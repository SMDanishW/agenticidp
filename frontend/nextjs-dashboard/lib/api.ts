import { clearToken, getToken } from "@/lib/auth";
import type { Job } from "@/lib/types";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

function authHeaders(): HeadersInit {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (res.status === 401) {
    clearToken();
    window.location.href = "/login";
    throw new Error("Unauthorized");
  }
  if (!res.ok) {
    const body = await res.text();
    throw new Error(body || res.statusText);
  }
  return res.json() as Promise<T>;
}

export interface AdminUser {
  id: string;
  email: string;
  role: "admin" | "user";
  is_active: boolean;
  created_at: string;
}

export async function listUsers(): Promise<AdminUser[]> {
  const res = await fetch(`${API}/api/v1/admin/users`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function updateUser(
  userId: string,
  body: { role?: string; is_active?: boolean }
): Promise<AdminUser> {
  const res = await fetch(`${API}/api/v1/admin/users/${userId}`, {
    method: "PATCH",
    headers: { ...authHeaders(), "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handleResponse(res);
}

export async function deleteUser(userId: string): Promise<void> {
  const res = await fetch(`${API}/api/v1/admin/users/${userId}`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  if (res.status === 204) return;
  await handleResponse<unknown>(res);
}

export async function login(email: string, password: string): Promise<string> {
  const form = new URLSearchParams({ username: email, password });
  const res = await fetch(`${API}/api/v1/auth/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: form.toString(),
  });
  const data = await handleResponse<{ access_token: string }>(res);
  return data.access_token;
}

export async function register(email: string, password: string): Promise<void> {
  const res = await fetch(`${API}/api/v1/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  await handleResponse<unknown>(res);
}

export async function uploadJob(file: File): Promise<{ job_id: string; status: string }> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API}/api/v1/jobs`, {
    method: "POST",
    headers: authHeaders(),
    body: form,
  });
  return handleResponse(res);
}

export async function fetchJob(jobId: string): Promise<Job> {
  const res = await fetch(`${API}/api/v1/jobs/${jobId}`, {
    headers: authHeaders(),
  });
  return handleResponse(res);
}

export async function fetchReviewQueue(): Promise<Job[]> {
  const res = await fetch(`${API}/api/v1/review`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function approveReview(jobId: string): Promise<void> {
  const res = await fetch(`${API}/api/v1/review/${jobId}/approve`, {
    method: "POST",
    headers: authHeaders(),
  });
  await handleResponse(res);
}

export async function rejectReview(jobId: string): Promise<void> {
  const res = await fetch(`${API}/api/v1/review/${jobId}/reject`, {
    method: "POST",
    headers: authHeaders(),
  });
  await handleResponse(res);
}

export async function deleteJob(jobId: string): Promise<void> {
  const res = await fetch(`${API}/api/v1/jobs/${jobId}`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  if (res.status === 204) return;
  await handleResponse<unknown>(res);
}

export async function retryFromAgent(jobId: string, agentName: string): Promise<void> {
  const res = await fetch(`${API}/api/v1/jobs/${jobId}/retry/${agentName}`, {
    method: "POST",
    headers: authHeaders(),
  });
  await handleResponse<unknown>(res);
}

export async function fetchJobs(skip = 0, limit = 20): Promise<Job[]> {
  const res = await fetch(`${API}/api/v1/jobs?skip=${skip}&limit=${limit}`, {
    headers: authHeaders(),
  });
  return handleResponse(res);
}

export async function downloadJobExport(jobId: string, fileName: string, format: "json" | "csv"): Promise<void> {
  const res = await fetch(`${API}/api/v1/jobs/${jobId}/export?format=${format}`, {
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error(await res.text());
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${fileName}.${format}`;
  a.click();
  URL.revokeObjectURL(url);
}

export function getJobFileUrl(jobId: string): string {
  const token = getToken();
  return `${API}/api/v1/jobs/${jobId}/file${token ? `?token=${token}` : ""}`;
}
