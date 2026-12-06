
from app.services.pump_extractor import identify_pumps

sample_text = """
Vertical turbine pumps RWP-101 to RWP-104.
Horizontal split casing pumps CWP-201 to CWP-203.
Filter backwash pumps BWP-301 and BWP-302.
PAC dosing pumps DP-401 to DP-403.
Submersible wash-water recovery pumps SDP-501 and SDP-502.
Main electric fire pump FFP-601.
Diesel fire pump FFP-602.
Jockey pump FFP-603.

Air blowers AB-101 and AB-102.
Valves and electrical panels.
"""

results = identify_pumps(sample_text)

print("\nTENDERIQ PUMP IDENTIFICATION TEST")
print("=" * 50)

print("Total matches:", len(results))

for pump in results:
    print("\nPump ID:", pump["pump_id"])
    print("Description:", pump["description"])
    print("Matched by:", pump["matched_by"])
