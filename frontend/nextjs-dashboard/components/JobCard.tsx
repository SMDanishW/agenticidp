import Link from "next/link";
import type { Job } from "@/lib/types";
import StatusBadge from "@/components/StatusBadge";

export default function JobCard({ job }: { job: Job }) {
  const date = new Date(job.created_at).toLocaleString();
  const confidence =
    job.overall_confidence != null
      ? `${Math.round(job.overall_confidence * 100)}%`
      : "—";

  return (
    <Link href={`/jobs/${job.job_id}`}>
      <div className="bg-card border border-border rounded-lg p-4 hover:border-indigo-500 transition-colors cursor-pointer">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="text-slate-100 font-medium truncate text-sm">
              {job.document_type.replace("_", " ")}
            </p>
            <p className="text-slate-400 text-xs mt-0.5 truncate">{job.job_id}</p>
          </div>
          <StatusBadge status={job.status} />
        </div>
        <div className="mt-3 flex items-center gap-4 text-xs text-slate-400">
          <span>Confidence: <span className="text-slate-200">{confidence}</span></span>
          {job.human_review_required && (
            <span className="text-amber-400">⚠ Review needed</span>
          )}
          <span className="ml-auto">{date}</span>
        </div>
      </div>
    </Link>
  );
}
