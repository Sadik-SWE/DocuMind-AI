
from io import BytesIO

from PIL import Image, ImageOps, ImageEnhance
import pytesseract

from app.core.config import settings


# Configure Tesseract executable path
if settings.TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD


def preprocess_image(image: Image.Image) -> Image.Image:
    """Improve image quality before OCR."""

    image = ImageOps.exif_transpose(image)
    image = image.convert("L")
    image = ImageOps.autocontrast(image)
    image = ImageEnhance.Contrast(image).enhance(1.5)

    return image


def extract_text_from_image(image: Image.Image) -> str:
    """Extract text from a PIL image using Tesseract."""

    processed_image = preprocess_image(image)

    try:
        text = pytesseract.image_to_string(
            processed_image,
            lang="eng",
            config="--oem 3 --psm 6"
        )

        return text.strip()

    except pytesseract.TesseractNotFoundError as exc:
        raise RuntimeError(
            "Tesseract OCR is not installed or its path is incorrect."
        ) from exc


def extract_text_from_image_bytes(file_bytes: bytes) -> str:
    """Extract text from image bytes, including multi-page TIFF."""

    try:
        image = Image.open(BytesIO(file_bytes))
        image.load()

        if image.format == "TIFF" and getattr(image, "n_frames", 1) > 1:
            page_texts = []

            for frame_index in range(image.n_frames):
                image.seek(frame_index)
                frame = image.copy()

                page_text = extract_text_from_image(frame)

                page_texts.append(
                    f"--- TIFF Page {frame_index + 1} ---\n{page_text}"
                )

            return "\n\n".join(page_texts)

        return extract_text_from_image(image)

    except (OSError, ValueError) as exc:
        raise ValueError(
            "Unable to read the image. The file may be corrupted."
        ) from exc
