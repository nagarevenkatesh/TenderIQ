
import pymupdf
from PIL import Image
import pytesseract

from app.services.ocr_service import extract_image_text

pdf_path = r"C:\Users\hp\Downloads\analyzer-tensor-tender-challenge-pack\tender_01\Annex F existing pumps.pdf"

print("Opening scanned PDF...")

document = pymupdf.open(pdf_path)

page = document[0]

# Convert PDF page into an image
pix = page.get_pixmap(dpi=250)

image_path = "annex_f_page.png"
pix.save(image_path)

document.close()

print("PDF page converted into image.")

# Run OCR
text = extract_image_text(image_path)

print("\nExtracted OCR text:")
print(text if text else "No text detected.")
