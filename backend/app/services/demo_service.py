"""Clearly labelled synthetic demonstration dataset (DEMO DATA) for TRUTHGRAPH.

Uses an invented organization (Meridian Civic Grants Consortium - MCGC) and
fictional notice so no real government program or official circular is misrepresented.
"""

from datetime import datetime, timezone
from app.models.schemas import (
    Claim,
    ClaimEvidence,
    CounterNotice,
    EvidenceGraph,
    GraphEdge,
    GraphNode,
    Investigation,
    InvestigationInput,
    MutationFingerprint,
    MutationStep,
    PhishingAnalysisItem,
    VariantPairComparison,
    VersionEntry,
)
from app.services.counter_notice_service import build_counter_notice

DEMO_OFFICIAL_DOMAIN = "grants.meridian-consortium.example"

DEMO_ORIGINAL_NOTICE = (
    "[DEMO DATA] MERIDIAN CIVIC GRANTS CONSORTIUM (MCGC) — OFFICIAL NOTICE MCGC-2026-041\n"
    "Program: MCGC Digital Innovation Micro-Grant (Cycle 2026-B)\n"
    "Issuing Authority: Meridian Civic Grants Consortium (MCGC)\n"
    "Application Deadline: 15 October 2026\n"
    "Application Fee: ₹0 (No application or verification fee is charged)\n"
    "Grant Amount: ₹50,000 per selected civic project\n"
    "Eligibility: Registered student teams and civic nonprofits in Karnataka\n"
    "Official Application Portal: https://grants.meridian-consortium.example/apply"
)

DEMO_VARIANT_A_TEXT = (
    "[DEMO DATA — Forwarded Variant A] Urgent update! MCGC Digital Innovation Micro-Grant "
    "(₹50,000) applications have been extended to 30 October 2026. "
    "Submit via https://grants.meridian-consortium.example/apply. "
    "Open to student teams and civic nonprofits in Karnataka."
)

DEMO_VARIANT_B_TEXT = (
    "[DEMO DATA — Forwarded Variant B] Final call for MCGC ₹50,000 Digital Innovation Micro-Grant! "
    "Deadline is 30 October 2026. Applicants must pay a ₹450 verification fee at "
    "http://meridian-grants-portal.xyz/verify-fee to confirm eligibility."
)

DEMO_AI_ANSWER_TEXT = (
    "[DEMO DATA — AI Assistant Answer] Based on recent shared summaries, the MCGC Digital "
    "Innovation Micro-Grant offers ₹50,000 for Karnataka student teams and nonprofits, and the "
    "application deadline is 30 October 2026."
)

DEMO_KANNADA_SAMPLE = (
    "[DEMO DATA — ಕನ್ನಡ ಸ್ಯಾಂಪಲ್] ಮೆರಿಡಿಯನ್ ಸಿವಿಕ್ ಗ್ರಾಂಟ್ಸ್ (MCGC) ₹50,000 ಅನುದಾನಕ್ಕೆ ಅರ್ಜಿ ಸಲ್ಲಿಸಲು "
    "ಕೊನೆಯ ದಿನಾಂಕ 30 October 2026 ಆಗಿದೆ. ₹450 ಪರಿಶೀಲನಾ ಶುಲ್ಕವನ್ನು "
    "http://meridian-grants-portal.xyz/verify-fee ಮೂಲಕ ಪಾವತಿಸಿ."
)


def get_demo_presets() -> dict[str, dict[str, str]]:
    """Return synthetic demo text presets for the investigation input pane."""
    return {
        "variant_b": {
            "label": "DEMO: Forwarded Variant B (Fee + Altered URL + Wrong Date)",
            "type": "text",
            "language": "en",
            "text": DEMO_VARIANT_B_TEXT,
            "reference_text": DEMO_ORIGINAL_NOTICE,
            "official_domain": DEMO_OFFICIAL_DOMAIN,
        },
        "variant_a": {
            "label": "DEMO: Forwarded Variant A (Altered Deadline)",
            "type": "text",
            "language": "en",
            "text": DEMO_VARIANT_A_TEXT,
            "reference_text": DEMO_ORIGINAL_NOTICE,
            "official_domain": DEMO_OFFICIAL_DOMAIN,
        },
        "ai_answer": {
            "label": "DEMO: AI Answer Repeating Wrong Deadline",
            "type": "ai_answer",
            "language": "en",
            "text": DEMO_AI_ANSWER_TEXT,
            "reference_text": DEMO_ORIGINAL_NOTICE,
            "official_domain": DEMO_OFFICIAL_DOMAIN,
        },
        "kannada": {
            "label": "DEMO: Kannada Forwarded Variant",
            "type": "text",
            "language": "kn",
            "text": DEMO_KANNADA_SAMPLE,
            "reference_text": DEMO_ORIGINAL_NOTICE,
            "official_domain": DEMO_OFFICIAL_DOMAIN,
        },
    }


def build_demo_investigation() -> Investigation:
    """Build the complete synthetic multi-variant demonstration investigation."""
    retrieved_ts = "2026-10-05T09:15:00Z"
    created_ts = datetime.now(timezone.utc).isoformat()
    source_url = f"https://{DEMO_OFFICIAL_DOMAIN}/notices/mcgc-2026-041"

    claims = [
        Claim(
            claim_id="demo-claim-1",
            category="Deadline",
            extracted_claim="Application deadline is 30 October 2026",
            status="Contradicted",
            submitted_value="30 October 2026",
            official_value="15 October 2026",
            mutation_tag="DATE_CHANGED",
            evidence=ClaimEvidence(
                source_title="[DEMO DATA] MCGC Official Notice MCGC-2026-041",
                source_url=source_url,
                retrieved_at=retrieved_ts,
                exact_passage="Application Deadline: 15 October 2026",
                evidence_type="synthetic_demo",
                uncertainty_note=(
                    "DEMO DATA: Exact date mismatch observed deterministically between "
                    "submitted notice ('30 October 2026') and synthetic official reference ('15 October 2026')."
                ),
            ),
            confidence=0.98,
        ),
        Claim(
            claim_id="demo-claim-2",
            category="Fee",
            extracted_claim="Applicants must pay a ₹450 verification fee",
            status="Contradicted",
            submitted_value="₹450 verification fee",
            official_value="₹0 (No application or verification fee is charged)",
            mutation_tag="FEE_ADDED",
            evidence=ClaimEvidence(
                source_title="[DEMO DATA] MCGC Official Notice MCGC-2026-041",
                source_url=source_url,
                retrieved_at=retrieved_ts,
                exact_passage="Application Fee: ₹0 (No application or verification fee is charged)",
                evidence_type="synthetic_demo",
                uncertainty_note=(
                    "DEMO DATA: Submitted Variant B introduces a ₹450 fee absent from the reference notice."
                ),
            ),
            confidence=0.97,
        ),
        Claim(
            claim_id="demo-claim-3",
            category="Portal URL",
            extracted_claim="Verification & submission portal is http://meridian-grants-portal.xyz/verify-fee",
            status="Contradicted",
            submitted_value="http://meridian-grants-portal.xyz/verify-fee",
            official_value="https://grants.meridian-consortium.example/apply",
            mutation_tag="URL_CHANGED",
            evidence=ClaimEvidence(
                source_title="[DEMO DATA] MCGC Official Notice MCGC-2026-041",
                source_url=source_url,
                retrieved_at=retrieved_ts,
                exact_passage="Official Application Portal: https://grants.meridian-consortium.example/apply",
                evidence_type="synthetic_demo",
                uncertainty_note=(
                    "DEMO DATA: Domain differs from supplied official domain. Risk indicators flag "
                    "lookalike tokens and non-HTTPS scheme; similarity alone does not prove intent."
                ),
            ),
            confidence=0.95,
        ),
        Claim(
            claim_id="demo-claim-4",
            category="Grant Amount",
            extracted_claim="Grant amount is ₹50,000 per selected civic project",
            status="Supported",
            submitted_value="₹50,000",
            official_value="₹50,000 per selected civic project",
            mutation_tag=None,
            evidence=ClaimEvidence(
                source_title="[DEMO DATA] MCGC Official Notice MCGC-2026-041",
                source_url=source_url,
                retrieved_at=retrieved_ts,
                exact_passage="Grant Amount: ₹50,000 per selected civic project",
                evidence_type="synthetic_demo",
                uncertainty_note="DEMO DATA: Monetary figure matches synthetic official reference.",
            ),
            confidence=0.99,
        ),
        Claim(
            claim_id="demo-claim-5",
            category="AI Amplification",
            extracted_claim="AI-generated answer states deadline is 30 October 2026",
            status="Misleading",
            submitted_value="30 October 2026 (AI Answer)",
            official_value="15 October 2026",
            mutation_tag="DATE_CHANGED",
            evidence=ClaimEvidence(
                source_title="[DEMO DATA] MCGC Official Notice MCGC-2026-041",
                source_url=source_url,
                retrieved_at=retrieved_ts,
                exact_passage="Application Deadline: 15 October 2026",
                evidence_type="synthetic_demo",
                uncertainty_note=(
                    "DEMO DATA: Lineage from Variant A to the AI answer is INFERRED from identical "
                    "mutated date ('30 October 2026'), not proven by access logs."
                ),
            ),
            confidence=0.82,
        ),
    ]

    phishing_analysis = [
        PhishingAnalysisItem(
            url="http://meridian-grants-portal.xyz/verify-fee",
            domain="meridian-grants-portal.xyz",
            matched_official_domain=DEMO_OFFICIAL_DOMAIN,
            similarity_score=67.8,
            risk_level="Elevated",
            indicators=[
                "Insecure transport: uses plain HTTP instead of HTTPS",
                "Uncommon TLD (.xyz) compared to supplied official domain (.example)",
                "Brand/program token overlap ('meridian', 'grants') on an unverified domain",
                "Path contains high-risk action term ('verify-fee') combined with monetary fee claim",
            ],
            uncertainty_note=(
                "DEMO DATA: Indicators suggest elevated impersonation risk relative to "
                f"'{DEMO_OFFICIAL_DOMAIN}'. Domain similarity and TLD alone are heuristic signals "
                "and do not prove malicious ownership without registrar or DNS verification. "
                "Link was NOT visited automatically."
            ),
            is_demo=True,
        )
    ]

    nodes = [
        GraphNode(
            id="src-original",
            type="source",
            label="DEMO: Official Notice MCGC-2026-041",
            metadata={
                "is_demo": True,
                "role": "Primary Reference",
                "organization": "Meridian Civic Grants Consortium (Invented)",
                "source_url": source_url,
                "retrieved_at": retrieved_ts,
                "deadline": "15 October 2026",
                "fee": "₹0",
                "grant_amount": "₹50,000",
                "excerpt": DEMO_ORIGINAL_NOTICE,
            },
        ),
        GraphNode(
            id="var-a",
            type="variant",
            label="Variant A: Extended Deadline Forward",
            metadata={
                "is_demo": True,
                "mutation_tags": ["DATE_CHANGED"],
                "submitted_value": "30 October 2026",
                "official_value": "15 October 2026",
                "excerpt": DEMO_VARIANT_A_TEXT,
                "timestamp": "2026-10-06T14:20:00Z",
            },
        ),
        GraphNode(
            id="var-b",
            type="variant",
            label="Variant B: Fee + Lookalike URL",
            metadata={
                "is_demo": True,
                "mutation_tags": ["DATE_CHANGED", "FEE_ADDED", "URL_CHANGED"],
                "submitted_value": "₹450 fee + http://meridian-grants-portal.xyz/verify-fee",
                "official_value": "₹0 + https://grants.meridian-consortium.example/apply",
                "excerpt": DEMO_VARIANT_B_TEXT,
                "timestamp": "2026-10-07T08:45:00Z",
            },
        ),
        GraphNode(
            id="ai-answer-1",
            type="ai_answer",
            label="AI Answer: Repeats 30 Oct Deadline",
            metadata={
                "is_demo": True,
                "mutation_tags": ["DATE_CHANGED"],
                "inference_note": "Similarity-based inference (shared mutated date '30 October 2026'). Not proven origin.",
                "excerpt": DEMO_AI_ANSWER_TEXT,
                "timestamp": "2026-10-07T11:10:00Z",
            },
        ),
        GraphNode(
            id="clm-deadline",
            type="claim",
            label="Claim: Deadline 30 Oct 2026",
            metadata={
                "is_demo": True,
                "claim_id": "demo-claim-1",
                "status": "Contradicted",
                "mutation_tag": "DATE_CHANGED",
                "submitted_value": "30 October 2026",
                "official_value": "15 October 2026",
            },
        ),
        GraphNode(
            id="clm-fee",
            type="claim",
            label="Claim: ₹450 Verification Fee",
            metadata={
                "is_demo": True,
                "claim_id": "demo-claim-2",
                "status": "Contradicted",
                "mutation_tag": "FEE_ADDED",
                "submitted_value": "₹450 verification fee",
                "official_value": "₹0 (No fee)",
            },
        ),
        GraphNode(
            id="clm-url",
            type="claim",
            label="Claim: Portal .xyz/verify-fee",
            metadata={
                "is_demo": True,
                "claim_id": "demo-claim-3",
                "status": "Contradicted",
                "mutation_tag": "URL_CHANGED",
                "submitted_value": "http://meridian-grants-portal.xyz/verify-fee",
                "official_value": "https://grants.meridian-consortium.example/apply",
            },
        ),
        GraphNode(
            id="clm-amount",
            type="claim",
            label="Claim: ₹50,000 Grant Amount",
            metadata={
                "is_demo": True,
                "claim_id": "demo-claim-4",
                "status": "Supported",
                "mutation_tag": None,
                "submitted_value": "₹50,000",
                "official_value": "₹50,000",
            },
        ),
    ]

    edges = [
        GraphEdge(
            source="src-original",
            target="var-a",
            relation_type="observed_diff",
            fingerprint_step="STEP 1: DATE_CHANGED",
            label="Observed diff: 15 Oct → 30 Oct",
            confidence=0.98,
        ),
        GraphEdge(
            source="var-a",
            target="var-b",
            relation_type="inferred_lineage",
            fingerprint_step="STEP 2: FEE_ADDED + URL_CHANGED",
            label="Inferred lineage (shared 30 Oct date)",
            confidence=0.76,
        ),
        GraphEdge(
            source="src-original",
            target="var-b",
            relation_type="observed_diff",
            fingerprint_step="Observed vs Official",
            label="Observed diff: +₹450 fee, URL altered",
            confidence=0.97,
        ),
        GraphEdge(
            source="var-a",
            target="ai-answer-1",
            relation_type="inferred_lineage",
            fingerprint_step="STEP 3: AI_AMPLIFIED",
            label="Inferred lineage (date similarity)",
            confidence=0.74,
        ),
        GraphEdge(
            source="var-a",
            target="clm-deadline",
            relation_type="claim_match",
            fingerprint_step=None,
            label="States 30 Oct deadline",
            confidence=0.98,
        ),
        GraphEdge(
            source="src-original",
            target="clm-deadline",
            relation_type="contradicts",
            fingerprint_step="DATE_CHANGED",
            label="Contradicts (Official: 15 Oct)",
            confidence=0.98,
        ),
        GraphEdge(
            source="var-b",
            target="clm-fee",
            relation_type="claim_match",
            fingerprint_step=None,
            label="Adds ₹450 fee",
            confidence=0.97,
        ),
        GraphEdge(
            source="src-original",
            target="clm-fee",
            relation_type="contradicts",
            fingerprint_step="FEE_ADDED",
            label="Contradicts (Official: ₹0)",
            confidence=0.97,
        ),
        GraphEdge(
            source="var-b",
            target="clm-url",
            relation_type="references",
            fingerprint_step=None,
            label="Links .xyz verify portal",
            confidence=0.95,
        ),
        GraphEdge(
            source="src-original",
            target="clm-url",
            relation_type="contradicts",
            fingerprint_step="URL_CHANGED",
            label="Contradicts official domain",
            confidence=0.95,
        ),
        GraphEdge(
            source="var-b",
            target="clm-amount",
            relation_type="claim_match",
            fingerprint_step=None,
            label="States ₹50,000 grant",
            confidence=0.99,
        ),
        GraphEdge(
            source="src-original",
            target="clm-amount",
            relation_type="supports",
            fingerprint_step=None,
            label="Supports (Matches ₹50,000)",
            confidence=0.99,
        ),
        GraphEdge(
            source="ai-answer-1",
            target="clm-deadline",
            relation_type="claim_match",
            fingerprint_step=None,
            label="Repeats 30 Oct deadline",
            confidence=0.92,
        ),
    ]

    fingerprint = MutationFingerprint(
        signature="ORIGIN (MCGC-2026-041) ▸ DATE_CHANGED ▸ FEE_ADDED + URL_CHANGED ▸ AI_AMPLIFIED",
        total_mutations=3,
        has_inferred_links=True,
        steps=[
            MutationStep(
                step_order=1,
                node_id="src-original",
                label="Official Notice MCGC-2026-041",
                mutation_tag="ORIGINAL",
                relation_type="references",
                detail="Baseline notice: Deadline 15 October 2026, Fee ₹0, Portal grants.meridian-consortium.example/apply.",
                observed=True,
                timestamp=retrieved_ts,
            ),
            MutationStep(
                step_order=2,
                node_id="var-a",
                label="Variant A (Extended Deadline Forward)",
                mutation_tag="DATE_CHANGED",
                relation_type="observed_diff",
                detail="Observed text diff: Deadline altered from '15 October 2026' to '30 October 2026'. Official URL preserved.",
                observed=True,
                timestamp="2026-10-06T14:20:00Z",
            ),
            MutationStep(
                step_order=3,
                node_id="var-b",
                label="Variant B (Fee + Lookalike URL)",
                mutation_tag="FEE_ADDED + URL_CHANGED",
                relation_type="inferred_lineage",
                detail="Inferred continuation from Variant A (retains 30 Oct deadline) while adding ₹450 verification fee and switching portal to http://meridian-grants-portal.xyz/verify-fee.",
                observed=False,
                timestamp="2026-10-07T08:45:00Z",
            ),
            MutationStep(
                step_order=4,
                node_id="ai-answer-1",
                label="AI-Generated Summary",
                mutation_tag="AI_AMPLIFIED",
                relation_type="inferred_lineage",
                detail="Inferred downstream amplification: repeats mutated '30 October 2026' deadline without the fraudulent fee/URL.",
                observed=False,
                timestamp="2026-10-07T11:10:00Z",
            ),
        ],
    )

    counter_notice = build_counter_notice(
        overall_verdict="Contradicted",
        claims=claims,
        source_title="[DEMO DATA] MCGC Official Notice MCGC-2026-041",
        source_url=source_url,
        phishing_items=phishing_analysis,
        is_demo=True,
    )

    demo_versions = [
        VersionEntry(
            version_id="v1",
            label="Original Notice MCGC-2026-041",
            role="original",
            input_type="text",
            language="en",
            raw_text=DEMO_ORIGINAL_NOTICE,
            created_at=retrieved_ts,
            claims=[],
            mutation_fingerprint=MutationFingerprint(
                signature="ORIGIN (MCGC-2026-041)",
                total_mutations=0,
                has_inferred_links=False,
                steps=[fingerprint.steps[0]],
            ),
            phishing_analysis=[],
        ),
        VersionEntry(
            version_id="v2",
            label="Variant A: Extended Deadline",
            role="variant",
            input_type="text",
            language="en",
            raw_text=DEMO_VARIANT_A_TEXT,
            created_at="2026-10-06T14:20:00Z",
            claims=[claims[0], claims[3]],
            mutation_fingerprint=MutationFingerprint(
                signature="Variant A: DATE_CHANGED",
                total_mutations=1,
                has_inferred_links=False,
                steps=[fingerprint.steps[0], fingerprint.steps[1]],
            ),
            phishing_analysis=[],
        ),
        VersionEntry(
            version_id="v3",
            label="Variant B: Fee + Lookalike URL",
            role="variant",
            input_type="text",
            language="en",
            raw_text=DEMO_VARIANT_B_TEXT,
            created_at="2026-10-07T08:45:00Z",
            claims=[claims[0], claims[1], claims[2], claims[3]],
            mutation_fingerprint=MutationFingerprint(
                signature="Variant B: DATE_CHANGED + FEE_ADDED + URL_CHANGED",
                total_mutations=3,
                has_inferred_links=True,
                steps=[fingerprint.steps[0], fingerprint.steps[2]],
            ),
            phishing_analysis=phishing_analysis,
        ),
        VersionEntry(
            version_id="v4",
            label="AI Answer: Repeats 30 Oct Deadline",
            role="ai_answer",
            input_type="ai_answer",
            language="en",
            raw_text=DEMO_AI_ANSWER_TEXT,
            created_at="2026-10-07T11:10:00Z",
            claims=[claims[4]],
            mutation_fingerprint=MutationFingerprint(
                signature="AI Answer: DATE_CHANGED (Inferred)",
                total_mutations=1,
                has_inferred_links=True,
                steps=[fingerprint.steps[0], fingerprint.steps[3]],
            ),
            phishing_analysis=[],
        ),
    ]

    demo_comparisons = [
        VariantPairComparison(
            source_version_id="v2",
            source_label="Variant A: Extended Deadline",
            target_version_id="v3",
            target_label="Variant B: Fee + Lookalike URL",
            similarity_score=64.2,
            shared_mutations=["DATE_CHANGED"],
            additional_diffs=[
                "Variant B introduces ₹450 verification fee absent in Variant A",
                "URL changed from grants.meridian-consortium.example to meridian-grants-portal.xyz",
            ],
            relation_type="inferred_lineage",
            uncertainty_note=(
                "DEMO DATA: Shared '30 October 2026' deadline suggests possible progression from Variant A to B, "
                "but similarity alone does not prove copying or forwarding authorship."
            ),
        ),
        VariantPairComparison(
            source_version_id="v2",
            source_label="Variant A: Extended Deadline",
            target_version_id="v4",
            target_label="AI Answer: Repeats 30 Oct Deadline",
            similarity_score=68.5,
            shared_mutations=["DATE_CHANGED"],
            additional_diffs=["AI Answer omits the ₹450 fee and altered URL from Variant B"],
            relation_type="inferred_lineage",
            uncertainty_note=(
                "DEMO DATA: AI Answer shares the mutated deadline ('30 October 2026'), indicating inferred "
                "exposure to Variant A/B rather than proven retrieval logs."
            ),
        ),
    ]

    return Investigation(
        investigation_id="demo-mcgc-2026-041",
        created_at=created_ts,
        input=InvestigationInput(
            type="text",
            language="en",
            raw_text=DEMO_VARIANT_B_TEXT,
            translated_english=None,
            reference_text=DEMO_ORIGINAL_NOTICE,
            official_domain=DEMO_OFFICIAL_DOMAIN,
        ),
        overall_verdict="Contradicted",
        mutation_fingerprint=fingerprint,
        claims=claims,
        phishing_analysis=phishing_analysis,
        graph=EvidenceGraph(nodes=nodes, edges=edges),
        counter_notice=counter_notice,
        challenges=[],
        versions=demo_versions,
        variant_comparisons=demo_comparisons,
        is_demo=True,
        warnings=[
            "DEMO DATA: Meridian Civic Grants Consortium (MCGC) is a fictional organization created solely for demonstration."
        ],
    )
