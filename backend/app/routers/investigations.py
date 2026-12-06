"""API routes for creating, listing, updating, and challenging TRUTHGRAPH investigations."""

import io
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request, UploadFile
from PIL import Image
from pydantic import ValidationError

from app.config import get_settings
from app.models.schemas import (
    ChallengePayload,
    CreateInvestigationPayload,
    CreateMultiVersionPayload,
    InputType,
    Investigation,
    InvestigationHistoryResponse,
    VersionRole,
)
from app.services.investigation_service import InvestigationService

router = APIRouter(prefix="/api/investigations", tags=["Investigations"])
service = InvestigationService()

ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
ALLOWED_IMAGE_MIMES = {"image/png", "image/jpeg", "image/webp"}
MAX_TEXT_CHARS = 50000


def _parse_bool(raw: object) -> bool:
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        return raw.strip().lower() in {"1", "true", "yes", "on"}
    return False


def _validate_upload(
    file: UploadFile, input_type: InputType, max_bytes: int, content: bytes
) -> None:
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Uploaded file exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
        )
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    filename = (file.filename or "").lower()
    ext = Path(filename).suffix
    content_type = (file.content_type or "").lower()

    if input_type == "pdf":
        if ext != ".pdf" and content_type != "application/pdf":
            raise HTTPException(
                status_code=400,
                detail="Invalid file type for PDF mode. Please upload a .pdf file.",
            )
    elif input_type == "image":
        if ext not in ALLOWED_IMAGE_EXTENSIONS and content_type not in ALLOWED_IMAGE_MIMES:
            raise HTTPException(
                status_code=400,
                detail="Invalid file type for image mode. Allowed: PNG, JPG, JPEG, WEBP.",
            )
        try:
            with Image.open(io.BytesIO(content)) as img:
                img.verify()
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail="Uploaded image file is corrupted or unreadable.",
            ) from exc


def _enforce_text_limits(raw_text: str, reference_text: Optional[str]) -> None:
    if len(raw_text) > MAX_TEXT_CHARS:
        raise HTTPException(
            status_code=413,
            detail=f"Submitted text exceeds maximum length of {MAX_TEXT_CHARS} characters.",
        )
    if reference_text and len(reference_text) > MAX_TEXT_CHARS:
        raise HTTPException(
            status_code=413,
            detail=f"Reference text exceeds maximum length of {MAX_TEXT_CHARS} characters.",
        )


@router.get("", response_model=InvestigationHistoryResponse)
def list_investigations(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> InvestigationHistoryResponse:
    """List persisted investigations ordered newest-first with pagination."""
    return service.list_history(limit=limit, offset=offset)


@router.post("", response_model=Investigation)
async def create_investigation(request: Request) -> Investigation:
    """Create a new investigation from JSON or multipart form-data (text, AI answer, PDF, or image)."""
    settings = get_settings()
    content_type = (request.headers.get("content-type") or "").lower()

    file_name: Optional[str] = None
    file_bytes: Optional[bytes] = None

    if "application/json" in content_type:
        try:
            body = await request.json()
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Malformed JSON request body.") from exc
        raw_len = len(str(body.get("raw_text", ""))) if isinstance(body, dict) else 0
        ref_len = len(str(body.get("reference_text") or "")) if isinstance(body, dict) else 0
        if raw_len > MAX_TEXT_CHARS or ref_len > MAX_TEXT_CHARS:
            raise HTTPException(
                status_code=413,
                detail=f"Submitted or reference text exceeds maximum length of {MAX_TEXT_CHARS} characters.",
            )
        try:
            payload = CreateInvestigationPayload.model_validate(body)
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.errors()) from exc
        input_type: InputType = payload.type
        language = payload.language
        raw_text = payload.raw_text
        reference_text = payload.reference_text
        official_domain = payload.official_domain
        source_url = payload.source_url
        use_demo_reference = payload.use_demo_reference
    else:
        form = await request.form()
        raw_type = str(form.get("type", "text"))
        if raw_type not in {"text", "pdf", "image", "ai_answer"}:
            raise HTTPException(status_code=400, detail=f"Unsupported input type: {raw_type}")
        input_type = raw_type  # type: ignore[assignment]
        language = str(form.get("language", "en"))[:16]
        raw_text = str(form.get("raw_text", ""))
        ref_val = form.get("reference_text")
        reference_text = str(ref_val) if ref_val else None
        dom_val = form.get("official_domain")
        official_domain = str(dom_val)[:255] if dom_val else None
        src_url_val = form.get("source_url")
        source_url = str(src_url_val)[:1024] if src_url_val else None
        use_demo_reference = _parse_bool(form.get("use_demo_reference", "false"))
        _enforce_text_limits(raw_text, reference_text)

        uploaded = form.get("file")
        if uploaded is not None and hasattr(uploaded, "read"):
            upload_file: UploadFile = uploaded  # type: ignore[assignment]
            if upload_file.filename:
                file_bytes = await upload_file.read()
                _validate_upload(
                    upload_file, input_type, settings.max_upload_bytes, file_bytes
                )
                file_name = upload_file.filename

    return service.create_investigation(
        input_type=input_type,
        language=language,
        raw_text=raw_text,
        reference_text=reference_text,
        official_domain=official_domain,
        source_url=source_url,
        use_demo_reference=use_demo_reference,
        file_name=file_name,
        file_bytes=file_bytes,
    )


@router.post("/multi", response_model=Investigation)
def create_multiversion_investigation(
    payload: CreateMultiVersionPayload,
) -> Investigation:
    """Create a multi-version investigation comparing submitted versions against Original and each other."""
    return service.create_multiversion_investigation(payload)


@router.post("/{investigation_id}/versions", response_model=Investigation)
async def add_investigation_version(
    investigation_id: str, request: Request
) -> Investigation:
    """Append a new version (text, AI answer, PDF, or image) to an existing investigation."""
    settings = get_settings()
    content_type = (request.headers.get("content-type") or "").lower()

    file_name: Optional[str] = None
    file_bytes: Optional[bytes] = None

    if "application/json" in content_type:
        try:
            body = await request.json()
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Malformed JSON request body.") from exc
        if not isinstance(body, dict):
            raise HTTPException(status_code=400, detail="Invalid JSON object.")
        raw_text = str(body.get("raw_text", ""))
        _enforce_text_limits(raw_text, None)
        label = str(body.get("label", "Submitted Variant"))[:100]
        raw_role = str(body.get("role", "variant"))
        if raw_role not in {"original", "variant", "ai_answer"}:
            raise HTTPException(status_code=400, detail=f"Unsupported version role: {raw_role}")
        role: VersionRole = raw_role  # type: ignore[assignment]
        raw_type = str(body.get("type", "text"))
        if raw_type not in {"text", "pdf", "image", "ai_answer"}:
            raise HTTPException(status_code=400, detail=f"Unsupported input type: {raw_type}")
        input_type: InputType = raw_type  # type: ignore[assignment]
        language = str(body.get("language", "en"))[:16]
        official_domain = str(body["official_domain"])[:255] if body.get("official_domain") else None
        source_url = str(body["source_url"])[:1024] if body.get("source_url") else None
    else:
        form = await request.form()
        label = str(form.get("label", "Submitted Variant"))[:100]
        raw_role = str(form.get("role", "variant"))
        if raw_role not in {"original", "variant", "ai_answer"}:
            raise HTTPException(status_code=400, detail=f"Unsupported version role: {raw_role}")
        role = raw_role  # type: ignore[assignment]
        raw_type = str(form.get("type", "text"))
        if raw_type not in {"text", "pdf", "image", "ai_answer"}:
            raise HTTPException(status_code=400, detail=f"Unsupported input type: {raw_type}")
        input_type = raw_type  # type: ignore[assignment]
        language = str(form.get("language", "en"))[:16]
        raw_text = str(form.get("raw_text", ""))
        _enforce_text_limits(raw_text, None)
        dom_val = form.get("official_domain")
        official_domain = str(dom_val)[:255] if dom_val else None
        src_val = form.get("source_url")
        source_url = str(src_val)[:1024] if src_val else None

        uploaded = form.get("file")
        if uploaded is not None and hasattr(uploaded, "read"):
            upload_file: UploadFile = uploaded  # type: ignore[assignment]
            if upload_file.filename:
                file_bytes = await upload_file.read()
                _validate_upload(
                    upload_file, input_type, settings.max_upload_bytes, file_bytes
                )
                file_name = upload_file.filename

    return service.add_version(
        investigation_id=investigation_id,
        label=label,
        role=role,
        input_type=input_type,
        language=language,
        raw_text=raw_text,
        official_domain=official_domain,
        source_url=source_url,
        file_name=file_name,
        file_bytes=file_bytes,
    )


@router.get("/{investigation_id}", response_model=Investigation)
def get_investigation(investigation_id: str) -> Investigation:
    """Retrieve a persisted investigation by ID."""
    return service.get_investigation(investigation_id)


@router.post("/{investigation_id}/challenge", response_model=Investigation)
def challenge_investigation(
    investigation_id: str, payload: ChallengePayload
) -> Investigation:
    """Record a challenge and optionally re-run deterministic comparison with supplied reference text."""
    return service.challenge_investigation(investigation_id, payload)
