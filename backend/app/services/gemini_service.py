"""Optional Gemini AI service for multimodal extraction, language detection, translation, and claim structuring.

Reads GEMINI_API_KEY and GEMINI_MODEL from backend/.env via app.config.Settings.
All outputs are validated with Pydantic, and missing keys, deprecated models,
quota exhaustion, timeouts, or malformed responses fall back cleanly to
deterministic rules without ever exposing API keys.
"""

import io
from typing import Literal, Optional
from pydantic import BaseModel, Field, ValidationError

from app.config import Settings, get_settings

try:
    from google import genai
    from google.genai import types as genai_types
    from google.genai.errors import APIError
    from PIL import Image

    GENAI_AVAILABLE = True
except Exception:
    GENAI_AVAILABLE = False
    APIError = Exception  # type: ignore[assignment,misc]


PREFERRED_FALLBACK_MODELS = (
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.6-flash",
    "gemini-3.1-flash-lite",
)


class GeminiExtractedClaim(BaseModel):
    category: str = Field(
        description="Category such as Deadline, Fee, URL, Amount, Eligibility, Authority, or General"
    )
    claim_text: str = Field(description="Concise factual claim statement in English")
    extracted_value: Optional[str] = Field(
        default=None,
        description="Specific key value such as date, fee, URL, or amount",
    )


class GeminiTextAnalysisResult(BaseModel):
    detected_language: Literal["en", "kn", "other"] = "en"
    translated_english: Optional[str] = None
    claims: list[GeminiExtractedClaim] = Field(default_factory=list)


class GeminiImageExtractionResult(BaseModel):
    extracted_text: str = ""
    detected_language: Literal["en", "kn", "other"] = "en"
    translated_english: Optional[str] = None
    claims: list[GeminiExtractedClaim] = Field(default_factory=list)


def _classify_error(exc: Exception) -> str:
    """Return a sanitized error category without leaking request secrets."""
    if isinstance(exc, ValidationError):
        return "malformed structured response"
    if isinstance(exc, TimeoutError) or "timeout" in type(exc).__name__.lower():
        return "request timeout"
    if GENAI_AVAILABLE and isinstance(exc, APIError):
        code = getattr(exc, "code", None)
        status = (getattr(exc, "status", "") or "").upper()
        if code == 429 or "RESOURCE_EXHAUSTED" in status:
            return "quota or rate limit exceeded (HTTP 429)"
        if code == 404 or "NOT_FOUND" in status:
            return "configured model unavailable (HTTP 404)"
        if code in (401, 403):
            return f"authentication/permission error (HTTP {code})"
        return f"API error (HTTP {code or type(exc).__name__})"
    return type(exc).__name__


class GeminiService:
    """Wrapper around google-genai with timeout, fallback model resolution, and deterministic fallback."""

    @property
    def settings(self) -> Settings:
        return get_settings()

    def _get_client(self):
        if not GENAI_AVAILABLE or not self.settings.gemini_configured:
            return None
        try:
            http_opts = genai_types.HttpOptions(timeout=25000)
            return genai.Client(
                api_key=self.settings.gemini_api_key,
                http_options=http_opts,
            )
        except TypeError:
            return genai.Client(api_key=self.settings.gemini_api_key)

    def _list_available_models(self, client) -> list[str]:
        available: list[str] = []
        for model in client.models.list():
            name = getattr(model, "name", "") or ""
            short_name = name.replace("models/", "")
            supported = getattr(model, "supported_actions", None) or []
            if "gemini" in short_name and (not supported or "generateContent" in supported):
                available.append(short_name)
        return available

    def _resolve_model(self, client, exclude: Optional[set[str]] = None) -> Optional[str]:
        """Resolve a currently available Gemini model, preferring configured GEMINI_MODEL."""
        exclude = exclude or set()
        preferred = self.settings.gemini_model
        try:
            available_names = [
                m for m in self._list_available_models(client) if m not in exclude
            ]
            if preferred and preferred not in exclude and preferred in available_names:
                return preferred
            for candidate in PREFERRED_FALLBACK_MODELS:
                if candidate in available_names:
                    return candidate
            for candidate in available_names:
                if "flash" in candidate and "image" not in candidate:
                    return candidate
            if available_names:
                return available_names[0]
        except Exception:
            if preferred and preferred not in exclude:
                return preferred
        return None

    def _call_with_model_fallback(self, client, contents, schema):
        """Invoke generate_content and retry once on 404 with a verified fallback model."""
        model_name = self._resolve_model(client)
        if not model_name:
            raise LookupError("No available Gemini model found")

        config = genai_types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=schema,
            temperature=0.1,
        )

        try:
            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=config,
            )
            return response, model_name
        except Exception as exc:
            is_not_found = (
                GENAI_AVAILABLE
                and isinstance(exc, APIError)
                and (getattr(exc, "code", None) == 404 or "NOT_FOUND" in str(getattr(exc, "status", "")).upper())
            )
            if not is_not_found:
                raise
            fallback_model = self._resolve_model(client, exclude={model_name})
            if not fallback_model:
                raise
            response = client.models.generate_content(
                model=fallback_model,
                contents=contents,
                config=config,
            )
            return response, fallback_model

    def analyze_text(
        self, text: str, declared_language: str = "en"
    ) -> tuple[Optional[GeminiTextAnalysisResult], Optional[str]]:
        """Detect language, translate Kannada -> English if needed, and extract structured claims."""
        if not text.strip():
            return None, None

        client = self._get_client()
        if client is None:
            return None, (
                "GEMINI_API_KEY is not configured; using deterministic extraction and comparison."
            )

        prompt = (
            "You are a digital forensics extraction assistant. Analyze the text below.\n"
            "1. Detect the primary language ('en', 'kn', or 'other').\n"
            "2. If the text is in Kannada ('kn') or contains Kannada phrases, provide an accurate English translation in translated_english; otherwise leave translated_english null.\n"
            "3. Extract concise factual claims (Deadlines, Fees, URLs, Amounts, Eligibility, Issuing Authority).\n"
            "Do NOT invent facts or verify external sources.\n\n"
            f"Declared language hint: {declared_language}\n"
            f"TEXT:\n{text}"
        )

        try:
            response, used_model = self._call_with_model_fallback(
                client, prompt, GeminiTextAnalysisResult
            )
            raw_json = getattr(response, "text", None)
            if not raw_json:
                return None, "Gemini returned an empty response; using deterministic extraction."
            parsed = GeminiTextAnalysisResult.model_validate_json(raw_json)
            note = (
                f"AI-assisted extraction/translation via {used_model}; claims remain unverified "
                "until matched deterministically against a reference notice."
            )
            return parsed, note
        except Exception as exc:
            reason = _classify_error(exc)
            return None, (
                f"Gemini structured extraction unavailable ({reason}); "
                "using deterministic fallback."
            )

    def extract_from_image(
        self, image_bytes: bytes, declared_language: str = "en"
    ) -> tuple[Optional[GeminiImageExtractionResult], Optional[str]]:
        """Extract text, language, translation, and claims from an uploaded screenshot image."""
        client = self._get_client()
        if client is None:
            return None, (
                "GEMINI_API_KEY is not configured for multimodal image OCR. "
                "Provide supplementary text or configure backend/.env to enable screenshot extraction."
            )

        try:
            image = Image.open(io.BytesIO(image_bytes))
        except Exception as exc:
            return None, f"Could not decode uploaded image ({type(exc).__name__})."

        prompt = (
            "Transcribe all visible text from this digital notice/message screenshot accurately. "
            "Detect language ('en', 'kn', or 'other'). If Kannada, provide translated_english. "
            "Also extract structured factual claims (dates, fees, URLs, amounts, eligibility, authority). "
            f"Declared language hint: {declared_language}."
        )

        try:
            response, used_model = self._call_with_model_fallback(
                client, [prompt, image], GeminiImageExtractionResult
            )
            raw_json = getattr(response, "text", None)
            if not raw_json:
                return None, "Gemini image extraction returned empty text."
            parsed = GeminiImageExtractionResult.model_validate_json(raw_json)
            note = (
                f"Multimodal OCR extracted via {used_model}; transcription is AI-assisted and "
                "compared deterministically against available reference text."
            )
            return parsed, note
        except Exception as exc:
            reason = _classify_error(exc)
            return None, (
                f"Gemini image extraction unavailable ({reason}); "
                "using deterministic fallback."
            )
