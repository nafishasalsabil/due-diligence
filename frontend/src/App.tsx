import { useEffect, useRef, useState } from "react";
import ProjectPanel from "./components/ProjectPanel";

import {
  createProjectAsync,
  getRequestStatus,
  indexDocumentAsync,
  generateSingleAnswer,
  generateAllAnswers,
  getProjectInfo,
  getProjectStatus,
  type RequestInfo,
  type RequestStatus,
  type ProjectInfoResponse,
  ProjectStatusResponse,
} from "./lib/api";
import QuestionReviewTable from "./components/QuestionReviewTable";

type PollState = {
  requestId: string;
  info?: RequestInfo;
  error?: string;
  label?: string;
};


function StatusPill({ status }: { status: RequestStatus }) {
  const base = "inline-flex items-center rounded px-2 py-1 text-xs font-medium";
  const cls =
    status === "SUCCEEDED"
      ? `${base} bg-green-100 text-green-800`
      : status === "FAILED"
      ? `${base} bg-red-100 text-red-800`
      : status === "RUNNING"
      ? `${base} bg-blue-100 text-blue-800`
      : `${base} bg-gray-100 text-gray-800`;

  return <span className={cls}>{status}</span>;
}

export default function App() {
  // ---- Create Project form ----
  const [projectName, setProjectName] = useState("Test Project");
  const [evaluating, setEvaluating] = useState(false);
  const [evalResult, setEvalResult] = useState<any>(null);
const [questionnaireUri, setQuestionnaireUri] = useState("data/ILPA_Due_Diligence_Questionnaire_v1.2.pdf");

  // ---- Index Document form ----
  const [docFilename, setDocFilename] = useState("sample.pdf");
  const [docUri, setDocUri] = useState("data/sample.pdf");
  const [docMime, setDocMime] = useState("application/pdf");

  // ---- Project context ----
  const [projectId, setProjectId] = useState<string>("");
  const [questionId, setQuestionId] = useState("Q1");

  // ---- Backend data ----
  const [projInfo, setProjInfo] = useState<ProjectInfoResponse | null>(null);
  const [projStatus, setProjStatus] = useState<ProjectStatusResponse | null>(null);
  const [projErr, setProjErr] = useState<string>("");

  // Parsed from projInfo.project (we assume backend includes these)
  const [questions, setQuestions] = useState<any[]>([]);
  const [answersByQuestionId, setAnswersByQuestionId] = useState<Record<string, any>>({});

  // ---- UI state ----
  const [creating, setCreating] = useState(false);
  const [indexing, setIndexing] = useState(false);
  const [generatingAll, setGeneratingAll] = useState(false);
  const [loadingInfo, setLoadingInfo] = useState(false);
  const [loadingStatus, setLoadingStatus] = useState(false);
  const [generatingOne, setGeneratingOne] = useState(false);

  const [updatingProject, setUpdatingProject] = useState(false);
const [updateName, setUpdateName] = useState("");
const [updateQuestionnaireUri, setUpdateQuestionnaireUri] = useState("");



  const [poll, setPoll] = useState<PollState | null>(null);
  const intervalRef = useRef<number | null>(null);

  // ---- Polling effect for async tasks ----
  useEffect(() => {
    if (!poll?.requestId) return;

    async function tick() {
      try {
        const info = await getRequestStatus(poll?.requestId ?? "");
        setPoll((prev) => (prev ? { ...prev, info, error: undefined } : prev));

        if (info.status === "SUCCEEDED" || info.status === "FAILED") {
          if (intervalRef.current) {
            window.clearInterval(intervalRef.current);
            intervalRef.current = null;
          }

          if (poll?.label === "create-project" && info.status === "SUCCEEDED" && info.result?.project_id) {
            setProjectId(String(info.result.project_id));
          }
          if (poll?.label === "update-project" && info.status === "SUCCEEDED") {
            await handleFetchProjectInfo();
            await handleFetchProjectStatus();
          }
          

        
        }
      } catch (e: any) {
        setPoll((prev) => (prev ? { ...prev, error: e?.message ?? "Polling failed" } : prev));
      }
    }

    tick();
    intervalRef.current = window.setInterval(tick, 1000);

    return () => {
      if (intervalRef.current) {
        window.clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
    };
  }, [poll?.requestId]);

  // ---- Helpers ----
  function parseProjectInfo(res: ProjectInfoResponse) {
    const p = res.project;

    // Expectation (recommended):
    // project.questions = [{question_id, order, text}, ...]
    // project.answers = [{question_id, ai_answer_text, ...}, ...]
    const qs = p?.questions ?? [];
    const ans = p?.answers ?? [];

    const map: Record<string, any> = {};
    for (const a of ans) map[a.question_id] = a;

    setQuestions(qs);
    setAnswersByQuestionId(map);
  }

  // ---- Handlers ----
  async function handleCreateProject() {
    setCreating(true);
    setPoll(null);
    setProjErr("");
    setProjInfo(null);
    setProjStatus(null);
    setQuestions([]);
    setAnswersByQuestionId({});

    try {
      const { request_id } = await createProjectAsync({
        name: projectName.trim() || "Untitled Project",
        questionnaire_uri: questionnaireUri.trim() || "data/unknown",
        config: {},
        scope: "ALL_DOCS"
      });
      setPoll({ requestId: request_id, label: "create-project" });
    } catch (e: any) {
      setPoll({ requestId: "", error: e?.message ?? "Failed to create project" });
    } finally {
      setCreating(false);
    }
  }

  async function handleUpdateProject() {
    setUpdatingProject(true);
    setPoll(null);
  
    try {
      const { request_id } = await fetch("http://127.0.0.1:8000/update-project-async", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          project_id: projectId.trim(),
          name: updateName.trim() || null,
          questionnaire_uri: updateQuestionnaireUri.trim() || null,
          config: null,
        }),
      }).then(async (r) => {
        if (!r.ok) throw new Error(await r.text());
        return r.json();
      });
  
      setPoll({ requestId: request_id, label: "update-project" });
    } catch (e: any) {
      setPoll({ requestId: "", error: e?.message ?? "Failed to update project" });
    } finally {
      setUpdatingProject(false);
    }
  }
  

  async function handleIndexDocument() {
    setIndexing(true);
    setPoll(null);

    try {
      const { request_id } = await indexDocumentAsync({
        filename: docFilename.trim() || "unknown",
        storage_uri: docUri.trim() || "data/unknown",
        mime_type: docMime.trim() || "application/octet-stream",
      });
      setPoll({ requestId: request_id, label: "index-document" });
    } catch (e: any) {
      setPoll({ requestId: "", error: e?.message ?? "Failed to index document" });
    } finally {
      setIndexing(false);
    }
  }

  async function handleGenerateAllAnswers() {
    setGeneratingAll(true);
    setPoll(null);
  
    try {
      const { request_id } = await generateAllAnswers({ project_id: projectId.trim() });
  
      // poll until done
      while (true) {
        const r = await getRequestStatus(request_id);
  
        if (r.status === "SUCCEEDED") {
          await handleFetchProjectInfo(); // <-- this is the missing refresh
          setPoll(null);
          break;
        }
  
        if (r.status === "FAILED") {
          throw new Error(r.error ?? "Failed to generate all answers");
        }
  
        await new Promise((res) => setTimeout(res, 800));
      }
    } catch (e: any) {
      setPoll({ requestId: "", error: e?.message ?? "Failed to generate all answers" });
    } finally {
      setGeneratingAll(false);
    }
  }
  

  
  async function handleEvaluateProject() {
    setEvaluating(true);
    try {
      const res = await fetch("http://127.0.0.1:8000/evaluate-project", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project_id: projectId.trim() }),
      });
      if (!res.ok) {
        const t = await res.text();
        throw new Error(t || "Failed to evaluate project");
      }
      const data = await res.json();
      setEvalResult(data);
    } catch (e: any) {
      setEvalResult({ error: e?.message ?? "Failed to evaluate project" });
    } finally {
      setEvaluating(false);
    }
  }

async function handleGenerateSingleAnswer() {
    setGeneratingOne(true);
    setPoll(null);
    try {
      await generateSingleAnswer({ project_id: projectId.trim(), question_id: questionId.trim() || "Q1" });
      // After generating a single answer, refresh project info to show it in table (if backend includes answers there)
      await handleFetchProjectInfo();
    } catch (e: any) {
      setPoll({ requestId: "", error: e?.message ?? "Failed to generate single answer" });
    } finally {
      setGeneratingOne(false);
    }
  }

  async function handleFetchProjectInfo() {
    setLoadingInfo(true);
    setProjErr("");
    setProjInfo(null);

    try {
      const res = await getProjectInfo(projectId.trim());
      setProjInfo(res);
      parseProjectInfo(res);
    } catch (e: any) {
      setProjErr(e?.message ?? "Failed to fetch project info");
    } finally {
      setLoadingInfo(false);
    }
  }

  async function handleFetchProjectStatus() {
    setLoadingStatus(true);
    setProjErr("");
    setProjStatus(null);

    try {
      const res = await getProjectStatus(projectId.trim());
      setProjStatus(res);
    } catch (e: any) {
      setProjErr(e?.message ?? "Failed to fetch project status");
    } finally {
      setLoadingStatus(false);
    }
  }

  const asyncStatus = poll?.info?.status;
  const evalByQid = new Map((evalResult?.per_question ?? []).map((r: any) => [r.question_id, r]));


  return (
    <main style={{ maxWidth: 980, margin: "40px auto", padding: "0 16px", fontFamily: "system-ui" }}>
      <h1 style={{ fontSize: 28, fontWeight: 700 }}>Questionnaire Agent</h1>
      <p style={{ marginTop: 8, color: "#555" }}>
        Project Info + Project Status + Review/Manual Overrides (update-answer) + Generate All Answers.
      </p>

      {/* 1) Create Project */}
      <section style={{ marginTop: 24, padding: 16, border: "1px solid #eee", borderRadius: 12 }}>
        <h2 style={{ fontSize: 16, fontWeight: 700 }}>1) Create Project (Async)</h2>

        <div style={{ marginTop: 12, display: "grid", gap: 12 }}>
          <label style={{ display: "grid", gap: 6 }}>
            <span style={{ fontSize: 12, fontWeight: 600 }}>Project name</span>
            <input
              value={projectName}
              onChange={(e) => setProjectName(e.target.value)}
              style={{ padding: 10, border: "1px solid #ddd", borderRadius: 8 }}
            />
          </label>

          <label style={{ display: "grid", gap: 6 }}>
            <span style={{ fontSize: 12, fontWeight: 600 }}>Questionnaire URI (placeholder)</span>
            <input
              value={questionnaireUri}
              onChange={(e) => setQuestionnaireUri(e.target.value)}
              style={{ padding: 10, border: "1px solid #ddd", borderRadius: 8 }}
            />
          </label>

          <button
            onClick={handleCreateProject}
            disabled={creating}
            style={{
              padding: "10px 12px",
              borderRadius: 10,
              border: "1px solid #111",
              background: creating ? "#eee" : "#111",
              color: creating ? "#333" : "#fff",
              cursor: creating ? "not-allowed" : "pointer",
              fontWeight: 600,
            }}
          >
            {creating ? "Creating..." : "Create Project (Async)"}
          </button>

          <div style={{ fontSize: 12, color: "#666" }}>
            <strong>project_id:</strong>{" "}
            {projectId ? (
              <code style={{ background: "#f6f6f6", padding: "2px 6px", borderRadius: 6 }}>{projectId}</code>
            ) : (
              "Not set yet"
            )}
          </div>
        </div>
      </section>

      {/* 2) Index Document */}
      <section style={{ marginTop: 16, padding: 16, border: "1px solid #eee", borderRadius: 12 }}>
        <h2 style={{ fontSize: 16, fontWeight: 700 }}>2) Index Document (Async)</h2>

        <div style={{ marginTop: 12, display: "grid", gap: 12 }}>
          <label style={{ display: "grid", gap: 6 }}>
            <span style={{ fontSize: 12, fontWeight: 600 }}>Filename</span>
            <input
              value={docFilename}
              onChange={(e) => setDocFilename(e.target.value)}
              style={{ padding: 10, border: "1px solid #ddd", borderRadius: 8 }}
            />
          </label>

          <label style={{ display: "grid", gap: 6 }}>
            <span style={{ fontSize: 12, fontWeight: 600 }}>Storage URI (placeholder)</span>
            <input
              value={docUri}
              onChange={(e) => setDocUri(e.target.value)}
              style={{ padding: 10, border: "1px solid #ddd", borderRadius: 8 }}
            />
          </label>

          <label style={{ display: "grid", gap: 6 }}>
            <span style={{ fontSize: 12, fontWeight: 600 }}>MIME type</span>
            <input
              value={docMime}
              onChange={(e) => setDocMime(e.target.value)}
              style={{ padding: 10, border: "1px solid #ddd", borderRadius: 8 }}
            />
          </label>

          <button
            onClick={handleIndexDocument}
            disabled={indexing}
            style={{
              padding: "10px 12px",
              borderRadius: 10,
              border: "1px solid #111",
              background: indexing ? "#eee" : "#111",
              color: indexing ? "#333" : "#fff",
              cursor: indexing ? "not-allowed" : "pointer",
              fontWeight: 600,
            }}
          >
            {indexing ? "Indexing..." : "Index Document (Async)"}
          </button>
        </div>
      </section>

      {/* 3) Project Inspector */}
      <section style={{ marginTop: 16, padding: 16, border: "1px solid #eee", borderRadius: 12 }}>
        <h2 style={{ fontSize: 16, fontWeight: 700 }}>3) Project Inspector</h2>

        <div style={{ marginTop: 12, display: "grid", gap: 12 }}>
          <label style={{ display: "grid", gap: 6 }}>
            <span style={{ fontSize: 12, fontWeight: 600 }}>Project ID</span>
            <input
              value={projectId}
              onChange={(e) => setProjectId(e.target.value)}
              style={{ padding: 10, border: "1px solid #ddd", borderRadius: 8 }}
            />
          </label>

          <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
            <button
              onClick={handleFetchProjectInfo}
              disabled={loadingInfo || !projectId.trim()}
              style={{
                padding: "10px 12px",
                borderRadius: 10,
                border: "1px solid #111",
                background: loadingInfo || !projectId.trim() ? "#eee" : "#111",
                color: loadingInfo || !projectId.trim() ? "#333" : "#fff",
                cursor: loadingInfo || !projectId.trim() ? "not-allowed" : "pointer",
                fontWeight: 600,
              }}
            >
              {loadingInfo ? "Loading..." : "Fetch Project Info"}
            </button>

            <button
              onClick={handleFetchProjectStatus}
              disabled={loadingStatus || !projectId.trim()}
              style={{
                padding: "10px 12px",
                borderRadius: 10,
                border: "1px solid #111",
                background: loadingStatus || !projectId.trim() ? "#eee" : "#111",
                color: loadingStatus || !projectId.trim() ? "#333" : "#fff",
                cursor: loadingStatus || !projectId.trim() ? "not-allowed" : "pointer",
                fontWeight: 600,
              }}
            >
              {loadingStatus ? "Loading..." : "Fetch Project Status"}
            </button>
          </div>
          <div style={{ marginTop: 12, padding: 12, border: "1px solid #eee", borderRadius: 10, background: "#fafafa" }}>
  <div style={{ fontSize: 12, fontWeight: 700, marginBottom: 8 }}>Update Project (Async)</div>

  <div style={{ display: "grid", gap: 10 }}>
    <label style={{ display: "grid", gap: 6 }}>
      <span style={{ fontSize: 12, fontWeight: 600 }}>New name (optional)</span>
      <input
        value={updateName}
        onChange={(e) => setUpdateName(e.target.value)}
        style={{ padding: 10, border: "1px solid #ddd", borderRadius: 8 }}
        placeholder="e.g., P1-renamed"
      />
    </label>

    <label style={{ display: "grid", gap: 6 }}>
      <span style={{ fontSize: 12, fontWeight: 600 }}>New questionnaire_uri (optional)</span>
      <input
        value={updateQuestionnaireUri}
        onChange={(e) => setUpdateQuestionnaireUri(e.target.value)}
        style={{ padding: 10, border: "1px solid #ddd", borderRadius: 8 }}
        placeholder="e.g., data/ILPA_Due_Diligence_Questionnaire_v1.2.pdf"
      />
    </label>

    <button
      onClick={handleUpdateProject}
      disabled={updatingProject || !projectId.trim()}
      style={{
        padding: "10px 12px",
        borderRadius: 10,
        border: "1px solid #111",
        background: updatingProject || !projectId.trim() ? "#eee" : "#111",
        color: updatingProject || !projectId.trim() ? "#333" : "#fff",
        cursor: updatingProject || !projectId.trim() ? "not-allowed" : "pointer",
        fontWeight: 600,
      }}
    >
      {updatingProject ? "Updating..." : "Update Project (Async)"}
    </button>

    <div style={{ fontSize: 12, color: "#666" }}>
      Uses <code>/update-project-async</code>. Check the “Async Request Status (Polling)” panel for result.
    </div>
  </div>
</div>

          {projErr && (
            <p style={{ marginTop: 8, color: "crimson" }}>
              <strong>Error:</strong> {projErr}
            </p>
          )}

          {projStatus && (
            <div style={{ marginTop: 8, padding: 12, background: "#fafafa", border: "1px solid #eee", borderRadius: 10 }}>
              <div style={{ fontSize: 12, color: "#666" }}>
                <strong>project_status:</strong> {projStatus.status}
              </div>
              {projStatus.outdated_reason && (
                <div style={{ fontSize: 12, color: "#666", marginTop: 6 }}>
                  <strong>outdated_reason:</strong> {projStatus.outdated_reason}
                </div>
              )}
            </div>
          )}

          {projInfo?.project && (
            <pre style={{ marginTop: 8, padding: 12, background: "#fafafa", border: "1px solid #eee", borderRadius: 10,
                maxHeight: 360,
                overflow: "auto",
}}>
              {JSON.stringify(projInfo.project, null, 2)}
            </pre>
          )}
        </div>
      </section>

      {/* 4) Answer Generation */}
      <section style={{ marginTop: 16, padding: 16, border: "1px solid #eee", borderRadius: 12 }}>
        <h2 style={{ fontSize: 16, fontWeight: 700 }}>4) Answer Generation</h2>

        <div style={{ marginTop: 12, display: "flex", gap: 10, flexWrap: "wrap" }}>
          <button
            onClick={handleGenerateAllAnswers}
            disabled={generatingAll || !projectId.trim()}
            style={{
              padding: "10px 12px",
              borderRadius: 10,
              border: "1px solid #111",
              background: generatingAll || !projectId.trim() ? "#eee" : "#111",
              color: generatingAll || !projectId.trim() ? "#333" : "#fff",
              cursor: generatingAll || !projectId.trim() ? "not-allowed" : "pointer",
              fontWeight: 600,
            }}
          >
            {generatingAll ? "Starting..." : "Generate All Answers (Async)"}
          </button>

          <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
            <input
              value={questionId}
              onChange={(e) => setQuestionId(e.target.value)}
              style={{ padding: 10, border: "1px solid #ddd", borderRadius: 8 }}
              placeholder="Question ID (e.g., Q1)"
            />
            <button
              onClick={handleGenerateSingleAnswer}
              disabled={generatingOne || !projectId.trim()}
              style={{
                padding: "10px 12px",
                borderRadius: 10,
                border: "1px solid #111",
                background: generatingOne || !projectId.trim() ? "#eee" : "#111",
                color: generatingOne || !projectId.trim() ? "#333" : "#fff",
                cursor: generatingOne || !projectId.trim() ? "not-allowed" : "pointer",
                fontWeight: 600,
              }}
            >
              {generatingOne ? "Generating..." : "Generate Single Answer"}
            </button>
          </div>

          <button
            onClick={handleFetchProjectInfo}
            disabled={loadingInfo || !projectId.trim()}
            style={{
              padding: "10px 12px",
              borderRadius: 10,
              border: "1px solid #111",
              background: loadingInfo || !projectId.trim() ? "#eee" : "#111",
              color: loadingInfo || !projectId.trim() ? "#333" : "#fff",
              cursor: loadingInfo || !projectId.trim() ? "not-allowed" : "pointer",
              fontWeight: 600,
            }}
          >
            {loadingInfo ? "Loading..." : "Refresh Project Info"}
          </button>

        </div>
      </section>

      {/* 5) Question Review (Update Answer UI) */}
      <section style={{ marginTop: 16, padding: 16, border: "1px solid #eee", borderRadius: 12 }}>
        <h2 style={{ fontSize: 16, fontWeight: 700 }}>5) Question Review (Manual Overrides)</h2>

        {questions.length === 0 ? (
          <p style={{ marginTop: 10, color: "#666" }}>
            No questions loaded. Click <strong>Fetch Project Info</strong>.
            <br />
            (Backend must include <code>project.questions</code> for this table.)
          </p>
        ) : (
          <QuestionReviewTable
            projectId={projectId}
            questions={questions}
            answersByQuestionId={answersByQuestionId}
            onSaved={() => void handleFetchProjectInfo()}
          />
        )}
      </section>

      <section>
      <h2 style={{ fontSize: 16, fontWeight: 700 }}>6) Evaluation (AI vs Human)</h2>

<div style={{ marginTop: 12 }}>
      <button onClick={handleEvaluateProject} disabled={evaluating || !projectId.trim()}
                 style={{
                  padding: "10px 12px",
                  borderRadius: 10,
                  border: "1px solid #111",
                  background: indexing ? "#eee" : "#111",
                  color: indexing ? "#333" : "#fff",
                  cursor: indexing ? "not-allowed" : "pointer",
                  fontWeight: 600,
                }}>
          {evaluating ? "Evaluating..." : "Evaluate (AI vs Human)"}
        </button>

        {evalResult?.error && (
          <div style={{ marginTop: 8, color: "crimson" }}>
            {String(evalResult.error)}
          </div>
        )}

        {evalResult?.aggregate_score !== undefined && (
          <div style={{ marginTop: 8 }}>
            <div><b>Aggregate score:</b> {evalResult.aggregate_score}</div>
            <div style={{ marginTop: 8 }}>
              <b>Per-question comparison:</b>
              <div style={{ maxHeight: 260, overflow: "auto", border: "1px solid #eee", padding: 8, marginTop: 6 }}>
                {(evalResult.per_question || []).map((r: any) => (
                  <div key={r.question_id} style={{ padding: "6px 0", borderBottom: "1px solid #f3f3f3" }}>
                    <div><b>{r.question_id}</b> — score: {r.score}</div>
                    <div style={{ fontSize: 12, opacity: 0.85 }}>{r.explanation}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
        </div>
      </section>

      {/* 6) Async Request Status */}
      
  
<section style={{ marginTop: 16, padding: 16, border: "1px solid #eee", borderRadius: 12 }}>
        <h2 style={{ fontSize: 16, fontWeight: 700 }}>6) Async Request Status (Polling)</h2>

        {!poll && <p style={{ marginTop: 8, color: "#666" }}>No active async request.</p>}

        {poll && poll.error && (
          <p style={{ marginTop: 8, color: "crimson" }}>
            <strong>Error:</strong> {poll.error}
          </p>
        )}

        {poll && poll.requestId && (
          <div style={{ marginTop: 8, display: "grid", gap: 8 }}>
            <div style={{ fontSize: 12, color: "#666" }}>
              <strong>type:</strong> {poll.label ?? "async"}
            </div>

            <div>
              <span style={{ fontSize: 12, fontWeight: 600 }}>request_id:</span>{" "}
              <code style={{ background: "#f6f6f6", padding: "2px 6px", borderRadius: 6 }}>{poll.requestId}</code>
            </div>

            {asyncStatus && (
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <span style={{ fontSize: 12, fontWeight: 600 }}>status:</span>
                <StatusPill status={asyncStatus} />
              </div>
            )}

            {poll.info?.result && (
              <pre style={{ marginTop: 8, padding: 12, background: "#fafafa", border: "1px solid #eee", borderRadius: 10 }}>
                {JSON.stringify(poll.info.result, null, 2)}
              </pre>
            )}
          </div>
        )}
      </section>
    </main>
  );
}

{/* Evaluate block could not be auto-placed; add manually near controls. */}
