"use client";

import React, { useCallback, useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { LeftInputPane } from "@/components/LeftInputPane";
import { EvidenceGraphCanvas } from "@/components/EvidenceGraphCanvas";
import { ForensicInspectorPane } from "@/components/ForensicInspectorPane";
import { InvestigationHistoryDrawer } from "@/components/InvestigationHistoryDrawer";
import {
  addInvestigationVersion,
  createInvestigation,
  createMultiVersionInvestigation,
  fetchDemoPresets,
  fetchDemoSample,
  fetchHealth,
  fetchInvestigation,
  fetchInvestigationHistory,
  submitChallenge,
  type AddVersionInput,
  type ChallengeInput,
  type CreateInvestigationInput,
  type CreateMultiVersionInput,
  type DemoPreset,
} from "@/lib/api";
import type {
  HealthResponse,
  Investigation,
  InvestigationSummary,
} from "@/types/investigation";

export default function TruthGraphWorkspace() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [presets, setPresets] = useState<Record<string, DemoPreset>>({});
  const [investigation, setInvestigation] = useState<Investigation | null>(
    null
  );
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [isLoadingDemo, setIsLoadingDemo] = useState<boolean>(true);
  const [isAnalyzing, setIsAnalyzing] = useState<boolean>(false);
  const [processingStage, setProcessingStage] = useState<string>("");
  const [isSubmittingChallenge, setIsSubmittingChallenge] =
    useState<boolean>(false);
  const [isAddingVersion, setIsAddingVersion] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Investigation History state
  const [historyOpen, setHistoryOpen] = useState<boolean>(false);
  const [historyItems, setHistoryItems] = useState<InvestigationSummary[]>([]);
  const [historyTotal, setHistoryTotal] = useState<number>(0);
  const [historyHasMore, setHistoryHasMore] = useState<boolean>(false);
  const [isLoadingHistory, setIsLoadingHistory] = useState<boolean>(false);
  const [historyError, setHistoryError] = useState<string | null>(null);

  const loadHistory = useCallback(async (append = false, offset = 0) => {
    setIsLoadingHistory(true);
    setHistoryError(null);
    try {
      const res = await fetchInvestigationHistory(15, offset);
      setHistoryItems((prev) =>
        append ? [...prev, ...res.items] : res.items
      );
      setHistoryTotal(res.total);
      setHistoryHasMore(res.has_more);
    } catch (err) {
      setHistoryError(
        err instanceof Error
          ? err.message
          : "Unable to load investigation history."
      );
    } finally {
      setIsLoadingHistory(false);
    }
  }, []);

  const loadInitialWorkspace = useCallback(async () => {
    setIsLoadingDemo(true);
    setErrorMessage(null);
    try {
      const [healthRes, sampleRes, presetsRes] = await Promise.all([
        fetchHealth().catch(() => null),
        fetchDemoSample(),
        fetchDemoPresets().catch(() => ({})),
      ]);
      if (healthRes) setHealth(healthRes);
      setInvestigation(sampleRes);
      setPresets(presetsRes);
      setSelectedNodeId(null);
      void loadHistory(false, 0);
    } catch (err) {
      setErrorMessage(
        err instanceof Error
          ? err.message
          : "Unable to connect to TRUTHGRAPH backend API."
      );
    } finally {
      setIsLoadingDemo(false);
    }
  }, [loadHistory]);

  useEffect(() => {
    void loadInitialWorkspace();
  }, [loadInitialWorkspace]);

  const handleLoadDemo = async () => {
    setIsLoadingDemo(true);
    setErrorMessage(null);
    try {
      const sample = await fetchDemoSample();
      setInvestigation(sample);
      setSelectedNodeId(null);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to load demo investigation."
      );
    } finally {
      setIsLoadingDemo(false);
    }
  };

  const handleAnalyze = async (payload: CreateInvestigationInput) => {
    setIsAnalyzing(true);
    setErrorMessage(null);
    setProcessingStage(
      payload.type === "pdf"
        ? "Extracting PDF via PyMuPDF..."
        : payload.type === "image"
          ? "Running Multimodal Extraction..."
          : "Extracting Claims & Diffing..."
    );

    try {
      const result = await createInvestigation(payload);
      setInvestigation(result);
      setSelectedNodeId(null);
      void loadHistory(false, 0);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Investigation analysis failed."
      );
    } finally {
      setIsAnalyzing(false);
      setProcessingStage("");
    }
  };

  const handleAnalyzeMulti = async (payload: CreateMultiVersionInput) => {
    setIsAnalyzing(true);
    setErrorMessage(null);
    setProcessingStage("Comparing Multi-Version Lineage...");
    try {
      const result = await createMultiVersionInvestigation(payload);
      setInvestigation(result);
      setSelectedNodeId(null);
      void loadHistory(false, 0);
    } catch (err) {
      setErrorMessage(
        err instanceof Error
          ? err.message
          : "Multi-version comparison failed."
      );
    } finally {
      setIsAnalyzing(false);
      setProcessingStage("");
    }
  };

  const handleAddVersion = async (payload: AddVersionInput) => {
    if (!investigation) return;
    setIsAddingVersion(true);
    try {
      const updated = await addInvestigationVersion(
        investigation.investigation_id,
        payload
      );
      setInvestigation(updated);
      setSelectedNodeId(null);
      void loadHistory(false, 0);
    } finally {
      setIsAddingVersion(false);
    }
  };

  const handleChallenge = async (payload: ChallengeInput) => {
    if (!investigation) return;
    setIsSubmittingChallenge(true);
    try {
      const updated = await submitChallenge(
        investigation.investigation_id,
        payload
      );
      setInvestigation(updated);
      void loadHistory(false, 0);
    } finally {
      setIsSubmittingChallenge(false);
    }
  };

  const handleSelectHistory = async (id: string) => {
    setErrorMessage(null);
    try {
      const loaded = await fetchInvestigation(id);
      setInvestigation(loaded);
      setSelectedNodeId(null);
      setHistoryOpen(false);
    } catch (err) {
      setHistoryError(
        err instanceof Error ? err.message : "Failed to reopen investigation."
      );
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-[#090d16] text-slate-200 lg:h-screen lg:overflow-hidden">
      <TopBar
        health={health}
        isDemo={Boolean(investigation?.is_demo)}
        investigationId={investigation?.investigation_id || null}
        overallVerdict={investigation?.overall_verdict || null}
        historyCount={historyTotal}
        onOpenHistory={() => {
          setHistoryOpen(true);
          void loadHistory(false, 0);
        }}
        onLoadDemo={handleLoadDemo}
        isLoadingDemo={isLoadingDemo}
      />

      {/* Unified Three-Pane Forensic Canvas */}
      <main className="grid flex-1 grid-cols-1 lg:min-h-0 lg:grid-cols-[330px_minmax(0,1fr)_390px] xl:grid-cols-[350px_minmax(0,1fr)_420px]">
        <div className="lg:min-h-0 lg:overflow-hidden">
          <LeftInputPane
            presets={presets}
            isAnalyzing={isAnalyzing}
            processingStage={processingStage}
            errorMessage={errorMessage}
            onAnalyze={handleAnalyze}
            onAnalyzeMulti={handleAnalyzeMulti}
          />
        </div>

        <div className="min-h-[520px] lg:min-h-0 lg:overflow-hidden">
          <EvidenceGraphCanvas
            investigation={investigation}
            selectedNodeId={selectedNodeId}
            onSelectNode={setSelectedNodeId}
          />
        </div>

        <div className="lg:min-h-0 lg:overflow-hidden">
          <ForensicInspectorPane
            investigation={investigation}
            selectedNodeId={selectedNodeId}
            onClearSelectedNode={() => setSelectedNodeId(null)}
            onSubmitChallenge={handleChallenge}
            isSubmittingChallenge={isSubmittingChallenge}
            onAddVersion={handleAddVersion}
            isAddingVersion={isAddingVersion}
          />
        </div>
      </main>

      <InvestigationHistoryDrawer
        open={historyOpen}
        onClose={() => setHistoryOpen(false)}
        items={historyItems}
        total={historyTotal}
        hasMore={historyHasMore}
        isLoading={isLoadingHistory}
        error={historyError}
        activeInvestigationId={investigation?.investigation_id || null}
        onSelectInvestigation={handleSelectHistory}
        onRefresh={() => void loadHistory(false, 0)}
        onLoadMore={() => void loadHistory(true, historyItems.length)}
      />
    </div>
  );
}
