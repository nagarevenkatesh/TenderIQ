# Generalization evaluation

Reproduce the synthetic unit evaluation from the repository root with:

```powershell
python backend/evaluation/run_synthetic_evaluation.py --output docs/generalization-evaluation.json
```

The checked-in [JSON report](generalization-evaluation.json) is a small synthetic fixture result, not a measured benchmark on independently collected tender packs. It reports equipment detection precision/recall/F1 of 1.00 on 11 labeled equipment mentions, technical pattern precision/recall/F1 of 1.00 on 9 labeled values, criticality accuracy of 1.00 on 6 clauses, and obligation accuracy of 1.00 on the same 6 clauses. A no-pump synthetic pack was correctly left without a pump match.

These small counts are only evidence that the tested examples behave as expected. They do not estimate accuracy on real tender documents. OCR success was **not measured** in the recorded run because `pytesseract` is not installed in the current environment. Commercial requirement extraction accuracy and source traceability accuracy were also not measured as end-to-end metrics.

Unit coverage includes unfamiliar identifier shapes, eleven equipment types, a description-only pump, no-pump pack, flow/head/power/voltage/frequency/material/dimension/standard/testing patterns, different obligations and criticality for clauses containing “shall”, negation, and conditional language. Rotated OCR is measured by the script only when Pillow, pytesseract, and a working Tesseract executable are installed. Multi-page scanned PDFs, varied table layouts, Excel source references, multiple real corrigenda, and end-to-end report provenance still need integration tests against authorized documents.
