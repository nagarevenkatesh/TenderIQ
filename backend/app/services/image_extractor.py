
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

    extracted_text = extract_image_text(file_path)

    return {
        "filename": Path(file_path).name,
        "image_format": image_format,
        "width": width,
        "height": height,
        "extracted_text": extracted_text,
        "needs_review": len(extracted_text.strip()) < 30
    }
