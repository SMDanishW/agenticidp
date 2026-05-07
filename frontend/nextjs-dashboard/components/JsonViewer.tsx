"use client";

import { useState } from "react";

export default function JsonViewer({ data }: { data: Record<string, unknown> }) {
  const [copied, setCopied] = useState(false);
  const text = JSON.stringify(data, null, 2);

  const copy = async () => {
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="relative">
      <button
        onClick={copy}
        className="absolute top-2 right-2 text-xs text-slate-400 hover:text-slate-200 bg-slate-700 px-2 py-1 rounded"
      >
        {copied ? "Copied!" : "Copy"}
      </button>
      <pre className="bg-slate-950 text-slate-300 text-xs rounded-lg p-4 overflow-x-auto max-h-96 leading-relaxed">
        {text}
      </pre>
    </div>
  );
}
