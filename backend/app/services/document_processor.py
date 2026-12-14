
from pathlib import Path
from io import BytesIO

import pymupdf
from PIL import Image

from app.services.ocr_service import (
    extract_text_from_image,
    extract_text_from_image_bytes
)

from app.services.spreadsheet_parser import (
    parse_excel,
    parse_csv
)


SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".jpg",
    ".jpeg",
    ".png",
    ".tif",
    ".tiff",
    ".xlsx",
    ".xls",
    ".csv"
}


def process_pdf(file_path: str) -> dict:
    """
    Extract text from digital and scanned PDF documents.
    Uses OCR when a PDF page has little or no digital text.
    """

    try:
        page_results = []
        all_text = []
        ocr_pages = 0

        with pymupdf.open(file_path) as document:

            if document.is_encrypted:
                raise ValueError(
                    "Password-protected PDF is not supported."
                )

            if not document.is_pdf:
                raise ValueError("Invalid PDF document.")

            for page_index, page in enumerate(document):

                extracted_text = page.get_text("text").strip()
                extraction_method = "digital_text"

                # Use OCR for scanned pages
                if len(extracted_text) < 30:

                    pixmap = page.get_pixmap(
                        matrix=pymupdf.Matrix(2, 2),
                        alpha=False
                    )

                    image = Image.frombytes(
                        "RGB",
                        (pixmap.width, pixmap.height),
                        pixmap.samples
                    )

                    extracted_text = extract_text_from_image(image)
                    extraction_method = "ocr"
                    ocr_pages += 1

                page_results.append({
                    "page_number": page_index + 1,
                    "method": extraction_method,
                    "text": extracted_text
                })

                all_text.append(
                    f"--- Page {page_index + 1} ---\n{extracted_text}"
                )

            page_count = len(document)

        return {
            "file_type": ".pdf",
            "page_count": page_count,
            "ocr_pages": ocr_pages,
            "pages": page_results,
            "extracted_text": "\n\n".join(all_text)
        }

    except ValueError:
        raise

    except Exception as exc:
        raise ValueError(
            f"PDF processing failed: {str(exc)}"
        ) from exc


def process_image(file_path: str) -> dict:
    """
    Extract text from JPG, JPEG, PNG and TIFF images.
    Supports multi-page TIFF files.
    """

    try:
        file_bytes = Path(file_path).read_bytes()

        with Image.open(BytesIO(file_bytes)) as image:
            page_count = getattr(image, "n_frames", 1)

        extracted_text = extract_text_from_image_bytes(file_bytes)

        return {
            "file_type": Path(file_path).suffix.lower(),
            "page_count": page_count,
            "ocr_pages": page_count,
            "extracted_text": extracted_text
        }

    except (OSError, ValueError) as exc:
        raise ValueError(
            f"Image processing failed: {str(exc)}"
        ) from exc


def process_document(file_path: str) -> dict:
    """
    Main document processing function.
    Detects file type and selects the appropriate pipeline.
    """

    path = Path(file_path)
    extension = path.suffix.lower()

    # Validate extension
    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file format: {extension}"
        )

    # Validate file existence
    if not path.exists() or not path.is_file():
        raise ValueError("Document file does not exist.")

    # Validate empty file
    if path.stat().st_size == 0:
        raise ValueError("The uploaded file is empty.")

    # PDF processing
    if extension == ".pdf":
        return process_pdf(str(path))

    # Image processing
    if extension in {".jpg", ".jpeg", ".png", ".tif", ".tiff"}:
        return process_image(str(path))

    # Excel processing
    if extension in {".xlsx", ".xls"}:
        return parse_excel(str(path))

    # CSV processing
    if extension == ".csv":
        return parse_csv(str(path))

    raise ValueError("No processing pipeline available.")
