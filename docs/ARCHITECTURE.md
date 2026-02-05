# Questionnaire Agent — Architecture & Design

## 0) System Goal
A minimal end-to-end system that:
1) ingests and indexes source documents,
2) parses a questionnaire into questions,
3) generates AI answers with citations + confidence + answerability,
4) supports human review/edits with explicit statuses,
5) evaluates AI vs. human answers,
6) tracks all async work via request status polling.

---

## 1) End-to-end Workflow (Acceptance B)
**Upload/Place files** → **Index docs** → **Create Project** → **Generate answers** → **Review & edit** → **Evaluate**

### 1.1 Indexing (upload/index)
- Documents are referenced by `storage_uri` (file path or object storage URI).
- Indexing produces chunks stored in an in-memory index (vector/lexical skeleton).
- `/debug-index` reports `{docs, chunks}`.

### 1.2 Project creation
- Creating a project parses the questionnaire file into ordered questions `Q1..Qn`.
- Project stores questions and an answer row per question (initially empty AI answer).

### 1.3 Answer generation
- Single answer: generate for one question.
- Batch: generate for all questions.
- Every AI answer must include:
  - `ai_is_answerable` (bool)
  - `ai_confidence` (0..1)
  - `ai_citations` (list)
  - `ai_answer_text` (contains an explicit answerability statement)

### 1.4 Review
- Human can edit:
  - `manual_answer_text`
  - `status` (AnswerStatus)
- Manual edits are stored alongside AI outputs (no overwriting of AI fields).

### 1.5 Evaluation
- Compare AI vs human (manual) for each question.
- Output:
  - numeric score per question (0..1)
  - aggregate score
  - qualitative explanation

---

## 2) Modules & Responsibilities (Backend Skeleton)
### src/api/
FastAPI route handlers. Thin controller layer: validate input, call services/storage, return schemas.

### src/models/
Pydantic models:
- ProjectModel, QuestionModel, AnswerModel
- RequestInfo and enums for statuses/scopes

### src/services/
Core business logic:
- questionnaire parsing
- answer generation orchestration
- evaluation logic
- batch drivers

### src/indexing/
Chunking + indexing pipeline (skeleton). Produces `docs` + `chunks`.

### src/storage/
Persistence abstraction. Currently in-memory store; index bootstrap can rebuild on restart.

### src/workers/
Async request queue emulation:
- stores RequestInfo
- updates RUNNING/SUCCEEDED/FAILED
- returns results

### src/utils/
Path resolution, helpers, constants.

---

## 3) Data Model Mapping (Acceptance A)
### Project
- `project_id` (uuid)
- `name`
- `questionnaire_uri`
- `scope`: ALL_DOCS or SELECTED_DOCS
- `status`: ACTIVE / OUTDATED / PROCESSING
- `outdated_reason` (nullable)
- `questions: [QuestionModel]`
- `answers: [AnswerModel]`

### QuestionModel
- `question_id` (Q1..Qn)
- `order` (int)
- `text` (string)

### AnswerModel (per question)
AI fields:
- `ai_answer_text`
- `ai_is_answerable`
- `ai_confidence`
- `ai_citations` (chunk references)

Human fields:
- `manual_answer_text`
- `manual_citations` (optional)

Audit/status:
- `status`: GENERATED / CONFIRMED / REJECTED / MANUAL_UPDATED / MISSING_DATA

### Async RequestInfo
- `request_id`
- `status`: QUEUED / RUNNING / SUCCEEDED / FAILED
- `result` or `error`
- timestamps

---

## 4) API Endpoints in Context (Acceptance A)
### Project lifecycle
- **POST /create-project-async**
  - starts async creation (parse questionnaire, create project record)
  - result contains `project_id`
- **POST /update-project-async**
  - async rename / questionnaire change / config changes
- **GET /get-project-info**
  - returns ProjectModel including questions + answers
- **GET /get-project-status**
  - returns status + outdated_reason

### Document ingestion/indexing
- **POST /index-document-async**
  - async indexing of one document
  - result contains `{indexed, doc_id, filename}`
- **GET /debug-index**
  - quick view of in-memory index counts

### Answer generation
- **POST /generate-single-answer**
  - generates AI answer for one question
- **POST /generate-all-answers**
  - async batch generation for all questions

### Review/audit
- **POST /update-answer**
  - updates status and optional manual answer text

### Evaluation
- **POST /evaluate-project**
  - compares AI vs manual per question and returns scores

### Async status
- **GET /get-request-status**
  - polls async work by request_id

---

## 5) OUTDATED Logic (Acceptance B)
When a new document is indexed:
- Projects with `scope=ALL_DOCS` are marked:
  - `status=OUTDATED`
  - `outdated_reason="New documents indexed"`
Rationale: answers may be stale because corpus changed.

Regeneration rule:
- After re-running generate-all (or regenerate), project can return to ACTIVE.

---

## 6) Review & Auditability (Acceptance C)
### Status transition model
Statuses:
- GENERATED
- CONFIRMED
- REJECTED
- MANUAL_UPDATED
- MISSING_DATA

Manual edits:
- Stored in `manual_answer_text` without deleting AI fields.
- Status captures review decisions.

### Transition rules (blocked → 409)
Example policy (align with your implemented 409 logic):
- GENERATED → CONFIRMED / REJECTED / MANUAL_UPDATED / MISSING_DATA
- CONFIRMED → MANUAL_UPDATED / MISSING_DATA
- REJECTED → MANUAL_UPDATED / MISSING_DATA
- MANUAL_UPDATED → CONFIRMED / REJECTED / MISSING_DATA
- MISSING_DATA → MANUAL_UPDATED / CONFIRMED / REJECTED
Blocked example:
- GENERATED → GENERATED (no-op) returns 409 if policy forbids it
Additional constraints:
- MANUAL_UPDATED requires non-empty manual_answer_text (409)
- CONFIRMED requires manual_answer_text OR existing ai_answer_text (409)

---

## 7) Evaluation Framework (Acceptance D)
### Current evaluation method
- Per question:
  - score = lexical Jaccard overlap between token sets of `ai_answer_text` and `manual_answer_text` (0..1)
- Explanation:
  - "High/Medium/Low overlap"
  - If manual is missing: explanation indicates no ground-truth

### Output contract
- `aggregate_score` numeric
- `per_question[]`: {question_id, score, explanation}

---

## 8) Non-functional Requirements (Acceptance E)
### Async processing
- create-project, update-project, index-document, generate-all run asynchronously.
- request status tracked as:
  - QUEUED → RUNNING → (SUCCEEDED | FAILED)

### Polling model
Frontend polls `/get-request-status?request_id=...` until terminal state.
On SUCCEEDED:
- UI refreshes `/get-project-info` and/or `/get-project-status`.

### Failure modes
- Bad input paths → FAILED with `error`
- Parsing failure (questionnaire) → FAILED with `error`
- Indexing failure (missing file/unsupported parser) → FAILED with `error`

### Missing data behavior
- If retrieval yields no relevant chunks → answer marked `ai_is_answerable=false`, `status=MISSING_DATA` (or preserved but flagged).
- Manual override allowed to close gaps.

### Regeneration logic
- OUTDATED projects can be regenerated by running generate-all again.
- After successful regeneration, project may be set ACTIVE (implementation-dependent).

---

## 9) Frontend UX (Acceptance F)
### Create project
- Input project name + questionnaire_uri
- Start async create
- Poll request status
- On success set project_id and allow review

### Update project
- Input new name / questionnaire_uri
- Start async update
- Poll request status
- On success refresh project info + status

### Index docs
- Input filename + storage_uri + mime_type
- Start async index
- Poll request status

### Generate answers
- Generate all (async) or single (sync)
- On completion refresh project info to render answers

### Review answers
- Show AI answer + confidence + citations
- Manual answer field + dropdown status
- Save triggers /update-answer and displays 409 messages if invalid transition

### Compare AI vs human
- Button triggers /evaluate-project
- Renders aggregate + per-question scores/explanations
