
from pathlib import Path
from PIL import Image

from app.services.ocr_service import extract_image_text


def extract_image_data(file_path: str) -> dict:
    """
    Extract text and metadata from tender drawing images.
    """

    image = Image.open(file_path)

    width, height = image.size
    image_format = image.format

    ocr = extract_image_text(file_path)
    extracted_text = ocr["text"]

    return {
        "filename": Path(file_path).name,
        "image_format": image_format,
        "width": width,
        "height": height,
        "extracted_text": extracted_text,
        "needs_review": ocr["quality"]["review_required"],
        "ocr": ocr,
        "ocr_attempted": ocr["ocr_attempted"],
        "ocr_status": ocr["ocr_status"],
        "ocr_pages_processed": ocr["ocr_pages_processed"],
        "ocr_pages_failed": ocr["ocr_pages_failed"],
        "ocr_error": ocr["ocr_error"],
        "ocr_rotation": ocr["ocr_rotation"],
        "ocr_quality": {"pages_requiring_review": [1] if ocr["quality"]["review_required"] else []},
        "processing_status": "completed" if ocr["ocr_status"] == "success" else "completed_with_warnings",
    }
