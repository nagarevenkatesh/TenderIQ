
from app.services.excel_extractor import extract_excel_data

files = [
    r"C:\Users\hp\Downloads\analyzer-tensor-tender-challenge-pack\tender_01\AnnexB_RWQ_report.xlsx",
    r"C:\Users\hp\Downloads\analyzer-tensor-tender-challenge-pack\tender_01\BOQ_Schedule-B.xlsx"
]

for file_path in files:

    print("\n" + "=" * 60)
    print("Testing:", file_path.split("\\")[-1])
    print("=" * 60)

    try:
        result = extract_excel_data(file_path)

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
        import traceback
        traceback.print_exc()
