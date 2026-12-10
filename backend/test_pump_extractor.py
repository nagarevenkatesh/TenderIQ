
from app.services.pump_extractor import identify_pumps

sample_text = """
Vertical turbine pumps P-101 to P-104.
Horizontal split casing pumps PU-201 to PU-203.
Chemical dosing pumps PMP/301 and PMP/302.
Submersible wastewater pump 101-P-01.
Air blowers AB-101 and AB-102.
Isolation valve VLV-11 and storage tank TK-02.
"""

results = identify_pumps(sample_text)

print("\nTENDERIQ PUMP IDENTIFICATION TEST")
print("=" * 50)

print("Total matches:", len(results))

for pump in results:
    print("\nPump ID:", pump["pump_id"])
    print("Description:", pump["description"])
    print("Matched by:", pump["matched_by"])
