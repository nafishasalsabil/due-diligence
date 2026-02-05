import { useEffect, useRef, useState } from "react";
import {
  getProjectInfo,
  getProjectStatus,
  generateAllAnswers,
  getRequestStatus,
  updateAnswer,
  type ProjectInfoResponse,
  type ProjectStatusResponse,
  type RequestInfo,
  type RequestStatus,
} from "../lib/api";

type Props = {
  projectId: string;
  onProjectIdChange: (v: string) => void;
};

function StatusPill({ status }: { status: RequestStatus }) {
  const base: React.CSSProperties = {
    display: "inline-flex",
    alignItems: "center",
    padding: "2px 8px",
    borderRadius: 999,
    fontSize: 12,
    fontWeight: 700,
    border: "1px solid #eee",
  };

  const style: React.CSSProperties =
    status === "SUCCEEDED"
      ? { ...base, background: "#e8fff1", color: "#126b2e" }
      : status === "FAILED"
      ? { ...base, background: "#ffecec", color: "#8a1f1f" }
      : status === "RUNNING"
      ? { ...base, background: "#eef5ff", color: "#174ea6" }
      : { ...base, background: "#f7f7f7", color: "#444" };

  return <span style={style}>{status}</span>;
}

export default function ProjectPanel({ projectId, onProjectIdChange }: Props) {
  const [info, setInfo] = useState<ProjectInfoResponse | null>(null);
  const [status, setStatus] = useState<ProjectStatusResponse | null>(null);

  const [loadingInfo, setLoadingInfo] = useState(false);
  const [loadingStatus, setLoadingStatus] = useState(false);

  // generate-all polling
  const [genRequestId, setGenRequestId] = useState<string | null>(null);
  const [genReqInfo, setGenReqInfo] = useState<RequestInfo | null>(null);
  const intervalRef = useRef<number | null>(null);

  // manual override
  const [selectedQ, setSelectedQ] = useState<string>("");
  const [manualText, setManualText] = useState<string>("");
  const [manualStatus, setManualStatus] = useState<
    "MANUAL_UPDATED" | "CONFIRMED" | "REJECTED" | "MISSING_DATA"
  >("MANUAL_UPDATED");

  const pid = projectId.trim();

  async function handleFetchInfo() {
    if (!pid) return;
    setLoadingInfo(true);
    try {
      const res = await getProjectInfo(pid);
      setInfo(res);

      // auto select first question if none selected
      if (!selectedQ && res.project.questions?.length) {
        setSelectedQ(res.project.questions[0].question_id);
      }
    } finally {
      setLoadingInfo(false);
    }
  }

  async function handleFetchStatus() {
    if (!pid) return;
    setLoadingStatus(true);
    try {
      const res = await getProjectStatus(pid);
      setStatus(res);
    } finally {
      setLoadingStatus(false);
    }
  }

  async function handleGenerateAll() {
    if (!pid) return;
    const { request_id } = await generateAllAnswers({ project_id: pid });
    setGenRequestId(request_id);
    setGenReqInfo(null);
  }

  async function handleManualUpdate() {
    if (!pid || !selectedQ.trim()) return;
    await updateAnswer({
      project_id: pid,
      question_id: selectedQ.trim(),
      status: manualStatus,
      manual_answer_text: manualText.trim() ? manualText.trim() : null,
    });
    await handleFetchInfo();
  }

  // Poll generate-all request; on SUCCEEDED refresh project info automatically
  useEffect(() => {
    if (!genRequestId) return;

    async function tick() {
      if (!genRequestId) return;
      const r = await getRequestStatus(genRequestId as string);
      setGenReqInfo(r);

      if (r.status === "SUCCEEDED") {
        if (intervalRef.current) {
          window.clearInterval(intervalRef.current);
          intervalRef.current = null;
        }
        await handleFetchInfo();
        await handleFetchStatus();
      }

      if (r.status === "FAILED") {
        if (intervalRef.current) {
          window.clearInterval(intervalRef.current);
          intervalRef.current = null;
        }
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
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [genRequestId]);

  const project = info?.project;
  const questions = project?.questions ?? [];
  const answers = project?.answers ?? [];

  const selectedAnswer = answers.find((a) => a.question_id === selectedQ);

  return (
    <section style={{ marginTop: 16, padding: 16, border: "1px solid #eee", borderRadius: 12 }}>
      <h2 style={{ fontSize: 16, fontWeight: 700 }}>3) Project Inspector</h2>

      <div style={{ marginTop: 12, display: "grid", gap: 10 }}>
        <label style={{ display: "grid", gap: 6 }}>
          <span style={{ fontSize: 12, fontWeight: 600 }}>Project ID</span>
          <input
            value={projectId}
            onChange={(e) => onProjectIdChange(e.target.value)}
            style={{ padding: 10, border: "1px solid #ddd", borderRadius: 8 }}
          />
        </label>

        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <button
            onClick={handleFetchInfo}
            disabled={!pid || loadingInfo}
            style={{ padding: "10px 12px", borderRadius: 10, border: "1px solid #111", background: "#111", color: "#fff", fontWeight: 600 }}
          >
            {loadingInfo ? "Loading..." : "Fetch Project Info"}
          </button>

          <button
            onClick={handleFetchStatus}
            disabled={!pid || loadingStatus}
            style={{ padding: "10px 12px", borderRadius: 10, border: "1px solid #111", background: "#111", color: "#fff", fontWeight: 600 }}
          >
            {loadingStatus ? "Loading..." : "Fetch Project Status"}
          </button>

          <button
            onClick={handleGenerateAll}
            disabled={!pid}
            style={{ padding: "10px 12px", borderRadius: 10, border: "1px solid #111", background: "#111", color: "#fff", fontWeight: 600 }}
          >
            Generate All Answers (Async)
          </button>
        </div>

        {status && (
          <div style={{ marginTop: 6, padding: 10, background: "#fafafa", border: "1px solid #eee", borderRadius: 10, fontSize: 12 }}>
            <strong>project_status:</strong> {status.status}
            {status.outdated_reason ? <div style={{ marginTop: 6 }}>{status.outdated_reason}</div> : null}
          </div>
        )}

        {genRequestId && (
          <div style={{ marginTop: 6, padding: 10, background: "#fafafa", border: "1px solid #eee", borderRadius: 10, fontSize: 12 }}>
            <div>
              <strong>generate-all request_id:</strong>{" "}
              <code style={{ background: "#f6f6f6", padding: "2px 6px", borderRadius: 6 }}>{genRequestId}</code>
            </div>
            {genReqInfo?.status ? (
              <div style={{ marginTop: 6, display: "flex", alignItems: "center", gap: 8 }}>
                <strong>status:</strong> <StatusPill status={genReqInfo.status} />
                {genReqInfo.error ? <span style={{ color: "crimson" }}>{genReqInfo.error}</span> : null}
              </div>
            ) : (
              <div style={{ marginTop: 6, color: "#666" }}>Polling…</div>
            )}
          </div>
        )}

        {project && (
          <>
            <div style={{ marginTop: 8, fontSize: 12, color: "#666" }}>
              <strong>Questions:</strong> {questions.length} | <strong>Answers:</strong> {answers.length}
            </div>

            {/* Project Info JSON viewer */}
            <pre
              style={{
                marginTop: 8,
                padding: 12,
                background: "#fafafa",
                border: "1px solid #eee",
                borderRadius: 10,
                maxHeight: 360,
                overflow: "auto",
                whiteSpace: "pre-wrap",
                wordBreak: "break-word",
              }}
            >
              {JSON.stringify(project, null, 2)}
            </pre>

            {/* Review / Manual Overrides */}
            <div style={{ marginTop: 12, padding: 12, border: "1px solid #eee", borderRadius: 10 }}>
              <h3 style={{ fontSize: 14, fontWeight: 800 }}>5) Question Review (Manual Overrides)</h3>

              {!questions.length ? (
                <div style={{ marginTop: 8, color: "#666", fontSize: 12 }}>
                  No questions loaded. Click <strong>Fetch Project Info</strong>.
                </div>
              ) : (
                <>
                  <label style={{ display: "grid", gap: 6, marginTop: 10 }}>
                    <span style={{ fontSize: 12, fontWeight: 600 }}>Select question</span>
                    <select
                      value={selectedQ}
                      onChange={(e) => setSelectedQ(e.target.value)}
                      style={{ padding: 10, border: "1px solid #ddd", borderRadius: 8 }}
                    >
                      {questions.map((q) => (
                        <option key={q.question_id} value={q.question_id}>
                          {q.question_id} — {q.text.slice(0, 90)}
                        </option>
                      ))}
                    </select>
                  </label>

                  <div style={{ marginTop: 10, padding: 10, background: "#fafafa", border: "1px solid #eee", borderRadius: 10 }}>
                    <div style={{ fontSize: 12, color: "#666" }}>
                      <strong>AI answerable:</strong> {String(selectedAnswer?.ai_is_answerable ?? "")}{" "}
                      | <strong>confidence:</strong> {String(selectedAnswer?.ai_confidence ?? "")}{" "}
                      | <strong>status:</strong> {String(selectedAnswer?.status ?? "")}
                    </div>

                    <div style={{ marginTop: 8 }}>
                  <strong>AI answer</strong>
                      <div style={{ marginTop: 6, whiteSpace: "pre-wrap" }}>{selectedAnswer?.ai_answer_text ?? ""}</div>
                    </div>

                    <div style={{ marginTop: 10 }}>
                      <strong>Citations</strong>
                      <pre
                        style={{
                          marginTop: 6,
                          padding: 10,
                          background: "#fff",
                          border: "1px solid #eee",
                          borderRadius: 10,
                          maxHeight: 220,
                          overflow: "auto",
                        }}
                      >
                        {JSON.stringify(selectedAnswer?.ai_citations ?? [], null, 2)}
                      </pre>
                    </div>
                  </div>

                  <label style={{ display: "grid", gap: 6, marginTop: 10 }}>
                    <span style={{ fontSize: 12, fontWeight: 600 }}>Manual status</span>
                    <select
                      value={manualStatus}
                      onChange={(e) => setManualStatus(e.target.value as any)}
                      style={{ padding: 10, border: "1px solid #ddd", borderRadius: 8 }}
                    >
                      <option value="MANUAL_UPDATED">MANUAL_UPDATED</option>
                      <option value="CONFIRMED">CONFIRMED</option>
                      <option value="REJECTED">REJECTED</option>
                      <option value="MISSING_DATA">MISSING_DATA</option>
                    </select>
                  </label>

                  <label style={{ display: "grid", gap: 6, marginTop: 10 }}>
                    <span style={{ fontSize: 12, fontWeight: 600 }}>Manual answer text</span>
                    <textarea
                      value={manualText}
                      onChange={(e) => setManualText(e.target.value)}
                      rows={4}
                      style={{ padding: 10, border: "1px solid #ddd", borderRadius: 8 }}
                    />
                  </label>

                  <button
                    onClick={handleManualUpdate}
                    disabled={!pid || !selectedQ.trim()}
                    style={{
                      marginTop: 10,
                      padding: "10px 12px",
                      borderRadius: 10,
                      border: "1px solid #111",
                      background: "#111",
                      color: "#fff",
                      fontWeight: 700,
                    }}
                  >
                    Save Manual Update
                  </button>
                </>
              )}
            </div>
          </>
        )}
      </div>
    </section>
  );
}
