export type VerdictType =
  | "Supported"
  | "Contradicted"
  | "Misleading"
  | "Unverified"
  | "Source Unavailable";

export type EdgeRelationType =
  | "observed_diff"
  | "inferred_lineage"
  | "supports"
  | "contradicts"
  | "references"
  | "claim_match";

export type NodeType = "source" | "claim" | "variant" | "ai_answer";

export type InputType = "text" | "pdf" | "image" | "ai_answer";

export type VersionRole = "original" | "variant" | "ai_answer";

export type MutationTag =
  | "DATE_CHANGED"
  | "FEE_ADDED"
  | "FEE_CHANGED"
  | "URL_CHANGED"
  | "ELIGIBILITY_CHANGED"
  | "AUTHORITY_CHANGED"
  | "AMOUNT_CHANGED"
  | "TEXT_ADDED"
  | "TEXT_REMOVED";

export type EvidenceType =
  | "official_reference"
  | "user_supplied_reference"
  | "submitted_comparison"
  | "synthetic_demo"
  | "unavailable";

export type RiskLevel = "Low" | "Moderate" | "Elevated" | "Indeterminate";

export interface InvestigationInput {
  type: InputType;
  language: string;
  raw_text: string;
  translated_english: string | null;
  file_name?: string | null;
  reference_text?: string | null;
  official_domain?: string | null;
}

export interface ClaimEvidence {
  source_title: string;
  source_url: string | null;
  retrieved_at: string | null;
  exact_passage: string;
  evidence_type: EvidenceType;
  uncertainty_note: string;
}

export interface Claim {
  claim_id: string;
  category: string;
  extracted_claim: string;
  status: VerdictType;
  submitted_value: string | null;
  official_value: string | null;
  mutation_tag: MutationTag | null;
  evidence: ClaimEvidence;
  confidence: number;
}

export interface PhishingAnalysisItem {
  url: string;
  domain: string;
  matched_official_domain: string | null;
  similarity_score: number;
  risk_level: RiskLevel;
  indicators: string[];
  uncertainty_note: string;
  is_demo: boolean;
}

export interface GraphNode {
  id: string;
  type: NodeType;
  label: string;
  metadata: Record<string, unknown>;
}

export interface GraphEdge {
  source: string;
  target: string;
  relation_type: EdgeRelationType;
  fingerprint_step: string | null;
  label: string;
  confidence: number;
}

export interface EvidenceGraph {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface MutationStep {
  step_order: number;
  node_id: string;
  label: string;
  mutation_tag: string;
  relation_type: string;
  detail: string;
  observed: boolean;
  timestamp?: string | null;
}

export interface MutationFingerprint {
  signature: string;
  total_mutations: number;
  has_inferred_links: boolean;
  steps: MutationStep[];
}

export interface VersionEntry {
  version_id: string;
  label: string;
  role: VersionRole;
  input_type: InputType;
  language: string;
  raw_text: string;
  translated_english: string | null;
  file_name?: string | null;
  created_at: string;
  claims: Claim[];
  mutation_fingerprint: MutationFingerprint;
  phishing_analysis: PhishingAnalysisItem[];
}

export interface VariantPairComparison {
  source_version_id: string;
  source_label: string;
  target_version_id: string;
  target_label: string;
  similarity_score: number;
  shared_mutations: string[];
  additional_diffs: string[];
  relation_type: EdgeRelationType;
  uncertainty_note: string;
}

export interface CounterNotice {
  title: string;
  summary: string;
  verified_facts: string[];
  guidance: string;
  is_demo: boolean;
  english_notice: string;
  kannada_notice: string;
  disputed_claims: string[];
  unresolved_claims: string[];
  supporting_links: string[];
  qr_target_url: string | null;
  qr_unavailable_reason: string | null;
}

export interface ChallengeRecord {
  challenge_id: string;
  created_at: string;
  claim_id: string | null;
  challenger_note: string;
  supplied_reference_text: string | null;
  supplied_source_title: string | null;
  supplied_source_url: string | null;
  resolution_note: string;
}

export interface Investigation {
  investigation_id: string;
  created_at: string;
  input: InvestigationInput;
  overall_verdict: VerdictType;
  mutation_fingerprint: MutationFingerprint;
  claims: Claim[];
  phishing_analysis: PhishingAnalysisItem[];
  graph: EvidenceGraph;
  counter_notice: CounterNotice;
  challenges: ChallengeRecord[];
  versions: VersionEntry[];
  variant_comparisons: VariantPairComparison[];
  is_demo: boolean;
  warnings: string[];
}

export interface InvestigationSummary {
  investigation_id: string;
  created_at: string;
  input_type: InputType;
  overall_verdict: VerdictType;
  mutation_fingerprint: string;
  total_mutations: number;
  version_count: number;
  is_demo: boolean;
  preview_text: string;
}

export interface InvestigationHistoryResponse {
  items: InvestigationSummary[];
  total: number;
  limit: number;
  offset: number;
  has_more: boolean;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  gemini_configured: boolean;
  database_ready: boolean;
  timestamp: string;
}
