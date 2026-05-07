````markdown
# AgenticIDP: Self-Healing Multi-Agent Document Intelligence System

## Overview

AgenticIDP is a portfolio-grade multi-agent Intelligent Document Processing (IDP) system designed to autonomously process, understand, validate, and correct complex documents using open-weight LLMs through inference APIs.

The system combines:
- OCR pipelines
- Vision-language models
- Multi-agent orchestration
- Validation workflows
- Self-healing correction loops
- Audit and explainability layers

Instead of relying on a single LLM call, the platform uses specialized agents that collaborate to classify documents, extract structured data, validate outputs, retry failed operations, and generate transparent audit trails.

---

# Core Objective

Build an autonomous AI document processing platform capable of:

1. Uploading PDFs/images
2. Detecting document type
3. Extracting structured fields
4. Validating extracted data
5. Correcting failed or low-confidence outputs
6. Maintaining agent execution history
7. Supporting human review when confidence is low

---

# Key Concept

The system is not a chatbot.

It is an autonomous workflow engine where multiple AI agents cooperate to solve document understanding tasks similar to enterprise systems used in:
- Insurance
- Banking
- Logistics
- LegalTech
- Healthcare
- Government digitization

---

# Multi-Agent Architecture

## Agents

### 1. Intake Agent
Responsible for:
- Receiving uploaded files
- Splitting PDFs into pages
- Detecting scanned vs digital documents
- Creating processing jobs

---

### 2. OCR / Parsing Agent
Responsible for:
- OCR extraction
- Text parsing
- Table extraction
- Layout preprocessing

Technologies:
- PaddleOCR
- Tesseract
- PyMuPDF
- pdfplumber

---

### 3. Classification Agent
Responsible for:
- Detecting document type
- Assigning extraction schema

Example:
- Invoice
- Medical report
- Insurance form
- Contract
- Receipt

---

### 4. Extraction Agent
Responsible for:
- Extracting structured fields
- Producing JSON outputs
- Mapping extracted data to schemas

---

### 5. Validation Agent
Responsible for:
- Checking field consistency
- Validating calculations
- Detecting missing values
- Ensuring schema compliance

---

### 6. Correction Agent
Responsible for:
- Retrying failed extractions
- Switching extraction strategies
- Using alternate models
- Re-processing low-confidence fields

This is the main "self-healing" component of the system.

---

### 7. Audit Agent
Responsible for:
- Tracking all agent decisions
- Recording retries
- Producing explainable processing logs
- Generating confidence reports

---

# OpenRouter-Based Inference Architecture

## Why OpenRouter

Instead of hosting large models locally during MVP development, the system uses OpenRouter as a centralized inference gateway for accessing multiple open-weight models through APIs.

Benefits:
- Faster development
- No GPU infrastructure required
- Easy model switching
- Lower operational complexity
- Cost-efficient experimentation
- Production-ready API orchestration experience

---

# Inference Flow

The system dynamically routes tasks to different models depending on workload type.

Example:

```python
if task == "vision_document_understanding":
    use_model("llama-4-maverick")

elif task == "structured_reasoning":
    use_model("mixtral-8x7b")

elif task == "validation":
    use_model("mistral-small")
````

---

# Recommended Models

## Vision / Multimodal Tasks

Used for:

* Scanned PDFs
* Layout understanding
* Visual extraction
* Tables/forms

Recommended:

* Llama 4 Maverick
* Qwen2.5-VL
* Gemini (optional fallback)

---

## Text Reasoning Tasks

Used for:

* Classification
* Validation
* JSON extraction
* Correction logic

Recommended:

* Mixtral 8x7B
* DeepSeek
* Mistral Small

---

# Self-Healing Logic

The system automatically retries failed tasks.

Example logic:

```python
if extraction_confidence < 0.75:
    retry_with_visual_model()

if required_field_missing:
    retry_with_page_context()

if validation_failed:
    re-extract_target_fields()

if retry_count > 3:
    send_to_human_review()
```

---

# Processing Workflow

```mermaid
flowchart TD

A[Upload Document]
--> B[Intake Agent]

B --> C[OCR Agent]

C --> D[Classification Agent]

D --> E[Schema Selection]

E --> F[Extraction Agent]

F --> G[Validation Agent]

G -->|Valid| H[Audit Agent]

G -->|Invalid| I[Correction Agent]

I --> F

H --> J[Final Structured JSON]

H --> K[Audit Report]

H --> L[Human Review Queue]
```

---

# Technology Stack

## Backend

* Python
* FastAPI
* Pydantic
* SQLAlchemy

## Database

* PostgreSQL

## Queue / State

* Redis
* Celery / Dramatiq

## OCR

* PaddleOCR
* Tesseract
* pdfplumber
* PyMuPDF

## AI Inference

* OpenRouter APIs

## Frontend

* Next.js

## Storage

* MinIO / S3-compatible storage

---

# Frontend Dashboard

## Screens

### 1. Upload Screen

Upload PDFs/images.

### 2. Processing Timeline

Displays:

* Active agents
* Current stage
* Retry attempts

### 3. Agent Trace View

Shows:

* Which agents executed
* Confidence scores
* Correction history

### 4. JSON Viewer

Displays extracted structured output.

### 5. Validation Errors

Displays failed validations.

### 6. Human Review Queue

Displays documents requiring manual intervention.

---

# Example Workflow

## Invoice Processing Example

1. User uploads invoice PDF
2. OCR Agent extracts text
3. Classification Agent detects "Invoice"
4. Extraction Agent extracts fields
5. Validation Agent detects incorrect total
6. Correction Agent retries table extraction
7. Correct value is found
8. Audit Agent records correction history
9. Final JSON output is generated

---

# Example Output

```json
{
  "document_type": "invoice",
  "invoice_number": "INV-10492",
  "vendor_name": "ABC Supplies",
  "total": 1250.50,
  "confidence": 0.91,
  "validated": true,
  "corrections_applied": 1
}
```

---

# Repo Structure

```text
agentic-idp/
│
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   ├── orchestrator/
│   │   ├── api/
│   │   ├── models/
│   │   ├── services/
│   │   └── main.py
│   │
│   └── tests/
│
├── frontend/
│   └── nextjs-dashboard/
│
├── prompts/
│
├── docs/
│
├── docker-compose.yml
│
└── README.md
```

---

# Key Portfolio Value

This project demonstrates:

* Multi-agent orchestration
* Autonomous workflows
* AI system reliability
* Self-healing pipelines
* LLM routing
* Enterprise document processing
* Explainable AI systems
* Modern AI infrastructure design

---

# Future Expansion

Potential future upgrades:

* MCP integrations
* Human-in-the-loop approval systems
* RAG-based knowledge retrieval
* Multi-tenant architecture
* Real-time streaming workflows
* Hybrid local + cloud inference
* Self-hosted vLLM deployment
* Fine-tuned domain models

---

# Final Vision

The long-term goal is to create an autonomous AI operations layer capable of processing complex enterprise workflows using collaborative AI agents instead of static automation pipelines.

```
```
