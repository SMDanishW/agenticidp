"use client";

import { useEffect, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import {
  approveReview,
  deleteJob,
  downloadJobExport,
  fetchJob,
  getJobFileUrl,
  rejectReview,
  retryFromAgent,
} from "@/lib/api";
import { isAuthenticated } from "@/lib/auth";
import { openJobSocket } from "@/lib/websocket";
import type { AgentName, Job, WsEvent } from "@/lib/types";
import AgentTimeline from "@/components/AgentTimeline";
import JsonViewer from "@/components/JsonViewer";
import StatusBadge from "@/components/StatusBadge";
import ValidationPanel from "@/components/ValidationPanel";

const TERMINAL = new Set(["completed", "failed", "human_review"]);

export default function JobDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [job, setJob] = useState<Job | null>(null);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [retrying, setRetrying] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    if (!isAuthenticated()) { router.push("/login"); return; }
    load();
  }, [id]);

  async function load() {
    try {
      const data = await fetchJob(id);
      setJob(data);
      setLoading(false);
      if (!TERMINAL.has(data.status)) openSocket();
    } catch {
      setLoading(false);
    }
  }

  function openSocket() {
    wsRef.current?.close();
    wsRef.current = openJobSocket(id, handleWsEvent, () => {
      fetchJob(id).then(setJob).catch(() => {});
    });
  }

  function handleWsEvent(event: WsEvent) {
    if (event.type === "job_state") {
      setJob((prev) => prev ? { ...prev,
        status: event.status ?? prev.status,
        document_type: event.document_type ?? prev.document_type,
        agent_trace: event.agent_trace ?? prev.agent_trace,
        overall_confidence: event.overall_confidence !== undefined ? event.overall_confidence : prev.overall_confidence,
        extracted_fields: event.extracted_fields ?? prev.extracted_fields,
        validation_errors: event.validation_errors ?? prev.validation_errors,
        human_review_required: event.human_review_required ?? prev.human_review_required,
      } : prev);
    }
    if (event.type === "agent_complete" || event.type === "job_complete") {
      fetchJob(id).then((j) => {
        setJob(j);
        if (j.status !== "processing") setRetrying(false);
      }).catch(() => {});
      if (event.type === "job_complete") wsRef.current?.close();
    }
  }

  useEffect(() => () => wsRef.current?.close(), []);

  const approve = async () => {
    if (!job) return;
    setActionLoading(true);
    await approveReview(job.job_id);
    setJob((prev) => prev ? { ...prev, human_review_required: false, status: "completed" } : prev);
    setActionLoading(false);
  };

  const reject = async () => {
    if (!job) return;
    setActionLoading(true);
    await rejectReview(job.job_id);
    setJob((prev) => prev ? {
      ...prev,
      human_review_required: false,
      status: "pending",
      agent_trace: [],
      extracted_fields: {},
      validation_errors: [],
      overall_confidence: null,
    } : prev);
    setActionLoading(false);
    openSocket();
  };

  const handleRetry = async (agentName: AgentName) => {
    if (!job) return;
    setRetrying(true);
    await retryFromAgent(job.job_id, agentName);
    // Optimistically clear downstream trace entries
    setJob((prev) => {
      if (!prev) return prev;
      const AGENT_ORDER: AgentName[] = ["intake","ocr","classification","extraction","validation","correction","audit"];
      const idx = AGENT_ORDER.indexOf(agentName);
      return {
        ...prev,
        status: "processing",
        agent_trace: prev.agent_trace.filter((t) => AGENT_ORDER.indexOf(t.agent) < idx),
      };
    });
    openSocket();
  };

  const handleDelete = async () => {
    if (!job) return;
    if (!confirm(`Delete job "${job.file_name}" permanently?`)) return;
    setActionLoading(true);
    await deleteJob(job.job_id);
    router.push("/");
  };

  const handleExport = async (format: "json" | "csv") => {
    if (!job) return;
    try {
      await downloadJobExport(job.job_id, job.file_name, format);
    } catch {
      // silent — browser already shows download errors
    }
  };

  if (loading) return <p className="text-slate-400 text-sm animate-pulse">Loading job…</p>;
  if (!job) return <p className="text-red-400 text-sm">Job not found.</p>;

  const confidence = job.overall_confidence != null
    ? `${Math.round(job.overall_confidence * 100)}%` : "—";
  const fileUrl = getJobFileUrl(job.job_id);
  const isPdf = job.mime_type?.includes("pdf") || job.file_name?.endsWith(".pdf");
  const isProcessing = job.status === "processing" || retrying;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between flex-wrap gap-3">
        <div>
          <button onClick={() => router.push("/")} className="text-slate-500 text-xs hover:text-slate-300 mb-2 block">
            ← Back
          </button>
          <h1 className="text-xl font-semibold text-slate-100 capitalize">
            {job.document_type.replace("_", " ")}
          </h1>
          <p className="text-slate-500 text-xs mt-0.5 font-mono">{job.job_id}</p>
          <p className="text-slate-500 text-xs mt-0.5">{job.file_name}</p>
        </div>
        <div className="flex items-center gap-3 flex-wrap">
          <span className="text-slate-400 text-sm">
            Confidence: <span className="text-slate-100">{confidence}</span>
          </span>
          <StatusBadge status={job.status} />

          {/* Export */}
          {Object.keys(job.extracted_fields).length > 0 && (
            <div className="flex gap-1">
              <button
                onClick={() => handleExport("json")}
                className="text-xs text-slate-400 hover:text-slate-200 px-2 py-1.5 rounded border border-slate-700 hover:border-slate-500 transition-colors"
              >
                JSON
              </button>
              <button
                onClick={() => handleExport("csv")}
                className="text-xs text-slate-400 hover:text-slate-200 px-2 py-1.5 rounded border border-slate-700 hover:border-slate-500 transition-colors"
              >
                CSV
              </button>
            </div>
          )}

          <button
            onClick={handleDelete}
            disabled={actionLoading}
            className="bg-slate-800 hover:bg-red-700 disabled:opacity-50 text-slate-300 hover:text-white text-xs px-3 py-1.5 rounded transition-colors"
          >
            Delete
          </button>
        </div>
      </div>

      {/* Human review banner */}
      {job.human_review_required && (
        <div className="bg-amber-950 border border-amber-700 rounded-lg p-4 flex items-center justify-between gap-4 flex-wrap">
          <div>
            <p className="text-amber-300 font-medium text-sm">Human review required</p>
            <p className="text-amber-400 text-xs mt-0.5">
              Automated processing could not complete with sufficient confidence.
              Review the extracted fields vs the source document, then approve or reject.
            </p>
          </div>
          <div className="flex gap-2 flex-shrink-0">
            <button
              onClick={reject}
              disabled={actionLoading}
              className="bg-slate-700 hover:bg-slate-600 disabled:opacity-50 text-slate-200 text-sm px-4 py-1.5 rounded transition-colors"
            >
              Reject &amp; Reprocess
            </button>
            <button
              onClick={approve}
              disabled={actionLoading}
              className="bg-amber-600 hover:bg-amber-500 disabled:opacity-50 text-white text-sm px-4 py-1.5 rounded transition-colors"
            >
              Approve
            </button>
          </div>
        </div>
      )}

      {/* Split view */}
      <div className="grid lg:grid-cols-2 gap-6">
        {/* Left: Extracted Fields + Validation */}
        <div className="flex flex-col gap-4">
          <div>
            <h2 className="text-sm font-medium text-slate-300 mb-2">Extracted Fields</h2>
            <div className="bg-card border border-border rounded-lg p-4">
              {Object.keys(job.extracted_fields).length === 0 ? (
                <p className="text-slate-500 text-xs">No fields extracted yet.</p>
              ) : (
                <JsonViewer data={job.extracted_fields} />
              )}
            </div>
          </div>

          <div>
            <h2 className="text-sm font-medium text-slate-300 mb-2">Validation</h2>
            <div className="bg-card border border-border rounded-lg p-4">
              <ValidationPanel errors={job.validation_errors} />
            </div>
          </div>
        </div>

        {/* Right: Source Document */}
        <div>
          <h2 className="text-sm font-medium text-slate-300 mb-2">Source Document</h2>
          <div className="bg-card border border-border rounded-lg overflow-hidden" style={{ height: 620 }}>
            {isPdf ? (
              <iframe src={fileUrl} className="w-full h-full" title="Source document" />
            ) : (
              <div className="w-full h-full overflow-auto flex items-center justify-center p-4">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={fileUrl} alt="Source document" className="max-w-full max-h-full object-contain rounded" />
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Agent Execution Trace */}
      <div>
        <h2 className="text-sm font-medium text-slate-300 mb-3">
          Agent Execution Trace
          <span className="ml-2 text-slate-500 font-normal">
            ({job.agent_trace.length} step{job.agent_trace.length !== 1 ? "s" : ""})
          </span>
          {isProcessing && (
            <span className="ml-2 text-xs text-indigo-400 animate-pulse">● running</span>
          )}
        </h2>
        <AgentTimeline
          trace={job.agent_trace}
          onRetry={isProcessing ? undefined : handleRetry}
          retrying={retrying}
        />
      </div>
    </div>
  );
}
