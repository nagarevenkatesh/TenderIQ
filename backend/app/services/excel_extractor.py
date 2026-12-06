from pathlib import Path
import pandas as pd


def extract_excel_data(file_path: str) -> dict:
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Excel workbook not found: {file_path}")
    if path.suffix.lower() != ".xlsx":
        raise ValueError("Only .xlsx workbooks are supported. Convert legacy .xls files to .xlsx first.")

    sheets, errors = [], []
    with pd.ExcelFile(path, engine="openpyxl") as workbook:
        for sheet_name in workbook.sheet_names:
            try:
                frame = pd.read_excel(workbook, sheet_name=sheet_name, header=None, dtype=object).fillna("")
                rows = []
                for row_number, row in enumerate(frame.values.tolist(), start=1):
                    values = []
                    for value in row:
                        if pd.isna(value):
                            values.append("")
                        elif isinstance(value, float) and value.is_integer():
                            values.append(str(int(value)))
                        else:
                            values.append(str(value).strip())
                    if any(v.strip() for v in values):
                        rows.append({"row_number": row_number, "values": values, "row_text": " | ".join(values)})
                sheets.append({"sheet_name": sheet_name, "total_rows": len(frame), "rows": rows, "status": "completed"})
            except Exception as exc:
                errors.append({"sheet_name": sheet_name, "error": f"{type(exc).__name__}: {exc}"})
                sheets.append({"sheet_name": sheet_name, "total_rows": 0, "rows": [], "status": "failed"})
    return {"filename": path.name, "total_sheets": len(sheets), "sheets": sheets, "errors": errors, "processing_status": "completed_with_errors" if errors else "completed"}
