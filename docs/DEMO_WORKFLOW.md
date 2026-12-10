# TenderIQ demonstration workflow

Use only tender documents that are public or explicitly authorized for the demonstration. `backend/demo/create_synthetic_pack.py` creates fictional PDF, XLSX, PNG, and corrigendum inputs for repeatable local demonstrations. Generated files go to a caller-selected directory and are not frontend assets.

## Demo checklist

- [ ] Start the backend with the supported dependencies installed and Tesseract available; record the configured OCR executable with `TESSERACT_CMD` when it is not on `PATH`.
- [ ] Start the Vite frontend and sign in with a demo account.
- [ ] Generate or select the authorized demo pack, then upload all PDF, XLSX, and image files together.
- [ ] Confirm document processing and OCR status, including pages that need review.
- [ ] Review detected equipment, unknown tags, unidentified equipment, confidence, and source locations.
- [ ] Review technical and commercial requirements, obligations, criticality reasons, and low-confidence items.
- [ ] Compare amendment entries with original requirements and confirm uncertain precedence remains flagged.
- [ ] Correct one extracted item in the review workflow and reopen the saved analysis.
- [ ] Generate the PDF and Excel reports and confirm the source references and warnings match the analysis.
- [ ] Remove generated demo inputs after the session if they contain anything other than synthetic material.

## Screenshot checklist

Capture the signed-in dashboard; uploaded document inventory with OCR statuses; equipment register with a nonstandard tag and an unidentified item; technical requirement evidence; commercial clauses showing different criticality for different `shall` clauses; amendment comparison; review edit and audit trail; PDF report pages; and Excel workbook sheets. Crop out account emails, local filesystem paths, tokens, and non-public tender details. Do not use Analyzer Tensor sample material.

## Report-generation checklist

- [ ] PDF includes the actual document inventory, equipment register, extracted requirements, commercial conditions, amendment history, warnings, and source references.
- [ ] Excel includes the executive summary, equipment register, pump requirements, commercial requirements, document inventory, validation, amendments, conflicts, missing data, and processing warnings.
- [ ] Confirm unverified values remain unverified and conflicting values are visible.

## 4–6 minute script (about 5 minutes)

1. **0:00–0:35 — Introduce the pack.** State that it is synthetic or authorized and show the mixed-format files selected for this run.
2. **0:35–1:10 — Upload and processing.** Upload the pack, show per-document status and OCR outcome, and call out any page requiring review.
3. **1:10–2:00 — Equipment discovery.** Show the equipment register. Point to a nonstandard identifier and an item without a formal tag; explain that tag text needs nearby equipment evidence.
4. **2:00–2:50 — Requirements and provenance.** Open a technical value and show the source file and page/sheet/row. Show the original text and unverified review status.
5. **2:50–3:40 — Commercial criticality.** Compare an EMD or rejection clause with an ordinary reporting clause. Both may say “shall”; obligation and consequence are displayed separately.
6. **3:40–4:20 — Amendments and review.** Show the amendment evidence, any unresolved conflict, edit one review record, and reopen the saved analysis.
7. **4:20–5:00 — Reports and limits.** Download PDF and Excel, show source and warning sections, and state that rule-based extraction supports review but requires human verification.

## Local verification commands

From the repository root:

```powershell
python backend/demo/create_synthetic_pack.py --output-dir .\demo-output
cd backend
python -m pytest -q test_generalization.py test_pump_extractor.py test_technical_requirements.py
```

The generated demo pack is local application input, not a checked-in fixture or public sample.
