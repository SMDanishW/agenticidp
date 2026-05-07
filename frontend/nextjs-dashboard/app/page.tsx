"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { deleteJob, fetchJobs, uploadJob } from "@/lib/api";
import { isAuthenticated } from "@/lib/auth";
import type { Job } from "@/lib/types";
import DropZone from "@/components/DropZone";
import JobCard from "@/components/JobCard";

const PAGE_SIZE = 20;

export default function HomePage() {
  const router = useRouter();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [hasMore, setHasMore] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [deleting, setDeleting] = useState<string | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const pollRef = useRef<NodeJS.Timeout | null>(null);

  useEffect(() => {
    if (!isAuthenticated()) { router.push("/login"); return; }
    loadJobs();
    pollRef.current = setInterval(loadJobs, 5000);
    return () => { if (pollRef.current) clearInterval(pollRef.current); };
  }, []);

  async function loadJobs() {
    try {
      const data = await fetchJobs(0, PAGE_SIZE);
      setJobs(data);
      setHasMore(data.length === PAGE_SIZE);
    } catch {
      // ignore polling errors silently
    }
  }

  async function loadMore() {
    setLoadingMore(true);
    try {
      const data = await fetchJobs(jobs.length, PAGE_SIZE);
      setJobs((prev) => [...prev, ...data]);
      setHasMore(data.length === PAGE_SIZE);
    } catch {
      setError("Failed to load more jobs");
    } finally {
      setLoadingMore(false);
    }
  }

  const handleDelete = async (e: React.MouseEvent, jobId: string) => {
    e.preventDefault();
    e.stopPropagation();
    if (!confirm("Delete this job permanently?")) return;
    setDeleting(jobId);
    try {
      await deleteJob(jobId);
      setJobs((prev) => prev.filter((j) => j.job_id !== jobId));
    } catch {
      setError("Failed to delete job");
    } finally {
      setDeleting(null);
    }
  };

  const handleFile = useCallback(async (file: File) => {
    setError(null);
    setUploading(true);
    try {
      const { job_id } = await uploadJob(file);
      await loadJobs();
      router.push(`/jobs/${job_id}`);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  }, []);

  return (
    <div className="space-y-8">
      {/* Upload */}
      <div>
        <h1 className="text-xl font-semibold text-slate-100 mb-4">Upload Document</h1>
        <DropZone onFile={handleFile} uploading={uploading} />
        {error && (
          <p className="mt-3 text-red-400 text-sm">{error}</p>
        )}
      </div>

      {/* Recent jobs */}
      <div>
        <h2 className="text-lg font-medium text-slate-100 mb-3">
          Recent Jobs
          <span className="ml-2 text-slate-500 text-sm font-normal">
            ({jobs.length}{hasMore ? "+" : ""})
          </span>
        </h2>
        {jobs.length === 0 ? (
          <p className="text-slate-500 text-sm">No jobs yet. Upload a document to get started.</p>
        ) : (
          <>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {jobs.map((j) => (
                <div key={j.job_id} className="relative group">
                  <JobCard job={j} />
                  <button
                    disabled={deleting === j.job_id}
                    onClick={(e) => handleDelete(e, j.job_id)}
                    className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 transition-opacity bg-slate-800 hover:bg-red-700 disabled:opacity-50 text-slate-300 hover:text-white text-xs px-2 py-1 rounded"
                    title="Delete job"
                  >
                    {deleting === j.job_id ? "…" : "✕"}
                  </button>
                </div>
              ))}
            </div>

            {hasMore && (
              <div className="mt-4 text-center">
                <button
                  onClick={loadMore}
                  disabled={loadingMore}
                  className="text-sm text-slate-400 hover:text-slate-200 disabled:opacity-50 px-4 py-2 rounded border border-slate-700 hover:border-slate-500 transition-colors"
                >
                  {loadingMore ? "Loading…" : "Load more"}
                </button>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
