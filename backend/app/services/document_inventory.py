
from pathlib import Path


SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".xlsx",
    ".png",
    ".jpg",
    ".jpeg"
}


def create_document_inventory(folder_path: str) -> dict:
    """
    Scan a folder and create an inventory of
    supported tender documents.
    """

    folder = Path(folder_path)

    if not folder.exists() or not folder.is_dir():
        raise ValueError("Invalid document folder.")

    documents = []

    for file_path in sorted(folder.iterdir()):

        if not file_path.is_file():
            continue

        extension = file_path.suffix.lower()

        if extension not in SUPPORTED_EXTENSIONS:
            continue

        documents.append({
            "filename": file_path.name,
            "file_type": extension.replace(".", "").upper(),
            "file_path": str(file_path),
            "status": "pending"
        })

    return {
        "total_documents": len(documents),
        "documents": documents
    }
