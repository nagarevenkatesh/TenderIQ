
from app.services.tender_analyzer import analyze_tender_folder

folder_path = (
    r"C:\Users\hp\Downloads"
    r"\analyzer-tensor-tender-challenge-pack\tender_01"
)

print("\nTENDERIQ CROSS-DOCUMENT ANALYSIS")
print("=" * 60)

try:
    result = analyze_tender_folder(folder_path)

    print("Total documents:", result["total_documents"])
    print("Processed documents:", result["processed_documents"])
    print("Failed documents:", result["failed_documents"])
    print("Unique pump IDs:", result["unique_pump_ids"])

    print("\nIDENTIFIED PUMPS")
    print("-" * 60)

    for pump in result["pumps"]:

        print("\nPump ID:", pump["pump_id"])

        for reference in pump["source_references"]:

            print("Source:", reference["filename"])
            print("Role:", reference["source_role"])
            print("Location:", reference["location"])
            print("Text:", reference["source_text"])

    if result["errors"]:
        print("\nPROCESSING ERRORS")
        for error in result["errors"]:
            print(error)

except Exception:
    import traceback
    traceback.print_exc()
