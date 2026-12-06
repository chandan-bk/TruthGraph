"""NetworkX-backed Evidence Graph and Mutation Fingerprint builder.

Explicitly separates observed differences (`observed_diff`) from similarity-based
lineage inferences (`inferred_lineage`).
"""

import networkx as nx
from typing import Optional

from app.models.schemas import (
    Claim,
    EvidenceGraph,
    GraphEdge,
    GraphNode,
    InputType,
    MutationFingerprint,
    MutationStep,
)


def build_evidence_graph(
    investigation_id: str,
    input_type: InputType,
    submitted_text: str,
    reference_text: Optional[str],
    claims: list[Claim],
    is_demo: bool = False,
) -> tuple[EvidenceGraph, MutationFingerprint]:
    """Construct a directed NetworkX graph and derive the mutation fingerprint."""
    graph = nx.DiGraph()
    has_reference = bool(reference_text and reference_text.strip())

    # 1. Submitted node (variant or ai_answer)
    submitted_node_id = "ai-answer-submitted" if input_type == "ai_answer" else "var-submitted"
    submitted_node_type = "ai_answer" if input_type == "ai_answer" else "variant"
    submitted_label = (
        "Submitted AI-Generated Answer"
        if input_type == "ai_answer"
        else f"Submitted {input_type.upper()} Evidence"
    )
    mutation_tags = [c.mutation_tag for c in claims if c.mutation_tag]

    graph.add_node(
        submitted_node_id,
        node_type=submitted_node_type,
        label=submitted_label,
        metadata={
            "is_demo": is_demo,
            "input_type": input_type,
            "mutation_tags": mutation_tags,
            "excerpt": submitted_text[:600],
            "inference_note": (
                "AI-generated output analyzed for claim drift against reference."
                if input_type == "ai_answer"
                else None
            ),
        },
    )

    # 2. Source node (if reference exists, or explicit Source Unavailable placeholder)
    source_node_id = "src-reference"
    if has_reference:
        graph.add_node(
            source_node_id,
            node_type="source",
            label="Official / Reference Notice",
            metadata={
                "is_demo": is_demo,
                "role": "Reference Baseline",
                "excerpt": (reference_text or "")[:600],
            },
        )
        # Observed diff or match edge from source -> submitted
        if mutation_tags:
            graph.add_edge(
                source_node_id,
                submitted_node_id,
                relation_type="observed_diff",
                fingerprint_step=" + ".join(mutation_tags[:3]),
                label=f"Observed diff: {', '.join(mutation_tags[:2])}",
                confidence=0.95,
            )
        else:
            graph.add_edge(
                source_node_id,
                submitted_node_id,
                relation_type="supports",
                fingerprint_step=None,
                label="Matches reference notice",
                confidence=0.94,
            )
    else:
        graph.add_node(
            source_node_id,
            node_type="source",
            label="Official Source: Unavailable",
            metadata={
                "is_demo": False,
                "role": "Missing Reference",
                "excerpt": "No official reference notice was provided for this investigation.",
            },
        )
        graph.add_edge(
            submitted_node_id,
            source_node_id,
            relation_type="references",
            fingerprint_step=None,
            label="Awaiting reference source",
            confidence=0.4,
        )

    # 3. Claim nodes & directed claim relationships
    has_inferred_links = False
    for claim in claims:
        claim_node_id = f"node-{claim.claim_id}"
        short_label = (
            claim.extracted_claim[:52] + "..."
            if len(claim.extracted_claim) > 55
            else claim.extracted_claim
        )
        graph.add_node(
            claim_node_id,
            node_type="claim",
            label=short_label,
            metadata={
                "is_demo": is_demo,
                "claim_id": claim.claim_id,
                "category": claim.category,
                "status": claim.status,
                "mutation_tag": claim.mutation_tag,
                "submitted_value": claim.submitted_value,
                "official_value": claim.official_value,
            },
        )

        # Submitted -> Claim edge
        graph.add_edge(
            submitted_node_id,
            claim_node_id,
            relation_type="claim_match",
            fingerprint_step=claim.mutation_tag,
            label=f"States ({claim.category})",
            confidence=claim.confidence,
        )

        # Reference -> Claim edge (only when reference exists)
        if has_reference:
            if claim.status == "Contradicted":
                graph.add_edge(
                    source_node_id,
                    claim_node_id,
                    relation_type="contradicts",
                    fingerprint_step=claim.mutation_tag,
                    label=f"Contradicts ({claim.mutation_tag or 'DIFF'})",
                    confidence=claim.confidence,
                )
            elif claim.status == "Supported":
                graph.add_edge(
                    source_node_id,
                    claim_node_id,
                    relation_type="supports",
                    fingerprint_step=None,
                    label="Supports claim",
                    confidence=claim.confidence,
                )
            elif claim.status == "Misleading":
                rel = "inferred_lineage" if input_type == "ai_answer" else "observed_diff"
                if rel == "inferred_lineage":
                    has_inferred_links = True
                graph.add_edge(
                    source_node_id,
                    claim_node_id,
                    relation_type=rel,
                    fingerprint_step=claim.mutation_tag,
                    label=(
                        "Inferred drift in AI answer"
                        if rel == "inferred_lineage"
                        else f"Misleading ({claim.mutation_tag or 'OMISSION'})"
                    ),
                    confidence=claim.confidence,
                )

    nodes = [
        GraphNode(
            id=node_id,
            type=attrs["node_type"],
            label=attrs["label"],
            metadata=attrs.get("metadata", {}),
        )
        for node_id, attrs in graph.nodes(data=True)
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

    # Build MutationFingerprint & chronological steps
    steps: list[MutationStep] = [
        MutationStep(
            step_order=1,
            node_id=source_node_id,
            label="Official / Reference Notice" if has_reference else "Source Unavailable",
            mutation_tag="ORIGINAL" if has_reference else "UNVERIFIED",
            relation_type="references",
            detail=(
                "Reference baseline supplied for deterministic claim comparison."
                if has_reference
                else "No reference notice supplied; claims cannot be verified against an official baseline."
            ),
            observed=True,
        )
    ]

    if mutation_tags:
        steps.append(
            MutationStep(
                step_order=2,
                node_id=submitted_node_id,
                label=submitted_label,
                mutation_tag=" + ".join(mutation_tags),
                relation_type="inferred_lineage" if input_type == "ai_answer" else "observed_diff",
                detail=(
                    f"Detected {len(mutation_tags)} mutation(s) relative to reference: {', '.join(mutation_tags)}."
                ),
                observed=(input_type != "ai_answer"),
            )
        )
        signature = "ORIGIN ▸ " + " ▸ ".join(mutation_tags)
    elif has_reference:
        steps.append(
            MutationStep(
                step_order=2,
                node_id=submitted_node_id,
                label=submitted_label,
                mutation_tag="NO_MUTATION",
                relation_type="supports",
                detail="All extracted claims align with the supplied reference notice.",
                observed=True,
            )
        )
        signature = "ORIGIN ▸ VERIFIED_MATCH"
    else:
        steps.append(
            MutationStep(
                step_order=2,
                node_id=submitted_node_id,
                label=submitted_label,
                mutation_tag="SOURCE_UNAVAILABLE",
                relation_type="references",
                detail="Claims extracted deterministically; awaiting official reference for diffing.",
                observed=True,
            )
        )
        signature = "SUBMITTED ▸ SOURCE_UNAVAILABLE"

    fingerprint = MutationFingerprint(
        signature=signature,
        total_mutations=len(mutation_tags),
        has_inferred_links=has_inferred_links,
        steps=steps,
    )

    return EvidenceGraph(nodes=nodes, edges=edges), fingerprint
