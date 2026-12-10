from fastapi import FastAPI, UploadFile, File, HTTPException, Body, Depends, Query
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import tempfile
import logging
import os
import re
import mimetypes
import uuid
import sqlite3
import hashlib
import hmac
import base64
import json
import secrets
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from fastapi import Header

from app.services.document_inventory import create_document_inventory
from app.services.image_extractor import extract_image_data
from app.services.pdf_extractor import extract_pdf_text
from app.services.excel_extractor import extract_excel_data
from app.services.tender_analyzer import analyze_tender_folder
from app.services.technical_requirement_extractor import (
    extract_all_pump_requirements,
)
from app.services.document_processor import process_document
from app.services.clause_classifier import classify_clause

from app.services.report_generator import (
    build_report_data,
    generate_pdf_report,
    generate_excel_report,
)

# --------------------------------------------------
# LOGGING
# --------------------------------------------------

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --------------------------------------------------
# APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="TenderIQ",
    description="Intelligent Tender Requirement Extraction System",
    version="1.1.0",
)

# Allow the local React/Vite frontend to call this FastAPI backend.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SUPPORTED_TENDER_EXTENSIONS = {".pdf", ".xlsx", ".png", ".jpg", ".jpeg"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}

# Uploaded analysis files are retained here so users can reopen source evidence.
ANALYSIS_STORAGE_DIR = Path(__file__).resolve().parents[1] / "storage" / "analyses"
ANALYSIS_STORAGE_DIR.mkdir(parents=True, exist_ok=True)

# Review records are stored separately from retained tender source documents.
REVIEW_DB_PATH = Path(__file__).resolve().parents[1] / "storage" / "tenderiq_reviews.db"
AUTH_SECRET_PATH = REVIEW_DB_PATH.parent / "auth_secret.key"
TOKEN_LIFETIME_HOURS = 12


@contextmanager
def get_review_db():
    connection = sqlite3.connect(REVIEW_DB_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_review_database():
    REVIEW_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with get_review_db() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('admin', 'sales_engineer')),
                created_at TEXT NOT NULL
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS analysis_ownership (
                analysis_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS tender_analyses (
                analysis_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                title TEXT NOT NULL,
                status TEXT NOT NULL,
                summary_json TEXT NOT NULL,
                result_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_tender_analyses_user_created
            ON tender_analyses (user_id, created_at DESC)
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS review_records (
                analysis_id TEXT NOT NULL,
                review_key TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                corrected_value TEXT NOT NULL DEFAULT '',
                comment TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL,
                PRIMARY KEY (analysis_id, review_key)
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS review_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                analysis_id TEXT NOT NULL,
                review_key TEXT NOT NULL,
                status TEXT NOT NULL,
                corrected_value TEXT NOT NULL,
                comment TEXT NOT NULL,
                changed_at TEXT NOT NULL,
                user_id TEXT,
                user_name TEXT
            )
        """)
        history_columns = {row["name"] for row in connection.execute("PRAGMA table_info(review_history)").fetchall()}
        if "user_id" not in history_columns:
            connection.execute("ALTER TABLE review_history ADD COLUMN user_id TEXT")
        if "user_name" not in history_columns:
            connection.execute("ALTER TABLE review_history ADD COLUMN user_name TEXT")
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_review_history_analysis
            ON review_history (analysis_id, changed_at)
        """)


initialize_review_database()


def _auth_secret():
    AUTH_SECRET_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not AUTH_SECRET_PATH.exists():
        AUTH_SECRET_PATH.write_text(secrets.token_urlsafe(48), encoding="utf-8")
    return AUTH_SECRET_PATH.read_text(encoding="utf-8").strip().encode("utf-8")


def _password_hash(password: str, salt: bytes | None = None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 310000)
    return base64.urlsafe_b64encode(salt).decode() + "$" + base64.urlsafe_b64encode(digest).decode()


def _verify_password(password: str, stored: str):
    try:
        salt_text, digest_text = stored.split("$", 1)
        salt = base64.urlsafe_b64decode(salt_text.encode())
        expected = base64.urlsafe_b64decode(digest_text.encode())
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 310000)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def _make_token(user):
    now = int(datetime.now(timezone.utc).timestamp())
    header = base64.urlsafe_b64encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode()).decode().rstrip("=")
    payload = base64.urlsafe_b64encode(json.dumps({"sub": user["id"], "role": user["role"], "iat": now, "exp": now + TOKEN_LIFETIME_HOURS * 3600}, separators=(",", ":")).encode()).decode().rstrip("=")
    signing_input = f"{header}.{payload}"
    signature = base64.urlsafe_b64encode(hmac.new(_auth_secret(), signing_input.encode(), hashlib.sha256).digest()).decode().rstrip("=")
    return f"{signing_input}.{signature}"


def get_current_user(authorization: str | None = Header(default=None), access_token: str | None = Query(default=None)):
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:].strip()
    elif access_token:
        token = access_token.strip()
    else:
        raise HTTPException(status_code=401, detail="Please log in to continue.")
    try:
        header, payload, signature = token.split(".")
        signing_input = f"{header}.{payload}"
        expected = base64.urlsafe_b64encode(hmac.new(_auth_secret(), signing_input.encode(), hashlib.sha256).digest()).decode().rstrip("=")
        if not hmac.compare_digest(signature, expected):
            raise ValueError("Invalid signature")
        decoded = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        if int(decoded.get("exp", 0)) < int(datetime.now(timezone.utc).timestamp()):
            raise ValueError("Expired token")
        with get_review_db() as connection:
            user = connection.execute("SELECT id, name, email, role FROM users WHERE id = ?", (decoded.get("sub"),)).fetchone()
        if not user:
            raise ValueError("Unknown user")
        return dict(user)
    except Exception:
        raise HTTPException(status_code=401, detail="Your session is invalid or expired. Please log in again.")


def require_analysis_access(analysis_id: str, user):
    validate_analysis_id(analysis_id)
    with get_review_db() as connection:
        owner = connection.execute("SELECT user_id FROM analysis_ownership WHERE analysis_id = ?", (analysis_id,)).fetchone()
    if not owner or owner["user_id"] != user["id"]:
        raise HTTPException(status_code=404, detail="Tender analysis was not found.")


def validate_analysis_id(analysis_id: str):
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", analysis_id):
        raise HTTPException(status_code=400, detail="Invalid analysis ID.")
    if not (ANALYSIS_STORAGE_DIR / analysis_id).is_dir():
        raise HTTPException(status_code=404, detail="Tender analysis was not found.")



# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def save_upload_to_path(upload: UploadFile, destination: Path) -> None:
    """Save an uploaded file to a temporary destination."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    upload.file.seek(0)

    with destination.open("wb") as output_file:
        shutil.copyfileobj(upload.file, output_file)


def validate_upload_filename(filename: str | None, allowed_extensions: set[str]):
    """Return a safe basename and validate its extension."""
    if not filename:
        raise HTTPException(status_code=400, detail="Uploaded file has no filename.")

    safe_name = Path(filename).name
    extension = Path(safe_name).suffix.lower()

    if extension not in allowed_extensions:
        allowed = ", ".join(sorted(allowed_extensions))
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type. Allowed extensions: {allowed}",
        )

    return safe_name, extension


# --------------------------------------------------
# HOME ENDPOINT
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "Welcome to TenderIQ",
        "status": "running",
        "version": app.version,
    }


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/health")
def health_check():
    return {"status": "healthy"}


# --------------------------------------------------
# AUTHENTICATION AND USER ROLES
# --------------------------------------------------

@app.post("/auth/register")
def register_user(payload: dict = Body(...)):
    name = str(payload.get("name") or "").strip()
    email = str(payload.get("email") or "").strip().lower()
    password = str(payload.get("password") or "")
    if len(name) < 2 or len(name) > 100:
        raise HTTPException(status_code=400, detail="Name must contain 2 to 100 characters.")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(email) > 254:
        raise HTTPException(status_code=400, detail="Enter a valid email address.")
    if len(password) < 8 or len(password) > 128:
        raise HTTPException(status_code=400, detail="Password must be 8 to 128 characters.")
    with get_review_db() as connection:
        count = connection.execute("SELECT COUNT(*) AS total FROM users").fetchone()["total"]
        role = "admin" if count == 0 else "sales_engineer"
        user_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        try:
            connection.execute("INSERT INTO users (id, name, email, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?, ?)", (user_id, name, email, _password_hash(password), role, created_at))
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="An account with this email already exists.")
        if role == "admin":
            for folder in ANALYSIS_STORAGE_DIR.iterdir():
                if folder.is_dir():
                    connection.execute("INSERT OR IGNORE INTO analysis_ownership (analysis_id, user_id, created_at) VALUES (?, ?, ?)", (folder.name, user_id, created_at))
    user = {"id": user_id, "name": name, "email": email, "role": role}
    return {"access_token": _make_token(user), "token_type": "bearer", "user": user}


@app.post("/auth/login")
def login_user(payload: dict = Body(...)):
    email = str(payload.get("email") or "").strip().lower()
    password = str(payload.get("password") or "")
    with get_review_db() as connection:
        row = connection.execute("SELECT id, name, email, password_hash, role FROM users WHERE email = ?", (email,)).fetchone()
    if not row or not _verify_password(password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    user = {"id": row["id"], "name": row["name"], "email": row["email"], "role": row["role"]}
    return {"access_token": _make_token(user), "token_type": "bearer", "user": user}


@app.get("/auth/me")
def get_my_account(user: dict = Depends(get_current_user)):
    return {"user": user}


@app.get("/auth/users")
def list_users(user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only an administrator can manage users.")
    with get_review_db() as connection:
        rows = connection.execute("SELECT id, name, email, role, created_at FROM users ORDER BY created_at").fetchall()
    return {"users": [dict(row) for row in rows]}



# --------------------------------------------------
# NON-TECHNICAL TENDER CONDITION EXTRACTION
# --------------------------------------------------

NON_TECHNICAL_CATEGORIES = {
    "Eligibility & qualification": re.compile(r"\b(eligib|qualification|experience|turnover|similar work|completion certificate|registration|manufacturer|authorized dealer|blacklist|debar)\b", re.I),
    "Deadlines & schedule": re.compile(r"\b(deadline|due date|last date|closing date|bid submission|submission date|opening date|pre.?bid|validity period|completion period|delivery period)\b", re.I),
    "Deposits & fees": re.compile(r"\b(EMD|earnest money|bid security|security deposit|performance security|tender fee|processing fee|bank guarantee)\b", re.I),
    "Documents to submit": re.compile(r"\b(submit|submission|upload|certificate|undertaking|declaration|affidavit|PAN|GST|audited|balance sheet|power of attorney|authorization)\b", re.I),
    "Penalties & liquidated damages": re.compile(r"\b(penalt|liquidated damages|LD\b|delay damages|forfeit|termination|risk and cost)\b", re.I),
    "Payment & contract terms": re.compile(r"\b(payment|payment terms|advance|retention|invoice|warranty|guarantee|defect liability|taxes|GST|arbitration|jurisdiction|contract period)\b", re.I),
    "Site & delivery conditions": re.compile(r"\b(site visit|site condition|delivery|transportation|installation|commissioning|inspection|packing|forwarding|freight|insurance|consignee)\b", re.I),
}
def extract_non_technical_requirements(folder_path: str, processed_extractions: dict | None = None) -> list[dict]:
    """Extract categorized source clauses, reusing extraction results from pump analysis.

    OCR lines are preferred for scanned PDFs; each result retains page/sheet/row
    provenance. This is keyword-based triage, not legal interpretation.
    """
    folder = Path(folder_path)
    extracted, seen = [], set()
    processed_extractions = processed_extractions or {}
    for file_path in sorted(folder.iterdir()):
        if not file_path.is_file() or file_path.suffix.lower() not in SUPPORTED_TENDER_EXTENSIONS:
            continue
        if any(term in file_path.name.lower() for term in ("reference only", "as-built", "as built", "existing asset register")):
            continue
        try:
            extraction = processed_extractions.get(file_path.name)
            if extraction is None:
                processed = process_document(str(file_path))
                if processed.get("processing_status") == "failed":
                    logger.warning("Non-technical extraction skipped %s: %s", file_path.name, processed.get("error"))
                    continue
                extraction = processed.get("extraction_result", {})
            lines = []
            if "pages" in extraction:
                for page in extraction.get("pages", []):
                    page_no = page.get("page_number")
                    ocr_lines = page.get("ocr_lines") or []
                    if ocr_lines:
                        for item in ocr_lines:
                            line = str(item.get("text", "")).strip()
                            if line:
                                lines.append((line, {"page_number": page_no}, bool(page.get("ocr_used"))))
                    else:
                        for line in str(page.get("text", "")).splitlines():
                            if line.strip():
                                lines.append((line.strip(), {"page_number": page_no}, bool(page.get("ocr_used"))))
            elif "sheets" in extraction:
                for sheet in extraction.get("sheets", []):
                    for row in sheet.get("rows", []):
                        line = row.get("row_text") or " | ".join(str(v) for v in row.get("values", []) if v is not None)
                        if line.strip():
                            lines.append((line.strip(), {"sheet_name": sheet.get("sheet_name"), "row_number": row.get("row_number")}, False))
            elif extraction.get("extracted_text"):
                for line_no, line in enumerate(extraction["extracted_text"].splitlines(), 1):
                    if line.strip():
                        lines.append((line.strip(), {"image_line_number": line_no}, True))

            source_role = "amendment" if re.search(r"corrigendum|addendum|amendment", file_path.name, re.I) else "reference_only" if re.search(r"reference|as-built|as built|baseline", file_path.name, re.I) else "tender_source"
            for line, location, ocr_used in lines:
                categories = [name for name, pattern in NON_TECHNICAL_CATEGORIES.items() if pattern.search(line)]
                if not categories:
                    continue
                normalized = re.sub(r"\s+", " ", line).strip().lower()
                key = (file_path.name.lower(), normalized, tuple(categories), str(location))
                if key in seen:
                    continue
                seen.add(key)
                classification = classify_clause(line, categories[0])
                condition_confidence = 0.35 + 0.2 + 0.15 * bool(location) + 0.1 * (not ocr_used)
                extracted.append({
                    "category": categories[0],
                    "requirement_type": categories[0],
                    "text": line,
                    "original_text": line,
                    "obligation": classification["obligation"],
                    "mandatory": classification["obligation"] == "mandatory",
                    "criticality": classification["criticality"],
                    "criticality_reason": classification["reason"],
                    "criticality_confidence": classification["confidence"],
                    "criticality_confidence_score": classification["confidence_score"],
                    "priority": "critical" if classification["criticality"] == "critical" else "important" if classification["criticality"] in {"high", "medium"} else "routine",
                    "source": {"filename": file_path.name, "location": location, "document_role": source_role, "ocr_used": ocr_used},
                    "confidence": "low" if ocr_used else "medium",
                    "confidence_score": round(max(0.0, condition_confidence - (0.15 if ocr_used else 0.0)), 2),
                    "confidence_method": "category_and_source_evidence_score_not_probability",
                    "extraction_method": "ocr_keyword_match" if ocr_used else "text_keyword_match",
                    "validation_status": "unverified",
                    "verification_status": "pending",
                    "review_status": "needs_review" if classification["needs_review"] or ocr_used else "unverified",
                })
        except Exception as exc:
            logger.warning("Non-technical extraction skipped %s: %s", file_path.name, exc)
    return extracted

# --------------------------------------------------
# SINGLE PDF UPLOAD
# --------------------------------------------------

@app.post("/upload-pdf")
async def upload_pdf(file: UploadFile = File(...)):
    _, extension = validate_upload_filename(file.filename, {".pdf"})
    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as temp_file:
            temp_path = Path(temp_file.name)

        save_upload_to_path(file, temp_path)
        result = extract_pdf_text(str(temp_path))
        result["filename"] = Path(file.filename).name

        logger.info("PDF processed successfully: %s", file.filename)
        return result

    except HTTPException:
        raise
    except Exception as error:
        logger.exception("PDF processing failed")
        raise HTTPException(
            status_code=500,
            detail=f"PDF processing failed: {str(error)}",
        )
    finally:
        if temp_path:
            temp_path.unlink(missing_ok=True)
        await file.close()


# --------------------------------------------------
# SINGLE EXCEL UPLOAD
# --------------------------------------------------

@app.post("/upload-excel")
async def upload_excel(file: UploadFile = File(...)):
    _, extension = validate_upload_filename(file.filename, {".xlsx"})
    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as temp_file:
            temp_path = Path(temp_file.name)

        save_upload_to_path(file, temp_path)
        result = extract_excel_data(str(temp_path))
        result["filename"] = Path(file.filename).name

        logger.info("Excel processed successfully: %s", file.filename)
        return result

    except HTTPException:
        raise
    except Exception as error:
        logger.exception("Excel processing failed")
        raise HTTPException(
            status_code=500,
            detail=f"Excel processing failed: {str(error)}",
        )
    finally:
        if temp_path:
            temp_path.unlink(missing_ok=True)
        await file.close()


# --------------------------------------------------
# SINGLE IMAGE UPLOAD
# --------------------------------------------------

@app.post("/upload-image")
async def upload_image(file: UploadFile = File(...)):
    _, extension = validate_upload_filename(file.filename, IMAGE_EXTENSIONS)
    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as temp_file:
            temp_path = Path(temp_file.name)

        save_upload_to_path(file, temp_path)
        result = extract_image_data(str(temp_path))
        result["filename"] = Path(file.filename).name

        logger.info("Image processed successfully: %s", file.filename)
        return result

    except HTTPException:
        raise
    except Exception as error:
        logger.exception("Image processing failed")
        raise HTTPException(
            status_code=500,
            detail=f"Image processing failed: {str(error)}",
        )
    finally:
        if temp_path:
            temp_path.unlink(missing_ok=True)
        await file.close()


# --------------------------------------------------
# COMPLETE TENDER ANALYSIS
# --------------------------------------------------

@app.post("/analyze-tender")
@app.post("/api/analyze-tender")
async def analyze_tender(files: list[UploadFile] = File(...), user: dict = Depends(get_current_user)):
    """
    Analyse multiple tender documents and retain the original uploads
    for later source-evidence viewing.
    """
    if not files:
        raise HTTPException(
            status_code=400,
            detail="Please upload at least one tender document.",
        )

    validated_files = []
    for upload in files:
        safe_name, extension = validate_upload_filename(
            upload.filename,
            SUPPORTED_TENDER_EXTENSIONS,
        )
        validated_files.append((upload, safe_name, extension))

    analysis_id = str(uuid.uuid4())
    tender_folder = ANALYSIS_STORAGE_DIR / analysis_id

    try:
        tender_folder.mkdir(parents=True, exist_ok=False)

        for index, (upload, safe_name, extension) in enumerate(
            validated_files, start=1
        ):
            stored_name = f"{index:03d}_{safe_name}"
            destination = tender_folder / stored_name
            save_upload_to_path(upload, destination)

        logger.info(
            "Starting tender analysis %s for %s uploaded documents",
            analysis_id,
            len(validated_files),
        )

        with get_review_db() as connection:
            connection.execute("INSERT INTO analysis_ownership (analysis_id, user_id, created_at) VALUES (?, ?, ?)", (analysis_id, user["id"], datetime.now(timezone.utc).isoformat()))

        tender_analysis = analyze_tender_folder(str(tender_folder))
        technical_requirements = extract_all_pump_requirements(tender_analysis)
        equipment_results = []
        for item in tender_analysis.get("equipment", []):
            extracted = extract_all_pump_requirements({"pumps": [{
                "pump_id": item.get("equipment_id"),
                "source_references": item.get("source_references", []),
            }]})["pump_requirements"]
            equipment_results.append({
                **item,
                "requirements": extracted[0]["requirements"] if extracted else [],
                "needs_review": item.get("needs_review", False) or any(req.get("review_status") != "verified" for req in (extracted[0]["requirements"] if extracted else [])),
            })

        response = {
            "analysis_id": analysis_id,
            "status": (
                "completed_with_errors" if tender_analysis.get("failed_documents", 0) else
                "completed_with_warnings" if any(item.get("status") != "completed" for item in tender_analysis.get("document_status", [])) else
                "completed"
            ),
            "summary": {
                "total_documents": tender_analysis.get("total_documents", 0),
                "processed_documents": tender_analysis.get("processed_documents", 0),
                "failed_documents": tender_analysis.get("failed_documents", 0),
                "documents_with_warnings": sum(1 for item in tender_analysis.get("document_status", []) if item.get("status") != "completed"),
                "unique_pump_ids": tender_analysis.get("unique_pump_ids", 0),
                "total_equipment": len(tender_analysis.get("equipment", [])),
                "total_pumps": technical_requirements.get("total_pumps", 0),
                "total_requirements": sum(len(item.get("requirements", [])) for item in equipment_results),
                "pumps_needing_review": technical_requirements.get(
                    "pumps_needing_review", 0
                ),
            },
            "documents": {
                "processed": tender_analysis.get("document_status", []),
                "failed": tender_analysis.get("errors", []),
            },
            "pumps": technical_requirements.get("pump_requirements", []),
            "equipment": equipment_results,
            "non_technical_requirements": extract_non_technical_requirements(str(tender_folder), tender_analysis.get("processed_extractions", {})),
        }

        source_names = [Path(item[1]).stem for item in validated_files]
        tender_title = source_names[0] if source_names else f"Tender analysis {analysis_id[:8]}"
        if len(tender_title) > 100:
            tender_title = tender_title[:97] + "..."
        with get_review_db() as connection:
            connection.execute(
                """INSERT INTO tender_analyses
                   (analysis_id, user_id, title, status, summary_json, result_json, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (analysis_id, user["id"], tender_title, response["status"],
                 json.dumps(response["summary"], ensure_ascii=False),
                 json.dumps(response, ensure_ascii=False),
                 datetime.now(timezone.utc).isoformat()),
            )

        logger.info(
            "Tender analysis %s finished: %s pumps, %s requirements",
            analysis_id,
            response["summary"]["total_pumps"],
            response["summary"]["total_requirements"],
        )
        return response

    except HTTPException:
        shutil.rmtree(tender_folder, ignore_errors=True)
        with get_review_db() as connection:
            connection.execute("DELETE FROM analysis_ownership WHERE analysis_id = ?", (analysis_id,))
            connection.execute("DELETE FROM tender_analyses WHERE analysis_id = ?", (analysis_id,))
        raise
    except ValueError as error:
        shutil.rmtree(tender_folder, ignore_errors=True)
        with get_review_db() as connection:
            connection.execute("DELETE FROM analysis_ownership WHERE analysis_id = ?", (analysis_id,))
            connection.execute("DELETE FROM tender_analyses WHERE analysis_id = ?", (analysis_id,))
        logger.warning("Tender analysis validation error: %s", error)
        raise HTTPException(status_code=400, detail=str(error))
    except Exception as error:
        shutil.rmtree(tender_folder, ignore_errors=True)
        with get_review_db() as connection:
            connection.execute("DELETE FROM analysis_ownership WHERE analysis_id = ?", (analysis_id,))
            connection.execute("DELETE FROM tender_analyses WHERE analysis_id = ?", (analysis_id,))
        logger.exception("Tender analysis failed")
        raise HTTPException(
            status_code=500,
            detail=f"Tender analysis failed: {str(error)}",
        )
    finally:
        for upload in files:
            await upload.close()


@app.get("/analyses")
def list_tender_analyses(user: dict = Depends(get_current_user), search: str = Query(default="", max_length=100)):
    """List the signed-in user's saved tender analyses."""
    with get_review_db() as connection:
        rows = connection.execute(
            """SELECT analysis_id, title, status, summary_json, created_at
               FROM tender_analyses WHERE user_id = ? AND title LIKE ?
               ORDER BY created_at DESC""",
            (user["id"], f"%{search.strip()}%"),
        ).fetchall()
    items = []
    for row in rows:
        try:
            summary = json.loads(row["summary_json"])
        except (TypeError, json.JSONDecodeError):
            summary = {}
        items.append({
            "analysis_id": row["analysis_id"],
            "title": row["title"],
            "status": row["status"],
            "summary": summary,
            "created_at": row["created_at"],
        })
    return {"analyses": items, "total": len(items)}


@app.get("/analyses/{analysis_id}")
def get_saved_tender_analysis(analysis_id: str, user: dict = Depends(get_current_user)):
    """Reopen a previously completed analysis owned by the signed-in user."""
    require_analysis_access(analysis_id, user)
    with get_review_db() as connection:
        row = connection.execute(
            "SELECT result_json FROM tender_analyses WHERE analysis_id = ? AND user_id = ?",
            (analysis_id, user["id"]),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Saved analysis result is unavailable. Only analyses completed after Tender Management was enabled can be reopened.")
    try:
        return json.loads(row["result_json"])
    except json.JSONDecodeError:
        raise HTTPException(status_code=500, detail="The saved analysis result could not be read.")


@app.get("/analyses/{analysis_id}/validation")
def validate_saved_tender_analysis(
    analysis_id: str,
    user: dict = Depends(get_current_user),
):
    """Build validation results from the saved analysis owned by this user."""
    require_analysis_access(analysis_id, user)

    with get_review_db() as connection:
        row = connection.execute(
            "SELECT result_json FROM tender_analyses WHERE analysis_id = ? AND user_id = ?",
            (analysis_id, user["id"]),
        ).fetchone()

    if not row:
        raise HTTPException(
            status_code=404,
            detail="Saved tender analysis result was not found.",
        )

    try:
        analysis = json.loads(row["result_json"])
        report_data = build_report_data(analysis)

        if not isinstance(report_data, dict):
            raise ValueError("Report validation returned an invalid result.")

        return {
            "analysis_id": analysis_id,
            **report_data,
        }

    except HTTPException:
        raise
    except Exception as error:
        logger.exception("Tender validation failed: %s", analysis_id)
        raise HTTPException(
            status_code=500,
            detail=f"Tender validation failed: {str(error)}",
        )


@app.get("/analyses/{analysis_id}/reports/pdf")
def download_tender_pdf_report(
    analysis_id: str,
    user: dict = Depends(get_current_user),
):
    """Generate and download a PDF report for an owned analysis."""
    require_analysis_access(analysis_id, user)

    with get_review_db() as connection:
        row = connection.execute(
            "SELECT result_json FROM tender_analyses WHERE analysis_id = ? AND user_id = ?",
            (analysis_id, user["id"]),
        ).fetchone()

    if not row:
        raise HTTPException(
            status_code=404,
            detail="Saved tender analysis result was not found.",
        )

    try:
        analysis = json.loads(row["result_json"])
        report_dir = ANALYSIS_STORAGE_DIR / analysis_id / "reports"
        report_dir.mkdir(parents=True, exist_ok=True)
        report_path = report_dir / "tender_report.pdf"

        generate_pdf_report(analysis, report_path)

        if not report_path.is_file() or report_path.stat().st_size == 0:
            raise RuntimeError("PDF generator did not create a valid report.")

        return FileResponse(
            path=report_path,
            media_type="application/pdf",
            filename=f"TenderIQ_Report_{analysis_id}.pdf",
        )

    except HTTPException:
        raise
    except Exception as error:
        logger.exception("PDF report generation failed: %s", analysis_id)
        raise HTTPException(
            status_code=500,
            detail=f"PDF report generation failed: {str(error)}",
        )


@app.get("/analyses/{analysis_id}/reports/excel")
def download_tender_excel_report(
    analysis_id: str,
    user: dict = Depends(get_current_user),
):
    """Generate and download an Excel report for an owned analysis."""
    require_analysis_access(analysis_id, user)

    with get_review_db() as connection:
        row = connection.execute(
            "SELECT result_json FROM tender_analyses WHERE analysis_id = ? AND user_id = ?",
            (analysis_id, user["id"]),
        ).fetchone()

    if not row:
        raise HTTPException(
            status_code=404,
            detail="Saved tender analysis result was not found.",
        )

    try:
        analysis = json.loads(row["result_json"])
        report_dir = ANALYSIS_STORAGE_DIR / analysis_id / "reports"
        report_dir.mkdir(parents=True, exist_ok=True)
        report_path = report_dir / "tender_report.xlsx"

        generate_excel_report(analysis, report_path)

        if not report_path.is_file() or report_path.stat().st_size == 0:
            raise RuntimeError("Excel generator did not create a valid report.")

        return FileResponse(
            path=report_path,
            media_type=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
            filename=f"TenderIQ_Report_{analysis_id}.xlsx",
        )

    except HTTPException:
        raise
    except Exception as error:
        logger.exception("Excel report generation failed: %s", analysis_id)
        raise HTTPException(
            status_code=500,
            detail=f"Excel report generation failed: {str(error)}",
        )


@app.get("/documents/{analysis_id}/{filename}")
def open_analysis_document(analysis_id: str, filename: str, user: dict = Depends(get_current_user)):
    """Safely serve an original document retained from a completed analysis."""
    require_analysis_access(analysis_id, user)

    safe_name = Path(filename).name
    if safe_name != filename or safe_name in {"", ".", ".."}:
        raise HTTPException(status_code=400, detail="Invalid document filename.")

    analysis_folder = (ANALYSIS_STORAGE_DIR / analysis_id).resolve()
    document_path = (analysis_folder / safe_name).resolve()

    if document_path.parent != analysis_folder or not document_path.is_file():
        raise HTTPException(status_code=404, detail="Source document was not found.")

    media_type = mimetypes.guess_type(document_path.name)[0] or "application/octet-stream"
    return FileResponse(
        path=document_path,
        media_type=media_type,
        headers={"Content-Disposition": f'inline; filename="{safe_name}"'},
    )


# --------------------------------------------------


# --------------------------------------------------
# REVIEW WORKFLOW PERSISTENCE
# --------------------------------------------------

@app.get("/analyses/{analysis_id}/reviews")
def get_analysis_reviews(analysis_id: str, user: dict = Depends(get_current_user)):
    """Return saved review records for one retained tender analysis."""
    require_analysis_access(analysis_id, user)
    with get_review_db() as connection:
        rows = connection.execute(
            """SELECT review_key, status, corrected_value, comment, updated_at
               FROM review_records WHERE analysis_id = ?""",
            (analysis_id,),
        ).fetchall()
    return {
        "analysis_id": analysis_id,
        "records": {
            row["review_key"]: {
                "status": row["status"],
                "correctedValue": row["corrected_value"],
                "comment": row["comment"],
                "updatedAt": row["updated_at"],
            }
            for row in rows
        },
    }


@app.put("/analyses/{analysis_id}/reviews")
def save_analysis_review(analysis_id: str, payload: dict = Body(...), user: dict = Depends(get_current_user)):
    """Upsert a review record and append an audit-history entry."""
    require_analysis_access(analysis_id, user)
    review_key = payload.get("key")
    record = payload.get("record") or {}
    if not isinstance(review_key, str) or not review_key.strip() or len(review_key) > 1000:
        raise HTTPException(status_code=400, detail="A valid review key is required.")

    status = record.get("status", "pending")
    if status not in {"pending", "verified", "incorrect", "needs_review"}:
        raise HTTPException(status_code=400, detail="Invalid review status.")

    corrected_value = str(record.get("correctedValue") or "")
    comment = str(record.get("comment") or "")
    if len(corrected_value) > 5000 or len(comment) > 10000:
        raise HTTPException(status_code=400, detail="Review fields exceed the allowed length.")

    changed_at = datetime.now(timezone.utc).isoformat()
    with get_review_db() as connection:
        connection.execute(
            """INSERT INTO review_records
               (analysis_id, review_key, status, corrected_value, comment, updated_at)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(analysis_id, review_key) DO UPDATE SET
                 status=excluded.status,
                 corrected_value=excluded.corrected_value,
                 comment=excluded.comment,
                 updated_at=excluded.updated_at""",
            (analysis_id, review_key, status, corrected_value, comment, changed_at),
        )
        connection.execute(
            """INSERT INTO review_history
               (analysis_id, review_key, status, corrected_value, comment, changed_at, user_id, user_name)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (analysis_id, review_key, status, corrected_value, comment, changed_at, user["id"], user["name"]),
        )
    return {"status": "saved", "key": review_key, "updatedAt": changed_at}


@app.get("/analyses/{analysis_id}/review-history")
def get_analysis_review_history(analysis_id: str, user: dict = Depends(get_current_user)):
    """Return the audit trail for review changes in one analysis."""
    require_analysis_access(analysis_id, user)
    with get_review_db() as connection:
        rows = connection.execute(
            """SELECT review_key, status, corrected_value, comment, changed_at, user_name
               FROM review_history WHERE analysis_id = ? ORDER BY id DESC""",
            (analysis_id,),
        ).fetchall()
    return {
        "analysis_id": analysis_id,
        "history": [
            {
                "key": row["review_key"],
                "status": row["status"],
                "correctedValue": row["corrected_value"],
                "comment": row["comment"],
                "changedAt": row["changed_at"],
                "changedBy": row["user_name"] or "Earlier reviewer",
            }
            for row in rows
        ],
    }


# DOCUMENT INVENTORY
# --------------------------------------------------

@app.get("/inventory")
def get_document_inventory():
    folder_path = os.getenv("TENDERIQ_DOCUMENTS_DIR")

    if not folder_path:
        raise HTTPException(
            status_code=500,
            detail=(
                "TENDERIQ_DOCUMENTS_DIR environment variable "
                "is not configured."
            ),
        )

    try:
        return create_document_inventory(folder_path)

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception as error:
        logger.exception("Document inventory failed")
        raise HTTPException(
            status_code=500,
            detail=f"Inventory processing failed: {str(error)}",
        )
