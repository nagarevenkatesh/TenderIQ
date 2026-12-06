from pathlib import Path
from app.services.pdf_extractor import extract_pdf_text
from app.services.excel_extractor import extract_excel_data
from app.services.image_extractor import extract_image_data

SUPPORTED_EXTENSIONS = {".pdf", ".xlsx", ".png", ".jpg", ".jpeg"}


def process_document(file_path: str) -> dict:
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Document not found: {file_path}")
    extension = path.suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported document format: {extension}")
    extractors = {".pdf": extract_pdf_text, ".xlsx": extract_excel_data, ".png": extract_image_data, ".jpg": extract_image_data, ".jpeg": extract_image_data}
    try:
        result = extractors[extension](str(path))
        status = result.get("processing_status", "completed")
        return {"filename": path.name, "file_type": extension[1:].upper(), "processing_status": status, "extraction_result": result}
    except Exception as exc:
        return {"filename": path.name, "file_type": extension[1:].upper(), "processing_status": "failed", "error": f"{type(exc).__name__}: {exc}", "extraction_result": {}}
