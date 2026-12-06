"use client";

import React, { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  ExternalLink,
  Fingerprint,
  FlaskConical,
  HelpCircle,
  Layers,
  Link2,
  MessageSquarePlus,
  Plus,
  Quote,
  Send,
  ShieldAlert,
  ShieldCheck,
  ShieldQuestion,
  X,
  XCircle,
} from "lucide-react";
import type {
  Claim,
  InputType,
  Investigation,
  RiskLevel,
  VerdictType,
  VersionRole,
} from "@/types/investigation";
import type { AddVersionInput, ChallengeInput } from "@/lib/api";
import { CounterNoticePanel } from "@/components/CounterNoticePanel";

interface ForensicInspectorPaneProps {
  investigation: Investigation | null;
  selectedNodeId: string | null;
  onClearSelectedNode: () => void;
  onSubmitChallenge: (payload: ChallengeInput) => Promise<void>;
  isSubmittingChallenge: boolean;
  onAddVersion: (payload: AddVersionInput) => Promise<void>;
  isAddingVersion: boolean;
}

const VERDICT_META: Record<
  VerdictType,
  {
    bg: string;
    border: string;
    text: string;
    badgeBg: string;
    icon: React.ComponentType<{ className?: string }>;
  }
> = {
  Supported: {
    bg: "bg-emerald-500/10",
    border: "border-emerald-500/40",
    text: "text-emerald-300",
    badgeBg: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
    icon: CheckCircle2,
  },
  Contradicted: {
    bg: "bg-rose-500/10",
    border: "border-rose-500/40",
    text: "text-rose-300",
    badgeBg: "bg-rose-500/20 text-rose-300 border-rose-500/40",
    icon: XCircle,
  },
  Misleading: {
    bg: "bg-amber-500/10",
    border: "border-amber-500/40",
    text: "text-amber-300",
    badgeBg: "bg-amber-500/20 text-amber-300 border-amber-500/40",
    icon: AlertTriangle,
  },
  Unverified: {
    bg: "bg-slate-500/10",
    border: "border-slate-600/50",
    text: "text-slate-300",
    badgeBg: "bg-slate-700/60 text-slate-300 border-slate-600",
    icon: HelpCircle,
  },
  "Source Unavailable": {
    bg: "bg-amber-500/10",
    border: "border-amber-500/35",
    text: "text-amber-200",
    badgeBg: "bg-amber-500/15 text-amber-200 border-amber-500/35",
    icon: ShieldQuestion,
  },
};

const RISK_STYLES: Record<RiskLevel, string> = {
  Elevated: "border-rose-500/40 bg-rose-500/15 text-rose-300",
  Moderate: "border-amber-500/40 bg-amber-500/15 text-amber-300",
  Low: "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
  Indeterminate: "border-slate-600 bg-slate-800 text-slate-300",
};

const EVIDENCE_RELIABILITY_META: Record<
  string,
  { label: string; style: string }
> = {
  official_reference: {
    label: "Official Reference",
    style: "border-emerald-500/35 bg-emerald-500/10 text-emerald-300",
  },
  user_supplied_reference: {
    label: "User-Supplied Reference",
    style: "border-cyan-500/35 bg-cyan-500/10 text-cyan-300",
  },
  submitted_comparison: {
    label: "Submitted Comparison",
    style: "border-blue-500/35 bg-blue-500/10 text-blue-300",
  },
  synthetic_demo: {
    label: "Synthetic Demo Reference",
    style: "border-amber-500/35 bg-amber-500/10 text-amber-300",
  },
  unavailable: {
    label: "Unavailable (No Source)",
    style: "border-slate-600 bg-slate-800/80 text-slate-300",
  },
};

const VERDICT_EXPLANATIONS: Record<VerdictType, string> = {
  Supported:
    "All extracted claims align deterministically with the supplied reference notice.",
  Contradicted:
    "One or more extracted claims directly contradict the supplied reference notice.",
  Misleading:
    "Claims omit key baseline context or repeat unverified mutations via inferred lineage.",
  Unverified:
    "Submitted claims could not be conclusively matched against the available reference.",
  "Source Unavailable":
    "No official reference notice was supplied; claims remain unverified without fabrication.",
};

function ClaimCard({
  claim,
  highlighted,
}: {
  claim: Claim;
  highlighted: boolean;
}) {
  const meta = VERDICT_META[claim.status] || VERDICT_META.Unverified;
  const Icon = meta.icon;
  const reliability =
    EVIDENCE_RELIABILITY_META[claim.evidence.evidence_type] ||
    EVIDENCE_RELIABILITY_META.unavailable;

  return (
    <article
      className={`rounded-xl border p-3.5 transition ${
        highlighted
          ? "border-cyan-400/70 bg-[#132038] shadow-lg shadow-cyan-500/10"
          : "border-slate-800 bg-[#0f172a]/90"
      }`}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="rounded border border-slate-700 bg-[#090d16] px-1.5 py-0.5 font-mono text-[10px] text-slate-300">
            {claim.category}
          </span>
          {claim.mutation_tag && (
            <span className="rounded border border-rose-500/35 bg-rose-500/10 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-rose-300">
              {claim.mutation_tag}
            </span>
          )}
        </div>
        <span
          className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-semibold ${meta.badgeBg}`}
        >
          <Icon className="h-3 w-3" />
          {claim.status}
        </span>
      </div>

      <p className="mt-2 text-xs font-medium leading-relaxed text-slate-100">
        {claim.extracted_claim}
      </p>

      {/* Official vs Submitted Value Diff Box */}
      {(claim.official_value || claim.submitted_value) && (
        <div className="mt-2.5 grid grid-cols-1 gap-2 rounded-lg border border-slate-800 bg-[#090d16] p-2.5 text-[11px] sm:grid-cols-2">
          <div>
            <span className="block font-mono text-[9px] tracking-wider text-emerald-400 uppercase">
              Official / Reference Value
            </span>
            <span className="mt-0.5 block break-words text-slate-200">
              {claim.official_value || "Not available"}
            </span>
          </div>
          <div>
            <span className="block font-mono text-[9px] tracking-wider text-amber-400 uppercase">
              Submitted Value
            </span>
            <span className="mt-0.5 block break-words text-slate-200">
              {claim.submitted_value || "Not extracted"}
            </span>
          </div>
        </div>
      )}

      {/* Exact Evidence Passage */}
      <div className="mt-2.5 rounded-lg border border-slate-800/90 bg-[#0b1220] p-2.5">
        <div className="flex items-center gap-1.5 text-[10px] font-semibold tracking-wider text-cyan-300 uppercase">
          <Quote className="h-3 w-3" />
          <span>Evidence Passage</span>
        </div>
        <p className="mt-1 font-mono text-[11px] leading-relaxed text-slate-300">
          {claim.evidence.exact_passage}
        </p>

        <div className="mt-2 space-y-1.5 border-t border-slate-800/80 pt-2 text-[10px] text-slate-400">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="truncate font-medium text-slate-300">
              Source: {claim.evidence.source_title}
            </span>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span
              className={`rounded border px-1.5 py-0.5 font-mono text-[9px] font-semibold ${reliability.style}`}
            >
              Reliability: {reliability.label}
            </span>
            <span className="shrink-0 font-mono text-slate-300">
              Extraction Confidence: {Math.round(claim.confidence * 100)}%
            </span>
          </div>
          {claim.evidence.source_url && (
            <div className="flex items-center gap-1 break-all font-mono text-cyan-400/90">
              <ExternalLink className="h-3 w-3 shrink-0" />
              <span>{claim.evidence.source_url}</span>
            </div>
          )}
          <div className="flex items-center gap-1 font-mono text-slate-500">
            <Clock className="h-3 w-3 shrink-0" />
            <span>
              Retrieved:{" "}
              {claim.evidence.retrieved_at || "Not retrieved (no reference source)"}
            </span>
          </div>
        </div>
      </div>

      {/* Uncertainty Explanation */}
      <div className="mt-2 rounded-md border border-slate-800/70 bg-slate-900/60 px-2.5 py-2 text-[11px] leading-relaxed text-slate-400">
        <span className="font-semibold text-slate-300">Uncertainty Note: </span>
        {claim.evidence.uncertainty_note}
      </div>
    </article>
  );
}

export function ForensicInspectorPane({
  investigation,
  selectedNodeId,
  onClearSelectedNode,
  onSubmitChallenge,
  isSubmittingChallenge,
  onAddVersion,
  isAddingVersion,
}: ForensicInspectorPaneProps) {
  const [challengeOpen, setChallengeOpen] = useState(false);
  const [challengerNote, setChallengerNote] = useState("");
  const [suppliedRef, setSuppliedRef] = useState("");
  const [suppliedTitle, setSuppliedTitle] = useState("");
  const [suppliedUrl, setSuppliedUrl] = useState("");
  const [challengeError, setChallengeError] = useState<string | null>(null);

  const [addVersionOpen, setAddVersionOpen] = useState(false);
  const [versionLabel, setVersionLabel] = useState("");
  const [versionRole, setVersionRole] = useState<VersionRole>("variant");
  const [versionLang, setVersionLang] = useState("en");
  const [versionText, setVersionText] = useState("");
  const [versionError, setVersionError] = useState<string | null>(null);

  if (!investigation) {
    return (
      <aside className="flex h-full flex-col border-l border-slate-800/90 bg-[#0c1322] p-6">
        <h2 className="text-xs font-semibold tracking-[0.12em] text-cyan-300 uppercase">
          Forensic Inspector
        </h2>
        <div className="mt-8 rounded-xl border border-slate-800 bg-[#0f172a] p-5 text-center">
          <ShieldCheck className="mx-auto mb-2 h-7 w-7 text-slate-500" />
          <p className="text-xs text-slate-400">
            Select or run an investigation to inspect claim comparisons,
            mutation fingerprints, and URL risk indicators.
          </p>
        </div>
      </aside>
    );
  }

  const verdictMeta =
    VERDICT_META[investigation.overall_verdict] || VERDICT_META.Unverified;
  const VerdictIcon = verdictMeta.icon;

  const selectedNode = selectedNodeId
    ? investigation.graph.nodes.find((n) => n.id === selectedNodeId) || null
    : null;

  const linkedClaimId = selectedNode?.metadata?.claim_id as string | undefined;

  const handleChallengeSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setChallengeError(null);
    if (challengerNote.trim().length < 3) {
      setChallengeError("Enter a concise challenge note (at least 3 characters).");
      return;
    }
    try {
      await onSubmitChallenge({
        claim_id: linkedClaimId || null,
        challenger_note: challengerNote.trim(),
        supplied_reference_text: suppliedRef.trim() || undefined,
        supplied_source_title: suppliedTitle.trim() || undefined,
        supplied_source_url: suppliedUrl.trim() || undefined,
      });
      setChallengerNote("");
      setSuppliedRef("");
      setSuppliedTitle("");
      setSuppliedUrl("");
      setChallengeOpen(false);
    } catch (err) {
      setChallengeError(
        err instanceof Error ? err.message : "Failed to submit challenge."
      );
    }
  };

  const handleAddVersionSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setVersionError(null);
    if (!versionText.trim()) {
      setVersionError("Paste version text before adding to this investigation.");
      return;
    }
    const inputType: InputType =
      versionRole === "ai_answer" ? "ai_answer" : "text";
    try {
      await onAddVersion({
        label:
          versionLabel.trim() ||
          `Version ${investigation.versions.length + 1}`,
        role: versionRole,
        type: inputType,
        language: versionLang,
        raw_text: versionText.trim(),
      });
      setVersionLabel("");
      setVersionText("");
      setAddVersionOpen(false);
    } catch (err) {
      setVersionError(
        err instanceof Error ? err.message : "Failed to add version."
      );
    }
  };

  return (
    <aside className="flex h-full flex-col border-l border-slate-800/90 bg-[#0c1322]">
      <div className="flex items-center justify-between border-b border-slate-800/80 px-4 py-3">
        <div>
          <h2 className="text-xs font-semibold tracking-[0.12em] text-cyan-300 uppercase">
            Forensic Inspector
          </h2>
          <p className="mt-0.5 text-[11px] text-slate-400">
            Verdict, evidence passages & URL risk indicators
          </p>
        </div>
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        {/* Synthetic Demo Notice */}
        {investigation.is_demo && (
          <div className="flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 p-2.5 text-[11px] text-amber-200">
            <FlaskConical className="mt-0.5 h-4 w-4 shrink-0 text-amber-300" />
            <div>
              <span className="font-semibold">DEMO DATA:</span> All entities,
              notices, and URLs in this case belong to an invented organization
              (MCGC) for demonstration.
            </div>
          </div>
        )}

        {/* Warnings / Language Translation */}
        {investigation.warnings.length > 0 && (
          <div className="space-y-1 rounded-lg border border-blue-500/30 bg-blue-500/10 p-2.5 text-[11px] text-blue-200">
            {investigation.warnings.map((w, i) => (
              <p key={i}>{w}</p>
            ))}
          </div>
        )}

        {investigation.input.translated_english && (
          <div className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 p-2.5 text-[11px]">
            <span className="block font-semibold text-cyan-300">
              Translated English Text (from {investigation.input.language}):
            </span>
            <p className="mt-1 font-mono text-slate-200">
              {investigation.input.translated_english}
            </p>
          </div>
        )}

        {/* Overall Verdict Card */}
        <div
          className={`rounded-xl border p-3.5 ${verdictMeta.bg} ${verdictMeta.border}`}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="font-mono text-[10px] tracking-wider text-slate-400 uppercase">
              Overall Investigation Verdict
            </span>
            <span className="font-mono text-[10px] text-slate-400">
              {investigation.created_at.slice(0, 19).replace("T", " ")} UTC
            </span>
          </div>
          <div className={`mt-1.5 flex items-center gap-2 ${verdictMeta.text}`}>
            <VerdictIcon className="h-5 w-5" />
            <span className="text-base font-bold">
              {investigation.overall_verdict}
            </span>
          </div>
          <p className="mt-1.5 text-[11px] leading-relaxed text-slate-300">
            {VERDICT_EXPLANATIONS[investigation.overall_verdict]}
          </p>
        </div>

        {/* Selected Node Focus Panel */}
        {selectedNode && (
          <div className="rounded-xl border border-cyan-500/45 bg-cyan-500/10 p-3.5">
            <div className="flex items-start justify-between gap-2">
              <div>
                <span className="font-mono text-[10px] font-semibold tracking-wider text-cyan-300 uppercase">
                  Selected Graph Node · {selectedNode.type}
                </span>
                <h3 className="mt-0.5 text-xs font-semibold text-slate-100">
                  {selectedNode.label}
                </h3>
              </div>
              <button
                type="button"
                onClick={onClearSelectedNode}
                className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-200"
                title="Clear selection"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
            {typeof selectedNode.metadata?.inference_note === "string" && (
              <p className="mt-2 rounded border border-amber-500/35 bg-amber-500/10 p-2 text-[11px] text-amber-200">
                {selectedNode.metadata.inference_note}
              </p>
            )}
            {typeof selectedNode.metadata?.excerpt === "string" && (
              <pre className="mt-2 max-h-28 overflow-y-auto whitespace-pre-wrap rounded border border-slate-800 bg-[#090d16] p-2 font-mono text-[10px] text-slate-300">
                {selectedNode.metadata.excerpt}
              </pre>
            )}
          </div>
        )}

        {/* Mutation Fingerprint */}
        <div className="rounded-xl border border-slate-800 bg-[#0f172a] p-3.5">
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-1.5 text-[11px] font-semibold tracking-wider text-cyan-300 uppercase">
              <Fingerprint className="h-3.5 w-3.5" />
              Mutation Fingerprint
            </span>
            <span className="font-mono text-[10px] text-slate-400">
              {investigation.mutation_fingerprint.total_mutations} detected
            </span>
          </div>
          <p className="mt-2 rounded-lg border border-slate-800 bg-[#090d16] px-2.5 py-2 font-mono text-[11px] leading-relaxed text-cyan-200">
            {investigation.mutation_fingerprint.signature}
          </p>
        </div>

        {/* Extracted Claims */}
        <div className="space-y-2.5">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-semibold tracking-[0.1em] text-slate-300 uppercase">
              Extracted Claims ({investigation.claims.length})
            </h3>
          </div>
          {investigation.claims.length === 0 ? (
            <div className="rounded-xl border border-slate-800 bg-[#0f172a] p-4 text-xs text-slate-400">
              No structured claims could be extracted from the submitted input.
            </div>
          ) : (
            investigation.claims.map((claim) => (
              <ClaimCard
                key={claim.claim_id}
                claim={claim}
                highlighted={linkedClaimId === claim.claim_id}
              />
            ))
          )}
        </div>

        {/* URL Risk Analysis */}
        <div className="space-y-2.5">
          <h3 className="flex items-center gap-1.5 text-xs font-semibold tracking-[0.1em] text-slate-300 uppercase">
            <Link2 className="h-3.5 w-3.5 text-cyan-400" />
            URL Risk Analysis ({investigation.phishing_analysis.length})
          </h3>
          {investigation.phishing_analysis.length === 0 ? (
            <div className="rounded-xl border border-slate-800 bg-[#0f172a] p-3.5 text-xs text-slate-400">
              No URLs detected in the submitted content.
            </div>
          ) : (
            investigation.phishing_analysis.map((item, idx) => (
              <div
                key={`${item.url}-${idx}`}
                className="rounded-xl border border-slate-800 bg-[#0f172a] p-3.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono text-xs font-semibold text-slate-100">
                    {item.domain}
                  </span>
                  <span
                    className={`rounded border px-2 py-0.5 text-[10px] font-semibold ${RISK_STYLES[item.risk_level]}`}
                  >
                    {item.risk_level} Risk Indicator
                  </span>
                </div>
                <p className="mt-1 break-all font-mono text-[10px] text-slate-400">
                  URL: {item.url}
                </p>

                {item.matched_official_domain && (
                  <div className="mt-2">
                    <div className="flex items-center justify-between text-[10px] text-slate-400">
                      <span>
                        RapidFuzz similarity to{" "}
                        <span className="font-mono text-slate-200">
                          {item.matched_official_domain}
                        </span>
                      </span>
                      <span className="font-mono text-cyan-300">
                        {item.similarity_score.toFixed(1)}%
                      </span>
                    </div>
                    <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                      <div
                        className="h-full rounded-full bg-amber-400"
                        style={{ width: `${Math.min(100, item.similarity_score)}%` }}
                      />
                    </div>
                  </div>
                )}

                {item.indicators.length > 0 && (
                  <ul className="mt-2.5 space-y-1 text-[11px] text-slate-300">
                    {item.indicators.map((ind, i) => (
                      <li key={i} className="flex items-start gap-1.5">
                        <ShieldAlert className="mt-0.5 h-3 w-3 shrink-0 text-amber-400" />
                        <span>{ind}</span>
                      </li>
                    ))}
                  </ul>
                )}

                <p className="mt-2.5 rounded border border-slate-800 bg-[#090d16] p-2 text-[10px] leading-relaxed text-slate-400">
                  {item.uncertainty_note}
                </p>
              </div>
            ))
          )}
        </div>

        {/* Bilingual Evidence-Based Counter-Notice & QR Generator */}
        <CounterNoticePanel counterNotice={investigation.counter_notice} />

        {/* Add Version to Multi-Version Investigation */}
        <div className="rounded-xl border border-slate-800 bg-[#0f172a] p-3.5">
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-200">
              <Layers className="h-3.5 w-3.5 text-cyan-400" />
              Versions in Case ({Math.max(1, investigation.versions.length)})
            </span>
            <button
              type="button"
              onClick={() => setAddVersionOpen((prev) => !prev)}
              className="inline-flex items-center gap-1 rounded-md border border-cyan-500/40 bg-cyan-500/10 px-2.5 py-1 text-[11px] font-medium text-cyan-300 hover:bg-cyan-500/20"
            >
              <Plus className="h-3 w-3" />
              <span>{addVersionOpen ? "Close" : "Add Version"}</span>
            </button>
          </div>

          {addVersionOpen && (
            <form onSubmit={handleAddVersionSubmit} className="mt-3 space-y-2">
              <input
                type="text"
                value={versionLabel}
                onChange={(e) => setVersionLabel(e.target.value)}
                placeholder="Version label (e.g. Variant C or AI Answer)"
                className="w-full rounded border border-slate-700 bg-[#090d16] px-2.5 py-1.5 text-xs text-slate-200 placeholder-slate-500 outline-none focus:border-cyan-500"
              />
              <div className="grid grid-cols-2 gap-2">
                <select
                  value={versionRole}
                  onChange={(e) =>
                    setVersionRole(e.target.value as VersionRole)
                  }
                  className="rounded border border-slate-700 bg-[#090d16] px-2 py-1.5 text-xs text-slate-200 outline-none focus:border-cyan-500"
                >
                  <option value="variant">Forwarded Variant</option>
                  <option value="ai_answer">AI Answer</option>
                  <option value="original">Original Baseline</option>
                </select>
                <select
                  value={versionLang}
                  onChange={(e) => setVersionLang(e.target.value)}
                  className="rounded border border-slate-700 bg-[#090d16] px-2 py-1.5 text-xs text-slate-200 outline-none focus:border-cyan-500"
                >
                  <option value="en">English (en)</option>
                  <option value="kn">Kannada (kn)</option>
                </select>
              </div>
              <textarea
                rows={3}
                value={versionText}
                onChange={(e) => setVersionText(e.target.value)}
                placeholder="Paste version text to compare against Original and existing variants..."
                className="w-full rounded border border-slate-700 bg-[#090d16] p-2 font-mono text-[11px] text-slate-200 placeholder-slate-500 outline-none focus:border-cyan-500"
              />
              {versionError && (
                <p className="text-[11px] text-rose-300">{versionError}</p>
              )}
              <button
                type="submit"
                disabled={isAddingVersion}
                className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-cyan-500 px-3 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-60"
              >
                <Plus className="h-3.5 w-3.5" />
                <span>
                  {isAddingVersion
                    ? "Comparing Version..."
                    : "Append & Recompute Graph"}
                </span>
              </button>
            </form>
          )}
        </div>

        {/* Challenge Workflow */}
        <div className="rounded-xl border border-slate-800 bg-[#0f172a] p-3.5">

          {/* Existing Challenges */}
          {investigation.challenges.length > 0 && (
            <div className="mt-3 space-y-1.5 border-t border-slate-800 pt-2.5">
              <span className="text-[10px] font-semibold tracking-wider text-cyan-300 uppercase">
                Recorded Challenges ({investigation.challenges.length})
              </span>
              {investigation.challenges.map((ch) => (
                <div
                  key={ch.challenge_id}
                  className="rounded border border-slate-800 bg-[#090d16] p-2 text-[11px]"
                >
                  <p className="text-slate-200">{ch.challenger_note}</p>
                  <p className="mt-1 text-[10px] text-cyan-300">
                    {ch.resolution_note}
                  </p>
                </div>
              ))}
            </div>
          )}

          {/* Challenge Toggle / Form */}
          <div className="mt-3 border-t border-slate-800 pt-3">
            <button
              type="button"
              onClick={() => setChallengeOpen((prev) => !prev)}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-slate-700 bg-[#090d16] px-3 py-2 text-xs font-medium text-slate-200 transition hover:border-cyan-500/50 hover:text-cyan-300"
            >
              <MessageSquarePlus className="h-3.5 w-3.5" />
              <span>
                {challengeOpen
                  ? "Close Challenge Form"
                  : "Challenge Verdict / Supply Official Reference"}
              </span>
            </button>

            {challengeOpen && (
              <form onSubmit={handleChallengeSubmit} className="mt-3 space-y-2">
                <textarea
                  rows={2}
                  value={challengerNote}
                  onChange={(e) => setChallengerNote(e.target.value)}
                  placeholder="Describe why this verdict should be re-evaluated or note missing context..."
                  className="w-full rounded border border-slate-700 bg-[#090d16] p-2 text-xs text-slate-200 placeholder-slate-500 outline-none focus:border-cyan-500"
                />
                <input
                  type="text"
                  value={suppliedTitle}
                  onChange={(e) => setSuppliedTitle(e.target.value)}
                  placeholder="Optional reference source title"
                  className="w-full rounded border border-slate-700 bg-[#090d16] px-2.5 py-1.5 text-xs text-slate-200 placeholder-slate-500 outline-none focus:border-cyan-500"
                />
                <input
                  type="text"
                  value={suppliedUrl}
                  onChange={(e) => setSuppliedUrl(e.target.value)}
                  placeholder="Optional official reference URL"
                  className="w-full rounded border border-slate-700 bg-[#090d16] px-2.5 py-1.5 font-mono text-xs text-slate-200 placeholder-slate-500 outline-none focus:border-cyan-500"
                />
                <textarea
                  rows={3}
                  value={suppliedRef}
                  onChange={(e) => setSuppliedRef(e.target.value)}
                  placeholder="Optional official notice text to re-run deterministic comparison..."
                  className="w-full rounded border border-slate-700 bg-[#090d16] p-2 font-mono text-[11px] text-slate-200 placeholder-slate-500 outline-none focus:border-cyan-500"
                />
                {challengeError && (
                  <p className="text-[11px] text-rose-300">{challengeError}</p>
                )}
                <button
                  type="submit"
                  disabled={isSubmittingChallenge}
                  className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-cyan-500 px-3 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-60"
                >
                  <Send className="h-3.5 w-3.5" />
                  <span>
                    {isSubmittingChallenge
                      ? "Re-evaluating..."
                      : "Submit Challenge"}
                  </span>
                </button>
              </form>
            )}
          </div>
        </div>
      </div>
    </aside>
  );
}
