export type JobStatus = "pending" | "processing" | "completed" | "failed" | "human_review";
export type DocumentType =
  | "invoice"
  | "medical_report"
  | "insurance_form"
  | "contract"
  | "receipt"
  | "unknown";
export type AgentName =
  | "intake"
  | "ocr"
  | "classification"
  | "extraction"
  | "validation"
  | "correction"
  | "audit";

export interface AgentTrace {
  agent: AgentName;
  started_at: string;
  completed_at: string;
  success: boolean;
  confidence: number | null;
  notes: string | null;
  retry_attempt: number;
  output: Record<string, unknown>;
  errors: string[];
}

export interface ValidationError {
  field: string;
  issue: string;
  severity: "error" | "warning";
}

export interface Job {
  job_id: string;
  status: JobStatus;
  document_type: DocumentType;
  file_name: string;
  mime_type: string | null;
  extracted_fields: Record<string, unknown>;
  overall_confidence: number | null;
  validation_errors: ValidationError[];
  human_review_required: boolean;
  agent_trace: AgentTrace[];
  created_at: string;
}

export interface WsEvent {
  type: "agent_complete" | "job_complete" | "job_state" | "error";
  agent?: AgentName;
  success?: boolean;
  confidence?: number | null;
  notes?: string | null;
  retry?: number;
  status?: JobStatus;
  overall_confidence?: number | null;
  document_type?: DocumentType;
  agent_trace?: AgentTrace[];
  extracted_fields?: Record<string, unknown>;
  validation_errors?: ValidationError[];
  human_review_required?: boolean;
  message?: string;
}
