from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class DocumentType(str, Enum):
    INVOICE = "invoice"
    MEDICAL_REPORT = "medical_report"
    INSURANCE_FORM = "insurance_form"
    CONTRACT = "contract"
    RECEIPT = "receipt"
    UNKNOWN = "unknown"


class AgentName(str, Enum):
    INTAKE = "intake"
    OCR = "ocr"
    CLASSIFICATION = "classification"
    EXTRACTION = "extraction"
    VALIDATION = "validation"
    CORRECTION = "correction"
    AUDIT = "audit"


class JobStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    HUMAN_REVIEW = "human_review"


class AgentTrace(BaseModel):
    agent: AgentName
    started_at: datetime
    completed_at: datetime
    success: bool
    confidence: float | None = None
    notes: str | None = None
    retry_attempt: int = 0
    output: dict[str, Any] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)


class ValidationError(BaseModel):
    field: str
    issue: str
    severity: str = "error"


class AgentResult(BaseModel):
    agent: AgentName
    success: bool
    confidence: float | None = None
    output: dict[str, Any] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)
    notes: str | None = None


class JobContext(BaseModel):
    job_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=datetime.utcnow)
    status: JobStatus = JobStatus.PENDING

    # File info
    file_path: str
    file_name: str
    mime_type: str | None = None
    is_scanned: bool = False

    # Pipeline state
    raw_text: str | None = None
    page_texts: list[str] = Field(default_factory=list)
    page_images: list[str] = Field(default_factory=list)  # base64 JPEG, ephemeral
    document_type: DocumentType = DocumentType.UNKNOWN
    extracted_fields: dict[str, Any] = Field(default_factory=dict)
    validation_errors: list[ValidationError] = Field(default_factory=list)

    # Self-healing
    retry_count: int = 0
    max_retries: int = 3
    correction_strategy: str | None = None

    # Audit trail
    agent_trace: list[AgentTrace] = Field(default_factory=list)
    overall_confidence: float | None = None
    human_review_required: bool = False
    human_review_reason: str | None = None


class JobCreateRequest(BaseModel):
    file_path: str
    file_name: str
    mime_type: str | None = None


class JobResponse(BaseModel):
    job_id: str
    status: JobStatus
    document_type: DocumentType
    file_name: str
    mime_type: str | None
    extracted_fields: dict[str, Any]
    overall_confidence: float | None
    validation_errors: list[ValidationError]
    human_review_required: bool
    agent_trace: list[AgentTrace]
    created_at: datetime
