"use client";

import React, { useEffect, useState } from "react";
import QRCode from "qrcode";
import {
  Check,
  Copy,
  ExternalLink,
  Languages,
  QrCode,
  ShieldAlert,
} from "lucide-react";
import type { CounterNotice } from "@/types/investigation";

interface CounterNoticePanelProps {
  counterNotice: CounterNotice;
}

export function CounterNoticePanel({ counterNotice }: CounterNoticePanelProps) {
  const [noticeLang, setNoticeLang] = useState<"en" | "kn">("en");
  const [copied, setCopied] = useState(false);
  const [qrSvg, setQrSvg] = useState<string>("");

  const activeText =
    noticeLang === "kn"
      ? counterNotice.kannada_notice || counterNotice.summary
      : counterNotice.english_notice || counterNotice.summary;

  useEffect(() => {
    let cancelled = false;
    async function generateQr() {
      if (!counterNotice.qr_target_url) {
        setQrSvg("");
        return;
      }
      try {
        const svg = await QRCode.toString(counterNotice.qr_target_url, {
          type: "svg",
          margin: 1,
          width: 132,
          color: {
            dark: "#e2e8f0",
            light: "#090d16",
          },
        });
        if (!cancelled) setQrSvg(svg);
      } catch {
        if (!cancelled) setQrSvg("");
      }
    }
    void generateQr();
    return () => {
      cancelled = true;
    };
  }, [counterNotice.qr_target_url]);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(activeText);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // Fallback ignored if clipboard permissions are blocked
    }
  };

  return (
    <div className="space-y-3 rounded-xl border border-slate-800 bg-[#0f172a] p-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-xs font-semibold text-slate-100">
          {counterNotice.title}
        </h3>
        <div className="flex items-center gap-1 rounded-md border border-slate-700 bg-[#090d16] p-0.5 text-[10px]">
          <button
            type="button"
            onClick={() => setNoticeLang("en")}
            className={`rounded px-2 py-0.5 font-medium transition ${
              noticeLang === "en"
                ? "bg-cyan-500/20 text-cyan-300"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            English
          </button>
          <button
            type="button"
            onClick={() => setNoticeLang("kn")}
            className={`inline-flex items-center gap-1 rounded px-2 py-0.5 font-medium transition ${
              noticeLang === "kn"
                ? "bg-cyan-500/20 text-cyan-300"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <Languages className="h-3 w-3" />
            ಕನ್ನಡ
          </button>
        </div>
      </div>

      {/* Formatted Bilingual Copyable Notice */}
      <div className="relative rounded-lg border border-slate-800 bg-[#090d16] p-3">
        <div className="mb-2 flex items-center justify-between border-b border-slate-800/80 pb-1.5">
          <span className="font-mono text-[10px] tracking-wider text-cyan-300 uppercase">
            {noticeLang === "kn"
              ? "Kannada Counter-Notice / Clarification"
              : "English Counter-Notice / Clarification"}
          </span>
          <button
            type="button"
            onClick={() => void handleCopy()}
            className="inline-flex items-center gap-1 rounded border border-slate-700 bg-[#0f172a] px-2 py-0.5 text-[10px] font-medium text-slate-200 transition hover:border-cyan-500/50 hover:text-cyan-300"
          >
            {copied ? (
              <>
                <Check className="h-3 w-3 text-emerald-400" />
                <span className="text-emerald-300">Copied</span>
              </>
            ) : (
              <>
                <Copy className="h-3 w-3" />
                <span>Copy Notice</span>
              </>
            )}
          </button>
        </div>
        <pre className="max-h-52 overflow-y-auto whitespace-pre-wrap font-sans text-[11px] leading-relaxed text-slate-200">
          {activeText}
        </pre>
      </div>

      {/* Confirmed vs Unresolved Breakdown */}
      {(counterNotice.disputed_claims.length > 0 ||
        counterNotice.verified_facts.length > 0 ||
        counterNotice.unresolved_claims.length > 0) && (
        <div className="space-y-2 text-[11px]">
          {counterNotice.disputed_claims.length > 0 && (
            <div className="rounded-lg border border-rose-500/25 bg-rose-500/5 p-2.5">
              <span className="block font-mono text-[9px] font-semibold tracking-wider text-rose-300 uppercase">
                Disputed / Altered Claims
              </span>
              <ul className="mt-1 space-y-1 text-rose-200/90">
                {counterNotice.disputed_claims.map((d, i) => (
                  <li key={i}>• {d}</li>
                ))}
              </ul>
            </div>
          )}

          {counterNotice.verified_facts.length > 0 && (
            <div className="rounded-lg border border-emerald-500/25 bg-emerald-500/5 p-2.5">
              <span className="block font-mono text-[9px] font-semibold tracking-wider text-emerald-300 uppercase">
                Confirmed Reference Facts
              </span>
              <ul className="mt-1 space-y-1 text-emerald-200/90">
                {counterNotice.verified_facts.map((f, i) => (
                  <li key={i}>• {f}</li>
                ))}
              </ul>
            </div>
          )}

          {counterNotice.unresolved_claims.length > 0 && (
            <div className="rounded-lg border border-amber-500/25 bg-amber-500/5 p-2.5">
              <span className="block font-mono text-[9px] font-semibold tracking-wider text-amber-300 uppercase">
                Unresolved / Pending Claims
              </span>
              <ul className="mt-1 space-y-1 text-amber-200/90">
                {counterNotice.unresolved_claims.map((u, i) => (
                  <li key={i}>• {u}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {/* Supporting Public Links */}
      {counterNotice.supporting_links.length > 0 && (
        <div className="rounded-lg border border-slate-800 bg-[#090d16] p-2.5 text-[10px]">
          <span className="block font-mono text-[9px] tracking-wider text-slate-400 uppercase">
            Supporting Reference URL(s)
          </span>
          <ul className="mt-1 space-y-1">
            {counterNotice.supporting_links.map((lnk, i) => (
              <li
                key={i}
                className="flex items-center gap-1 break-all font-mono text-cyan-400"
              >
                <ExternalLink className="h-3 w-3 shrink-0" />
                <span>{lnk}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Shareable QR Code (Strictly gated on validated public URL) */}
      <div className="rounded-lg border border-slate-800 bg-[#090d16] p-2.5">
        <div className="flex items-center gap-1.5 text-[10px] font-semibold tracking-wider text-cyan-300 uppercase">
          <QrCode className="h-3.5 w-3.5" />
          <span>Shareable Verification QR Code</span>
        </div>

        {counterNotice.qr_target_url && qrSvg ? (
          <div className="mt-2 flex items-center gap-3">
            <div
              className="shrink-0 overflow-hidden rounded-md border border-slate-700 bg-[#090d16] p-1"
              dangerouslySetInnerHTML={{ __html: qrSvg }}
            />
            <div className="min-w-0 text-[10px] text-slate-300">
              <p className="font-medium text-emerald-300">
                Public reference URL validated
              </p>
              <p className="mt-1 break-all font-mono text-cyan-400">
                {counterNotice.qr_target_url}
              </p>
            </div>
          </div>
        ) : (
          <div className="mt-1.5 flex items-start gap-1.5 text-[11px] text-amber-200/90">
            <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
            <span>
              {counterNotice.qr_unavailable_reason ||
                "QR code unavailable because no verified public reference URL exists."}
            </span>
          </div>
        )}
      </div>
    </div>
  );
}
