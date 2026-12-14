
from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    HTTPException,
    Query
)
from sqlalchemy import or_

from app.core.config import settings
from app.db.database import SessionLocal
from app.db.models.document import Document, ProcessingHistory

from app.schemas.invoice import InvoiceCorrectionRequest

from app.services.document_processor import SUPPORTED_EXTENSIONS
from app.services.invoice_validator import validate_invoice

from app.workers.tasks import process_document_task


router = APIRouter()

UPLOAD_DIR = Path(settings.UPLOAD_DIR).resolve()
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024


def utc_now():
    return datetime.now(timezone.utc)


# Convert database document to JSON response
def document_to_dict(document):
    return {
        "id": document.id,
        "original_filename": document.original_filename,
        "stored_filename": document.stored_filename,
        "file_type": document.file_type,
        "file_size": document.file_size,
        "status": document.status,
        "task_id": document.task_id,
        "is_duplicate": document.is_duplicate,
        "extracted_text": document.extracted_text,
        "extracted_data": document.extracted_data,
        "validation_errors": document.validation_errors,
        "created_at": (
            document.created_at.isoformat()
            if document.created_at else None
        ),
        "updated_at": (
            document.updated_at.isoformat()
            if document.updated_at else None
        )
    }


# Get all invoice records from a document
def get_document_invoices(extracted_data):
    extracted_data = extracted_data or {}

    invoices = extracted_data.get("invoices") or []

    if not isinstance(invoices, list):
        invoices = []

    primary_invoice = extracted_data.get("invoice")

    if isinstance(primary_invoice, dict):
        if not invoices:
            invoices = [primary_invoice]
        elif invoices[0] != primary_invoice:
            invoices = [primary_invoice] + invoices[1:]

    return [
        invoice
        for invoice in invoices
        if isinstance(invoice, dict)
    ]


# Check duplicate invoices across single and multi-invoice documents
def check_duplicate_invoice(
    db,
    invoice_data,
    exclude_document_id=None
):
    invoice_number = invoice_data.get("invoice_number")
    supplier_name = invoice_data.get("supplier_name")

    if not invoice_number or not supplier_name:
        return False

    query = db.query(Document).filter(
        Document.status.in_(["completed", "needs_review"])
    )

    if exclude_document_id is not None:
        query = query.filter(
            Document.id != exclude_document_id
        )

    existing_documents = query.all()

    target_number = str(invoice_number).strip().casefold()
    target_supplier = str(supplier_name).strip().casefold()

    for existing in existing_documents:
        existing_data = existing.extracted_data or {}

        for old_invoice in get_document_invoices(existing_data):
            old_number = old_invoice.get("invoice_number")
            old_supplier = old_invoice.get("supplier_name")

            if not old_number or not old_supplier:
                continue

            if (
                str(old_number).strip().casefold() == target_number
                and str(old_supplier).strip().casefold() == target_supplier
            ):
                return True

    return False


# POST: Upload documents and queue background processing
@router.post("/upload")
async def upload_documents(files: list[UploadFile] = File(...)):

    if not files:
        raise HTTPException(
            status_code=400,
            detail="Please upload at least one document."
        )

    results = []

    for uploaded_file in files:

        original_name = Path(
            uploaded_file.filename or "unknown"
        ).name

        extension = Path(original_name).suffix.lower()

        destination = None
        db = SessionLocal()
        document = None
        database_saved = False

        try:
            # Validate file extension
            if extension not in SUPPORTED_EXTENSIONS:
                results.append({
                    "filename": original_name,
                    "status": "rejected",
                    "error": "Unsupported file format."
                })
                continue

            # Read uploaded file
            content = await uploaded_file.read(
                MAX_FILE_SIZE + 1
            )

            if not content:
                results.append({
                    "filename": original_name,
                    "status": "failed",
                    "error": "The uploaded file is empty."
                })
                continue

            # Validate file size
            if len(content) > MAX_FILE_SIZE:
                results.append({
                    "filename": original_name,
                    "status": "rejected",
                    "error": "File exceeds maximum upload size."
                })
                continue

            # Save uploaded file
            stored_name = f"{uuid4().hex}{extension}"
            destination = UPLOAD_DIR / stored_name

            destination.write_bytes(content)

            # Create database document
            document = Document(
                original_filename=original_name,
                stored_filename=stored_name,
                file_type=extension,
                file_size=len(content),
                status="queued",
                is_duplicate=False,
                task_id=None,
                extracted_text=None,
                extracted_data=None,
                validation_errors=[]
            )

            db.add(document)
            db.flush()

            db.add(ProcessingHistory(
                document_id=document.id,
                action="document_upload",
                status="queued",
                message=(
                    "Document uploaded successfully and "
                    "queued for background processing."
                )
            ))

            db.commit()
            db.refresh(document)

            database_saved = True

            # Dispatch Celery task
            try:
                task = process_document_task.delay(document.id)

                document.task_id = task.id
                document.updated_at = utc_now()

                db.commit()
                db.refresh(document)

                results.append({
                    "filename": original_name,
                    "document_id": document.id,
                    "status": "queued",
                    "task_id": document.task_id,
                    "database_saved": True,
                    "message": (
                        "Document uploaded and queued "
                        "for background processing."
                    )
                })

            except Exception as queue_error:

                db.rollback()

                document = db.query(Document).filter(
                    Document.id == document.id
                ).first()

                if document:
                    document.status = "failed"
                    document.updated_at = utc_now()

                    db.add(ProcessingHistory(
                        document_id=document.id,
                        action="background_processing",
                        status="failed",
                        message=(
                            "Unable to add document to processing "
                            f"queue: {str(queue_error)[:500]}"
                        )
                    ))

                    db.commit()

                results.append({
                    "filename": original_name,
                    "document_id": document.id if document else None,
                    "status": "failed",
                    "database_saved": True,
                    "error": (
                        "Document saved, but background "
                        "processing could not be started."
                    )
                })

        except Exception as exc:

            db.rollback()

            if (
                not database_saved
                and destination
                and destination.exists()
            ):
                destination.unlink()

            results.append({
                "filename": original_name,
                "status": "failed",
                "error": str(exc)
            })

        finally:
            db.close()
            await uploaded_file.close()

    return {
        "total_files": len(files),
        "queued": sum(
            item["status"] == "queued"
            for item in results
        ),
        "failed": sum(
            item["status"] == "failed"
            for item in results
        ),
        "rejected": sum(
            item["status"] == "rejected"
            for item in results
        ),
        "results": results
    }


# GET: List all documents
@router.get("/")
def get_all_documents(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    status: str | None = None
):
    db = SessionLocal()

    try:
        query = db.query(Document)

        if status:
            query = query.filter(
                Document.status == status
            )

        total = query.count()

        documents = (
            query
            .order_by(Document.created_at.desc())
            .offset((page - 1) * limit)
            .limit(limit)
            .all()
        )

        return {
            "total": total,
            "page": page,
            "limit": limit,
            "documents": [
                document_to_dict(doc)
                for doc in documents
            ]
        }

    finally:
        db.close()


# GET: Search documents
@router.get("/search")
def search_documents(
    q: str = Query(..., min_length=1),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100)
):
    db = SessionLocal()

    try:
        search_term = f"%{q.strip()}%"

        query = db.query(Document).filter(
            or_(
                Document.original_filename.ilike(search_term),
                Document.extracted_text.ilike(search_term)
            )
        )

        total = query.count()

        documents = (
            query
            .order_by(Document.created_at.desc())
            .offset((page - 1) * limit)
            .limit(limit)
            .all()
        )

        return {
            "query": q,
            "total": total,
            "page": page,
            "limit": limit,
            "documents": [
                document_to_dict(doc)
                for doc in documents
            ]
        }

    finally:
        db.close()


# GET: Get one document
@router.get("/{document_id}")
def get_document(document_id: int):
    db = SessionLocal()

    try:
        document = (
            db.query(Document)
            .filter(Document.id == document_id)
            .first()
        )

        if not document:
            raise HTTPException(
                status_code=404,
                detail="Document not found."
            )

        return document_to_dict(document)

    finally:
        db.close()


# GET: Get processing history
@router.get("/{document_id}/history")
def get_document_history(document_id: int):
    db = SessionLocal()

    try:
        document = (
            db.query(Document)
            .filter(Document.id == document_id)
            .first()
        )

        if not document:
            raise HTTPException(
                status_code=404,
                detail="Document not found."
            )

        history = (
            db.query(ProcessingHistory)
            .filter(
                ProcessingHistory.document_id == document_id
            )
            .order_by(
                ProcessingHistory.created_at.desc()
            )
            .all()
        )

        return {
            "document_id": document_id,
            "history": [
                {
                    "id": item.id,
                    "action": item.action,
                    "status": item.status,
                    "message": item.message,
                    "created_at": (
                        item.created_at.isoformat()
                        if item.created_at else None
                    )
                }
                for item in history
            ]
        }

    finally:
        db.close()


# PATCH: Manually correct invoice data
@router.patch("/{document_id}/correct")
def correct_invoice(
    document_id: int,
    correction: InvoiceCorrectionRequest
):
    db = SessionLocal()

    try:
        document = (
            db.query(Document)
            .filter(Document.id == document_id)
            .first()
        )

        if not document:
            raise HTTPException(
                status_code=404,
                detail="Document not found."
            )

        corrected_data = correction.model_dump()

        validation_errors = validate_invoice(corrected_data)

        is_duplicate = check_duplicate_invoice(
            db,
            corrected_data,
            exclude_document_id=document.id
        )

        if is_duplicate:
            validation_errors.append({
                "field": "invoice_number",
                "type": "duplicate_invoice",
                "message": (
                    "Duplicate invoice detected "
                    "for this supplier."
                )
            })

        extracted_data = dict(document.extracted_data or {})

        # Update primary invoice
        extracted_data["invoice"] = corrected_data

        # Synchronize first record in multi-invoice data
        existing_invoices = extracted_data.get("invoices") or []

        if existing_invoices:
            updated_invoices = list(existing_invoices)
            updated_invoices[0] = corrected_data
            extracted_data["invoices"] = updated_invoices
        else:
            extracted_data["invoices"] = [corrected_data]

        document.extracted_data = extracted_data
        document.validation_errors = validation_errors
        document.is_duplicate = is_duplicate

        document.status = (
            "needs_review"
            if validation_errors
            else "completed"
        )

        document.updated_at = utc_now()

        db.add(ProcessingHistory(
            document_id=document.id,
            action="manual_invoice_correction",
            status=document.status,
            message=(
                "Invoice data manually corrected and revalidated."
            )
        ))

        db.commit()
        db.refresh(document)

        return {
            "message": "Invoice corrected successfully.",
            "document": document_to_dict(document)
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Invoice correction failed: {str(exc)}"
        )

    finally:
        db.close()


# POST: Queue an existing document for background reprocessing
@router.post("/{document_id}/reprocess")
def reprocess_document(document_id: int):
    db = SessionLocal()

    try:
        document = (
            db.query(Document)
            .filter(Document.id == document_id)
            .first()
        )

        if not document:
            raise HTTPException(
                status_code=404,
                detail="Document not found."
            )

        file_path = UPLOAD_DIR / document.stored_filename

        if not file_path.exists():
            raise HTTPException(
                status_code=404,
                detail="Original uploaded file not found."
            )

        document.status = "queued"
        document.updated_at = utc_now()

        db.add(ProcessingHistory(
            document_id=document.id,
            action="document_reprocessing",
            status="queued",
            message=(
                "Document reprocessing requested and "
                "queued for background processing."
            )
        ))

        db.commit()
        db.refresh(document)

        try:
            task = process_document_task.delay(document.id)

            document.task_id = task.id
            document.updated_at = utc_now()

            db.commit()
            db.refresh(document)

        except Exception:

            db.rollback()

            document = db.query(Document).filter(
                Document.id == document_id
            ).first()

            if document:
                document.status = "failed"
                document.updated_at = utc_now()

                db.add(ProcessingHistory(
                    document_id=document.id,
                    action="document_reprocessing",
                    status="failed",
                    message="Unable to queue document reprocessing."
                ))

                db.commit()

            raise HTTPException(
                status_code=503,
                detail=(
                    "Document was found, but background "
                    "reprocessing could not be started."
                )
            )

        return {
            "message": "Document queued for reprocessing.",
            "document": document_to_dict(document)
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as exc:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail=f"Document reprocessing failed: {str(exc)}"
        )

    finally:
        db.close()
