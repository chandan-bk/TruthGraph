"""Investigation orchestration service connecting ingestion, AI, diffing, multi-version, graph, and SQLite."""

from datetime import datetime, timezone
import re
from typing import Optional
import uuid

from fastapi import HTTPException

from app.models.schemas import (
    ChallengePayload,
    ChallengeRecord,
    CreateMultiVersionPayload,
    InputType,
    Investigation,
    InvestigationHistoryResponse,
    InvestigationInput,
    MutationFingerprint,
    VersionEntry,
    VersionRole,
)
from app.services import database
from app.services.demo_service import (
    DEMO_OFFICIAL_DOMAIN,
    DEMO_ORIGINAL_NOTICE,
    build_demo_investigation,
)
from app.services.gemini_service import GeminiExtractedClaim, GeminiService
from app.services.graph_builder import build_evidence_graph
from app.services.multiversion_analyzer import evaluate_multiversion
from app.services.mutation_analyzer import analyze_claims_against_reference
from app.services.pdf_extractor import PDFExtractionError, extract_text_from_pdf_bytes
from app.services.url_analyzer import analyze_urls_in_text

KANNADA_UNICODE_RE = re.compile(r"[\u0C80-\u0CFF]")


def _contains_kannada(text: str) -> bool:
    return bool(KANNADA_UNICODE_RE.search(text or ""))


class InvestigationService:
    """Coordinates creation, history listing, multi-version analysis, and challenging of investigations."""

    def __init__(self) -> None:
        self.gemini = GeminiService()

    def _ingest_content(
        self,
        input_type: InputType,
        language: str,
        raw_text: str,
        file_bytes: Optional[bytes] = None,
    ) -> tuple[str, str, Optional[str], list[GeminiExtractedClaim], list[str]]:
        """Extract text from PDF/image, detect language/translate Kannada via Gemini with fallback."""
        warnings: list[str] = []
        extracted_text = (raw_text or "").strip()
        translated_english: Optional[str] = None
        gemini_claims: list[GeminiExtractedClaim] = []

        if input_type == "pdf" and file_bytes is not None:
            try:
                pdf_text, page_count = extract_text_from_pdf_bytes(file_bytes)
                warnings.append(
                    f"Extracted {len(pdf_text)} characters from {page_count} PDF page(s) via PyMuPDF."
                )
                extracted_text = (
                    f"{pdf_text}\n\n[Notes]\n{extracted_text}" if extracted_text else pdf_text
                )
            except PDFExtractionError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

        elif input_type == "image" and file_bytes is not None:
            img_result, img_warning = self.gemini.extract_from_image(
                file_bytes, declared_language=language
            )
            if img_warning:
                warnings.append(img_warning)
            if img_result and img_result.extracted_text.strip():
                ocr_text = img_result.extracted_text.strip()
                extracted_text = (
                    f"{ocr_text}\n\n[Notes]\n{extracted_text}" if extracted_text else ocr_text
                )
                if img_result.translated_english:
                    translated_english = img_result.translated_english
                if img_result.detected_language in ("en", "kn"):
                    language = img_result.detected_language
                gemini_claims = img_result.claims

        if not extracted_text:
            raise HTTPException(
                status_code=400,
                detail="No analyzable text found. Paste text or upload a readable PDF/image.",
            )

        has_kn = language == "kn" or _contains_kannada(extracted_text)
        if input_type != "image" or not gemini_claims:
            if has_kn or self.gemini.settings.gemini_configured:
                ai_res, ai_warn = self.gemini.analyze_text(
                    extracted_text, declared_language=language
                )
                if ai_warn:
                    warnings.append(ai_warn)
                if ai_res:
                    if ai_res.detected_language in ("en", "kn"):
                        language = ai_res.detected_language
                    if ai_res.translated_english:
                        translated_english = ai_res.translated_english
                    gemini_claims = ai_res.claims

        if has_kn and not translated_english:
            if _contains_kannada(extracted_text):
                warnings.append(
                    "Kannada script detected without active Gemini translation; deterministic rules will inspect numbers, dates, and URLs directly."
                )
            else:
                warnings.append(
                    "Source language is set to Kannada without active Gemini translation; deterministic rules inspected numbers, dates, and URLs directly."
                )

        return extracted_text, language, translated_english, gemini_claims, warnings

    def create_investigation(
        self,
        input_type: InputType,
        language: str,
        raw_text: str,
        reference_text: Optional[str] = None,
        official_domain: Optional[str] = None,
        source_url: Optional[str] = None,
        use_demo_reference: bool = False,
        file_name: Optional[str] = None,
        file_bytes: Optional[bytes] = None,
    ) -> Investigation:
        extracted_text, language, translated_english, gemini_claims, warnings = self._ingest_content(
            input_type=input_type,
            language=language,
            raw_text=raw_text,
            file_bytes=file_bytes,
        )

        analysis_text = translated_english or extracted_text

        effective_ref = reference_text.strip() if reference_text and reference_text.strip() else None
        effective_domain = official_domain.strip() if official_domain and official_domain.strip() else None
        effective_source_url = source_url.strip() if source_url and source_url.strip() else None
        is_demo_ref = False

        if use_demo_reference and not effective_ref:
            effective_ref = DEMO_ORIGINAL_NOTICE
            effective_domain = effective_domain or DEMO_OFFICIAL_DOMAIN
            is_demo_ref = True
            warnings.append(
                "DEMO DATA: Comparing against the synthetic MCGC official demonstration notice."
            )

        phishing_items = analyze_urls_in_text(
            analysis_text,
            official_domain=effective_domain,
            is_demo=is_demo_ref,
        )

        source_title = (
            "[DEMO DATA] MCGC Official Notice MCGC-2026-041"
            if is_demo_ref
            else "User-Supplied Reference Notice"
        )
        resolved_source_url = (
            f"https://{DEMO_OFFICIAL_DOMAIN}/notices/mcgc-2026-041"
            if is_demo_ref
            else effective_source_url
        )
        evidence_type = "synthetic_demo" if is_demo_ref else "user_supplied_reference"

        claims, overall_verdict, counter_notice = analyze_claims_against_reference(
            submitted_text=analysis_text,
            reference_text=effective_ref,
            input_type=input_type,
            source_title=source_title,
            source_url=resolved_source_url,
            evidence_type=evidence_type,
            phishing_items=phishing_items,
            gemini_claims=gemini_claims,
        )

        inv_id = f"inv-{uuid.uuid4().hex[:10]}"
        now_iso = datetime.now(timezone.utc).isoformat()
        graph, fingerprint = build_evidence_graph(
            investigation_id=inv_id,
            input_type=input_type,
            submitted_text=analysis_text,
            reference_text=effective_ref,
            claims=claims,
            is_demo=is_demo_ref,
        )

        initial_versions: list[VersionEntry] = []
        if effective_ref:
            initial_versions.append(
                VersionEntry(
                    version_id="v1",
                    label=source_title,
                    role="original",
                    input_type="text",
                    language="en",
                    raw_text=effective_ref,
                    created_at=now_iso,
                    claims=[],
                    mutation_fingerprint=MutationFingerprint(
                        signature="ORIGIN (BASELINE)",
                        total_mutations=0,
                        has_inferred_links=False,
                        steps=fingerprint.steps[:1],
                    ),
                    phishing_analysis=[],
                )
            )
        initial_versions.append(
            VersionEntry(
                version_id=f"v{len(initial_versions) + 1}",
                label="Submitted AI Answer" if input_type == "ai_answer" else f"Submitted {input_type.upper()}",
                role="ai_answer" if input_type == "ai_answer" else "variant",
                input_type=input_type,
                language=language,
                raw_text=extracted_text,
                translated_english=translated_english,
                file_name=file_name,
                created_at=now_iso,
                claims=claims,
                mutation_fingerprint=fingerprint,
                phishing_analysis=phishing_items,
            )
        )

        investigation = Investigation(
            investigation_id=inv_id,
            created_at=now_iso,
            input=InvestigationInput(
                type=input_type,
                language=language,
                raw_text=extracted_text,
                translated_english=translated_english,
                file_name=file_name,
                reference_text=effective_ref,
                official_domain=effective_domain,
            ),
            overall_verdict=overall_verdict,
            mutation_fingerprint=fingerprint,
            claims=claims,
            phishing_analysis=phishing_items,
            graph=graph,
            counter_notice=counter_notice,
            challenges=[],
            versions=initial_versions,
            variant_comparisons=[],
            is_demo=is_demo_ref,
            warnings=warnings,
        )

        database.save_investigation(investigation)
        return investigation

    def create_multiversion_investigation(
        self, payload: CreateMultiVersionPayload
    ) -> Investigation:
        """Create an investigation comparing multiple submitted versions against an Original and each other."""
        now_iso = datetime.now(timezone.utc).isoformat()
        warnings: list[str] = []
        raw_versions: list[dict] = []

        for idx, item in enumerate(payload.versions, start=1):
            extracted_text, lang, translated_en, _g_claims, item_warns = self._ingest_content(
                input_type=item.type,
                language=item.language,
                raw_text=item.raw_text,
            )
            for w in item_warns:
                if w not in warnings:
                    warnings.append(w)
            raw_versions.append(
                {
                    "version_id": f"v{idx}",
                    "label": item.label.strip(),
                    "role": item.role,
                    "input_type": item.type,
                    "language": lang,
                    "raw_text": extracted_text,
                    "translated_english": translated_en,
                    "created_at": now_iso,
                }
            )

        is_demo = bool(payload.use_demo_reference)
        if is_demo and not any(v["role"] == "original" for v in raw_versions):
            raw_versions.insert(
                0,
                {
                    "version_id": "v0",
                    "label": "[DEMO DATA] Official Notice MCGC-2026-041",
                    "role": "original",
                    "input_type": "text",
                    "language": "en",
                    "raw_text": DEMO_ORIGINAL_NOTICE,
                    "translated_english": None,
                    "created_at": now_iso,
                },
            )
            warnings.append("DEMO DATA: Added synthetic MCGC official notice as Original baseline.")

        official_domain = (
            payload.official_domain.strip()
            if payload.official_domain and payload.official_domain.strip()
            else (DEMO_OFFICIAL_DOMAIN if is_demo else None)
        )
        source_url = (
            payload.source_url.strip()
            if payload.source_url and payload.source_url.strip()
            else (f"https://{DEMO_OFFICIAL_DOMAIN}/notices/mcgc-2026-041" if is_demo else None)
        )

        (
            evaluated_versions,
            pair_comparisons,
            all_claims,
            all_phishing,
            overall_verdict,
            graph,
            fingerprint,
            counter_notice,
        ) = evaluate_multiversion(
            raw_versions=raw_versions,
            official_domain=official_domain,
            source_url=source_url,
            evidence_type="synthetic_demo" if is_demo else "user_supplied_reference",
            is_demo=is_demo,
        )

        orig = next((v for v in evaluated_versions if v.role == "original"), None)
        primary_variant = next((v for v in evaluated_versions if v.role != "original"), evaluated_versions[0])
        inv_id = f"inv-{uuid.uuid4().hex[:10]}"

        investigation = Investigation(
            investigation_id=inv_id,
            created_at=now_iso,
            input=InvestigationInput(
                type=primary_variant.input_type,
                language=primary_variant.language,
                raw_text=primary_variant.raw_text,
                translated_english=primary_variant.translated_english,
                reference_text=orig.raw_text if orig else None,
                official_domain=official_domain,
            ),
            overall_verdict=overall_verdict,
            mutation_fingerprint=fingerprint,
            claims=all_claims,
            phishing_analysis=all_phishing,
            graph=graph,
            counter_notice=counter_notice,
            challenges=[],
            versions=evaluated_versions,
            variant_comparisons=pair_comparisons,
            is_demo=is_demo,
            warnings=warnings,
        )
        database.save_investigation(investigation)
        return investigation

    def add_version(
        self,
        investigation_id: str,
        label: str,
        role: VersionRole,
        input_type: InputType,
        language: str,
        raw_text: str,
        official_domain: Optional[str] = None,
        source_url: Optional[str] = None,
        file_name: Optional[str] = None,
        file_bytes: Optional[bytes] = None,
    ) -> Investigation:
        """Append a new version (original, variant, or ai_answer) to an existing investigation and recompute diffs."""
        inv = self.get_investigation(investigation_id)
        now_iso = datetime.now(timezone.utc).isoformat()

        extracted_text, lang, translated_en, _g_claims, new_warns = self._ingest_content(
            input_type=input_type,
            language=language,
            raw_text=raw_text,
            file_bytes=file_bytes,
        )
        for w in new_warns:
            if w not in inv.warnings:
                inv.warnings.append(w)

        raw_versions: list[dict] = []
        if inv.versions:
            for v in inv.versions:
                raw_versions.append(
                    {
                        "version_id": v.version_id,
                        "label": v.label,
                        "role": v.role,
                        "input_type": v.input_type,
                        "language": v.language,
                        "raw_text": v.raw_text,
                        "translated_english": v.translated_english,
                        "file_name": v.file_name,
                        "created_at": v.created_at,
                    }
                )
        else:
            if inv.input.reference_text:
                raw_versions.append(
                    {
                        "version_id": "v1",
                        "label": "Original Reference Notice",
                        "role": "original",
                        "input_type": "text",
                        "language": "en",
                        "raw_text": inv.input.reference_text,
                        "translated_english": None,
                        "created_at": inv.created_at,
                    }
                )
            raw_versions.append(
                {
                    "version_id": f"v{len(raw_versions) + 1}",
                    "label": "Initial Submission",
                    "role": "ai_answer" if inv.input.type == "ai_answer" else "variant",
                    "input_type": inv.input.type,
                    "language": inv.input.language,
                    "raw_text": inv.input.raw_text,
                    "translated_english": inv.input.translated_english,
                    "file_name": inv.input.file_name,
                    "created_at": inv.created_at,
                }
            )

        # If user adds a new 'original' role and an earlier original existed, replace or convert old original
        if role == "original":
            raw_versions = [rv for rv in raw_versions if rv["role"] != "original"]

        new_vid = f"v{len(raw_versions) + 1}"
        raw_versions.append(
            {
                "version_id": new_vid,
                "label": label.strip() or f"Version {len(raw_versions) + 1}",
                "role": role,
                "input_type": input_type,
                "language": lang,
                "raw_text": extracted_text,
                "translated_english": translated_en,
                "file_name": file_name,
                "created_at": now_iso,
            }
        )

        effective_domain = (
            official_domain.strip()
            if official_domain and official_domain.strip()
            else inv.input.official_domain
        )
        existing_links = inv.counter_notice.supporting_links
        effective_source_url = (
            source_url.strip()
            if source_url and source_url.strip()
            else (existing_links[0] if existing_links else None)
        )

        (
            evaluated_versions,
            pair_comparisons,
            all_claims,
            all_phishing,
            overall_verdict,
            graph,
            fingerprint,
            counter_notice,
        ) = evaluate_multiversion(
            raw_versions=raw_versions,
            official_domain=effective_domain,
            source_url=effective_source_url,
            evidence_type="synthetic_demo" if inv.is_demo else "user_supplied_reference",
            is_demo=inv.is_demo,
        )

        orig = next((v for v in evaluated_versions if v.role == "original"), None)
        if orig:
            inv.input.reference_text = orig.raw_text
        inv.input.official_domain = effective_domain
        inv.versions = evaluated_versions
        inv.variant_comparisons = pair_comparisons
        inv.claims = all_claims
        inv.phishing_analysis = all_phishing
        inv.overall_verdict = overall_verdict
        inv.graph = graph
        inv.mutation_fingerprint = fingerprint
        inv.counter_notice = counter_notice

        # If modifying demo case, keep demo record or save under its ID
        database.save_investigation(inv)
        return inv

    def list_history(
        self, limit: int = 20, offset: int = 0
    ) -> InvestigationHistoryResponse:
        items, total = database.list_investigations(limit=limit, offset=offset)
        return InvestigationHistoryResponse(
            items=items,
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + len(items) < total),
        )

    def get_investigation(self, investigation_id: str) -> Investigation:
        inv = database.get_investigation(investigation_id)
        if inv is not None:
            return inv
        if investigation_id == "demo-mcgc-2026-041":
            demo = build_demo_investigation()
            database.save_investigation(demo)
            return demo
        raise HTTPException(
            status_code=404,
            detail=f"Investigation '{investigation_id}' not found.",
        )

    def challenge_investigation(
        self, investigation_id: str, payload: ChallengePayload
    ) -> Investigation:
        inv = self.get_investigation(investigation_id)
        now_iso = datetime.now(timezone.utc).isoformat()
        challenge_id = f"chl-{uuid.uuid4().hex[:8]}"

        analysis_text = inv.input.translated_english or inv.input.raw_text
        supplied_ref = (
            payload.supplied_reference_text.strip()
            if payload.supplied_reference_text and payload.supplied_reference_text.strip()
            else None
        )

        if supplied_ref:
            source_title = (
                payload.supplied_source_title.strip()
                if payload.supplied_source_title and payload.supplied_source_title.strip()
                else "Challenge-Supplied Official Reference"
            )
            source_url = (
                payload.supplied_source_url.strip()
                if payload.supplied_source_url and payload.supplied_source_url.strip()
                else None
            )
            official_domain = (
                payload.official_domain.strip()
                if payload.official_domain and payload.official_domain.strip()
                else inv.input.official_domain
            )

            phishing_items = analyze_urls_in_text(
                analysis_text,
                official_domain=official_domain,
                is_demo=inv.is_demo,
            )
            claims, overall_verdict, counter_notice = analyze_claims_against_reference(
                submitted_text=analysis_text,
                reference_text=supplied_ref,
                input_type=inv.input.type,
                source_title=source_title,
                source_url=source_url,
                evidence_type="user_supplied_reference",
                phishing_items=phishing_items,
            )
            graph, fingerprint = build_evidence_graph(
                investigation_id=inv.investigation_id,
                input_type=inv.input.type,
                submitted_text=analysis_text,
                reference_text=supplied_ref,
                claims=claims,
                is_demo=inv.is_demo,
            )

            inv.input.reference_text = supplied_ref
            inv.input.official_domain = official_domain
            inv.phishing_analysis = phishing_items
            inv.claims = claims
            inv.overall_verdict = overall_verdict
            inv.counter_notice = counter_notice
            inv.graph = graph
            inv.mutation_fingerprint = fingerprint
            resolution_note = (
                f"Re-evaluated against supplied reference '{source_title}'. Updated overall verdict: {overall_verdict}."
            )
        else:
            resolution_note = (
                "Challenge note logged for investigator review. Supply reference notice text to trigger deterministic re-evaluation."
            )

        record = ChallengeRecord(
            challenge_id=challenge_id,
            created_at=now_iso,
            claim_id=payload.claim_id,
            challenger_note=payload.challenger_note.strip(),
            supplied_reference_text=supplied_ref,
            supplied_source_title=payload.supplied_source_title,
            supplied_source_url=payload.supplied_source_url,
            resolution_note=resolution_note,
        )
        inv.challenges.append(record)
        database.save_investigation(inv)
        database.save_challenge_row(
            investigation_id=inv.investigation_id,
            challenge_id=challenge_id,
            created_at=now_iso,
            claim_id=payload.claim_id,
            challenger_note=record.challenger_note,
            payload_json=record.model_dump_json(),
        )
        return inv
