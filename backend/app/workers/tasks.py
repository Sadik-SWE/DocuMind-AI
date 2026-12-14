
from pathlib import Path
from datetime import datetime, timezone

from app.workers.celery_app import celery_app
from app.core.config import settings
from app.db.database import SessionLocal
from app.db.models.document import Document, ProcessingHistory
from app.services.document_processor import process_document
from app.services.invoice_extractor import extract_invoice_records
from app.services.invoice_validator import validate_invoice


def utc_now():
    return datetime.now(timezone.utc)


def check_duplicate_invoice(db, invoice_data, exclude_document_id=None):
    invoice_number = invoice_data.get("invoice_number")
    supplier_name = invoice_data.get("supplier_name")

    if not invoice_number or not supplier_name:
        return False

    query = db.query(Document).filter(
        Document.is_duplicate.is_(False),
        Document.status.in_(["completed", "needs_review"])
    )

    if exclude_document_id is not None:
        query = query.filter(Document.id != exclude_document_id)

    for existing in query.all():
        existing_data = existing.extracted_data or {}

        existing_invoices = existing_data.get("invoices")

        if not existing_invoices:
            existing_invoices = [existing_data.get("invoice", {})]

        for old_invoice in existing_invoices:
            if not old_invoice:
                continue

            old_number = old_invoice.get("invoice_number")
            old_supplier = old_invoice.get("supplier_name")

            if not old_number or not old_supplier:
                continue

            same_number = (
                str(old_number).strip().casefold()
                == str(invoice_number).strip().casefold()
            )

            same_supplier = (
                str(old_supplier).strip().casefold()
                == str(supplier_name).strip().casefold()
            )

            if same_number and same_supplier:
                return True

    return False


@celery_app.task(
    bind=True,
    name="app.workers.tasks.process_document_task"
)
def process_document_task(self, document_id: int):
    db = SessionLocal()

    try:
        document = db.query(Document).filter(
            Document.id == document_id
        ).first()

        if document is None:
            return {
                "success": False,
                "message": f"Document {document_id} not found."
            }

        document.status = "processing"

        db.add(ProcessingHistory(
            document_id=document.id,
            action="background_processing",
            status="started",
            message="Celery worker started document processing."
        ))
        db.commit()

        file_path = (
            Path(settings.UPLOAD_DIR).resolve()
            / document.stored_filename
        )

        if not file_path.exists():
            raise FileNotFoundError(
                f"Uploaded file not found: {document.stored_filename}"
            )

        processing_result = process_document(str(file_path))
        extracted_text = processing_result.get("extracted_text", "")

        # Extract one or multiple invoices.
        csv_records = processing_result.get("records", [])

        invoices = extract_invoice_records(
            extracted_text,
            records=csv_records
        )

        if not invoices:
            raise ValueError("No invoice records could be extracted.")

        all_validation_errors = []
        duplicate_found = False

        # Validate every invoice independently.
        for index, invoice_data in enumerate(invoices):
            invoice_errors = validate_invoice(invoice_data)

            for error in invoice_errors:
                if isinstance(error, dict):
                    error = {
                        **error,
                        "invoice_index": index
                    }

                all_validation_errors.append(error)

            is_duplicate = check_duplicate_invoice(
                db,
                invoice_data,
                exclude_document_id=document.id
            )

            if is_duplicate:
                duplicate_found = True
                all_validation_errors.append({
                    "field": "invoice_number",
                    "type": "duplicate_invoice",
                    "invoice_index": index,
                    "message": (
                        "Duplicate invoice detected for the same supplier."
                    )
                })

        # Keep the first invoice in the legacy field for compatibility.
        primary_invoice = invoices[0]

        document.extracted_text = extracted_text
        document.extracted_data = {
            "invoice": primary_invoice,
            "invoices": invoices,
            "document_processing": processing_result
        }

        document.validation_errors = all_validation_errors
        document.is_duplicate = duplicate_found

        document.status = (
            "needs_review"
            if all_validation_errors
            else "completed"
        )

        document.updated_at = utc_now()

        db.add(ProcessingHistory(
            document_id=document.id,
            action="background_processing",
            status=document.status,
            message=(
                f"Processed {len(invoices)} invoice record(s). "
                + (
                    "Manual review is required."
                    if document.status == "needs_review"
                    else "Processing completed successfully."
                )
            )
        ))

        db.commit()

        return {
            "success": True,
            "document_id": document.id,
            "status": document.status,
            "invoice_count": len(invoices),
            "is_duplicate": duplicate_found,
            "validation_errors": all_validation_errors
        }

    except Exception as exc:
        db.rollback()

        document = db.query(Document).filter(
            Document.id == document_id
        ).first()

        if document is not None:
            document.status = "failed"
            document.updated_at = utc_now()

            db.add(ProcessingHistory(
                document_id=document.id,
                action="background_processing",
                status="failed",
                message=str(exc)[:1000]
            ))

            db.commit()

        raise

    finally:
        db.close()
