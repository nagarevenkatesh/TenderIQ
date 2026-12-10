"""Portable OCR availability check; never creates tender-derived files."""
from app.services.ocr_service import configure_tesseract


def test_ocr_availability_is_explicit():
    status = configure_tesseract()
    assert isinstance(status.get("available"), bool)
    if not status["available"]:
        assert status.get("error")


if __name__ == "__main__":
    print(configure_tesseract())
