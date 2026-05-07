"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { approveReview, fetchReviewQueue, rejectReview } from "@/lib/api";
import { isAuthenticated } from "@/lib/auth";
import type { Job } from "@/lib/types";
import JobCard from "@/components/JobCard";

export default function ReviewPage() {
  const router = useRouter();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [acting, setActing] = useState<string | null>(null);

  useEffect(() => {
    if (!isAuthenticated()) { router.push("/login"); return; }
    fetchReviewQueue().then(setJobs).finally(() => setLoading(false));
  }, []);

  const approve = async (jobId: string) => {
    setActing(jobId);
    await approveReview(jobId);
    setJobs((prev) => prev.filter((j) => j.job_id !== jobId));
    setActing(null);
  };

  const reject = async (jobId: string) => {
    setActing(jobId);
    await rejectReview(jobId);
    setJobs((prev) => prev.filter((j) => j.job_id !== jobId));
    setActing(null);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-100">Human Review Queue</h1>
        <p className="text-slate-400 text-sm mt-1">
          Documents that could not be processed automatically with sufficient confidence.
          Click a job to inspect it, then approve or reject below.
        </p>
      </div>

      {loading ? (
        <p className="text-slate-400 text-sm animate-pulse">Loading…</p>
      ) : jobs.length === 0 ? (
        <div className="bg-card border border-border rounded-lg p-8 text-center">
          <p className="text-emerald-400 text-sm">✓ No documents awaiting review</p>
        </div>
      ) : (
        <div className="space-y-3">
          {jobs.map((j) => (
            <div key={j.job_id} className="flex items-stretch gap-3">
              <div className="flex-1 min-w-0">
                <JobCard job={j} />
              </div>
              <div className="flex flex-col gap-2 flex-shrink-0">
                <button
                  disabled={acting === j.job_id}
                  onClick={() => approve(j.job_id)}
                  className="flex-1 bg-emerald-700 hover:bg-emerald-600 disabled:opacity-50 text-white text-xs px-4 rounded transition-colors"
                >
                  Approve
                </button>
                <button
                  disabled={acting === j.job_id}
                  onClick={() => reject(j.job_id)}
                  className="flex-1 bg-slate-700 hover:bg-slate-600 disabled:opacity-50 text-slate-200 text-xs px-4 rounded transition-colors"
                >
                  Reject &amp; Reprocess
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
