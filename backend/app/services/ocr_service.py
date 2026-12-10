"""Portable, observable Tesseract OCR helpers."""
import os
import shutil

_pytesseract = None

def configure_tesseract() -> dict:
    """Find Tesseract from TESSERACT_CMD/TESSERACT_PATH or the system PATH."""
    configured = os.getenv("TESSERACT_CMD") or os.getenv("TESSERACT_PATH")
    global _pytesseract
    try:
        import pytesseract as pytesseract_module
        _pytesseract = pytesseract_module
    except ImportError as exc:
        return {"available": False, "executable": None, "error": f"pytesseract is not installed: {exc}"}
    executable = configured or shutil.which("tesseract")
    if not executable:
        return {"available": False, "executable": None, "error": "Tesseract was not found. Install Tesseract OCR or set TESSERACT_CMD."}
    _pytesseract.pytesseract.tesseract_cmd = executable
    try:
        version = str(_pytesseract.get_tesseract_version())
    except Exception as exc:
        return {"available": False, "executable": executable, "error": f"Tesseract could not be started: {type(exc).__name__}: {exc}"}
    return {"available": True, "executable": executable, "version": version, "error": None}


def preprocess_image(image):
    """Normalize contrast and reduce noise before recognition."""
    from PIL import ImageOps, ImageFilter
    prepared = ImageOps.exif_transpose(image).convert("L")
    prepared = ImageOps.autocontrast(prepared)
    return prepared.filter(ImageFilter.MedianFilter(size=3))


def extract_image_text(image_path: str) -> dict:
    """Recognize image text and return outcome metadata with the text."""
    status = configure_tesseract()
    if not status["available"]:
        raise RuntimeError(status["error"])
    from PIL import Image
    with Image.open(image_path) as image:
        prepared = preprocess_image(image)
        attempts = []
        for rotation in (0, 90, 180, 270):
            candidate = prepared.rotate(rotation, expand=True)
            text = _pytesseract.image_to_string(candidate, lang="eng", config="--psm 11").strip()
            score = sum(character.isalnum() for character in text) + 3 * len(text.split())
            attempts.append((score, rotation, text))
        _, rotation, text = max(attempts, key=lambda item: item[0])
    return {
        "text": text,
        "ocr_attempted": True,
        "ocr_status": "success" if text else "no_text",
        "ocr_pages_processed": 1,
        "ocr_pages_failed": 0 if text else 1,
        "ocr_error": None,
        "ocr_rotation": rotation,
        "quality": {"characters": len(text), "review_required": len(text.strip()) < 30},
    }
