"use client";

import { useState } from "react";
import type { AgentName, AgentTrace } from "@/lib/types";

const AGENT_LABELS: Record<AgentName, string> = {
  intake: "Intake",
  ocr: "OCR / Parsing",
  classification: "Classification",
  extraction: "Extraction",
  validation: "Validation",
  correction: "Correction",
  audit: "Audit",
};

const AGENT_DESC: Record<AgentName, string> = {
  intake: "File validation, mime detection, scanned-vs-digital detection",
  ocr: "Text extraction via pdfplumber or Tesseract OCR",
  classification: "Document type detection via LLM",
  extraction: "Structured field extraction via LLM",
  validation: "Rule-based + LLM semantic validation",
  correction: "Self-healing re-extraction strategy",
  audit: "Confidence scoring and final status assignment",
};

// Intake cannot be retried (it just reads the file; re-running the full pipeline handles it)
const NON_RETRYABLE: Set<AgentName> = new Set(["intake"]);

interface CardProps {
  trace: AgentTrace;
  onRetry?: (agent: AgentName) => void;
  retrying: boolean;
}

function AgentCard({ trace, onRetry, retrying }: CardProps) {
  const [open, setOpen] = useState(false);
  const duration =
    (new Date(trace.completed_at).getTime() - new Date(trace.started_at).getTime()) / 1000;
  const hasOutput = Object.keys(trace.output).length > 0;
  const hasErrors = trace.errors.length > 0;
  const canRetry = !NON_RETRYABLE.has(trace.agent) && !!onRetry;

  return (
    <div className={`border rounded-lg overflow-hidden transition-colors ${
      trace.success ? "border-slate-700" : "border-red-800"
    }`}>
      {/* Header row */}
      <div className="flex items-center gap-3 px-4 py-3 bg-card">
        {/* Status dot */}
        <div className={`w-2.5 h-2.5 rounded-full flex-shrink-0 ${
          trace.success ? "bg-emerald-500" : "bg-red-500"
        }`} />

        {/* Agent info */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-slate-100 text-sm font-medium">
              {AGENT_LABELS[trace.agent] ?? trace.agent}
            </span>
            {trace.retry_attempt > 0 && (
              <span className="text-xs bg-amber-900 text-amber-300 px-1.5 py-0.5 rounded">
                retry #{trace.retry_attempt}
              </span>
            )}
            {trace.success ? (
              <span className="text-xs text-emerald-400">✓ passed</span>
            ) : (
              <span className="text-xs text-red-400">✕ failed</span>
            )}
          </div>
          <p className="text-xs text-slate-500 mt-0.5">{AGENT_DESC[trace.agent]}</p>
        </div>

        {/* Meta + actions */}
        <div className="flex items-center gap-2 flex-shrink-0">
          {trace.confidence != null && (
            <span className="text-xs text-slate-400">
              {Math.round(trace.confidence * 100)}%
            </span>
          )}
          <span className="text-xs text-slate-500">{duration.toFixed(1)}s</span>

          {canRetry && (
            <button
              disabled={retrying}
              onClick={() => onRetry(trace.agent)}
              title={`Retry from ${AGENT_LABELS[trace.agent]} and re-run all downstream agents`}
              className="text-xs text-amber-400 hover:text-amber-300 disabled:opacity-40 px-2 py-1 rounded border border-amber-800 hover:border-amber-500 transition-colors"
            >
              {retrying ? "…" : "Retry"}
            </button>
          )}

          {(hasOutput || hasErrors || trace.notes) && (
            <button
              onClick={() => setOpen((v) => !v)}
              className="text-xs text-indigo-400 hover:text-indigo-300 px-2 py-1 rounded border border-slate-700 hover:border-indigo-500 transition-colors"
            >
              {open ? "Hide" : "Details"}
            </button>
          )}
        </div>
      </div>

      {/* Expanded panel */}
      {open && (
        <div className="border-t border-slate-700 bg-slate-950 px-4 py-3 space-y-3">
          {trace.notes && (
            <p className="text-xs text-slate-300">{trace.notes}</p>
          )}

          {hasErrors && (
            <div>
              <p className="text-xs font-medium text-red-400 mb-1">Errors</p>
              <ul className="space-y-1">
                {trace.errors.map((e, i) => (
                  <li key={i} className="text-xs text-red-300 bg-red-950 rounded px-2 py-1">
                    {e}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {hasOutput && (
            <div>
              <p className="text-xs font-medium text-slate-400 mb-1">Output</p>
              <pre className="text-xs text-slate-300 overflow-x-auto max-h-48 leading-relaxed">
                {JSON.stringify(trace.output, null, 2)}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

interface Props {
  trace: AgentTrace[];
  onRetry?: (agent: AgentName) => void;
  retrying?: boolean;
}

export default function AgentTimeline({ trace, onRetry, retrying = false }: Props) {
  if (trace.length === 0) {
    return (
      <p className="text-slate-500 text-xs animate-pulse">Waiting for agents to start…</p>
    );
  }

  return (
    <div className="space-y-2">
      {trace.map((t, i) => (
        <AgentCard key={i} trace={t} onRetry={onRetry} retrying={retrying} />
      ))}
    </div>
  );
}
