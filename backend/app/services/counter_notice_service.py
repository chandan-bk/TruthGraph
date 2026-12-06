"""Evidence-based bilingual (English & Kannada) Counter-Notice generator and safe QR URL validator."""

import ipaddress
from typing import Optional
from urllib.parse import urlparse

from app.models.schemas import (
    Claim,
    CounterNotice,
    PhishingAnalysisItem,
    VerdictType,
)

BLOCKED_QR_HOSTS = {
    "localhost",
    "127.0.0.1",
    "0.0.0.0",
    "::1",
}

BLOCKED_QR_SUFFIXES = (
    ".localhost",
    ".local",
    ".internal",
    ".lan",
    ".home",
    ".example",
    ".invalid",
    ".test",
)


def validate_public_qr_url(
    candidate_url: Optional[str],
    phishing_items: Optional[list[PhishingAnalysisItem]] = None,
) -> tuple[Optional[str], Optional[str]]:
    """Return (valid_public_url, None) or (None, explanation) for QR code generation.

    Never allows localhost, private/loopback IPs, reserved demo domains (.example),
    non-FQDN hosts, or URLs flagged as Elevated risk.
    """
    if not candidate_url or not candidate_url.strip():
        return (
            None,
            "No public official reference URL is available; QR code generation is disabled.",
        )

    url = candidate_url.strip()
    try:
        parsed = urlparse(url)
        scheme = (parsed.scheme or "").lower()
        host = (parsed.hostname or "").lower()
    except ValueError:
        return None, "Reference URL is malformed; QR code generation is disabled."

    if scheme not in {"https", "http"} or not host:
        return (
            None,
            "Reference URL lacks a valid HTTP/HTTPS public host; QR code generation is disabled.",
        )

    if host in BLOCKED_QR_HOSTS or any(host.endswith(suf) for suf in BLOCKED_QR_SUFFIXES):
        return (
            None,
            f"QR code disabled for non-public/demo host '{host}' (localhost, private, or reserved domains are blocked).",
        )

    try:
        ip_obj = ipaddress.ip_address(host)
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_reserved
            or ip_obj.is_multicast
            or ip_obj.is_unspecified
        ):
            return (
                None,
                "QR code disabled because the target address is a private or non-public IP.",
            )
    except ValueError:
        # Host is a domain name; ensure it has at least one dot and a valid TLD
        labels = [p for p in host.split(".") if p]
        if len(labels) < 2 or len(labels[-1]) < 2:
            return (
                None,
                "QR code disabled because the domain does not appear to be a valid public FQDN.",
            )

    if phishing_items:
        for item in phishing_items:
            if item.url.strip() == url and item.risk_level == "Elevated":
                return (
                    None,
                    "QR code disabled because the URL triggered elevated phishing risk indicators.",
                )

    return url, None


def build_counter_notice(
    overall_verdict: VerdictType,
    claims: list[Claim],
    source_title: Optional[str] = None,
    source_url: Optional[str] = None,
    phishing_items: Optional[list[PhishingAnalysisItem]] = None,
    is_demo: bool = False,
) -> CounterNotice:
    """Build a factual, cautious English + Kannada counter-notice from evaluated claims."""
    disputed_claims: list[str] = []
    verified_facts: list[str] = []
    unresolved_claims: list[str] = []
    supporting_links: list[str] = []

    if source_url and source_url.strip():
        supporting_links.append(source_url.strip())

    for c in claims:
        if c.evidence.source_url and c.evidence.source_url not in supporting_links:
            supporting_links.append(c.evidence.source_url)

        if c.status in {"Contradicted", "Misleading"}:
            diff_desc = (
                f"{c.category}: Submitted '{c.submitted_value or c.extracted_claim}' "
                f"differs from reference '{c.official_value or 'Not confirmed'}'"
                + (f" [{c.mutation_tag}]" if c.mutation_tag else "")
            )
            disputed_claims.append(diff_desc)
            if c.official_value and c.evidence.evidence_type != "unavailable":
                fact_line = f"{c.category}: {c.official_value}"
                if fact_line not in verified_facts:
                    verified_facts.append(fact_line)
        elif c.status == "Supported":
            fact_line = f"{c.category}: {c.official_value or c.submitted_value}"
            if fact_line not in verified_facts:
                verified_facts.append(fact_line)
        else:
            unresolved_claims.append(
                f"{c.category}: {c.extracted_claim} ({c.status})"
            )

    demo_prefix = "[DEMO DATA] " if is_demo else ""
    is_unverified_overall = overall_verdict in {"Source Unavailable", "Unverified"}

    if is_unverified_overall and not verified_facts:
        title = f"{demo_prefix}Cautious Clarification — Verification Pending"
        summary = (
            "No verified reference notice was available for deterministic comparison. "
            "Do not treat unverified forwarded claims as either confirmed or proven false."
        )
        guidance = (
            "Before acting on or sharing these claims, obtain the primary notice directly "
            "from the issuing organization's official channel."
        )
    elif overall_verdict == "Supported" and not disputed_claims:
        title = f"{demo_prefix}Verification Clarification — Claims Align With Supplied Reference"
        summary = (
            f"All checked claims align with '{source_title or 'the supplied reference'}'. "
            "Continue to verify links independently before submitting personal data."
        )
        guidance = "Use only the confirmed official channel listed in the supporting reference."
    else:
        title = f"{demo_prefix}Evidence-Based Counter-Notice"
        summary = (
            f"Comparison against '{source_title or 'the supplied reference notice'}' identified "
            f"{len(disputed_claims)} disputed/altered claim(s) and {len(verified_facts)} confirmed fact(s)."
        )
        guidance = (
            "Rely strictly on the confirmed official details below, avoid unverified payment/portal links, "
            "and share clarifications neutrally with source attribution."
        )

    # Compose formatted English Notice
    en_lines: list[str] = [title, "-" * min(len(title), 54)]
    en_lines.append(summary)
    if disputed_claims:
        en_lines.append("\nDisputed / Altered Claims:")
        en_lines.extend(f"• {item}" for item in disputed_claims)
    if verified_facts:
        en_lines.append("\nConfirmed Reference Facts:")
        en_lines.extend(f"• {item}" for item in verified_facts)
    if unresolved_claims:
        en_lines.append("\nUnresolved / Pending Claims (Not Verified):")
        en_lines.extend(f"• {item}" for item in unresolved_claims)
    if supporting_links:
        en_lines.append("\nReference Source(s):")
        en_lines.extend(f"• {lnk}" for lnk in supporting_links)
    en_lines.append(f"\nGuidance: {guidance}")
    english_notice = "\n".join(en_lines)

    # Compose formatted Kannada Notice (neutral, factual, preserving verified values & links)
    kn_demo = "[ಪ್ರಾಯೋಗಿಕ ಮಾಹಿತಿ / DEMO DATA] " if is_demo else ""
    if is_unverified_overall and not verified_facts:
        kn_title = f"{kn_demo}ಎಚ್ಚರಿಕೆ ಸ್ಪಷ್ಟೀಕರಣ — ಅಧಿಕೃತ ದೃಢೀಕರಣ ಬಾಕಿ ಇದೆ"
        kn_summary = (
            "ಪರಿಶೀಲನೆಗಾಗಿ ಅಧಿಕೃತ ಮೂಲ ಸೂಚನೆ ಲಭ್ಯವಿಲ್ಲ. ದೃಢೀಕರಿಸದ ಸಂದೇಶಗಳನ್ನು ನಿಜವೆಂದು ಅಥವಾ ಸುಳ್ಳೆಂದು "
            "ತೀರ್ಮಾನಿಸುವ ಮೊದಲು ಅಧಿಕೃತ ಮೂಲದಿಂದ ಪರಿಶೀಲಿಸಿ."
        )
        kn_guidance = "ಯಾವುದೇ ಶುಲ್ಕ ಪಾವತಿಸುವ ಅಥವಾ ಲಿಂಕ್ ತೆರೆಯುವ ಮೊದಲು ಸಂಬಂಧಿತ ಸಂಸ್ಥೆಯ ಅಧಿಕೃತ ಜಾಲತಾಣವನ್ನು ಪರಿಶೀಲಿಸಿ."
    elif overall_verdict == "Supported" and not disputed_claims:
        kn_title = f"{kn_demo}ಪರಿಶೀಲನಾ ಸ್ಪಷ್ಟೀಕರಣ — ಒದಗಿಸಿದ ಮೂಲ ಸೂಚನೆಯೊಂದಿಗೆ ಹೊಂದಿಕೆಯಾಗುತ್ತದೆ"
        kn_summary = "ಪರಿಶೀಲಿಸಲಾದ ಅಂಶಗಳು ಒದಗಿಸಿದ ಅಧಿಕೃತ ಉಲ್ಲೇಖ ಸೂಚನೆಯೊಂದಿಗೆ ಹೊಂದಿಕೆಯಾಗುತ್ತವೆ."
        kn_guidance = "ಅಧಿಕೃತ ಜಾಲತಾಣ ಮತ್ತು ದಾಖಲೆಗಳ ಮೂಲಕ ಮಾತ್ರ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ."
    else:
        kn_title = f"{kn_demo}ಪುರಾವೆ-ಆಧಾರಿತ ಸ್ಪಷ್ಟೀಕರಣ ಸೂಚನೆ (Counter-Notice)"
        kn_summary = (
            f"ಒದಗಿಸಿದ ಉಲ್ಲೇಖ ಸೂಚನೆಯೊಂದಿಗೆ ಹೋಲಿಸಿದಾಗ {len(disputed_claims)} ವ್ಯತ್ಯಾಸಗೊಂಡ/ವಿವಾದಿತ "
            f"ಹೇಳಿಕೆ(ಗಳು) ಮತ್ತು {len(verified_facts)} ದೃಢೀಕೃತ ಅಂಶ(ಗಳು) ಕಂಡುಬಂದಿವೆ."
        )
        kn_guidance = "ದೃಢೀಕೃತ ಅಧಿಕೃತ ವಿವರಗಳನ್ನು ಮಾತ್ರ ಅನುಸರಿಸಿ ಮತ್ತು ಅನಧಿಕೃತ ಪಾವತಿ ಅಥವಾ ಲಿಂಕ್‌ಗಳ ಬಗ್ಗೆ ಎಚ್ಚರಿಕೆಯಿಂದಿರಿ."

    kn_lines: list[str] = [kn_title, "-" * 40, kn_summary]
    if disputed_claims:
        kn_lines.append("\nವಿವಾದಿತ / ಬದಲಾದ ಅಂಶಗಳು (Disputed Claims):")
        kn_lines.extend(f"• {item}" for item in disputed_claims)
    if verified_facts:
        kn_lines.append("\nದೃಢೀಕೃತ ಉಲ್ಲೇಖ ಅಂಶಗಳು (Confirmed Facts):")
        kn_lines.extend(f"• {item}" for item in verified_facts)
    if unresolved_claims:
        kn_lines.append("\nಇತ್ಯರ್ಥವಾಗದ / ಬಾಕಿ ಅಂಶಗಳು (Unresolved Claims):")
        kn_lines.extend(f"• {item}" for item in unresolved_claims)
    if supporting_links:
        kn_lines.append("\nಅಧಿಕೃತ ಉಲ್ಲೇಖ ಕೊಂಡಿ(ಗಳು):")
        kn_lines.extend(f"• {lnk}" for lnk in supporting_links)
    kn_lines.append(f"\nಸೂಚನೆ: {kn_guidance}")
    kannada_notice = "\n".join(kn_lines)

    # QR validation: only allow verified public URLs
    qr_candidate: Optional[str] = None
    if not is_unverified_overall and supporting_links:
        qr_candidate = supporting_links[0]

    qr_target_url, qr_reason = validate_public_qr_url(
        qr_candidate, phishing_items=phishing_items
    )
    if is_unverified_overall and not qr_candidate:
        qr_reason = (
            "No verified public reference URL exists for this unresolved investigation; "
            "QR code generation is disabled."
        )

    return CounterNotice(
        title=title,
        summary=summary,
        verified_facts=verified_facts,
        guidance=guidance,
        is_demo=is_demo,
        english_notice=english_notice,
        kannada_notice=kannada_notice,
        disputed_claims=disputed_claims,
        unresolved_claims=unresolved_claims,
        supporting_links=supporting_links,
        qr_target_url=qr_target_url,
        qr_unavailable_reason=qr_reason,
    )
