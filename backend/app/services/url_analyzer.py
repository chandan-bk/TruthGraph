"""Phishing and lookalike URL risk indicator analysis using RapidFuzz.

Never visits links automatically and never asserts definitive fraud solely from
domain similarity or TLD extensions; presents structured indicators and uncertainty.
"""

import ipaddress
import re
from typing import Optional
from urllib.parse import urlparse
from rapidfuzz import fuzz

from app.models.schemas import PhishingAnalysisItem, RiskLevel

URL_PATTERN = re.compile(r"https?://[^\s<>\"'\]\)]+", re.IGNORECASE)

UNUSUAL_TLDS = {
    "xyz",
    "top",
    "click",
    "tk",
    "ml",
    "ga",
    "cf",
    "gq",
    "zip",
    "mov",
    "buzz",
    "icu",
    "work",
    "support",
    "info",
}

HIGH_RISK_PATH_TOKENS = {
    "verify",
    "verify-fee",
    "fee",
    "pay",
    "payment",
    "kyc",
    "login",
    "signin",
    "claim",
    "update-bank",
    "urgent",
}

SUBSTITUTION_PATTERNS = [
    (r"[01]", "Contains digits (0/1) often used as lookalike character substitutions for o/l/i"),
    (r"rn", "Contains 'rn' sequence which can visually mimic 'm'"),
    (r"vv", "Contains 'vv' sequence which can visually mimic 'w'"),
    (r"xn--", "Uses Punycode (IDN) encoding which can mask non-ASCII lookalike characters"),
]


def extract_urls(text: str) -> list[str]:
    """Extract unique HTTP/HTTPS URLs from text while preserving order."""
    seen: set[str] = set()
    urls: list[str] = []
    for match in URL_PATTERN.findall(text or ""):
        cleaned = match.rstrip(".,;:!?)")
        if cleaned not in seen:
            seen.add(cleaned)
            urls.append(cleaned)
    return urls


def _safe_parse_url(raw_url: str):
    """Parse URL safely without raising ValueError on malformed IPv6/port strings."""
    try:
        parsed = urlparse(raw_url)
        host = parsed.hostname or ""
        port = parsed.port
        return parsed, host.lower(), port, None
    except ValueError as exc:
        return None, "", None, str(exc)


def _normalize_domain(domain_or_url: str) -> str:
    candidate = domain_or_url.strip().lower()
    if not candidate:
        return ""
    if "://" in candidate:
        _parsed, host, _port, _err = _safe_parse_url(candidate)
    else:
        host = candidate.split("/")[0].split(":")[0]
    if host.startswith("www."):
        host = host[4:]
    return host


def _is_ip_address(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def analyze_url(
    url: str,
    official_domain: Optional[str] = None,
    is_demo: bool = False,
) -> PhishingAnalysisItem:
    """Analyze a single URL for structural and lookalike risk indicators."""
    parsed, raw_host, _port, parse_err = _safe_parse_url(url)
    host = raw_host[4:] if raw_host.startswith("www.") else raw_host
    if not host and parsed is not None:
        host = _normalize_domain(parsed.netloc or "")
    official_host = _normalize_domain(official_domain) if official_domain else None

    indicators: list[str] = []
    similarity_score = 0.0

    if parse_err or not host or "." not in host and not _is_ip_address(host):
        indicators.append(
            "Malformed or incomplete URL structure (missing, unparseable, or non-FQDN host)"
        )

    scheme = parsed.scheme.lower() if parsed else ""
    if scheme == "http":
        indicators.append("Insecure transport: uses plain HTTP instead of HTTPS")

    if (parsed and (parsed.username or parsed.password)) or "@" in url:
        indicators.append("Contains '@' userinfo segment which can obscure the true destination host")

    if ".." in host:
        indicators.append("Contains consecutive dots ('..') indicating malformed domain syntax")

    if host and _is_ip_address(host):
        indicators.append("Uses a raw IP address instead of a registered domain name")

    labels = [part for part in host.split(".") if part]
    if len(labels) >= 4:
        indicators.append(
            f"Deep subdomain nesting ({len(labels)} labels) may disguise the registrable domain"
        )

    tld = labels[-1] if labels else ""
    if tld in UNUSUAL_TLDS:
        indicators.append(
            f"Uses an uncommon/low-trust TLD (.{tld}) frequently seen in short-lived campaigns"
        )

    for pattern, description in SUBSTITUTION_PATTERNS:
        if host and re.search(pattern, host):
            indicators.append(description)

    path_lower = ((parsed.path if parsed else "") or "").lower()
    matched_path_terms = [t for t in HIGH_RISK_PATH_TOKENS if t in path_lower]
    if matched_path_terms:
        indicators.append(
            f"Path includes sensitive action keywords ({', '.join(sorted(matched_path_terms))})"
        )

    if official_host:
        if host == official_host:
            similarity_score = 100.0
        elif host.endswith(f".{official_host}"):
            similarity_score = 96.0
        else:
            similarity_score = round(
                float(fuzz.WRatio(host, official_host)), 1
            )
            official_tokens = {
                tok for tok in re.split(r"[.-]", official_host) if len(tok) >= 4
            }
            host_tokens = {
                tok for tok in re.split(r"[.-]", host) if len(tok) >= 4
            }
            shared_tokens = official_tokens & host_tokens
            if shared_tokens and host != official_host:
                indicators.append(
                    f"Shares brand/program token(s) ({', '.join(sorted(shared_tokens))}) while differing from '{official_host}'"
                )
            elif similarity_score >= 65.0:
                indicators.append(
                    f"High string similarity ({similarity_score:.1f}%) to supplied official domain '{official_host}'"
                )

            if len(labels) >= 3:
                subdomain_part = ".".join(labels[:-2])
                for tok in official_tokens:
                    if tok in subdomain_part:
                        indicators.append(
                            f"Misleading subdomain places '{tok}' before an unrelated registrable domain"
                        )
                        break

    # Determine restrained risk indicator tier without asserting absolute fraud
    if official_host and host and (host == official_host or host.endswith(f".{official_host}")) and scheme == "https":
        risk_level: RiskLevel = "Low"
        uncertainty_note = (
            f"Domain matches the supplied official domain '{official_host}' over HTTPS. "
            "Still verify full path authenticity before submitting sensitive data."
        )
    elif not official_host and not indicators:
        risk_level = "Indeterminate"
        uncertainty_note = (
            "No official reference domain was supplied for comparison, and no obvious structural "
            "anomalies were detected. Absence of anomalies does not guarantee legitimacy. Link was NOT visited."
        )
    elif len(indicators) >= 3 or (official_host and host != official_host and similarity_score >= 65.0 and len(indicators) >= 2):
        risk_level = "Elevated"
        uncertainty_note = (
            "Multiple structural and/or similarity indicators suggest elevated impersonation risk, "
            "but similarity scores and domain extensions alone cannot prove malicious ownership without "
            "WHOIS, TLS certificate, or official registry confirmation. Link was NOT visited automatically."
        )
    elif len(indicators) >= 1:
        risk_level = "Moderate"
        uncertainty_note = (
            "At least one structural risk indicator was observed. This is a heuristic warning, not a "
            "definitive fraud determination. Link was NOT visited automatically."
        )
    else:
        risk_level = "Low"
        uncertainty_note = (
            "No obvious phishing patterns detected locally, though domain ownership was not checked "
            "against live registrars. Link was NOT visited automatically."
        )

    return PhishingAnalysisItem(
        url=url,
        domain=host or url,
        matched_official_domain=official_host,
        similarity_score=similarity_score,
        risk_level=risk_level,
        indicators=indicators,
        uncertainty_note=uncertainty_note,
        is_demo=is_demo,
    )


def analyze_urls_in_text(
    text: str,
    official_domain: Optional[str] = None,
    is_demo: bool = False,
) -> list[PhishingAnalysisItem]:
    """Extract and analyze all URLs present in submitted text."""
    return [
        analyze_url(url, official_domain=official_domain, is_demo=is_demo)
        for url in extract_urls(text)
    ]
