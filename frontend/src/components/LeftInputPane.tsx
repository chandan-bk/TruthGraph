"use client";

import React, { useRef, useState } from "react";
import {
  AlertCircle,
  Bot,
  ChevronDown,
  ChevronUp,
  FileText,
  FileUp,
  FlaskConical,
  Image as ImageIcon,
  Languages,
  Layers,
  Loader2,
  MessageSquareWarning,
  Plus,
  SearchCheck,
  Trash2,
} from "lucide-react";
import type { InputType, VersionRole } from "@/types/investigation";
import type {
  CreateInvestigationInput,
  CreateMultiVersionInput,
  DemoPreset,
  VersionDraftInput,
} from "@/lib/api";

interface LeftInputPaneProps {
  presets: Record<string, DemoPreset>;
  isAnalyzing: boolean;
  processingStage: string;
  errorMessage: string | null;
  onAnalyze: (payload: CreateInvestigationInput) => void;
  onAnalyzeMulti: (payload: CreateMultiVersionInput) => void;
}

const INPUT_TABS: {
  id: InputType;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  placeholder: string;
}[] = [
  {
    id: "text",
    label: "Forwarded Msg",
    icon: MessageSquareWarning,
    placeholder:
      "Paste a forwarded message, WhatsApp/Telegram alert, or announcement text to extract claims and detect mutations...",
  },
  {
    id: "ai_answer",
    label: "AI Answer",
    icon: Bot,
    placeholder:
      "Paste an AI-generated summary or chatbot answer to check if it repeats altered dates, fees, or URLs...",
  },
  {
    id: "pdf",
    label: "PDF Notice",
    icon: FileText,
    placeholder:
      "Optional investigator notes or supplementary text (the uploaded PDF will be extracted via PyMuPDF)...",
  },
  {
    id: "image",
    label: "Screenshot",
    icon: ImageIcon,
    placeholder:
      "Optional caption or OCR hint (uploaded image uses Gemini multimodal extraction when configured)...",
  },
];

const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024;

const DEFAULT_MULTI_VERSIONS: VersionDraftInput[] = [
  {
    label: "Original Notice",
    role: "original",
    type: "text",
    language: "en",
    raw_text: "",
  },
  {
    label: "Forwarded Variant A",
    role: "variant",
    type: "text",
    language: "en",
    raw_text: "",
  },
];

export function LeftInputPane({
  presets,
  isAnalyzing,
  processingStage,
  errorMessage,
  onAnalyze,
  onAnalyzeMulti,
}: LeftInputPaneProps) {
  const [paneMode, setPaneMode] = useState<"single" | "multi">("single");
  const [inputType, setInputType] = useState<InputType>("text");
  const [language, setLanguage] = useState<string>("en");
  const [rawText, setRawText] = useState<string>("");
  const [referenceText, setReferenceText] = useState<string>("");
  const [officialDomain, setOfficialDomain] = useState<string>("");
  const [sourceUrl, setSourceUrl] = useState<string>("");
  const [useDemoRef, setUseDemoRef] = useState<boolean>(false);
  const [showReferencePanel, setShowReferencePanel] = useState<boolean>(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  // Multi-version composer state
  const [multiVersions, setMultiVersions] = useState<VersionDraftInput[]>(
    DEFAULT_MULTI_VERSIONS
  );
  const [multiDomain, setMultiDomain] = useState<string>("");
  const [multiSourceUrl, setMultiSourceUrl] = useState<string>("");
  const [multiUseDemo, setMultiUseDemo] = useState<boolean>(false);

  const activeTab = INPUT_TABS.find((t) => t.id === inputType) || INPUT_TABS[0];

  const handleTabChange = (nextType: InputType) => {
    setInputType(nextType);
    setSelectedFile(null);
    setFileError(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const validateAndSetFile = (file: File | null) => {
    setFileError(null);
    if (!file) {
      setSelectedFile(null);
      return;
    }

    if (file.size > MAX_FILE_SIZE_BYTES) {
      setFileError(
        `File exceeds 10 MB limit (${(file.size / (1024 * 1024)).toFixed(1)} MB).`
      );
      return;
    }

    const lower = file.name.toLowerCase();
    if (inputType === "pdf") {
      if (!lower.endsWith(".pdf") && file.type !== "application/pdf") {
        setFileError("Please select a valid .pdf document.");
        return;
      }
    } else if (inputType === "image") {
      const validImage =
        /\.(png|jpe?g|webp)$/i.test(lower) ||
        ["image/png", "image/jpeg", "image/webp"].includes(file.type);
      if (!validImage) {
        setFileError("Please select a PNG, JPG, JPEG, or WEBP screenshot.");
        return;
      }
    }

    setSelectedFile(file);
  };

  const handleApplyPreset = (presetKey: string) => {
    const preset = presets[presetKey];
    if (!preset) return;
    setPaneMode("single");
    setInputType(preset.type);
    setLanguage(preset.language);
    setRawText(preset.text);
    setReferenceText(preset.reference_text);
    setOfficialDomain(preset.official_domain);
    setSourceUrl("");
    setUseDemoRef(true);
    setShowReferencePanel(true);
    setSelectedFile(null);
    setFileError(null);
  };

  const handleLoadDemoMulti = () => {
    const varA = presets["variant_a"];
    const varB = presets["variant_b"];
    const aiAns = presets["ai_answer"];
    if (!varA || !varB || !aiAns) return;
    setPaneMode("multi");
    setMultiVersions([
      {
        label: "DEMO: Original Notice MCGC-2026-041",
        role: "original",
        type: "text",
        language: "en",
        raw_text: varA.reference_text,
      },
      {
        label: "Variant A (Extended Deadline)",
        role: "variant",
        type: "text",
        language: "en",
        raw_text: varA.text,
      },
      {
        label: "Variant B (Fee + Lookalike URL)",
        role: "variant",
        type: "text",
        language: "en",
        raw_text: varB.text,
      },
      {
        label: "AI Answer (Repeats Wrong Date)",
        role: "ai_answer",
        type: "ai_answer",
        language: "en",
        raw_text: aiAns.text,
      },
    ]);
    setMultiDomain(varB.official_domain);
    setMultiSourceUrl("");
    setMultiUseDemo(true);
    setFileError(null);
  };

  const handleSubmitSingle = (e: React.FormEvent) => {
    e.preventDefault();
    setFileError(null);

    if (
      (inputType === "pdf" || inputType === "image") &&
      !selectedFile &&
      !rawText.trim()
    ) {
      setFileError(
        inputType === "pdf"
          ? "Upload a PDF file to extract and analyze."
          : "Upload an image screenshot or provide text."
      );
      return;
    }

    if ((inputType === "text" || inputType === "ai_answer") && !rawText.trim()) {
      setFileError("Paste text or an AI answer before running analysis.");
      return;
    }

    onAnalyze({
      type: inputType,
      language,
      raw_text: rawText.trim(),
      reference_text: referenceText.trim() || undefined,
      official_domain: officialDomain.trim() || undefined,
      source_url: sourceUrl.trim() || undefined,
      use_demo_reference: useDemoRef,
      file: selectedFile,
    });
  };

  const handleSubmitMulti = (e: React.FormEvent) => {
    e.preventDefault();
    setFileError(null);
    const cleaned = multiVersions
      .map((v) => ({
        ...v,
        label: v.label.trim() || "Untitled Version",
        raw_text: v.raw_text.trim(),
      }))
      .filter((v) => v.raw_text.length > 0);

    if (cleaned.length < 2) {
      setFileError("Provide text for at least 2 versions to compare.");
      return;
    }

    onAnalyzeMulti({
      versions: cleaned,
      official_domain: multiDomain.trim() || undefined,
      source_url: multiSourceUrl.trim() || undefined,
      use_demo_reference: multiUseDemo,
    });
  };

  const updateMultiVersion = (
    idx: number,
    patch: Partial<VersionDraftInput>
  ) => {
    setMultiVersions((prev) =>
      prev.map((item, i) => (i === idx ? { ...item, ...patch } : item))
    );
  };

  return (
    <aside className="flex h-full flex-col border-r border-slate-800/90 bg-[#0c1322]">
      <div className="flex items-center justify-between border-b border-slate-800/80 px-4 py-3">
        <div>
          <h2 className="text-xs font-semibold tracking-[0.12em] text-cyan-300 uppercase">
            Investigation Input
          </h2>
          <p className="mt-0.5 text-[11px] text-slate-400">
            Single evidence or multi-version comparison
          </p>
        </div>
        <div className="flex rounded-md border border-slate-700 bg-[#090d16] p-0.5 text-[10px]">
          <button
            type="button"
            onClick={() => {
              setPaneMode("single");
              setFileError(null);
            }}
            className={`rounded px-2 py-1 font-medium transition ${
              paneMode === "single"
                ? "bg-cyan-500/20 text-cyan-300"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Single
          </button>
          <button
            type="button"
            onClick={() => {
              setPaneMode("multi");
              setFileError(null);
            }}
            className={`inline-flex items-center gap-1 rounded px-2 py-1 font-medium transition ${
              paneMode === "multi"
                ? "bg-cyan-500/20 text-cyan-300"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <Layers className="h-3 w-3" />
            Multi
          </button>
        </div>
      </div>

      {paneMode === "single" ? (
        <form
          onSubmit={handleSubmitSingle}
          className="flex flex-1 flex-col gap-3.5 overflow-y-auto p-4"
        >
          {/* Input Mode Selector */}
          <div className="grid grid-cols-2 gap-1.5 rounded-lg border border-slate-800 bg-[#090d16] p-1">
            {INPUT_TABS.map((tab) => {
              const Icon = tab.icon;
              const active = tab.id === inputType;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => handleTabChange(tab.id)}
                  className={`flex items-center justify-center gap-1.5 rounded-md px-2 py-2 text-[11px] font-medium transition ${
                    active
                      ? "border border-cyan-500/40 bg-cyan-500/15 text-cyan-200 shadow-sm"
                      : "border border-transparent text-slate-400 hover:bg-slate-800/60 hover:text-slate-200"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5 shrink-0" />
                  <span className="truncate">{tab.label}</span>
                </button>
              );
            })}
          </div>

          {/* Language Selector */}
          <div className="flex items-center justify-between gap-2 rounded-lg border border-slate-800/90 bg-[#0f172a]/80 px-3 py-2">
            <label
              htmlFor="tg-language"
              className="flex items-center gap-1.5 text-xs font-medium text-slate-300"
            >
              <Languages className="h-3.5 w-3.5 text-cyan-400" />
              <span>Source Language</span>
            </label>
            <select
              id="tg-language"
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="rounded border border-slate-700 bg-[#090d16] px-2 py-1 text-xs text-slate-200 outline-none focus:border-cyan-500"
            >
              <option value="en">English (en)</option>
              <option value="kn">Kannada — ಕನ್ನಡ (kn)</option>
            </select>
          </div>

          {/* File Upload Dropzone for PDF / Image */}
          {(inputType === "pdf" || inputType === "image") && (
            <div className="space-y-2">
              <label className="block text-[11px] font-medium text-slate-300">
                {inputType === "pdf"
                  ? "Upload PDF Notice (.pdf, max 10 MB)"
                  : "Upload Screenshot / Image (.png, .jpg, .webp, max 10 MB)"}
              </label>
              <div
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  const dropped = e.dataTransfer.files?.[0] || null;
                  validateAndSetFile(dropped);
                }}
                className="flex flex-col items-center justify-center rounded-lg border border-dashed border-slate-700 bg-[#090d16]/80 px-3 py-4 text-center transition hover:border-cyan-500/60"
              >
                <FileUp className="mb-1.5 h-5 w-5 text-cyan-400" />
                <p className="text-xs text-slate-300">
                  Drag & drop or{" "}
                  <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    className="font-medium text-cyan-400 underline-offset-2 hover:underline"
                  >
                    browse file
                  </button>
                </p>
                <p className="mt-1 text-[10px] text-slate-500">
                  {inputType === "pdf"
                    ? "Extracted locally using PyMuPDF"
                    : "Multimodal extraction via Gemini (with deterministic fallback)"}
                </p>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept={
                    inputType === "pdf"
                      ? ".pdf,application/pdf"
                      : ".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp"
                  }
                  onChange={(e) =>
                    validateAndSetFile(e.target.files?.[0] || null)
                  }
                  className="hidden"
                />
              </div>

              {selectedFile && (
                <div className="flex items-center justify-between rounded-md border border-cyan-500/30 bg-cyan-500/10 px-2.5 py-2 text-xs">
                  <div className="min-w-0">
                    <p className="truncate font-medium text-cyan-200">
                      {selectedFile.name}
                    </p>
                    <p className="font-mono text-[10px] text-cyan-300/70">
                      {(selectedFile.size / 1024).toFixed(1)} KB
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => validateAndSetFile(null)}
                    title="Remove selected file"
                    className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-rose-300"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              )}
            </div>
          )}

          {/* Text Area */}
          <div className="flex flex-col gap-1.5">
            <div className="flex items-center justify-between">
              <label
                htmlFor="tg-raw-text"
                className="text-[11px] font-medium text-slate-300"
              >
                {inputType === "pdf" || inputType === "image"
                  ? "Supplementary Text / Notes (Optional)"
                  : "Submitted Content"}
              </label>
              {rawText && (
                <button
                  type="button"
                  onClick={() => setRawText("")}
                  className="text-[10px] text-slate-400 hover:text-slate-200"
                >
                  Clear
                </button>
              )}
            </div>
            <textarea
              id="tg-raw-text"
              rows={inputType === "pdf" || inputType === "image" ? 4 : 6}
              value={rawText}
              onChange={(e) => setRawText(e.target.value)}
              placeholder={activeTab.placeholder}
              className="w-full resize-y rounded-lg border border-slate-700/80 bg-[#090d16] p-3 font-mono text-xs leading-relaxed text-slate-200 placeholder-slate-500 outline-none transition focus:border-cyan-500/70 focus:ring-1 focus:ring-cyan-500/30"
            />
          </div>

          {/* Optional Reference Notice & Official Domain */}
          <div className="rounded-lg border border-slate-800/90 bg-[#0f172a]/70">
            <button
              type="button"
              onClick={() => setShowReferencePanel((prev) => !prev)}
              className="flex w-full items-center justify-between px-3 py-2 text-left text-xs font-medium text-slate-300 hover:text-cyan-300"
            >
              <span>Reference Notice & Domain (Optional)</span>
              {showReferencePanel ? (
                <ChevronUp className="h-3.5 w-3.5" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5" />
              )}
            </button>

            {showReferencePanel && (
              <div className="space-y-2.5 border-t border-slate-800 px-3 py-3">
                <div>
                  <label
                    htmlFor="tg-official-domain"
                    className="mb-1 block text-[11px] text-slate-400"
                  >
                    Official Domain (for URL comparison)
                  </label>
                  <input
                    id="tg-official-domain"
                    type="text"
                    value={officialDomain}
                    onChange={(e) => setOfficialDomain(e.target.value)}
                    placeholder="e.g. grants.meridian-consortium.example"
                    className="w-full rounded border border-slate-700 bg-[#090d16] px-2.5 py-1.5 font-mono text-xs text-slate-200 placeholder-slate-600 outline-none focus:border-cyan-500"
                  />
                </div>
                <div>
                  <label
                    htmlFor="tg-source-url"
                    className="mb-1 block text-[11px] text-slate-400"
                  >
                    Public Reference URL (optional, enables Counter-Notice QR)
                  </label>
                  <input
                    id="tg-source-url"
                    type="text"
                    value={sourceUrl}
                    onChange={(e) => setSourceUrl(e.target.value)}
                    placeholder="https://official-organization.org/notice"
                    className="w-full rounded border border-slate-700 bg-[#090d16] px-2.5 py-1.5 font-mono text-xs text-slate-200 placeholder-slate-600 outline-none focus:border-cyan-500"
                  />
                </div>
                <div>
                  <label
                    htmlFor="tg-reference-text"
                    className="mb-1 block text-[11px] text-slate-400"
                  >
                    Official Reference Text (leave empty if unavailable)
                  </label>
                  <textarea
                    id="tg-reference-text"
                    rows={4}
                    value={referenceText}
                    onChange={(e) => {
                      setReferenceText(e.target.value);
                      if (!e.target.value.trim()) setUseDemoRef(false);
                    }}
                    placeholder="Paste verified original notice text to enable deterministic diffing..."
                    className="w-full resize-y rounded border border-slate-700 bg-[#090d16] p-2 font-mono text-[11px] text-slate-200 placeholder-slate-600 outline-none focus:border-cyan-500"
                  />
                </div>
                <label className="flex items-center gap-2 text-[11px] text-slate-400">
                  <input
                    type="checkbox"
                    checked={useDemoRef}
                    onChange={(e) => setUseDemoRef(e.target.checked)}
                    className="rounded border-slate-700 bg-[#090d16] text-cyan-500"
                  />
                  <span>Use synthetic MCGC demo notice as reference</span>
                </label>
              </div>
            )}
          </div>

          {/* Synthetic Demo Presets */}
          {Object.keys(presets).length > 0 && (
            <div className="space-y-1.5 rounded-lg border border-amber-500/20 bg-amber-500/5 p-2.5">
              <div className="flex items-center gap-1.5 text-[10px] font-semibold tracking-wider text-amber-300 uppercase">
                <FlaskConical className="h-3 w-3" />
                <span>Synthetic Demo Presets (DEMO DATA)</span>
              </div>
              <div className="grid grid-cols-1 gap-1.5">
                {Object.entries(presets).map(([key, preset]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => handleApplyPreset(key)}
                    className="truncate rounded border border-slate-800 bg-[#090d16]/80 px-2.5 py-1.5 text-left text-[11px] text-slate-300 transition hover:border-amber-500/40 hover:text-amber-200"
                    title={preset.label}
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
            </div>
          )}

          {(fileError || errorMessage) && (
            <div className="flex items-start gap-2 rounded-lg border border-rose-500/40 bg-rose-500/10 p-2.5 text-xs text-rose-200">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
              <span>{fileError || errorMessage}</span>
            </div>
          )}

          <div className="mt-auto space-y-2 pt-1">
            <button
              type="submit"
              disabled={isAnalyzing}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-gradient-to-r from-cyan-500 to-blue-600 px-4 py-2.5 text-xs font-semibold tracking-wide text-slate-950 shadow-lg shadow-cyan-500/20 transition hover:from-cyan-400 hover:to-blue-500 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isAnalyzing ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>{processingStage || "Analyzing Evidence..."}</span>
                </>
              ) : (
                <>
                  <SearchCheck className="h-4 w-4" />
                  <span>Analyze Evidence</span>
                </>
              )}
            </button>
          </div>
        </form>
      ) : (
        /* Multi-Version Batch Composer */
        <form
          onSubmit={handleSubmitMulti}
          className="flex flex-1 flex-col gap-3 overflow-y-auto p-4"
        >
          <div className="flex items-center justify-between gap-2 rounded-lg border border-amber-500/25 bg-amber-500/5 px-2.5 py-2">
            <span className="text-[11px] text-amber-200">
              Compare Original + Variants + AI Answer
            </span>
            <button
              type="button"
              onClick={handleLoadDemoMulti}
              className="inline-flex shrink-0 items-center gap-1 rounded border border-amber-500/40 bg-amber-500/15 px-2 py-1 text-[10px] font-semibold text-amber-300 hover:bg-amber-500/25"
            >
              <FlaskConical className="h-3 w-3" />
              Demo Set
            </button>
          </div>

          <div className="space-y-2.5">
            {multiVersions.map((ver, idx) => (
              <div
                key={idx}
                className="space-y-2 rounded-lg border border-slate-800 bg-[#0f172a]/80 p-2.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <input
                    type="text"
                    value={ver.label}
                    onChange={(e) =>
                      updateMultiVersion(idx, { label: e.target.value })
                    }
                    placeholder={`Version ${idx + 1} label`}
                    className="min-w-0 flex-1 rounded border border-slate-700 bg-[#090d16] px-2 py-1 text-xs font-medium text-slate-200 outline-none focus:border-cyan-500"
                  />
                  {multiVersions.length > 2 && (
                    <button
                      type="button"
                      onClick={() =>
                        setMultiVersions((prev) =>
                          prev.filter((_, i) => i !== idx)
                        )
                      }
                      title="Remove version"
                      className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-rose-300"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  )}
                </div>

                <div className="grid grid-cols-2 gap-1.5">
                  <select
                    value={ver.role}
                    onChange={(e) => {
                      const nextRole = e.target.value as VersionRole;
                      updateMultiVersion(idx, {
                        role: nextRole,
                        type: nextRole === "ai_answer" ? "ai_answer" : "text",
                      });
                    }}
                    className="rounded border border-slate-700 bg-[#090d16] px-2 py-1 text-[11px] text-slate-200 outline-none focus:border-cyan-500"
                  >
                    <option value="original">Original Baseline</option>
                    <option value="variant">Forwarded Variant</option>
                    <option value="ai_answer">AI Answer</option>
                  </select>
                  <select
                    value={ver.language}
                    onChange={(e) =>
                      updateMultiVersion(idx, { language: e.target.value })
                    }
                    className="rounded border border-slate-700 bg-[#090d16] px-2 py-1 text-[11px] text-slate-200 outline-none focus:border-cyan-500"
                  >
                    <option value="en">English (en)</option>
                    <option value="kn">Kannada (kn)</option>
                  </select>
                </div>

                <textarea
                  rows={3}
                  value={ver.raw_text}
                  onChange={(e) =>
                    updateMultiVersion(idx, { raw_text: e.target.value })
                  }
                  placeholder="Paste text for this version..."
                  className="w-full resize-y rounded border border-slate-700 bg-[#090d16] p-2 font-mono text-[11px] text-slate-200 placeholder-slate-600 outline-none focus:border-cyan-500"
                />
              </div>
            ))}
          </div>

          <button
            type="button"
            onClick={() =>
              setMultiVersions((prev) => [
                ...prev,
                {
                  label: `Variant ${prev.length}`,
                  role: "variant",
                  type: "text",
                  language: "en",
                  raw_text: "",
                },
              ])
            }
            disabled={multiVersions.length >= 6}
            className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-dashed border-slate-700 bg-[#090d16] py-2 text-xs text-slate-300 hover:border-cyan-500/50 hover:text-cyan-300 disabled:opacity-50"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Add Version Slot</span>
          </button>

          <div className="space-y-2 rounded-lg border border-slate-800 bg-[#0f172a]/70 p-2.5">
            <input
              type="text"
              value={multiDomain}
              onChange={(e) => setMultiDomain(e.target.value)}
              placeholder="Official domain (optional)"
              className="w-full rounded border border-slate-700 bg-[#090d16] px-2 py-1 font-mono text-[11px] text-slate-200 placeholder-slate-600 outline-none focus:border-cyan-500"
            />
            <input
              type="text"
              value={multiSourceUrl}
              onChange={(e) => setMultiSourceUrl(e.target.value)}
              placeholder="Public reference URL (optional, for QR)"
              className="w-full rounded border border-slate-700 bg-[#090d16] px-2 py-1 font-mono text-[11px] text-slate-200 placeholder-slate-600 outline-none focus:border-cyan-500"
            />
          </div>

          {(fileError || errorMessage) && (
            <div className="flex items-start gap-2 rounded-lg border border-rose-500/40 bg-rose-500/10 p-2.5 text-xs text-rose-200">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
              <span>{fileError || errorMessage}</span>
            </div>
          )}

          <div className="mt-auto pt-1">
            <button
              type="submit"
              disabled={isAnalyzing}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-gradient-to-r from-cyan-500 to-blue-600 px-4 py-2.5 text-xs font-semibold tracking-wide text-slate-950 shadow-lg shadow-cyan-500/20 transition hover:from-cyan-400 hover:to-blue-500 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isAnalyzing ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>{processingStage || "Comparing Versions..."}</span>
                </>
              ) : (
                <>
                  <Layers className="h-4 w-4" />
                  <span>Compare All Versions</span>
                </>
              )}
            </button>
          </div>
        </form>
      )}
    </aside>
  );
}
