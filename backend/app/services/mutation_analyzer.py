"""Deterministic claim comparison, mutation tagging, and verdict computation.

Never fabricates official evidence: when no reference notice is supplied,
claims remain Unverified or Source Unavailable with explicit uncertainty notes.
"""

from datetime import datetime, timezone
import re
from typing import Optional
from rapidfuzz import fuzz

from app.models.schemas import (
    Claim,
    ClaimEvidence,
    CounterNotice,
    InputType,
    MutationTag,
    PhishingAnalysisItem,
    VerdictType,
)
from app.services.claim_extractor import ExtractedDocumentFacets, ExtractedFacet, extract_facets
from app.services.counter_notice_service import build_counter_notice
from app.services.gemini_service import GeminiExtractedClaim


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip().lower())


def _extract_numeric_amount(value: str) -> Optional[float]:
    cleaned = value.replace(",", "")
    m = re.search(r"(\d+(?:\.\d+)?)", cleaned)
    if not m:
        return None
    try:
        return float(m.group(1))
    except ValueError:
        return None


def _normalize_date_token(value: str) -> str:
    return re.sub(r"[,]", "", _normalize_text(value))


def _compare_single_facet(
    claim_idx: int,
    sub: Optional[ExtractedFacet],
    ref: Optional[ExtractedFacet],
    source_title: str,
    source_url: Optional[str],
    retrieved_at: str,
    evidence_type: str,
    is_ai_answer: bool,
) -> Optional[Claim]:
    """Deterministically compare one submitted facet against its reference facet."""
    if sub is None and ref is None:
        return None

    claim_id = f"claim-{claim_idx}"

    # Case 1: Submitted introduces a Fee that is absent or zero in reference
    if sub is not None and ref is not None and sub.category == "Fee":
        sub_num = _extract_numeric_amount(sub.value)
        ref_num = _extract_numeric_amount(ref.value)
        if (ref_num == 0 or "no fee" in _normalize_text(ref.value)) and (sub_num is not None and sub_num > 0):
            return Claim(
                claim_id=claim_id,
                category="Fee",
                extracted_claim=sub.claim_text,
                status="Contradicted",
                submitted_value=sub.value,
                official_value=ref.value,
                mutation_tag="FEE_ADDED",
                evidence=ClaimEvidence(
                    source_title=source_title,
                    source_url=source_url,
                    retrieved_at=retrieved_at,
                    exact_passage=ref.passage,
                    evidence_type=evidence_type,  # type: ignore[arg-type]
                    uncertainty_note=(
                        "Deterministic comparison shows submitted text adds a monetary fee absent from the reference notice."
                    ),
                ),
                confidence=0.97,
            )
        if sub_num is not None and ref_num is not None and sub_num != ref_num:
            return Claim(
                claim_id=claim_id,
                category="Fee",
                extracted_claim=sub.claim_text,
                status="Contradicted",
                submitted_value=sub.value,
                official_value=ref.value,
                mutation_tag="FEE_CHANGED",
                evidence=ClaimEvidence(
                    source_title=source_title,
                    source_url=source_url,
                    retrieved_at=retrieved_at,
                    exact_passage=ref.passage,
                    evidence_type=evidence_type,  # type: ignore[arg-type]
                    uncertainty_note="Fee figure differs deterministically from the supplied reference notice.",
                ),
                confidence=0.96,
            )
        return Claim(
            claim_id=claim_id,
            category="Fee",
            extracted_claim=sub.claim_text,
            status="Supported",
            submitted_value=sub.value,
            official_value=ref.value,
            mutation_tag=None,
            evidence=ClaimEvidence(
                source_title=source_title,
                source_url=source_url,
                retrieved_at=retrieved_at,
                exact_passage=ref.passage,
                evidence_type=evidence_type,  # type: ignore[arg-type]
                uncertainty_note="Fee statement aligns with the supplied reference notice.",
            ),
            confidence=0.95,
        )

    # Submitted adds a Fee when reference had no Fee line at all
    if sub is not None and ref is None and sub.category == "Fee":
        return Claim(
            claim_id=claim_id,
            category="Fee",
            extracted_claim=sub.claim_text,
            status="Misleading",
            submitted_value=sub.value,
            official_value="No fee mentioned in reference notice",
            mutation_tag="FEE_ADDED",
            evidence=ClaimEvidence(
                source_title=source_title,
                source_url=source_url,
                retrieved_at=retrieved_at,
                exact_passage=sub.passage,
                evidence_type=evidence_type,  # type: ignore[arg-type]
                uncertainty_note=(
                    "Submitted text introduces a fee requirement not found in the supplied reference notice."
                ),
            ),
            confidence=0.88,
        )

    # Case 2: Reference exists, submitted omitted an essential fact
    if sub is None and ref is not None:
        return Claim(
            claim_id=claim_id,
            category=ref.category,
            extracted_claim=f"Reference requirement omitted in submission: {ref.value}",
            status="Misleading",
            submitted_value="Omitted from submitted text",
            official_value=ref.value,
            mutation_tag="TEXT_REMOVED",
            evidence=ClaimEvidence(
                source_title=source_title,
                source_url=source_url,
                retrieved_at=retrieved_at,
                exact_passage=ref.passage,
                evidence_type=evidence_type,  # type: ignore[arg-type]
                uncertainty_note=(
                    "Omission may be due to summarization rather than deliberate tampering; inspect full context."
                ),
            ),
            confidence=0.76,
        )

    assert sub is not None
    # Case 3: Submitted has a claim, reference lacks that facet
    if ref is None:
        return Claim(
            claim_id=claim_id,
            category=sub.category,
            extracted_claim=sub.claim_text,
            status="Unverified",
            submitted_value=sub.value,
            official_value=None,
            mutation_tag="TEXT_ADDED",
            evidence=ClaimEvidence(
                source_title=source_title,
                source_url=source_url,
                retrieved_at=retrieved_at,
                exact_passage=sub.passage,
                evidence_type=evidence_type,  # type: ignore[arg-type]
                uncertainty_note=(
                    "Submitted content includes a claim not present in the supplied reference text; cannot verify without broader official records."
                ),
            ),
            confidence=0.65,
        )

    # Case 4: Both submitted and reference have this facet -> compare deterministically
    tag_map: dict[str, MutationTag] = {
        "Deadline": "DATE_CHANGED",
        "Grant Amount": "AMOUNT_CHANGED",
        "Eligibility": "ELIGIBILITY_CHANGED",
        "Authority": "AUTHORITY_CHANGED",
        "Portal URL": "URL_CHANGED",
    }

    matches = False
    if sub.category == "Deadline":
        matches = _normalize_date_token(sub.value) == _normalize_date_token(ref.value)
    elif sub.category == "Grant Amount":
        sub_num = _extract_numeric_amount(sub.value)
        ref_num = _extract_numeric_amount(ref.value)
        matches = (sub_num is not None and ref_num is not None and sub_num == ref_num) or (
            _normalize_text(sub.value) == _normalize_text(ref.value)
        )
    else:
        sim = fuzz.token_set_ratio(_normalize_text(sub.value), _normalize_text(ref.value))
        matches = sim >= 84.0

    if matches:
        return Claim(
            claim_id=claim_id,
            category=sub.category,
            extracted_claim=sub.claim_text,
            status="Supported",
            submitted_value=sub.value,
            official_value=ref.value,
            mutation_tag=None,
            evidence=ClaimEvidence(
                source_title=source_title,
                source_url=source_url,
                retrieved_at=retrieved_at,
                exact_passage=ref.passage,
                evidence_type=evidence_type,  # type: ignore[arg-type]
                uncertainty_note="Submitted value matches the supplied reference notice.",
            ),
            confidence=0.96,
        )

    mutation_tag = tag_map.get(sub.category, "TEXT_ADDED")
    status: VerdictType = "Misleading" if is_ai_answer and sub.category == "Deadline" else "Contradicted"
    ai_note = (
        " AI-generated answer repeats a value differing from the reference notice; lineage to any prior variant is inferred, not proven."
        if is_ai_answer
        else ""
    )

    return Claim(
        claim_id=claim_id,
        category=sub.category,
        extracted_claim=sub.claim_text,
        status=status,
        submitted_value=sub.value,
        official_value=ref.value,
        mutation_tag=mutation_tag,
        evidence=ClaimEvidence(
            source_title=source_title,
            source_url=source_url,
            retrieved_at=retrieved_at,
            exact_passage=ref.passage,
            evidence_type=evidence_type,  # type: ignore[arg-type]
            uncertainty_note=(
                f"Deterministic mismatch detected ({mutation_tag}) between submitted value and reference passage.{ai_note}"
            ),
        ),
        confidence=0.94 if not is_ai_answer else 0.85,
    )


def analyze_claims_against_reference(
    submitted_text: str,
    reference_text: Optional[str],
    input_type: InputType,
    source_title: str = "User-Supplied Reference Notice",
    source_url: Optional[str] = None,
    evidence_type: str = "user_supplied_reference",
    phishing_items: Optional[list[PhishingAnalysisItem]] = None,
    gemini_claims: Optional[list[GeminiExtractedClaim]] = None,
) -> tuple[list[Claim], VerdictType, CounterNotice]:
    """Compare submitted text against optional reference text and compute overall verdict."""
    now_iso = datetime.now(timezone.utc).isoformat()
    sub_facets = extract_facets(submitted_text)
    is_ai_answer = input_type == "ai_answer"
    phishing_items = phishing_items or []

    # When NO reference notice is available: never fabricate verification!
    if not reference_text or not reference_text.strip():
        claims: list[Claim] = []
        idx = 1

        all_sub: list[ExtractedFacet] = []
        for f in (sub_facets.deadline, sub_facets.fee, sub_facets.amount, sub_facets.eligibility, sub_facets.authority):
            if f is not None:
                all_sub.append(f)
        all_sub.extend(sub_facets.urls)
        all_sub.extend(sub_facets.extra_clauses)

        # Merge any unique Gemini-structured claims if deterministic found very few
        if gemini_claims and len(all_sub) < 2:
            existing_lower = {_normalize_text(c.claim_text) for c in all_sub}
            for gc in gemini_claims[:4]:
                if _normalize_text(gc.claim_text) not in existing_lower:
                    all_sub.append(
                        ExtractedFacet(
                            category=gc.category,
                            value=gc.extracted_value or gc.claim_text,
                            passage=gc.claim_text,
                            claim_text=gc.claim_text,
                        )
                    )

        for facet in all_sub:
            url_risk_extra = ""
            if facet.category == "Portal URL":
                matched_risk = next((p for p in phishing_items if p.url == facet.value), None)
                if matched_risk and matched_risk.indicators:
                    url_risk_extra = f" URL risk indicators: {'; '.join(matched_risk.indicators)}."

            claims.append(
                Claim(
                    claim_id=f"claim-{idx}",
                    category=facet.category,
                    extracted_claim=facet.claim_text,
                    status="Source Unavailable",
                    submitted_value=facet.value,
                    official_value=None,
                    mutation_tag=None,
                    evidence=ClaimEvidence(
                        source_title="No Official Reference Supplied",
                        source_url=None,
                        retrieved_at=None,
                        exact_passage=f"[Submitted excerpt — no official reference available] {facet.passage}",
                        evidence_type="unavailable",
                        uncertainty_note=(
                            "No official reference notice was supplied or retrieved; TRUTHGRAPH does not fabricate "
                            "official sources. Supply a reference notice or use Challenge to verify this claim."
                            + url_risk_extra
                        ),
                    ),
                    confidence=0.45,
                )
            )
            idx += 1

        overall_verdict: VerdictType = "Source Unavailable"
        counter = build_counter_notice(
            overall_verdict=overall_verdict,
            claims=claims,
            source_title=None,
            source_url=None,
            phishing_items=phishing_items,
            is_demo=False,
        )
        return claims, overall_verdict, counter

    # Reference notice IS supplied -> perform deterministic facet-by-facet diff
    ref_facets = extract_facets(reference_text)
    claims = []
    idx = 1

    pairs: list[tuple[Optional[ExtractedFacet], Optional[ExtractedFacet]]] = [
        (sub_facets.deadline, ref_facets.deadline),
        (sub_facets.fee, ref_facets.fee),
        (sub_facets.amount, ref_facets.amount),
        (sub_facets.eligibility, ref_facets.eligibility),
        (sub_facets.authority, ref_facets.authority),
    ]

    for sub_f, ref_f in pairs:
        claim = _compare_single_facet(
            claim_idx=idx,
            sub=sub_f,
            ref=ref_f,
            source_title=source_title,
            source_url=source_url,
            retrieved_at=now_iso,
            evidence_type=evidence_type,
            is_ai_answer=is_ai_answer,
        )
        if claim is not None:
            claims.append(claim)
            idx += 1

    # Compare URLs
    if sub_facets.urls or ref_facets.urls:
        ref_url = ref_facets.urls[0] if ref_facets.urls else None
        if sub_facets.urls:
            for s_url in sub_facets.urls:
                if ref_url is None:
                    claims.append(
                        Claim(
                            claim_id=f"claim-{idx}",
                            category="Portal URL",
                            extracted_claim=s_url.claim_text,
                            status="Unverified",
                            submitted_value=s_url.value,
                            official_value="No URL in reference notice",
                            mutation_tag="URL_CHANGED",
                            evidence=ClaimEvidence(
                                source_title=source_title,
                                source_url=source_url,
                                retrieved_at=now_iso,
                                exact_passage=s_url.passage,
                                evidence_type=evidence_type,  # type: ignore[arg-type]
                                uncertainty_note="Submitted text contains a URL not present in the reference notice.",
                            ),
                            confidence=0.72,
                        )
                    )
                else:
                    same_url = _normalize_text(s_url.value) == _normalize_text(ref_url.value)
                    claims.append(
                        Claim(
                            claim_id=f"claim-{idx}",
                            category="Portal URL",
                            extracted_claim=s_url.claim_text,
                            status="Supported" if same_url else "Contradicted",
                            submitted_value=s_url.value,
                            official_value=ref_url.value,
                            mutation_tag=None if same_url else "URL_CHANGED",
                            evidence=ClaimEvidence(
                                source_title=source_title,
                                source_url=source_url,
                                retrieved_at=now_iso,
                                exact_passage=ref_url.passage,
                                evidence_type=evidence_type,  # type: ignore[arg-type]
                                uncertainty_note=(
                                    "URL matches the reference notice."
                                    if same_url
                                    else "Submitted URL differs from the official portal URL in the reference notice."
                                ),
                            ),
                            confidence=0.96,
                        )
                    )
                idx += 1

    # Fallback if no structured pairs matched
    if not claims:
        sim = fuzz.token_set_ratio(_normalize_text(submitted_text), _normalize_text(reference_text))
        status: VerdictType = "Supported" if sim >= 85 else "Unverified"
        claims.append(
            Claim(
                claim_id="claim-1",
                category="General Content",
                extracted_claim=submitted_text[:200],
                status=status,
                submitted_value=submitted_text[:160],
                official_value=reference_text[:160],
                mutation_tag=None if sim >= 85 else "TEXT_ADDED",
                evidence=ClaimEvidence(
                    source_title=source_title,
                    source_url=source_url,
                    retrieved_at=now_iso,
                    exact_passage=reference_text[:240],
                    evidence_type=evidence_type,  # type: ignore[arg-type]
                    uncertainty_note=f"Token-set text similarity to reference notice is {sim:.1f}%.",
                ),
                confidence=round(min(0.95, max(0.45, sim / 100.0)), 2),
            )
        )

    statuses = {c.status for c in claims}
    if "Contradicted" in statuses:
        overall_verdict = "Contradicted"
    elif "Misleading" in statuses:
        overall_verdict = "Misleading"
    elif "Supported" in statuses and "Unverified" not in statuses:
        overall_verdict = "Supported"
    else:
        overall_verdict = "Unverified"

    counter = build_counter_notice(
        overall_verdict=overall_verdict,
        claims=claims,
        source_title=source_title,
        source_url=source_url,
        phishing_items=phishing_items,
        is_demo=(evidence_type == "synthetic_demo"),
    )

    return claims, overall_verdict, counter
