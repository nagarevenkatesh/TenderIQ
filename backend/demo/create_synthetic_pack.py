"""Create a fictional mixed-format TenderIQ demo pack for local use."""
import argparse
from pathlib import Path

from openpyxl import Workbook
from PIL import Image, ImageDraw, ImageFont
import pymupdf


def write_pdf(path: Path, pages: list[str]):
    document = pymupdf.open()
    for content in pages:
        page = document.new_page()
        page.insert_textbox(pymupdf.Rect(48, 48, 550, 790), content, fontsize=12)
    document.save(path)
    document.close()


def create_pack(output_dir: Path):
    output_dir.mkdir(parents=True, exist_ok=True)
    write_pdf(output_dir / "01_Tender_Notice.pdf", [
        "FICTIONAL DEMONSTRATION TENDER — NOT A LIVE PROCUREMENT\n"
        "Bidder eligibility: firms shall provide two relevant project references.\n"
        "The bid shall include EMD of INR 5,000. Failure to include EMD results in rejection.\n"
        "The supplier shall submit routine progress updates each month.\n"
        "Delivery shall occur within 10 weeks after the purchase order."
    ])
    write_pdf(output_dir / "02_Technical_Specification.pdf", [
        "FICTIONAL EQUIPMENT SCHEDULE\n"
        "P-101 | Transfer pump | Quantity 1 duty + 1 standby\n"
        "Rated flow: 45 m3/h; rated head: 32 m; motor power: 7.5 kW.\n"
        "XV-02 | Isolation valve | Quantity 2 | DN 80.\n"
        "Tank TK-01 | Storage tank | Capacity 2,000 litres."
    ])
    write_pdf(output_dir / "03_Corrigendum_01.pdf", [
        "FICTIONAL CORRIGENDUM 01 — 10 December 2026\n"
        "Replace the pump rated head requirement with 35 m. Other requirements remain unchanged."
    ])

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Schedule"
    for row in [
        ["Item", "Description", "Equipment tag", "Qty", "Rated flow", "Unit", "Remarks"],
        [1, "Transfer pump", "P-101", 2, 45, "m3/h", "1 duty + 1 standby"],
        [2, "Air compressor", "AC/07", 1, "", "", "Oil free"],
        [3, "Local pressure transmitter", "PT-301", 2, "", "", "4-20 mA"],
    ]:
        sheet.append(row)
    workbook.save(output_dir / "04_Equipment_Schedule.xlsx")

    image = Image.new("RGB", (900, 500), "white")
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.truetype("arial.ttf", 30)
    except OSError:
        font = ImageFont.load_default()
    draw.text((40, 60), "FICTIONAL PUMP ROOM DRAWING", fill="black", font=font)
    draw.text((40, 130), "Pump P-101   Flow 45 m3/h   Head 32 m", fill="black", font=font)
    draw.text((40, 200), "Valve XV-02   DN 80", fill="black", font=font)
    image.rotate(90, expand=True).save(output_dir / "05_Rotated_Drawing.png")
    return output_dir


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    print(create_pack(args.output_dir.resolve()))
