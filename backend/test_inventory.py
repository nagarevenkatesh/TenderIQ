
from app.services.document_inventory import create_document_inventory

folder_path = (
    r"C:\Users\hp\Downloads"
    r"\analyzer-tensor-tender-challenge-pack\tender_01"
)

try:
    result = create_document_inventory(folder_path)

    print("\nTENDERIQ DOCUMENT INVENTORY")
    print("=" * 50)

    print("Total documents:", result["total_documents"])

    for index, document in enumerate(result["documents"], start=1):
        print(f"\nDocument {index}")
        print("Filename:", document["filename"])
        print("Type:", document["file_type"])
        print("Status:", document["status"])

except Exception as error:
    import traceback
    traceback.print_exc()
