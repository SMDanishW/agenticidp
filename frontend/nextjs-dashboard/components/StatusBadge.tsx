import type { JobStatus } from "@/lib/types";

const styles: Record<JobStatus, string> = {
  pending: "bg-slate-700 text-slate-300",
  processing: "bg-blue-900 text-blue-300 animate-pulse",
  completed: "bg-emerald-900 text-emerald-300",
  failed: "bg-red-900 text-red-300",
  human_review: "bg-amber-900 text-amber-300",
};

const labels: Record<JobStatus, string> = {
  pending: "Pending",
  processing: "Processing",
  completed: "Completed",
  failed: "Failed",
  human_review: "Human Review",
};

export default function StatusBadge({ status }: { status: JobStatus }) {
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${styles[status]}`}>
      {labels[status]}
    </span>
  );
}
