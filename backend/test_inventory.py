
from app.services.document_inventory import create_document_inventory
import os

def main():
    folder_path = os.environ.get("TENDERIQ_DOCUMENTS_DIR")
    if not folder_path:
        raise SystemExit("Set TENDERIQ_DOCUMENTS_DIR to an authorized tender folder.")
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
        print(type(error).__name__, error)


if __name__ == "__main__":
    main()
