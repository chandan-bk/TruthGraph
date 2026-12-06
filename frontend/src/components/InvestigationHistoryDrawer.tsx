"use client";

import React from "react";
import {
  AlertCircle,
  Clock,
  FlaskConical,
  History,
  Layers,
  Loader2,
  RefreshCw,
  X,
} from "lucide-react";
import type {
  InvestigationSummary,
  VerdictType,
} from "@/types/investigation";

interface InvestigationHistoryDrawerProps {
  open: boolean;
  onClose: () => void;
  items: InvestigationSummary[];
  total: number;
  hasMore: boolean;
  isLoading: boolean;
  error: string | null;
  activeInvestigationId: string | null;
  onSelectInvestigation: (id: string) => void;
  onRefresh: () => void;
  onLoadMore: () => void;
}

const VERDICT_BADGE: Record<VerdictType, string> = {
  Supported: "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
  Contradicted: "border-rose-500/40 bg-rose-500/15 text-rose-300",
  Misleading: "border-amber-500/40 bg-amber-500/15 text-amber-300",
  Unverified: "border-slate-500/40 bg-slate-500/15 text-slate-300",
  "Source Unavailable": "border-amber-500/35 bg-amber-500/10 text-amber-200",
};

export function InvestigationHistoryDrawer({
  open,
  onClose,
  items,
  total,
  hasMore,
  isLoading,
  error,
  activeInvestigationId,
  onSelectInvestigation,
  onRefresh,
  onLoadMore,
}: InvestigationHistoryDrawerProps) {
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/65 backdrop-blur-xs"
      role="dialog"
      aria-label="Investigation History"
    >
      <div className="flex h-full w-full max-w-md flex-col border-l border-slate-800 bg-[#0b1120] shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-800 px-4 py-3">
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-cyan-400" />
            <div>
              <h2 className="text-xs font-semibold tracking-[0.12em] text-cyan-300 uppercase">
                Investigation History
              </h2>
              <p className="text-[11px] text-slate-400">
                {total} persisted case{total === 1 ? "" : "s"} in SQLite
              </p>
            </div>
          </div>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={onRefresh}
              disabled={isLoading}
              title="Refresh history"
              className="rounded-md border border-slate-700 bg-[#0f172a] p-1.5 text-slate-300 hover:border-cyan-500/50 hover:text-cyan-300 disabled:opacity-50"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${isLoading ? "animate-spin" : ""}`}
              />
            </button>
            <button
              type="button"
              onClick={onClose}
              title="Close history"
              className="rounded-md border border-slate-700 bg-[#0f172a] p-1.5 text-slate-300 hover:border-slate-500 hover:text-white"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        <div className="flex-1 space-y-2.5 overflow-y-auto p-4">
          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
              <div>
                <p>{error}</p>
                <button
                  type="button"
                  onClick={onRefresh}
                  className="mt-1.5 text-[11px] font-semibold text-rose-300 underline"
                >
                  Retry
                </button>
              </div>
            </div>
          )}

          {isLoading && items.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-12 text-xs text-slate-400">
              <Loader2 className="mb-2 h-6 w-6 animate-spin text-cyan-400" />
              <span>Loading persisted investigations...</span>
            </div>
          ) : items.length === 0 ? (
            <div className="rounded-xl border border-slate-800 bg-[#0f172a] p-6 text-center">
              <History className="mx-auto mb-2 h-6 w-6 text-slate-500" />
              <p className="text-xs font-medium text-slate-300">
                No Saved Investigations Yet
              </p>
              <p className="mt-1 text-[11px] text-slate-500">
                Analyze a message, PDF, screenshot, or multi-version batch to
                save it here automatically.
              </p>
            </div>
          ) : (
            items.map((item) => {
              const active = item.investigation_id === activeInvestigationId;
              return (
                <button
                  key={item.investigation_id}
                  type="button"
                  onClick={() => onSelectInvestigation(item.investigation_id)}
                  className={`w-full rounded-xl border p-3 text-left transition ${
                    active
                      ? "border-cyan-400/70 bg-cyan-500/10 shadow-md"
                      : "border-slate-800 bg-[#0f172a]/90 hover:border-slate-700 hover:bg-[#131e36]"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-1.5">
                    <div className="flex items-center gap-1.5">
                      <span className="font-mono text-[11px] font-semibold text-cyan-300">
                        {item.investigation_id}
                      </span>
                      {item.is_demo && (
                        <span className="inline-flex items-center gap-1 rounded border border-amber-500/40 bg-amber-500/10 px-1.5 py-0.5 font-mono text-[9px] text-amber-300">
                          <FlaskConical className="h-2.5 w-2.5" />
                          DEMO
                        </span>
                      )}
                    </div>
                    <span
                      className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${VERDICT_BADGE[item.overall_verdict]}`}
                    >
                      {item.overall_verdict}
                    </span>
                  </div>

                  {item.preview_text && (
                    <p className="mt-1.5 line-clamp-2 text-[11px] leading-snug text-slate-300">
                      {item.preview_text}
                    </p>
                  )}

                  <div className="mt-2 rounded border border-slate-800/80 bg-[#090d16] px-2 py-1 font-mono text-[10px] text-slate-400 truncate">
                    {item.mutation_fingerprint}
                  </div>

                  <div className="mt-2 flex items-center justify-between text-[10px] text-slate-500">
                    <span className="inline-flex items-center gap-1 font-mono">
                      <Clock className="h-3 w-3" />
                      {item.created_at.slice(0, 19).replace("T", " ")}
                    </span>
                    <span className="inline-flex items-center gap-2 font-mono">
                      <span className="uppercase">{item.input_type}</span>
                      <span>·</span>
                      <span className="inline-flex items-center gap-1 text-slate-400">
                        <Layers className="h-3 w-3" />
                        {item.version_count}v
                      </span>
                    </span>
                  </div>
                </button>
              );
            })
          )}

          {hasMore && (
            <button
              type="button"
              onClick={onLoadMore}
              disabled={isLoading}
              className="w-full rounded-lg border border-slate-700 bg-[#0f172a] py-2 text-xs font-medium text-cyan-300 hover:border-cyan-500/50 disabled:opacity-50"
            >
              {isLoading ? "Loading..." : "Load Older Investigations"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
