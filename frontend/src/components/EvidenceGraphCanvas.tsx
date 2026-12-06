"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  Background,
  BackgroundVariant,
  Controls,
  Handle,
  MarkerType,
  MiniMap,
  Position,
  ReactFlow,
  useEdgesState,
  useNodesState,
  useReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  Bot,
  ChevronDown,
  ChevronUp,
  Clock,
  FileCheck2,
  GitBranch,
  GitCommitHorizontal,
  Layers,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import type {
  EdgeRelationType,
  GraphEdge,
  GraphNode,
  Investigation,
  NodeType,
} from "@/types/investigation";

interface EvidenceGraphCanvasProps {
  investigation: Investigation | null;
  selectedNodeId: string | null;
  onSelectNode: (nodeId: string | null) => void;
}

interface ForensicNodeData extends Record<string, unknown> {
  label: string;
  nodeType: NodeType;
  metadata: Record<string, unknown>;
}

type ForensicFlowNode = Node<ForensicNodeData, "forensic">;

const NODE_STYLES: Record<
  NodeType,
  {
    border: string;
    bg: string;
    badgeBg: string;
    badgeText: string;
    title: string;
    icon: React.ComponentType<{ className?: string }>;
  }
> = {
  source: {
    border: "border-cyan-400/70",
    bg: "bg-[#0e1b2e]",
    badgeBg: "bg-cyan-500/20",
    badgeText: "text-cyan-300",
    title: "SOURCE",
    icon: FileCheck2,
  },
  variant: {
    border: "border-amber-400/70",
    bg: "bg-[#1a1826]",
    badgeBg: "bg-amber-500/20",
    badgeText: "text-amber-300",
    title: "VARIANT",
    icon: GitBranch,
  },
  ai_answer: {
    border: "border-blue-400/70",
    bg: "bg-[#121a32]",
    badgeBg: "bg-blue-500/20",
    badgeText: "text-blue-300",
    title: "AI ANSWER",
    icon: Bot,
  },
  claim: {
    border: "border-slate-500/70",
    bg: "bg-[#0f172a]",
    badgeBg: "bg-slate-700/60",
    badgeText: "text-slate-200",
    title: "CLAIM",
    icon: ShieldAlert,
  },
};

function getClaimStatusAccent(status: unknown): string {
  if (status === "Supported") return "border-emerald-400/80";
  if (status === "Contradicted") return "border-rose-500/80";
  if (status === "Misleading") return "border-amber-400/80";
  return "border-slate-500/70";
}

function ForensicNodeComponent({ data, selected }: NodeProps<ForensicFlowNode>) {
  const style = NODE_STYLES[data.nodeType] || NODE_STYLES.claim;
  const Icon = style.icon;
  const status = data.metadata?.status as string | undefined;
  const mutationTag = data.metadata?.mutation_tag as string | undefined;
  const mutationTags = data.metadata?.mutation_tags as string[] | undefined;

  const borderClass =
    data.nodeType === "claim" && status
      ? getClaimStatusAccent(status)
      : style.border;

  return (
    <div
      className={`min-w-[205px] max-w-[240px] rounded-xl border-2 px-3 py-2.5 shadow-xl transition ${style.bg} ${borderClass} ${
        selected
          ? "ring-2 ring-cyan-400 ring-offset-2 ring-offset-[#070b14]"
          : "hover:brightness-110"
      }`}
    >
      <Handle
        type="target"
        position={Position.Left}
        className="!h-2.5 !w-2.5 !border-slate-900 !bg-cyan-400"
      />
      <div className="mb-1.5 flex items-center justify-between gap-1.5">
        <span
          className={`inline-flex items-center gap-1 rounded px-1.5 py-0.5 font-mono text-[9px] font-semibold tracking-wider uppercase ${style.badgeBg} ${style.badgeText}`}
        >
          <Icon className="h-3 w-3" />
          {style.title}
        </span>
        {status && (
          <span
            className={`rounded px-1.5 py-0.5 text-[9px] font-semibold ${
              status === "Supported"
                ? "bg-emerald-500/20 text-emerald-300"
                : status === "Contradicted"
                  ? "bg-rose-500/20 text-rose-300"
                  : status === "Misleading"
                    ? "bg-amber-500/20 text-amber-300"
                    : "bg-slate-700 text-slate-300"
            }`}
          >
            {status}
          </span>
        )}
      </div>

      <p className="text-xs font-semibold leading-snug text-slate-100">
        {data.label}
      </p>

      {(mutationTag || (mutationTags && mutationTags.length > 0)) && (
        <div className="mt-2 flex flex-wrap gap-1">
          {mutationTag && (
            <span className="rounded border border-rose-500/35 bg-rose-500/10 px-1.5 py-0.5 font-mono text-[9px] text-rose-300">
              {mutationTag}
            </span>
          )}
          {mutationTags?.slice(0, 3).map((tag) => (
            <span
              key={tag}
              className="rounded border border-amber-500/35 bg-amber-500/10 px-1.5 py-0.5 font-mono text-[9px] text-amber-300"
            >
              {tag}
            </span>
          ))}
        </div>
      )}

      <Handle
        type="source"
        position={Position.Right}
        className="!h-2.5 !w-2.5 !border-slate-900 !bg-cyan-400"
      />
    </div>
  );
}

const nodeTypes = {
  forensic: ForensicNodeComponent,
};

const EDGE_VISUALS: Record<
  EdgeRelationType,
  { color: string; dashed: boolean; width: number }
> = {
  observed_diff: { color: "#22d3ee", dashed: false, width: 2.4 },
  inferred_lineage: { color: "#f59e0b", dashed: true, width: 2.0 },
  contradicts: { color: "#f43f5e", dashed: false, width: 2.2 },
  supports: { color: "#10b981", dashed: false, width: 2.2 },
  references: { color: "#64748b", dashed: false, width: 1.5 },
  claim_match: { color: "#60a5fa", dashed: false, width: 1.6 },
};

function computeNodePositions(graphNodes: GraphNode[]): Map<string, { x: number; y: number }> {
  const tiers: Record<NodeType, GraphNode[]> = {
    source: [],
    variant: [],
    ai_answer: [],
    claim: [],
  };

  for (const n of graphNodes) {
    (tiers[n.type] || tiers.claim).push(n);
  }

  const positions = new Map<string, { x: number; y: number }>();

  // Column X positions: Source -> Variants / AI Answer -> Claims
  tiers.source.forEach((n, idx) => {
    positions.set(n.id, { x: 40, y: 120 + idx * 170 });
  });

  const middleColumn = [...tiers.variant, ...tiers.ai_answer];
  middleColumn.forEach((n, idx) => {
    positions.set(n.id, { x: 350, y: 50 + idx * 165 });
  });

  tiers.claim.forEach((n, idx) => {
    positions.set(n.id, { x: 690, y: 40 + idx * 145 });
  });

  return positions;
}

function toFlowNodes(
  graphNodes: GraphNode[],
  selectedNodeId: string | null
): ForensicFlowNode[] {
  const posMap = computeNodePositions(graphNodes);
  return graphNodes.map((n) => ({
    id: n.id,
    type: "forensic",
    position: posMap.get(n.id) || { x: 100, y: 100 },
    selected: n.id === selectedNodeId,
    data: {
      label: n.label,
      nodeType: n.type,
      metadata: n.metadata || {},
    },
  }));
}

function toFlowEdges(graphEdges: GraphEdge[]): Edge[] {
  return graphEdges.map((e, idx) => {
    const visual = EDGE_VISUALS[e.relation_type] || EDGE_VISUALS.references;
    const isInferred = e.relation_type === "inferred_lineage";
    return {
      id: `edge-${idx}-${e.source}-${e.target}`,
      source: e.source,
      target: e.target,
      label: isInferred ? `INFERRED · ${e.label}` : e.label,
      animated: isInferred,
      style: {
        stroke: visual.color,
        strokeWidth: visual.width,
        strokeDasharray: visual.dashed ? "6 4" : undefined,
      },
      labelStyle: {
        fill: isInferred ? "#fcd34d" : "#cbd5e1",
        fontSize: 10,
        fontWeight: 500,
      },
      labelBgStyle: {
        fill: "#090d16",
        fillOpacity: 0.88,
      },
      labelBgPadding: [5, 3] as [number, number],
      labelBgBorderRadius: 4,
      markerEnd: {
        type: MarkerType.ArrowClosed,
        color: visual.color,
        width: 16,
        height: 16,
      },
    };
  });
}

function AutoFitOnChange({ triggerKey }: { triggerKey: string }) {
  const { fitView } = useReactFlow();
  useEffect(() => {
    const id = window.setTimeout(() => {
      void fitView({ padding: 0.24, duration: 200 });
    }, 40);
    return () => window.clearTimeout(id);
  }, [triggerKey, fitView]);
  return null;
}

export function EvidenceGraphCanvas({
  investigation,
  selectedNodeId,
  onSelectNode,
}: EvidenceGraphCanvasProps) {
  const [timelineOpen, setTimelineOpen] = useState<boolean>(true);
  const [showMinimap, setShowMinimap] = useState<boolean>(false);
  const [bottomTab, setBottomTab] = useState<"timeline" | "versions">("timeline");

  const initialNodes = useMemo(
    () =>
      investigation
        ? toFlowNodes(investigation.graph.nodes, selectedNodeId)
        : [],
    [investigation, selectedNodeId]
  );

  const initialEdges = useMemo(
    () => (investigation ? toFlowEdges(investigation.graph.edges) : []),
    [investigation]
  );

  const [nodes, setNodes, onNodesChange] = useNodesState<ForensicFlowNode>(
    initialNodes
  );
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges);

  useEffect(() => {
    setNodes(initialNodes);
  }, [initialNodes, setNodes]);

  useEffect(() => {
    setEdges(initialEdges);
  }, [initialEdges, setEdges]);

  if (!investigation) {
    return (
      <section className="forensic-grid flex h-full flex-col items-center justify-center p-8 text-center">
        <div className="max-w-md rounded-xl border border-slate-800 bg-[#0f172a]/90 p-6 shadow-xl">
          <Sparkles className="mx-auto mb-3 h-8 w-8 text-cyan-400" />
          <h3 className="text-sm font-semibold text-slate-100">
            Evidence Canvas Ready
          </h3>
          <p className="mt-1.5 text-xs leading-relaxed text-slate-400">
            Submit a forwarded message, PDF, screenshot, or AI answer on the
            left, or load the synthetic demo case to inspect claim mutations and
            lineage relationships.
          </p>
        </div>
      </section>
    );
  }

  const fingerprint = investigation.mutation_fingerprint;

  return (
    <section className="flex h-full min-h-[480px] flex-col bg-[#070b14]">
      {/* Canvas Header + Legend */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800/80 bg-[#0b1120] px-4 py-2.5">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold tracking-[0.12em] text-cyan-300 uppercase">
            Evidence Graph
          </span>
          <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-slate-300">
            {investigation.graph.nodes.length} nodes ·{" "}
            {investigation.graph.edges.length} edges
          </span>
        </div>

        {/* Observed vs Inferred Legend */}
        <div className="flex flex-wrap items-center gap-3 text-[10px]">
          <span className="inline-flex items-center gap-1.5 text-cyan-300">
            <span className="inline-block h-0.5 w-4 bg-cyan-400" />
            Observed Diff
          </span>
          <span className="inline-flex items-center gap-1.5 text-amber-300">
            <span className="inline-block h-0.5 w-4 border-t-2 border-dashed border-amber-400" />
            Inferred Lineage (Similarity)
          </span>
          <span className="inline-flex items-center gap-1.5 text-rose-300">
            <span className="inline-block h-0.5 w-4 bg-rose-500" />
            Contradicts
          </span>
          <span className="inline-flex items-center gap-1.5 text-emerald-300">
            <span className="inline-block h-0.5 w-4 bg-emerald-500" />
            Supports
          </span>
          <button
            type="button"
            onClick={() => setShowMinimap((prev) => !prev)}
            className={`rounded border px-2 py-0.5 font-mono text-[10px] transition ${
              showMinimap
                ? "border-cyan-500/50 bg-cyan-500/15 text-cyan-300"
                : "border-slate-700 bg-slate-900 text-slate-400 hover:text-slate-200"
            }`}
          >
            {showMinimap ? "Hide Minimap" : "Minimap"}
          </button>
        </div>
      </div>

      {/* Epistemic Guardrail Strip (non-overlapping above graph viewport) */}
      {fingerprint.has_inferred_links && (
        <div className="border-b border-amber-500/25 bg-amber-500/5 px-4 py-1.5 text-[11px] text-amber-200">
          <span className="font-semibold text-amber-300">
            Epistemic Boundary:
          </span>{" "}
          Dashed amber edges represent similarity-based{" "}
          <span className="font-mono">inferred_lineage</span>, not proven
          transmission history.
        </div>
      )}

      {/* React Flow Viewport */}
      <div className="forensic-grid relative flex-1 min-h-[340px]">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          nodeTypes={nodeTypes}
          onNodeClick={(_event, node) => onSelectNode(node.id)}
          onPaneClick={() => onSelectNode(null)}
          fitView
          fitViewOptions={{ padding: 0.24 }}
          minZoom={0.35}
          maxZoom={1.75}
          proOptions={{ hideAttribution: true }}
        >
          <AutoFitOnChange triggerKey={investigation.investigation_id} />
          <Background
            variant={BackgroundVariant.Dots}
            gap={22}
            size={1}
            color="rgba(56, 189, 248, 0.16)"
          />
          <Controls showInteractive={false} />
          {showMinimap && (
            <MiniMap
              style={{ width: 128, height: 84 }}
              nodeColor={(n) => {
                const t = (n.data as ForensicNodeData)?.nodeType;
                if (t === "source") return "#22d3ee";
                if (t === "variant") return "#f59e0b";
                if (t === "ai_answer") return "#3b82f6";
                return "#94a3b8";
              }}
              maskColor="rgba(7, 11, 20, 0.72)"
            />
          )}
        </ReactFlow>
      </div>

      {/* Expandable Mutation Timeline & Multi-Version Comparison Drawer Below Graph */}
      <div className="border-t border-slate-800/90 bg-[#0b1120]">
        <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => {
                setBottomTab("timeline");
                setTimelineOpen(true);
              }}
              className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-[11px] font-semibold transition ${
                bottomTab === "timeline"
                  ? "border-cyan-500/45 bg-cyan-500/15 text-cyan-200"
                  : "border-slate-800 bg-[#090d16] text-slate-400 hover:text-slate-200"
              }`}
            >
              <GitCommitHorizontal className="h-3.5 w-3.5" />
              <span>Mutation Timeline ({fingerprint.steps.length})</span>
            </button>
            <button
              type="button"
              onClick={() => {
                setBottomTab("versions");
                setTimelineOpen(true);
              }}
              className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-[11px] font-semibold transition ${
                bottomTab === "versions"
                  ? "border-cyan-500/45 bg-cyan-500/15 text-cyan-200"
                  : "border-slate-800 bg-[#090d16] text-slate-400 hover:text-slate-200"
              }`}
            >
              <Layers className="h-3.5 w-3.5" />
              <span>
                Versions & Diffs ({investigation.versions.length})
              </span>
            </button>
            <span className="hidden truncate rounded border border-slate-700 bg-[#090d16] px-2 py-0.5 font-mono text-[10px] text-cyan-300 xl:inline-block">
              {fingerprint.signature}
            </span>
          </div>

          <button
            type="button"
            onClick={() => setTimelineOpen((prev) => !prev)}
            className="inline-flex items-center gap-1 text-[11px] text-slate-400 hover:text-slate-200"
          >
            <span>{timelineOpen ? "Collapse" : "Expand"}</span>
            {timelineOpen ? (
              <ChevronDown className="h-4 w-4" />
            ) : (
              <ChevronUp className="h-4 w-4" />
            )}
          </button>
        </div>

        {timelineOpen && (
          <div className="max-h-52 overflow-y-auto border-t border-slate-800/80 px-4 py-2.5">
            {bottomTab === "timeline" ? (
              fingerprint.steps.length === 0 ? (
                <p className="text-xs text-slate-500">
                  No mutation steps recorded for this investigation.
                </p>
              ) : (
                <ol className="space-y-2">
                  {fingerprint.steps.map((step) => {
                    const active = step.node_id === selectedNodeId;
                    return (
                      <li key={`${step.step_order}-${step.node_id}`}>
                        <button
                          type="button"
                          onClick={() => onSelectNode(step.node_id)}
                          className={`flex w-full items-start justify-between gap-3 rounded-lg border px-3 py-2 text-left transition ${
                            active
                              ? "border-cyan-500/60 bg-cyan-500/10"
                              : "border-slate-800 bg-[#0f172a]/70 hover:border-slate-700"
                          }`}
                        >
                          <div className="flex items-start gap-2.5">
                            <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border border-slate-700 bg-[#090d16] font-mono text-[10px] font-semibold text-cyan-300">
                              {step.step_order}
                            </span>
                            <div>
                              <div className="flex flex-wrap items-center gap-1.5">
                                <span className="text-xs font-semibold text-slate-200">
                                  {step.label}
                                </span>
                                <span className="rounded border border-slate-700 bg-[#090d16] px-1.5 py-0.5 font-mono text-[9px] text-slate-300">
                                  {step.mutation_tag}
                                </span>
                                <span
                                  className={`rounded px-1.5 py-0.5 font-mono text-[9px] font-semibold ${
                                    step.observed
                                      ? "bg-cyan-500/15 text-cyan-300"
                                      : "bg-amber-500/15 text-amber-300"
                                  }`}
                                >
                                  {step.observed
                                    ? "OBSERVED"
                                    : "INFERRED LINEAGE"}
                                </span>
                              </div>
                              <p className="mt-1 text-[11px] leading-snug text-slate-400">
                                {step.detail}
                              </p>
                            </div>
                          </div>
                          {step.timestamp && (
                            <span className="hidden shrink-0 items-center gap-1 font-mono text-[10px] text-slate-500 sm:inline-flex">
                              <Clock className="h-3 w-3" />
                              {step.timestamp.slice(0, 10)}
                            </span>
                          )}
                        </button>
                      </li>
                    );
                  })}
                </ol>
              )
            ) : (
              <div className="space-y-3">
                {investigation.versions.length === 0 ? (
                  <p className="text-xs text-slate-500">
                    No version breakdown recorded for this case.
                  </p>
                ) : (
                  <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
                    {investigation.versions.map((ver) => (
                      <div
                        key={ver.version_id}
                        className="rounded-lg border border-slate-800 bg-[#0f172a]/80 p-2.5 text-[11px]"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-slate-100">
                            {ver.label}
                          </span>
                          <span className="rounded border border-slate-700 bg-[#090d16] px-1.5 py-0.5 font-mono text-[9px] text-cyan-300 uppercase">
                            {ver.role}
                          </span>
                        </div>
                        <p className="mt-1 font-mono text-[10px] text-amber-300">
                          {ver.mutation_fingerprint.signature}
                        </p>
                        <p className="mt-1 line-clamp-2 text-[10px] text-slate-400">
                          {ver.raw_text}
                        </p>
                      </div>
                    ))}
                  </div>
                )}

                {investigation.variant_comparisons.length > 0 && (
                  <div className="space-y-1.5">
                    <span className="block font-mono text-[10px] font-semibold tracking-wider text-amber-300 uppercase">
                      Pairwise Variant Comparisons (Similarity ≠ Proven Copying)
                    </span>
                    {investigation.variant_comparisons.map((cmp, idx) => (
                      <div
                        key={idx}
                        className="rounded-lg border border-amber-500/25 bg-amber-500/5 p-2.5 text-[11px]"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold text-slate-200">
                            {cmp.source_label} ↔ {cmp.target_label}
                          </span>
                          <span className="rounded bg-amber-500/15 px-1.5 py-0.5 font-mono text-[10px] text-amber-300">
                            {cmp.relation_type} · {cmp.similarity_score.toFixed(1)}%
                          </span>
                        </div>
                        {cmp.additional_diffs.length > 0 && (
                          <ul className="mt-1 space-y-0.5 text-[10px] text-slate-300">
                            {cmp.additional_diffs.map((d, di) => (
                              <li key={di}>• {d}</li>
                            ))}
                          </ul>
                        )}
                        <p className="mt-1 text-[10px] text-amber-200/80">
                          {cmp.uncertainty_note}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </section>
  );
}
