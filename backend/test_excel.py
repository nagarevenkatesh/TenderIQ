
from pathlib import Path
import os
from app.services.excel_extractor import extract_excel_data

def main():
    folder = os.environ.get("TENDERIQ_DOCUMENTS_DIR")
    if not folder:
        raise SystemExit("Set TENDERIQ_DOCUMENTS_DIR to an authorized tender folder.")
    files = sorted(Path(folder).glob("*.xlsx"))
    for file_path in files:

        print("\n" + "=" * 60)
        print("Testing:", file_path.name)
        print("=" * 60)

        try:
            result = extract_excel_data(str(file_path))

            print("Extraction successful!")
            print("Filename:", result["filename"])
            print("Total sheets:", result["total_sheets"])

            for sheet in result["sheets"]:
                print("\nSheet name:", sheet["sheet_name"])
                print("Total rows:", sheet["total_rows"])
                print("Extracted rows:", len(sheet["rows"]))

            # Display first 5 extracted rows
                for row in sheet["rows"][:5]:
                    print(row)

        except Exception as error:
            print(type(error).__name__, error)


if __name__ == "__main__":
    main()
