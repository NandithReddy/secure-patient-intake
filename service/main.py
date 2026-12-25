"""FastAPI service.

The SSN disclosure policy
------------------------
The original project could not decide who sees a Social Security Number. Its
README said clinicians; its code (`routes/patients.ts:56`) gave it to admins
and masked it for clinicians; its frontend (`Dashboard.tsx:238`) did the
reverse of the backend, so in practice nobody ever saw one and the clinician
edit form was unusable.

That was not a bug so much as an absent policy. Here is a policy, built on
separation of duties and HIPAA's "minimum necessary" principle:

  admin      Operates the system. Manages users, reads the audit log,
             verifies the hash chain. Never sees PHI. Not a clinician.
  clinician  Treats patients. Sees masked SSNs by default. May "break glass"
             to reveal one, must state a reason, and every reveal is written
             to the audit log.

Nobody sees a full SSN as a side effect of listing patients. The SSN is
encrypted at rest, so the database file alone discloses nothing.
"""

from __future__ import annotations

import os
import time
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Annotated, Any, Literal

from deid.audit import AuditLog
from deid.config import O_LOGIT_PENALTY
from deid.guard import EgressGuard, PhiLeakBlocked
from deid.redactors.rules import RuleRedactor
from deid.types import apply_redaction
from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator

from . import db, security
from .logging_config import configure_logging

log = configure_logging()

AUDIT_PATH = Path(__file__).resolve().parent.parent / "data" / "audit.jsonl"
RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"

audit = AuditLog(AUDIT_PATH)

MODEL_DIR = Path(__file__).resolve().parent.parent / "models" / "deid-roberta"


def _build_detector():
    """Prefer the trained local model; fall back to rules.

    Both run entirely in this process — EgressGuard rejects any detector whose
    `transmits_offsite` is True, so the LLM redactor can never end up here by
    accident. The fallback is loud rather than silent: a service quietly serving
    a 20.81% leak rate because a checkpoint was missing is worse than one that
    refuses to start.
    """
    if MODEL_DIR.exists():
        try:
            from deid.redactors.transformer import TransformerRedactor
            return TransformerRedactor(MODEL_DIR, o_logit_penalty=O_LOGIT_PENALTY)
        except ImportError:
            log.warning(
                "checkpoint present but torch is not installed; "
                "falling back to the rule baseline (~20.81% leak on the benchmark). "
                "Install with: pip install -e '.[ml]'",
                extra={"extra_fields": {"model_dir": str(MODEL_DIR), "detector": "rules"}},
            )
    else:
        log.warning(
            "no trained checkpoint found; serving the rule baseline "
            "(~20.81% leak on the benchmark). "
            "Train one: python -m deid.train --out models/deid-roberta --n-synth 200 --epochs 6",
            extra={"extra_fields": {"model_dir": str(MODEL_DIR), "detector": "rules"}},
        )
    return RuleRedactor()


detector = _build_detector()
guard = EgressGuard(detector, audit)

REPO_URL = "https://github.com/NandithReddy/secure-patient-intake"

TAGS_METADATA = [
    {"name": "auth", "description": "Login and the current-user probe. Passwords are "
     "bcrypt-hashed; sessions are short-lived JWTs."},
    {"name": "patients", "description": "Patient records. SSNs are encrypted at rest and "
     "masked in every list; revealing one is a separate, audited, clinician-only action."},
    {"name": "de-identification", "description": "The local detector and the egress guard — "
     "the trust boundary that refuses to transmit anything still containing PHI."},
    {"name": "audit", "description": "The tamper-evident, hash-chained audit log. Admin-only."},
    {"name": "benchmark", "description": "Evaluation reports generated into `results/`."},
    {"name": "system", "description": "Liveness and which detector is serving."},
]

app = FastAPI(
    title="Secure Patient Intake",
    summary="PHI de-identification with a measured trust boundary.",
    description=(
        "A service built around one rule: **note text never leaves this machine "
        "un-redacted.**\n\n"
        "- Detection runs locally. The `EgressGuard` fails closed — a detector "
        "error blocks the send rather than letting raw PHI through.\n"
        "- Social Security Numbers are encrypted at rest and masked everywhere. "
        "Revealing one is a deliberate, clinician-only, audited act.\n"
        "- Every compliance-relevant action is written to a hash-chained audit "
        "log that detects tampering.\n\n"
        f"Source: [{REPO_URL}]({REPO_URL})."
    ),
    version="0.1.0",
    openapi_tags=TAGS_METADATA,
    contact={"name": "Nandith Reddy", "url": REPO_URL},
    license_info={"name": "MIT", "url": f"{REPO_URL}/blob/main/LICENSE"},
)
# Which frontends may call this API. In production, set DEID_CORS_ORIGINS to the
# Vercel URL (comma-separated for more than one), e.g.
#   DEID_CORS_ORIGINS=https://secure-patient-intake.vercel.app
# Defaults to the local dev server so nothing breaks on a laptop.
_ORIGINS = os.environ.get(
    "DEID_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
)
ALLOWED_ORIGINS = [o.strip() for o in _ORIGINS.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
bearer = HTTPBearer(auto_error=False)


@app.middleware("http")
async def log_requests(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Trace every request as one structured log line, and tag it with an id.

    Only metadata is logged — method, path, status, duration. Request and
    response bodies (which may carry PHI) are never touched.
    """
    request_id = uuid.uuid4().hex[:12]
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
    log.info(
        "request",
        extra={"extra_fields": {
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "duration_ms": duration_ms,
        }},
    )
    response.headers["X-Request-ID"] = request_id
    return response


# ------------------------------------------------------------------ schemas
class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    username: str


class PatientIn(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    dob: str = Field(min_length=1, max_length=32)
    ssn: str
    symptoms: str = ""
    clinical_notes: str = ""

    @field_validator("ssn")
    @classmethod
    def ssn_must_be_nine_digits(cls, v: str) -> str:
        digits = "".join(c for c in v if c.isdigit())
        if len(digits) != 9:
            # The original had this check only in the React form, so any direct
            # API call could overwrite a stored SSN with the string "***-**-1441".
            raise ValueError("SSN must contain exactly 9 digits")
        return f"{digits[:3]}-{digits[3:5]}-{digits[5:]}"


class PatientOut(BaseModel):
    id: str
    full_name: str
    dob: str
    ssn: str  # always masked; see /patients/{id}/ssn to reveal
    symptoms: str
    clinical_notes: str
    created_by: int


class RevealRequest(BaseModel):
    reason: str = Field(min_length=8, max_length=500)


class RedactRequest(BaseModel):
    text: str = Field(min_length=1, max_length=100_000)


class SpanOut(BaseModel):
    start: int
    end: int
    category: str
    text: str


class RedactResponse(BaseModel):
    redacted_text: str
    spans: list[SpanOut]
    counts: dict[str, int]
    latency_ms: float
    safe_to_transmit: bool


class EgressRequest(BaseModel):
    text: str
    destination: str = "anthropic:claude-opus-4-8"


class EgressResidualSpan(BaseModel):
    start: int
    end: int
    category: str


class EgressResponse(BaseModel):
    allowed: bool
    destination: str
    reason: str | None = None
    residual: list[EgressResidualSpan] | None = None
    chars_transmitted: int | None = None


class RevealResponse(BaseModel):
    ssn: str
    audited: bool
    reason: str


class HealthResponse(BaseModel):
    status: str
    detector: str
    detector_is_local: bool


class User(BaseModel):
    id: int
    username: str
    role: Literal["admin", "clinician"]


# --------------------------------------------------------------- dependencies
def current_user(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing bearer token")
    payload = security.decode_token(creds.credentials)
    if not payload:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    return User(id=int(payload["sub"]), username=payload["username"],
                role=payload["role"])


def require_role(*roles: str) -> Callable[..., User]:
    def dep(user: Annotated[User, Depends(current_user)]) -> User:
        if user.role not in roles:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                f"Role {user.role!r} may not perform this action",
            )
        return user
    return dep


CurrentUser = Annotated[User, Depends(current_user)]
Clinician = Annotated[User, Depends(require_role("clinician"))]
Admin = Annotated[User, Depends(require_role("admin"))]


# ---------------------------------------------------------------- lifecycle
@app.on_event("startup")
def _startup() -> None:
    db.init_db()
    with db.connect() as conn:
        row = conn.execute(
            "SELECT id FROM users WHERE role='clinician' LIMIT 1"
        ).fetchone()
    if row:
        db.seed_demo_patients(row["id"])
    log.info(
        "startup",
        extra={"extra_fields": {
            "detector": detector.name,
            "detector_is_local": not detector.transmits_offsite,
        }},
    )


# --------------------------------------------------------------------- auth
@app.post("/api/auth/login", response_model=TokenResponse, tags=["auth"],
          summary="Log in and receive a JWT")
def login(body: LoginRequest, request: Request) -> TokenResponse:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE username = ?", (body.username,)
        ).fetchone()

    # Hash even on a missing user so response time does not reveal which
    # usernames exist.
    stored = row["password_hash"] if row else security.hash_password("dummy")
    if not security.verify_password(body.password, stored) or row is None:
        audit.record("LOGIN_FAILED", username=body.username,
                     ip=request.client.host if request.client else None)
        log.warning("login_failed", extra={"extra_fields": {"username": body.username}})
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")

    audit.record("LOGIN", actor_id=row["id"], actor_role=row["role"])
    log.info("login", extra={"extra_fields": {
        "actor_id": row["id"], "actor_role": row["role"]}})
    return TokenResponse(
        access_token=security.create_token(row["id"], row["username"], row["role"]),
        role=row["role"], username=row["username"],
    )


@app.get("/api/auth/me", response_model=User, tags=["auth"],
         summary="Return the authenticated user")
def me(user: CurrentUser) -> User:
    return user


# ----------------------------------------------------------------- patients
def _to_out(row: Any) -> PatientOut:
    return PatientOut(
        id=row["id"], full_name=row["full_name"], dob=row["dob"],
        ssn=f"***-**-{row['ssn_last4']}",
        symptoms=row["symptoms"], clinical_notes=row["clinical_notes"],
        created_by=row["created_by"],
    )


@app.get("/api/patients", response_model=list[PatientOut], tags=["patients"],
         summary="List patients (SSNs masked)")
def list_patients(user: CurrentUser) -> list[PatientOut]:
    """Both roles list patients. Neither sees an SSN here."""
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT * FROM patients ORDER BY created_at DESC"
        ).fetchall()
    audit.record("VIEW_PATIENTS", actor_id=user.id, actor_role=user.role,
                 count=len(rows))
    return [_to_out(r) for r in rows]


@app.post("/api/patients", response_model=PatientOut,
          status_code=status.HTTP_201_CREATED, tags=["patients"],
          summary="Create a patient (clinician only)")
def create_patient(body: PatientIn, user: Clinician) -> PatientOut:
    pid = str(uuid.uuid4())
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO patients (id, created_by, full_name, dob, "
            "ssn_encrypted, ssn_last4, symptoms, clinical_notes) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (pid, user.id, body.full_name, body.dob,
             security.encrypt_field(body.ssn), body.ssn[-4:],
             body.symptoms, body.clinical_notes),
        )
        row = conn.execute("SELECT * FROM patients WHERE id=?", (pid,)).fetchone()
    audit.record("CREATE_PATIENT", actor_id=user.id, actor_role=user.role,
                 patient_id=pid)
    return _to_out(row)


@app.put("/api/patients/{patient_id}", response_model=PatientOut, tags=["patients"],
         summary="Update one of your patients (clinician only)")
def update_patient(patient_id: str, body: PatientIn, user: Clinician) -> PatientOut:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT * FROM patients WHERE id=?", (patient_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Patient not found")
        if row["created_by"] != user.id:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not your patient")
        conn.execute(
            "UPDATE patients SET full_name=?, dob=?, ssn_encrypted=?, "
            "ssn_last4=?, symptoms=?, clinical_notes=? WHERE id=?",
            (body.full_name, body.dob, security.encrypt_field(body.ssn),
             body.ssn[-4:], body.symptoms, body.clinical_notes, patient_id),
        )
        row = conn.execute(
            "SELECT * FROM patients WHERE id=?", (patient_id,)
        ).fetchone()
    audit.record("EDIT_PATIENT", actor_id=user.id, actor_role=user.role,
                 patient_id=patient_id)
    return _to_out(row)


@app.delete("/api/patients/{patient_id}", status_code=status.HTTP_204_NO_CONTENT,
            tags=["patients"], summary="Delete one of your patients (clinician only)")
def delete_patient(patient_id: str, user: Clinician) -> None:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT created_by FROM patients WHERE id=?", (patient_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Patient not found")
        if row["created_by"] != user.id:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not your patient")
        conn.execute("DELETE FROM patients WHERE id=?", (patient_id,))
    audit.record("DELETE_PATIENT", actor_id=user.id, actor_role=user.role,
                 patient_id=patient_id)


@app.post("/api/patients/{patient_id}/ssn", response_model=RevealResponse,
          tags=["patients"], summary="Break glass: reveal a full SSN (clinician only, audited)")
def reveal_ssn(patient_id: str, body: RevealRequest, user: Clinician) -> dict:
    """Break-glass. Clinicians only, reason required, always audited.

    An admin calling this gets a 403. Managing the system does not entitle you
    to a patient's Social Security Number.
    """
    with db.connect() as conn:
        row = conn.execute(
            "SELECT ssn_encrypted FROM patients WHERE id=?", (patient_id,)
        ).fetchone()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Patient not found")

    audit.record("REVEAL_SSN", actor_id=user.id, actor_role=user.role,
                 patient_id=patient_id, reason=body.reason)
    return {"ssn": security.decrypt_field(row["ssn_encrypted"]),
            "audited": True, "reason": body.reason}


# ---------------------------------------------------------------- de-id core
@app.post("/api/deid/redact", response_model=RedactResponse, tags=["de-identification"],
          summary="Redact a note with the local detector")
def redact(body: RedactRequest, user: CurrentUser) -> RedactResponse:
    """Run the local detector. Note text never leaves this process."""
    t0 = time.perf_counter()
    spans = detector.find(body.text)
    elapsed = (time.perf_counter() - t0) * 1000.0

    counts: dict[str, int] = {}
    for s in spans:
        counts[s.category.value] = counts.get(s.category.value, 0) + 1

    redacted = apply_redaction(body.text, spans)
    audit.record("REDACT", actor_id=user.id, actor_role=user.role,
                 chars=len(body.text), redactions=counts)

    return RedactResponse(
        redacted_text=redacted,
        spans=[SpanOut(start=s.start, end=s.end, category=s.category.value,
                       text=s.text) for s in spans],
        counts=counts,
        latency_ms=round(elapsed, 3),
        # Re-inspect the *output* through the guard, which ignores the detector's
        # false positives on its own [**NAME**] markers. Any span left here is a
        # genuinely incomplete redaction.
        safe_to_transmit=not guard.inspect(redacted),
    )


@app.post("/api/deid/egress", response_model=EgressResponse,
          response_model_exclude_none=True, tags=["de-identification"],
          summary="Attempt to transmit through the guard")
def attempt_egress(body: EgressRequest, user: CurrentUser) -> dict:
    """Ask the guard to transmit. Demonstrates the boundary refusing raw PHI."""
    try:
        guard.send(
            body.text, destination=body.destination,
            fn=lambda safe: safe, actor_id=user.id, actor_role=user.role,
        )
    except PhiLeakBlocked as e:
        log.info("egress_blocked", extra={"extra_fields": {
            "destination": body.destination, "residual_spans": len(e.spans)}})
        return {
            "allowed": False,
            "destination": body.destination,
            "reason": str(e),
            "residual": [
                {"start": s.start, "end": s.end, "category": s.category.value}
                for s in e.spans
            ],
        }
    return {"allowed": True, "destination": body.destination,
            "chars_transmitted": len(body.text)}


# -------------------------------------------------------------------- audit
@app.get("/api/audit", tags=["audit"], summary="Read the audit log and verify its chain")
def read_audit(user: Admin, limit: int = 200) -> dict:
    """Admins read the log. Clinicians do not audit themselves."""
    entries = list(audit.read())
    verification = audit.verify()
    return {
        "entries": entries[-limit:][::-1],
        "total": len(entries),
        "chain_valid": verification.ok,
        "broken_at": verification.broken_at,
        "reason": verification.reason,
    }


# ---------------------------------------------------------------- benchmark
@app.get("/api/benchmark", tags=["benchmark"], summary="Serve generated evaluation reports")
def benchmark() -> dict:
    """Serve whatever eval reports have been generated into results/."""
    import json
    reports = []
    if RESULTS_DIR.is_dir():
        for path in sorted(RESULTS_DIR.glob("*.json")):
            try:
                reports.append(json.loads(path.read_text()))
            except json.JSONDecodeError:
                continue
    return {"reports": reports}


@app.get("/api/health", response_model=HealthResponse, tags=["system"],
         summary="Liveness and the active detector")
def health() -> dict:
    return {"status": "ok", "detector": detector.name,
            "detector_is_local": not detector.transmits_offsite}
