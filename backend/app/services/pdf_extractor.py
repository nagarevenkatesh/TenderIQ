from pathlib import Path
from io import BytesIO
import re

import pymupdf
from app.services.ocr_service import configure_tesseract, preprocess_image


def text_quality_score(text: str) -> int:
    if not text:
        return 0
    return sum(ch.isalnum() for ch in text) + 3 * len(re.findall(r"[A-Za-z0-9]{2,}", text))


def _ocr_page(page, pytesseract, image_module):
    pix = page.get_pixmap(dpi=300, colorspace=pymupdf.csRGB, alpha=False)
    image = preprocess_image(image_module.open(BytesIO(pix.tobytes("png"))))
    best = {"score": -1, "text": "", "rotation": 0, "data": None}
    for rotation in (0, 90, 180, 270):
        rotated = image.rotate(rotation, expand=True)
        data = pytesseract.image_to_data(
            rotated, lang="eng", config="--psm 4",
            output_type=pytesseract.Output.DICT
        )
        words = [w.strip() for w in data.get("text", []) if w and w.strip()]
        candidate = " ".join(words)
        score = text_quality_score(candidate)
        if score > best["score"]:
            best = {"score": score, "text": candidate, "rotation": rotation, "data": data}
    if not best["text"]:
        return "", 0, []

    data = best["data"]
    grouped = {}
    count = len(data.get("text", []))
    for i in range(count):
        word = str(data["text"][i]).strip()
        if not word:
            continue
        key = (data.get("block_num", [0]*count)[i], data.get("par_num", [0]*count)[i], data.get("line_num", [0]*count)[i])
        grouped.setdefault(key, []).append({
            "text": word,
            "left": int(data["left"][i]),
            "top": int(data["top"][i]),
            "width": int(data["width"][i]),
            "height": int(data["height"][i]),
            "confidence": float(data.get("conf", [-1]*count)[i])
        })
    lines = []
    for key in sorted(grouped):
        row = sorted(grouped[key], key=lambda w: w["left"])
        lines.append({"text": " ".join(w["text"] for w in row), "words": row})
    return best["text"], best["rotation"], lines


def extract_pdf_text(file_path: str) -> dict:
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"PDF not found: {file_path}")

    ocr_engine = configure_tesseract()
    pytesseract_module = None
    PILImage = None
    if ocr_engine["available"]:
        try:
            import pytesseract as pytesseract_module
            from PIL import Image as PILImage
        except ImportError as exc:
            ocr_engine = {"available": False, "error": f"OCR Python dependency is unavailable: {exc}"}

    pages = []
    with pymupdf.open(str(path)) as document:
        for page_number, page in enumerate(document, start=1):
            native = page.get_text("text").strip()
            scanned = len(re.sub(r"\s+", "", native)) < 30
            text, method, used, rotation, error, ocr_lines = native, "pymupdf", False, 0, None, []
            if scanned:
                if pytesseract_module is None:
                    method, error = "ocr_unavailable", ocr_engine["error"]
                else:
                    try:
                        text, rotation, ocr_lines = _ocr_page(page, pytesseract_module, PILImage)
                        if text:
                            method, used = "tesseract_ocr", True
                        else:
                            method = "ocr_no_text"
                    except Exception as exc:
                        method, error, text = "ocr_failed", f"{type(exc).__name__}: {exc}", ""
            pages.append({
                "page_number": page_number,
                "text": text,
                "is_scanned": scanned,
                "ocr_used": used,
                "ocr_attempted": scanned,
                "ocr_rotation": rotation,
                "extraction_method": method,
                "ocr_error": error,
                "ocr_lines": ocr_lines,
            })

    ocr_pages = sum(p["ocr_used"] for p in pages)
    failed = sum(p["extraction_method"] in {"ocr_failed", "ocr_unavailable", "ocr_no_text"} for p in pages if p["is_scanned"])
    attempted = sum(page["ocr_attempted"] for page in pages)
    succeeded = sum(page["ocr_used"] for page in pages)
    return {
        "filename": path.name,
        "total_pages": len(pages),
        "ocr_pages_processed": ocr_pages,
        "ocr_pages_failed": failed,
        "ocr_attempted": attempted > 0,
        "ocr_status": "not_needed" if not attempted else "success" if failed == 0 else "partial_failure" if succeeded else "failed",
        "ocr_error": next((page["ocr_error"] for page in pages if page["ocr_error"]), None),
        "ocr_quality": {"pages_requiring_review": [page["page_number"] for page in pages if page["is_scanned"] and (not page["text"] or len(page["text"].strip()) < 30)]},
        "processing_status": "completed_with_warnings" if failed else "completed",
        "pages": pages,
    }
