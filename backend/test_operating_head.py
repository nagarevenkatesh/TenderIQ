
from app.services.technical_requirement_extractor import (
    PATTERNS,
    convert_match_value
)

evidence = """
Rated head: 68 m; Operating
head range: 64 m to 72 m
Rated head: 72 m; Operating
head range: 68 m to 76 m
"""

pattern = PATTERNS["operating_head"]

matches = list(pattern.finditer(evidence))

print("\nOPERATING HEAD TEST")
print("=" * 40)

print("Matches found:", len(matches))

for match in matches:

    print("Evidence:", repr(match.group(0)))

    print(
        "Extracted value:",
        convert_match_value("operating_head", match)
    )
