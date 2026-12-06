"use client";

import React from "react";
import {
  Activity,
  FlaskConical,
  History,
  Network,
  RefreshCw,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import type { HealthResponse, VerdictType } from "@/types/investigation";

interface TopBarProps {
  health: HealthResponse | null;
  isDemo: boolean;
  investigationId: string | null;
  overallVerdict: VerdictType | null;
  historyCount: number;
  onOpenHistory: () => void;
  onLoadDemo: () => void;
  isLoadingDemo: boolean;
}

const VERDICT_PILL_STYLES: Record<VerdictType, string> = {
  Supported: "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
  Contradicted: "border-rose-500/40 bg-rose-500/15 text-rose-300",
  Misleading: "border-amber-500/40 bg-amber-500/15 text-amber-300",
  Unverified: "border-slate-500/40 bg-slate-500/15 text-slate-300",
  "Source Unavailable": "border-amber-500/35 bg-amber-500/10 text-amber-200",
};

export function TopBar({
  health,
  isDemo,
  investigationId,
  overallVerdict,
  historyCount,
  onOpenHistory,
  onLoadDemo,
  isLoadingDemo,
}: TopBarProps) {
  return (
    <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800/90 bg-[#0b1120] px-4 py-2.5 shadow-md">
      <div className="flex items-center gap-3">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-cyan-500/35 bg-cyan-500/10 text-cyan-400 shadow-inner">
          <Network className="h-5 w-5" />
        </div>
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-sm font-bold tracking-[0.14em] text-slate-100 uppercase">
              TRUTHGRAPH
            </h1>
            <span className="rounded border border-blue-500/30 bg-blue-500/10 px-1.5 py-0.5 font-mono text-[10px] font-medium text-blue-300">
              FORENSIC WORKSTATION
            </span>
            {isDemo && (
              <span className="inline-flex items-center gap-1 rounded border border-amber-500/45 bg-amber-500/15 px-2 py-0.5 font-mono text-[10px] font-semibold tracking-wider text-amber-300 uppercase">
                <FlaskConical className="h-3 w-3" />
                DEMO DATA
              </span>
            )}
          </div>
          <p className="text-[11px] text-slate-400">
            Trace the source. Verify the claim. Expose the mutation.
          </p>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2.5">
        {investigationId && (
          <div className="hidden items-center gap-2 rounded-md border border-slate-800 bg-[#0f172a] px-2.5 py-1 text-xs md:flex">
            <span className="text-slate-500">CASE</span>
            <span className="font-mono text-slate-300">{investigationId}</span>
          </div>
        )}

        {overallVerdict && (
          <div
            className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-semibold ${VERDICT_PILL_STYLES[overallVerdict]}`}
          >
            <ShieldAlert className="h-3.5 w-3.5" />
            <span>{overallVerdict}</span>
          </div>
        )}

        <div className="flex items-center gap-2 rounded-md border border-slate-800 bg-[#0f172a] px-2.5 py-1 text-[11px]">
          <Activity
            className={`h-3.5 w-3.5 ${
              health?.status === "ok" ? "text-emerald-400" : "text-rose-400"
            }`}
          />
          <span className="text-slate-300">
            {health?.status === "ok" ? "API Online" : "API Offline"}
          </span>
          <span className="text-slate-700">|</span>
          <Sparkles
            className={`h-3.5 w-3.5 ${
              health?.gemini_configured ? "text-cyan-400" : "text-slate-500"
            }`}
          />
          <span className="text-slate-400">
            {health?.gemini_configured ? "Gemini Active" : "Deterministic Mode"}
          </span>
        </div>

        <button
          type="button"
          onClick={onOpenHistory}
          className="inline-flex items-center gap-1.5 rounded-md border border-slate-700 bg-[#0f172a] px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-cyan-500/60 hover:text-cyan-300"
        >
          <History className="h-3.5 w-3.5 text-cyan-400" />
          <span>History ({historyCount})</span>
        </button>

        <button
          type="button"
          onClick={onLoadDemo}
          disabled={isLoadingDemo}
          className="inline-flex items-center gap-1.5 rounded-md border border-cyan-500/40 bg-cyan-500/10 px-3 py-1.5 text-xs font-medium text-cyan-300 transition hover:border-cyan-400/70 hover:bg-cyan-500/20 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${isLoadingDemo ? "animate-spin" : ""}`}
          />
          <span>Load Demo Case</span>
        </button>
      </div>
    </header>
  );
}
