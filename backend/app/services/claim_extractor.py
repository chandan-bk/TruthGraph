"""Deterministic claim and structured-facet extractor.

Extracts dates, fees, grant/monetary amounts, URLs, eligibility clauses,
and issuing authority lines deterministically using regex and line heuristics.
"""

from dataclasses import dataclass
import re
from typing import Optional

from app.services.url_analyzer import URL_PATTERN, extract_urls

MONTH_NAMES = (
    "january|february|march|april|may|june|july|august|september|october|november|december|"
    "jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec"
)

DATE_REGEX = re.compile(
    rf"\b(?:\d{{1,2}}\s+(?:{MONTH_NAMES})\s+\d{{4}}|"
    rf"(?:{MONTH_NAMES})\s+\d{{1,2}},?\s+\d{{4}}|"
    rf"\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}[-/]\d{{1,2}}[-/]\d{{2,4}})\b",
    re.IGNORECASE,
)

MONEY_REGEX = re.compile(
    r"(?:₹|INR|Rs\.?|\$)\s?[\d,]+(?:\.\d{1,2})?",
    re.IGNORECASE,
)


@dataclass
class ExtractedFacet:
    category: str
    value: str
    passage: str
    claim_text: str


@dataclass
class ExtractedDocumentFacets:
    deadline: Optional[ExtractedFacet] = None
    fee: Optional[ExtractedFacet] = None
    amount: Optional[ExtractedFacet] = None
    urls: list[ExtractedFacet] = None  # type: ignore[assignment]
    eligibility: Optional[ExtractedFacet] = None
    authority: Optional[ExtractedFacet] = None
    extra_clauses: list[ExtractedFacet] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.urls is None:
            self.urls = []
        if self.extra_clauses is None:
            self.extra_clauses = []


def _split_segments(text: str) -> list[str]:
    """Split text into clean sentences/lines for deterministic passage attribution."""
    lines: list[str] = []
    for raw_line in (text or "").splitlines():
        cleaned = raw_line.strip()
        if not cleaned:
            continue
        # Split sentences while preserving currency/notice abbreviations (Rs., No., Dr., Mr., Ms.)
        parts = re.split(
            r"(?<!\bRs\.)(?<!\bNo\.)(?<!\bDr\.)(?<!\bMr\.)(?<!\bMs\.)(?<=[.!?])\s+(?=[A-Z0-9₹\[\u0C80-\u0CFF])",
            cleaned,
            flags=re.IGNORECASE,
        )
        for p in parts:
            s = p.strip()
            if s:
                lines.append(s)
    return lines


def _extract_contextual_money(seg_no_urls: str, target_kind: str) -> Optional[str]:
    """Pick the monetary token whose local context best matches 'fee' or 'amount'."""
    matches = list(MONEY_REGEX.finditer(seg_no_urls))
    if not matches:
        return None
    fee_keywords = ("fee", "charge", "cost", "verification", "processing", "ಶುಲ್ಕ")
    grant_keywords = ("grant", "amount", "stipend", "scholarship", "award", "micro-grant", "ಅನುದಾನ")
    keywords = fee_keywords if target_kind == "fee" else grant_keywords

    for m in matches:
        start = max(0, m.start() - 32)
        end = min(len(seg_no_urls), m.end() + 32)
        window = seg_no_urls[start:end].lower()
        if any(k in window for k in keywords):
            return m.group(0).strip()

    if target_kind == "amount":
        # Avoid returning a fee figure as the grant amount when both appear
        for m in matches:
            start = max(0, m.start() - 24)
            end = min(len(seg_no_urls), m.end() + 24)
            window = seg_no_urls[start:end].lower()
            if not any(k in window for k in fee_keywords):
                return m.group(0).strip()
        return None
    return matches[0].group(0).strip()


def extract_facets(text: str) -> ExtractedDocumentFacets:
    """Deterministically extract key verifiable facets from raw or translated text."""
    facets = ExtractedDocumentFacets()
    segments = _split_segments(text)

    # 1. URLs
    for url in extract_urls(text):
        passage = next((seg for seg in segments if url in seg), url)
        facets.urls.append(
            ExtractedFacet(
                category="Portal URL",
                value=url,
                passage=passage,
                claim_text=f"Portal or verification URL referenced: {url}",
            )
        )

    # 2. Segment-by-segment structured facet matching (URLs stripped for keyword detection)
    for seg in segments:
        seg_no_urls = URL_PATTERN.sub("", seg)
        low = seg_no_urls.lower()

        # Deadline / Date
        if facets.deadline is None:
            date_matches = DATE_REGEX.findall(seg_no_urls)
            if date_matches and (
                any(
                    k in low
                    for k in (
                        "deadline",
                        "last date",
                        "extended",
                        "due",
                        "closing",
                        "apply by",
                        "ಕೊನೆಯ ದಿನಾಂಕ",
                    )
                )
                or ":" in seg_no_urls
                or len(segments) <= 4
            ):
                val = date_matches[-1].strip()
                facets.deadline = ExtractedFacet(
                    category="Deadline",
                    value=val,
                    passage=seg,
                    claim_text=f"Application deadline is {val}",
                )

        # Fee
        if facets.fee is None and any(
            k in low
            for k in (
                "fee",
                "charge",
                "registration cost",
                "verification cost",
                "free",
                "ಶುಲ್ಕ",
            )
        ):
            if any(
                k in low
                for k in ("no fee", "no application", "₹0", "rs. 0", "rs 0", "free", "none")
            ):
                fee_val = "₹0 (No fee)"
            else:
                picked_fee = _extract_contextual_money(seg_no_urls, "fee")
                fee_val = f"{picked_fee} fee" if picked_fee else seg
            facets.fee = ExtractedFacet(
                category="Fee",
                value=fee_val,
                passage=seg,
                claim_text=f"Application/verification fee requirement: {fee_val}",
            )

        # Grant / Monetary Amount (supports mixed grant + fee sentences)
        if facets.amount is None:
            has_grant_kw = any(
                k in low
                for k in (
                    "grant",
                    "amount",
                    "stipend",
                    "scholarship",
                    "award",
                    "micro-grant",
                    "ಅನುದಾನ",
                )
            )
            has_fee_only = any(k in low for k in ("fee", "charge", "ಶುಲ್ಕ")) and not has_grant_kw
            if not has_fee_only and MONEY_REGEX.search(seg_no_urls):
                picked_amt = _extract_contextual_money(seg_no_urls, "amount")
                if picked_amt:
                    facets.amount = ExtractedFacet(
                        category="Grant Amount",
                        value=picked_amt,
                        passage=seg,
                        claim_text=f"Program monetary amount stated as {picked_amt}",
                    )

        # Eligibility
        if facets.eligibility is None and any(
            k in low
            for k in (
                "eligibility",
                "eligible",
                "open to",
                "student",
                "nonprofit",
                "applicants must be",
            )
        ):
            val = seg.split(":", 1)[1].strip() if ":" in seg else seg
            facets.eligibility = ExtractedFacet(
                category="Eligibility",
                value=val,
                passage=seg,
                claim_text=f"Eligibility criteria: {val}",
            )

        # Issuing Authority (prefer explicit "Issuing Authority:" / "Issued by:" over header mentions)
        has_explicit_auth = any(k in low for k in ("issuing authority", "issued by"))
        has_generic_auth = any(
            k in low
            for k in (
                "consortium",
                "ministry",
                "department",
                "commission",
                "directorate",
            )
        )
        if has_explicit_auth or (facets.authority is None and has_generic_auth):
            val = seg.split(":", 1)[1].strip() if ":" in seg else seg
            facets.authority = ExtractedFacet(
                category="Authority",
                value=val,
                passage=seg,
                claim_text=f"Issuing authority cited: {val}",
            )

    # Fallback: if no specific structured facets were found, keep up to 3 core sentence claims
    if (
        facets.deadline is None
        and facets.fee is None
        and facets.amount is None
        and not facets.urls
        and facets.eligibility is None
        and facets.authority is None
    ):
        for seg in segments[:3]:
            facets.extra_clauses.append(
                ExtractedFacet(
                    category="General Claim",
                    value=seg,
                    passage=seg,
                    claim_text=seg,
                )
            )

    return facets
