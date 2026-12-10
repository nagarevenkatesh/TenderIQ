# TenderIQ
### AI-Powered Tender Requirement Extraction and Analysis System

TenderIQ is a web-based document analysis application designed to simplify the process of reviewing industrial tender documents. It extracts technical pump specifications and non-technical bidding requirements from multiple tender documents, helping users organize important information and reduce manual document review.

The application supports PDF documents, scanned documents, Excel spreadsheets, and images.

## Overview

Industrial tenders often contain large amounts of technical specifications, eligibility conditions, commercial terms, and submission requirements spread across multiple documents.

TenderIQ aims to make this process easier by automatically processing tender documents and presenting the extracted information in a structured and searchable format.

## Key Features

- **Multi-Document Upload:** Upload and process multiple tender documents together.
- **PDF Extraction:** Extract text from native PDF documents.
- **OCR Processing:** Extract text from scanned documents and images.
- **Excel Processing:** Read tender specifications from Excel worksheets.
- **Pump Identification:** Identify pump tags and related equipment requirements.
- **Equipment Discovery:** Discover pumps and other equipment from descriptions, schedule context, specifications and unfamiliar identifiers; low-confidence items are flagged for review.
- **Technical Requirement Extraction:** Extract specifications such as flow rate, head, motor power, speed, pressure, and efficiency.
- **Non-Technical Requirement Extraction:** Identify eligibility criteria, EMD, submission deadlines, payment terms, delivery conditions, penalties, and documentation requirements.
- **Source Traceability:** Maintain references to source documents, pages, worksheets, and rows wherever available.
- **Tender Analysis:** Organize extracted information for easier review.
- **Report Generation:** Generate PDF and Excel reports.
- **Analysis History:** Save and retrieve previously processed tender analyses.
- **Obligation and Criticality:** Keep mandatory, optional, conditional, prohibited, informational and unclear obligations separate from consequence-based criticality.

## Technology Stack

| Component | Technologies |
|---|---|
| Frontend | React.js, Vite, JavaScript, CSS |
| Backend | Python, FastAPI |
| Database | SQLite |
| PDF Processing | PyMuPDF |
| OCR | Tesseract OCR |
| Excel Processing | OpenPyXL |
| Data Processing | Python |
| API Testing | FastAPI Swagger UI |
| Version Control | Git, GitHub |

## Application Architecture

```text
                 TenderIQ
                    |
          React.js Frontend
                    |
               FastAPI
                    |
          Document Processing
                    |
        -------------------------
        |           |           |
       PDF        Excel       Images
        |           |           |
    PyMuPDF     OpenPyXL    Tesseract OCR
        |           |           |
        -------------------------
                    |
          Requirement Extraction
                    |
        -------------------------
        |                       |
 Technical Requirements   Non-Technical
        |                  Requirements
        -------------------------
                    |
           Structured Results
                    |
             SQLite Database
                    |
          PDF / Excel Reports
```

## Project Structure

```text
TenderIQ/
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   └── services/
│   │
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   ├── public/
│   ├── package.json
│   └── index.html
│
├── app/
├── .gitignore
└── README.md
```

*Note: Update this structure if your actual folder organization differs.*

## Installation and Setup

### Prerequisites

Install the following before running the application:

- Python 3.10 or later
- Node.js and npm
- Git
- Tesseract OCR

On Render, the root `apt.txt` installs the Tesseract executable. The Python package is installed from `backend/requirements.txt`. Locally, Tesseract can be found on `PATH`, or configured with `TESSERACT_CMD` (or `TESSERACT_PATH`). Missing OCR dependencies and execution failures are returned as document warnings instead of being treated as successful OCR.

### 1. Clone the repository

```bash
git clone https://github.com/nagarevenkatesh/TenderIQ.git
cd TenderIQ
```

### 2. Backend Setup

Open a terminal in the backend directory:

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the backend:

```bash
uvicorn app.main:app --reload
```

Backend API:

```text
http://127.0.0.1:8000
```

Swagger API documentation:

```text
http://127.0.0.1:8000/docs
```

### 3. Frontend Setup

Open another terminal:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Start the development server:

```bash
npm run dev
```

Frontend:

```text
http://localhost:5173
```

## How It Works

1. The user uploads a collection of tender documents.
2. The backend identifies the supported file formats.
3. Text is extracted from PDFs and Excel files.
4. OCR is applied to scanned PDFs and images when required.
5. The extraction modules identify pump information and technical specifications.
6. Non-technical bidding conditions are categorized.
7. Extracted information is presented through the web application.
8. Users can review the results and generate reports.

Equipment confidence scores are transparent heuristic evidence scores, not model probabilities or verified facts. All extracted values remain unverified until a reviewer checks the source. `TENDERIQ_CRITICALITY_RULES` can override criticality keyword groups with a JSON object containing `critical`, `high`, and `medium` arrays of regular expressions.

For a synthetic mixed-format pack, demonstration steps, screenshot checklist, and timed script, see [docs/DEMO_WORKFLOW.md](docs/DEMO_WORKFLOW.md). Confidential-data handling and the human-run GitHub history cleanup procedure are in [docs/SECURITY.md](docs/SECURITY.md).
The measured synthetic-only checks and unmeasured metrics are recorded in [docs/GENERALIZATION_EVALUATION.md](docs/GENERALIZATION_EVALUATION.md).

## Supported Document Formats

| Format | Extension |
|---|---|
| PDF | `.pdf` |
| Excel | `.xlsx` |
| PNG Image | `.png` |
| JPEG Image | `.jpg`, `.jpeg` |

## Future Enhancements

- Improved extraction accuracy across different tender formats.
- Advanced table and layout understanding.
- Better corrigendum and revision comparison.
- Requirement confidence and manual verification workflows.
- Support for additional document formats.
- Advanced tender comparison and analytics.

## Project Information

**Project Name:** TenderIQ  
**Domain:** Artificial Intelligence, Document Intelligence and Full-Stack Development

**Developer:** Venkatesh Nagare

**GitHub:** https://github.com/nagarevenkatesh/TenderIQ

---

*Note: TenderIQ is intended to assist with tender document review. Extracted requirements should be verified against their original source documents before making bidding decisions.*
