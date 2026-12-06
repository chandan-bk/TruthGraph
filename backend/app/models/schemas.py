"""Shared Pydantic data models for TRUTHGRAPH investigations, claims, and evidence graphs."""

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

VerdictType = Literal[
    "Supported",
    "Contradicted",
    "Misleading",
    "Unverified",
    "Source Unavailable",
]

EdgeRelationType = Literal[
    "observed_diff",
    "inferred_lineage",
    "supports",
    "contradicts",
    "references",
    "claim_match",
]

NodeType = Literal["source", "claim", "variant", "ai_answer"]

InputType = Literal["text", "pdf", "image", "ai_answer"]

VersionRole = Literal["original", "variant", "ai_answer"]

MutationTag = Literal[
    "DATE_CHANGED",
    "FEE_ADDED",
    "FEE_CHANGED",
    "URL_CHANGED",
    "ELIGIBILITY_CHANGED",
    "AUTHORITY_CHANGED",
    "AMOUNT_CHANGED",
    "TEXT_ADDED",
    "TEXT_REMOVED",
]

EvidenceType = Literal[
    "official_reference",
    "user_supplied_reference",
    "submitted_comparison",
    "synthetic_demo",
    "unavailable",
]

RiskLevel = Literal["Low", "Moderate", "Elevated", "Indeterminate"]


class InvestigationInput(BaseModel):
    type: InputType
    language: str = Field(default="en", description="ISO language code: en or kn")
    raw_text: str
    translated_english: Optional[str] = None
    file_name: Optional[str] = None
    reference_text: Optional[str] = None
    official_domain: Optional[str] = None


class ClaimEvidence(BaseModel):
    source_title: str
    source_url: Optional[str] = None
    retrieved_at: Optional[str] = None
    exact_passage: str
    evidence_type: EvidenceType
    uncertainty_note: str


class Claim(BaseModel):
    claim_id: str
    category: str
    extracted_claim: str
    status: VerdictType
    submitted_value: Optional[str] = None
    official_value: Optional[str] = None
    mutation_tag: Optional[MutationTag] = None
    evidence: ClaimEvidence
    confidence: float = Field(ge=0.0, le=1.0)


class PhishingAnalysisItem(BaseModel):
    url: str
    domain: str
    matched_official_domain: Optional[str] = None
    similarity_score: float = Field(ge=0.0, le=100.0)
    risk_level: RiskLevel
    indicators: list[str] = Field(default_factory=list)
    uncertainty_note: str
    is_demo: bool = False


class GraphNode(BaseModel):
    id: str
    type: NodeType
    label: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    source: str
    target: str
    relation_type: EdgeRelationType
    fingerprint_step: Optional[str] = None
    label: str
    confidence: float = Field(ge=0.0, le=1.0)


class EvidenceGraph(BaseModel):
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)


class MutationStep(BaseModel):
    step_order: int
    node_id: str
    label: str
    mutation_tag: str
    relation_type: str
    detail: str
    observed: bool = True
    timestamp: Optional[str] = None


class MutationFingerprint(BaseModel):
    signature: str
    total_mutations: int
    has_inferred_links: bool = False
    steps: list[MutationStep] = Field(default_factory=list)


class VersionEntry(BaseModel):
    version_id: str
    label: str
    role: VersionRole
    input_type: InputType
    language: str = "en"
    raw_text: str
    translated_english: Optional[str] = None
    file_name: Optional[str] = None
    created_at: str
    claims: list[Claim] = Field(default_factory=list)
    mutation_fingerprint: MutationFingerprint
    phishing_analysis: list[PhishingAnalysisItem] = Field(default_factory=list)


class VariantPairComparison(BaseModel):
    source_version_id: str
    source_label: str
    target_version_id: str
    target_label: str
    similarity_score: float = Field(ge=0.0, le=100.0)
    shared_mutations: list[str] = Field(default_factory=list)
    additional_diffs: list[str] = Field(default_factory=list)
    relation_type: EdgeRelationType
    uncertainty_note: str


class CounterNotice(BaseModel):
    title: str
    summary: str
    verified_facts: list[str] = Field(default_factory=list)
    guidance: str
    is_demo: bool = False
    english_notice: str = ""
    kannada_notice: str = ""
    disputed_claims: list[str] = Field(default_factory=list)
    unresolved_claims: list[str] = Field(default_factory=list)
    supporting_links: list[str] = Field(default_factory=list)
    qr_target_url: Optional[str] = None
    qr_unavailable_reason: Optional[str] = None


class ChallengeRecord(BaseModel):
    challenge_id: str
    created_at: str
    claim_id: Optional[str] = None
    challenger_note: str
    supplied_reference_text: Optional[str] = None
    supplied_source_title: Optional[str] = None
    supplied_source_url: Optional[str] = None
    resolution_note: str


class Investigation(BaseModel):
    investigation_id: str
    created_at: str
    input: InvestigationInput
    overall_verdict: VerdictType
    mutation_fingerprint: MutationFingerprint
    claims: list[Claim] = Field(default_factory=list)
    phishing_analysis: list[PhishingAnalysisItem] = Field(default_factory=list)
    graph: EvidenceGraph = Field(default_factory=EvidenceGraph)
    counter_notice: CounterNotice
    challenges: list[ChallengeRecord] = Field(default_factory=list)
    versions: list[VersionEntry] = Field(default_factory=list)
    variant_comparisons: list[VariantPairComparison] = Field(default_factory=list)
    is_demo: bool = False
    warnings: list[str] = Field(default_factory=list)


class InvestigationSummary(BaseModel):
    investigation_id: str
    created_at: str
    input_type: InputType
    overall_verdict: VerdictType
    mutation_fingerprint: str
    total_mutations: int
    version_count: int = 1
    is_demo: bool = False
    preview_text: str = ""


class InvestigationHistoryResponse(BaseModel):
    items: list[InvestigationSummary] = Field(default_factory=list)
    total: int
    limit: int
    offset: int
    has_more: bool


class CreateInvestigationPayload(BaseModel):
    type: InputType = "text"
    language: str = Field(default="en", max_length=16)
    raw_text: str = Field(default="", max_length=50000)
    reference_text: Optional[str] = Field(default=None, max_length=50000)
    official_domain: Optional[str] = Field(default=None, max_length=255)
    source_url: Optional[str] = Field(default=None, max_length=1024)
    use_demo_reference: bool = False


class VersionInputItem(BaseModel):
    label: str = Field(min_length=1, max_length=100)
    role: VersionRole = "variant"
    type: InputType = "text"
    language: str = Field(default="en", max_length=16)
    raw_text: str = Field(default="", max_length=50000)


class CreateMultiVersionPayload(BaseModel):
    versions: list[VersionInputItem] = Field(min_length=2, max_length=10)
    official_domain: Optional[str] = Field(default=None, max_length=255)
    source_url: Optional[str] = Field(default=None, max_length=1024)
    use_demo_reference: bool = False


class ChallengePayload(BaseModel):
    claim_id: Optional[str] = Field(default=None, max_length=64)
    challenger_note: str = Field(min_length=3, max_length=2000)
    supplied_reference_text: Optional[str] = Field(default=None, max_length=50000)
    supplied_source_title: Optional[str] = Field(default=None, max_length=255)
    supplied_source_url: Optional[str] = Field(default=None, max_length=1024)
    official_domain: Optional[str] = Field(default=None, max_length=255)


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    gemini_configured: bool
    database_ready: bool
    timestamp: str
