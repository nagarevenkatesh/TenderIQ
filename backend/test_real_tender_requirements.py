
from app.services.tender_analyzer import analyze_tender_folder
from app.services.technical_requirement_extractor import (
    extract_all_pump_requirements
)

TENDER_FOLDER = (
    r"C:\Users\hp\Downloads\analyzer-tensor-tender-challenge-pack"
    r"\tender_01"
)


def main():

    print("\nPROCESSING TENDER DOCUMENTS")
    print("=" * 50)

    tender_analysis = analyze_tender_folder(TENDER_FOLDER)

    print("Documents processed:", tender_analysis["processed_documents"])
    print("Failed documents:", tender_analysis["failed_documents"])
    print("Unique pump IDs:", tender_analysis["unique_pump_ids"])

    print("\nEXTRACTING TECHNICAL REQUIREMENTS")
    print("=" * 50)

    result = extract_all_pump_requirements(tender_analysis)

    print("Total pumps:", result["total_pumps"])
    print("Total requirements:", result["total_requirements"]),
    print("Pumps needing review:", result["pumps_needing_review"])

    for pump in result["pump_requirements"]:

        print("\nPump ID:", pump["pump_id"])
        print("Requirement count:", pump["requirement_count"])

        if not pump["requirements"]:
            print("No technical requirements detected.")
            continue

        for item in pump["requirements"]:

            print(
                "Requirement:",
                item["requirement"]
            )

            print(
                "Value:",
                item["value"]
            )

            print(
                "Source:",
                item["source"]["filename"]
            )

            print(
                "Location:",
                item["source"]["location"]
            )

            print(
                "Review status:",
                item["review_status"]
            )

            print("-" * 30)


if __name__ == "__main__":
    main()
