"""Multi-version investigation engine comparing submitted variants against an original and one another.

Distinguishes observed textual diffs from similarity-based inferred lineage.
Never claims proof of authorship, copying, or earliest origin solely from similarity.
"""

from datetime import datetime, timezone
from typing import Optional
import networkx as nx
from rapidfuzz import fuzz

from app.models.schemas import (
    Claim,
    EvidenceGraph,
    GraphEdge,
    GraphNode,
    InputType,
    MutationFingerprint,
    MutationStep,
    PhishingAnalysisItem,
    VariantPairComparison,
    VerdictType,
    VersionEntry,
    VersionRole,
)
from app.services.claim_extractor import extract_facets
from app.services.counter_notice_service import build_counter_notice
from app.services.mutation_analyzer import analyze_claims_against_reference
from app.services.url_analyzer import analyze_urls_in_text


def _node_id_for_version(version_id: str, role: VersionRole) -> str:
    if role == "original":
        return "src-original"
    if role == "ai_answer":
        return f"ai-{version_id}"
    return f"var-{version_id}"


def _node_type_for_role(role: VersionRole) -> str:
    if role == "original":
        return "source"
    if role == "ai_answer":
        return "ai_answer"
    return "variant"


def _compute_pair_comparison(
    v1: VersionEntry,
    v2: VersionEntry,
) -> VariantPairComparison:
    """Compare two non-original versions deterministically and flag similarity-based inference."""
    t1 = v1.translated_english or v1.raw_text
    t2 = v2.translated_english or v2.raw_text
    sim = round(float(fuzz.token_set_ratio(t1, t2)), 1)

    tags1 = [c.mutation_tag for c in v1.claims if c.mutation_tag]
    tags2 = [c.mutation_tag for c in v2.claims if c.mutation_tag]
    shared = sorted(set(tags1) & set(tags2))

    f1 = extract_facets(t1)
    f2 = extract_facets(t2)
    additional_diffs: list[str] = []

    if (f1.deadline and f2.deadline and f1.deadline.value.lower() != f2.deadline.value.lower()):
        additional_diffs.append(f"Deadline differs: '{f1.deadline.value}' vs '{f2.deadline.value}'")
    elif bool(f1.deadline) != bool(f2.deadline):
        additional_diffs.append("Deadline present in only one version")

    if (f1.fee and f2.fee and f1.fee.value.lower() != f2.fee.value.lower()):
        additional_diffs.append(f"Fee differs: '{f1.fee.value}' vs '{f2.fee.value}'")
    elif f1.fee is None and f2.fee is not None:
        additional_diffs.append(f"{v2.label} introduces fee ({f2.fee.value}) absent in {v1.label}")
    elif f2.fee is None and f1.fee is not None:
        additional_diffs.append(f"{v1.label} includes fee ({f1.fee.value}) absent in {v2.label}")

    u1 = f1.urls[0].value if f1.urls else None
    u2 = f2.urls[0].value if f2.urls else None
    if u1 != u2 and (u1 or u2):
        additional_diffs.append(f"URL differs: '{u1 or 'None'}' vs '{u2 or 'None'}'")

    if f1.amount and f2.amount and f1.amount.value != f2.amount.value:
        additional_diffs.append(f"Amount differs: '{f1.amount.value}' vs '{f2.amount.value}'")

    if not additional_diffs and sim < 95.0:
        additional_diffs.append(f"General textual divergence (similarity {sim:.1f}%)")

    rel = "inferred_lineage" if (shared or sim >= 55.0) else "observed_diff"
    uncertainty = (
        f"Token similarity ({sim:.1f}%) and {len(shared)} shared mutation tag(s) suggest potential "
        "textual relatedness, NOT proven copying, authorship, or forwarding direction."
    )

    return VariantPairComparison(
        source_version_id=v1.version_id,
        source_label=v1.label,
        target_version_id=v2.version_id,
        target_label=v2.label,
        similarity_score=sim,
        shared_mutations=shared,
        additional_diffs=additional_diffs,
        relation_type=rel,  # type: ignore[arg-type]
        uncertainty_note=uncertainty,
    )


def evaluate_multiversion(
    raw_versions: list[dict],
    official_domain: Optional[str] = None,
    source_url: Optional[str] = None,
    source_title: str = "Supplied Original Notice",
    evidence_type: str = "user_supplied_reference",
    is_demo: bool = False,
):
    """Evaluate all submitted versions against Original + pairwise, building graph, fingerprint, and counter-notice."""
    now_iso = datetime.now(timezone.utc).isoformat()
    original_entry = next((v for v in raw_versions if v["role"] == "original"), None)
    reference_text = (
        (original_entry.get("translated_english") or original_entry["raw_text"]).strip()
        if original_entry is not None
        else None
    )

    evaluated_versions: list[VersionEntry] = []
    all_claims: list[Claim] = []
    all_phishing: list[PhishingAnalysisItem] = []
    seen_urls: set[str] = set()

    graph = nx.DiGraph()
    has_original = bool(reference_text)

    # 1. Source node
    if original_entry is not None:
        src_id = "src-original"
        graph.add_node(
            src_id,
            node_type="source",
            label=original_entry["label"],
            metadata={
                "is_demo": is_demo,
                "version_id": original_entry["version_id"],
                "role": "Primary Reference",
                "source_url": source_url,
                "excerpt": (reference_text or "")[:600],
                "timestamp": original_entry.get("created_at", now_iso),
            },
        )
    else:
        src_id = "src-unavailable"
        graph.add_node(
            src_id,
            node_type="source",
            label="Official Source: Unavailable",
            metadata={
                "is_demo": False,
                "role": "Missing Reference",
                "excerpt": "No Original version supplied; variants are compared only with one another.",
            },
        )

    # 2. Evaluate each version
    claim_counter = 1
    steps: list[MutationStep] = [
        MutationStep(
            step_order=1,
            node_id=src_id,
            label=original_entry["label"] if original_entry else "Source Unavailable",
            mutation_tag="ORIGINAL" if has_original else "SOURCE_UNAVAILABLE",
            relation_type="references",
            detail=(
                "Baseline original notice used for deterministic comparison."
                if has_original
                else "No Original version provided; claims remain unverified against an authoritative baseline."
            ),
            observed=True,
            timestamp=original_entry.get("created_at", now_iso) if original_entry else now_iso,
        )
    ]

    all_mutation_tags: list[str] = []
    has_inferred_links = False

    for idx, v in enumerate(raw_versions):
        v_id = v["version_id"]
        role: VersionRole = v["role"]
        v_text = (v.get("translated_english") or v["raw_text"]).strip()
        v_input_type: InputType = v.get("input_type", "text")
        v_created = v.get("created_at", now_iso)

        v_phishing = analyze_urls_in_text(
            v_text, official_domain=official_domain, is_demo=is_demo
        )
        for p in v_phishing:
            if p.url not in seen_urls:
                seen_urls.add(p.url)
                all_phishing.append(p)

        if role == "original":
            # Original version records baseline facets as Supported self-reference
            orig_fp = MutationFingerprint(
                signature="ORIGIN (BASELINE)",
                total_mutations=0,
                has_inferred_links=False,
                steps=[steps[0]],
            )
            evaluated_versions.append(
                VersionEntry(
                    version_id=v_id,
                    label=v["label"],
                    role=role,
                    input_type=v_input_type,
                    language=v.get("language", "en"),
                    raw_text=v["raw_text"],
                    translated_english=v.get("translated_english"),
                    file_name=v.get("file_name"),
                    created_at=v_created,
                    claims=[],
                    mutation_fingerprint=orig_fp,
                    phishing_analysis=v_phishing,
                )
            )
            continue

        # Compare non-original version against Original (if present)
        v_claims, _v_verdict, _ = analyze_claims_against_reference(
            submitted_text=v_text,
            reference_text=reference_text,
            input_type="ai_answer" if role == "ai_answer" else v_input_type,
            source_title=original_entry["label"] if original_entry else source_title,
            source_url=source_url,
            evidence_type=evidence_type,
            phishing_items=v_phishing,
        )

        # Make claim_ids unique across versions
        remapped_claims: list[Claim] = []
        for c in v_claims:
            c_copy = c.model_copy(
                update={
                    "claim_id": f"{v_id}-claim-{claim_counter}",
                    "extracted_claim": f"[{v['label']}] {c.extracted_claim}",
                }
            )
            claim_counter += 1
            remapped_claims.append(c_copy)
            all_claims.append(c_copy)

        v_tags = [c.mutation_tag for c in remapped_claims if c.mutation_tag]
        all_mutation_tags.extend(v_tags)
        v_node_id = _node_id_for_version(v_id, role)
        v_node_type = _node_type_for_role(role)

        graph.add_node(
            v_node_id,
            node_type=v_node_type,
            label=v["label"],
            metadata={
                "is_demo": is_demo,
                "version_id": v_id,
                "role": role,
                "mutation_tags": v_tags,
                "excerpt": v_text[:600],
                "timestamp": v_created,
                "inference_note": (
                    "AI-generated output checked against baseline; propagation path is inferred."
                    if role == "ai_answer"
                    else None
                ),
            },
        )

        # Edge from Original -> Version
        if has_original:
            if v_tags:
                graph.add_edge(
                    src_id,
                    v_node_id,
                    relation_type="observed_diff",
                    fingerprint_step=" + ".join(v_tags[:3]),
                    label=f"Observed diff: {', '.join(v_tags[:2])}",
                    confidence=0.95,
                )
            else:
                graph.add_edge(
                    src_id,
                    v_node_id,
                    relation_type="supports",
                    fingerprint_step=None,
                    label="Matches Original",
                    confidence=0.94,
                )
        else:
            graph.add_edge(
                v_node_id,
                src_id,
                relation_type="references",
                fingerprint_step=None,
                label="No Original supplied",
                confidence=0.45,
            )

        # Atomic Claim nodes (keep graph readable by attaching claims for each version)
        for c in remapped_claims:
            c_node_id = f"node-{c.claim_id}"
            short = c.extracted_claim[:54] + "..." if len(c.extracted_claim) > 57 else c.extracted_claim
            graph.add_node(
                c_node_id,
                node_type="claim",
                label=short,
                metadata={
                    "is_demo": is_demo,
                    "claim_id": c.claim_id,
                    "version_id": v_id,
                    "category": c.category,
                    "status": c.status,
                    "mutation_tag": c.mutation_tag,
                    "submitted_value": c.submitted_value,
                    "official_value": c.official_value,
                },
            )
            graph.add_edge(
                v_node_id,
                c_node_id,
                relation_type="claim_match",
                fingerprint_step=c.mutation_tag,
                label=f"{v['label']}: {c.category}",
                confidence=c.confidence,
            )
            if has_original:
                if c.status == "Contradicted":
                    graph.add_edge(
                        src_id,
                        c_node_id,
                        relation_type="contradicts",
                        fingerprint_step=c.mutation_tag,
                        label=f"Contradicts ({c.mutation_tag or 'DIFF'})",
                        confidence=c.confidence,
                    )
                elif c.status == "Supported":
                    graph.add_edge(
                        src_id,
                        c_node_id,
                        relation_type="supports",
                        fingerprint_step=None,
                        label="Supports",
                        confidence=c.confidence,
                    )
                elif c.status == "Misleading":
                    rel = "inferred_lineage" if role == "ai_answer" else "observed_diff"
                    if rel == "inferred_lineage":
                        has_inferred_links = True
                    graph.add_edge(
                        src_id,
                        c_node_id,
                        relation_type=rel,
                        fingerprint_step=c.mutation_tag,
                        label="Inferred drift" if rel == "inferred_lineage" else f"Misleading ({c.mutation_tag or 'DIFF'})",
                        confidence=c.confidence,
                    )

        v_sig = (
            f"{v['label']}: " + " + ".join(v_tags)
            if v_tags
            else (f"{v['label']}: NO_MUTATION" if has_original else f"{v['label']}: SOURCE_UNAVAILABLE")
        )
        v_step = MutationStep(
            step_order=len(steps) + 1,
            node_id=v_node_id,
            label=v["label"],
            mutation_tag=" + ".join(v_tags) if v_tags else ("NO_MUTATION" if has_original else "SOURCE_UNAVAILABLE"),
            relation_type="inferred_lineage" if role == "ai_answer" else ("observed_diff" if v_tags else "supports"),
            detail=(
                f"Observed {len(v_tags)} mutation(s) vs Original: {', '.join(v_tags)}."
                if v_tags
                else ("Matches Original baseline." if has_original else "Awaiting Original baseline.")
            ),
            observed=(role != "ai_answer"),
            timestamp=v_created,
        )
        steps.append(v_step)

        evaluated_versions.append(
            VersionEntry(
                version_id=v_id,
                label=v["label"],
                role=role,
                input_type=v_input_type,
                language=v.get("language", "en"),
                raw_text=v["raw_text"],
                translated_english=v.get("translated_english"),
                file_name=v.get("file_name"),
                created_at=v_created,
                claims=remapped_claims,
                mutation_fingerprint=MutationFingerprint(
                    signature=v_sig,
                    total_mutations=len(v_tags),
                    has_inferred_links=(role == "ai_answer" and bool(v_tags)),
                    steps=[steps[0], v_step],
                ),
                phishing_analysis=v_phishing,
            )
        )

    # 3. Pairwise variant-to-variant comparisons (never claim proven copying!)
    non_originals = [ev for ev in evaluated_versions if ev.role != "original"]
    pair_comparisons: list[VariantPairComparison] = []
    for i in range(len(non_originals)):
        for j in range(i + 1, len(non_originals)):
            v_a = non_originals[i]
            v_b = non_originals[j]
            pair = _compute_pair_comparison(v_a, v_b)
            pair_comparisons.append(pair)

            if pair.relation_type == "inferred_lineage":
                has_inferred_links = True
            n_a = _node_id_for_version(v_a.version_id, v_a.role)
            n_b = _node_id_for_version(v_b.version_id, v_b.role)
            edge_label = (
                f"Inferred similarity ({pair.similarity_score:.0f}%)"
                if pair.relation_type == "inferred_lineage"
                else f"Diff ({len(pair.additional_diffs)} changes)"
            )
            graph.add_edge(
                n_a,
                n_b,
                relation_type=pair.relation_type,
                fingerprint_step="SIMILARITY_COMPARE",
                label=edge_label,
                confidence=round(max(0.4, min(0.85, pair.similarity_score / 100.0)), 2),
            )

    # 4. Aggregate Verdict, Graph, Fingerprint, Counter-Notice
    statuses = {c.status for c in all_claims}
    if not has_original:
        overall_verdict: VerdictType = "Source Unavailable"
    elif "Contradicted" in statuses:
        overall_verdict = "Contradicted"
    elif "Misleading" in statuses:
        overall_verdict = "Misleading"
    elif "Supported" in statuses and "Unverified" not in statuses:
        overall_verdict = "Supported"
    else:
        overall_verdict = "Unverified"

    unique_tags: list[str] = []
    for t in all_mutation_tags:
        if t not in unique_tags:
            unique_tags.append(t)

    signature = (
        ("ORIGIN ▸ " + " ▸ ".join(unique_tags))
        if (has_original and unique_tags)
        else ("ORIGIN ▸ VERIFIED_MATCH" if has_original else "VARIANTS ▸ SOURCE_UNAVAILABLE")
    )

    nodes = [
        GraphNode(
            id=nid,
            type=attrs["node_type"],
            label=attrs["label"],
            metadata=attrs.get("metadata", {}),
        )
        for nid, attrs in graph.nodes(data=True)
    ]
    edges = [
        GraphEdge(
            source=u,
            target=v,
            relation_type=attrs["relation_type"],
            fingerprint_step=attrs.get("fingerprint_step"),
            label=attrs["label"],
            confidence=attrs["confidence"],
        )
        for u, v, attrs in graph.edges(data=True)
    ]

    fingerprint = MutationFingerprint(
        signature=signature,
        total_mutations=len(all_mutation_tags),
        has_inferred_links=has_inferred_links,
        steps=steps,
    )

    counter_notice = build_counter_notice(
        overall_verdict=overall_verdict,
        claims=all_claims,
        source_title=original_entry["label"] if original_entry else source_title,
        source_url=source_url,
        phishing_items=all_phishing,
        is_demo=is_demo,
    )

    return (
        evaluated_versions,
        pair_comparisons,
        all_claims,
        all_phishing,
        overall_verdict,
        EvidenceGraph(nodes=nodes, edges=edges),
        fingerprint,
        counter_notice,
    )
