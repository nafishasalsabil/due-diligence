import { useMemo, useState } from "react";
import { updateAnswer } from "../lib/api";

type Question = {
  question_id: string;
  order?: number;
  text: string;
};

type AnswerRow = {
  question_id: string;
  ai_answer_text?: string;
  ai_is_answerable?: boolean;
  ai_confidence?: number;
  ai_citations?: any[];
  status?: string;
  manual_answer_text?: string | null;
};

type Props = {
  projectId: string;
  questions: Question[];
  answersByQuestionId: Record<string, AnswerRow | undefined>;
  onSaved?: () => void;
};
type UpdateAnswerStatus =
  | "GENERATED"
  | "CONFIRMED"
  | "REJECTED"
  | "MANUAL_UPDATED"
  | "MISSING_DATA";


const STATUSES: UpdateAnswerStatus[] = ["CONFIRMED", "REJECTED", "MANUAL_UPDATED", "MISSING_DATA"];

export default function QuestionReviewTable({ projectId, questions, answersByQuestionId, onSaved }: Props) {
  const sorted = useMemo(() => {
    return [...questions].sort((a, b) => (a.order ?? 0) - (b.order ?? 0));
  }, [questions]);

  const [saving, setSaving] = useState<Record<string, boolean>>({});
  const [draftStatus, setDraftStatus] = useState<Record<string, UpdateAnswerStatus>>({});
  const [draftManual, setDraftManual] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<Record<string, string>>({});

  async function save(questionId: string) {
    setMsg((p) => ({ ...p, [questionId]: "" }));
    setSaving((p) => ({ ...p, [questionId]: true }));

    try {
      const current = answersByQuestionId[questionId];
      const rawStatus: UpdateAnswerStatus =
      draftStatus[questionId] ??
      ((current?.status as UpdateAnswerStatus) || "CONFIRMED");
    
    const manual = draftManual[questionId] ?? (current?.manual_answer_text ?? "");
    
    // if manual text exists (or changed), force MANUAL_UPDATED
    const hasManual = manual.trim().length > 0;
    
    const status: UpdateAnswerStatus = hasManual ? "MANUAL_UPDATED" : rawStatus;

      const res = await updateAnswer({
        project_id: projectId,
        question_id: questionId,
        status: status === "GENERATED" ? "CONFIRMED" : status,
        manual_answer_text: manual,
        manual_citations: null,
      });

      setMsg((p) => ({ ...p, [questionId]: res.ok ? "Saved." : "Save failed." }));
      setDraftManual((p) => {
        const copy = { ...p };
        delete copy[questionId];
        return copy;
      });
      setDraftStatus((p) => {
        const copy = { ...p };
        delete copy[questionId];
        return copy;
      });
      
      onSaved?.();
    } catch (e: any) {
      setMsg((p) => ({ ...p, [questionId]: e?.message ?? "Save failed." }));
    } finally {
      setSaving((p) => ({ ...p, [questionId]: false }));
    }
  }

  return (
    <div style={{ marginTop: 12, display: "grid", gap: 12 }}>
      {sorted.map((q) => {
        const a = answersByQuestionId[q.question_id];
        const aiText = a?.ai_answer_text ?? "";
        const answerable = a?.ai_is_answerable;
        const conf = a?.ai_confidence;
        const citationsCount = a?.ai_citations?.length ?? 0;

        const statusValue: UpdateAnswerStatus =
          draftStatus[q.question_id] ??
          ((a?.status as UpdateAnswerStatus) || "CONFIRMED");

          
          const manualValue =
          draftManual[q.question_id] ??
          (a?.manual_answer_text ?? "");
        

        return (
          <div key={q.question_id} style={{ border: "1px solid #eee", borderRadius: 12, padding: 12 }}>
            <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
              <div>
                <div style={{ fontSize: 12, color: "#666" }}>
                  <strong>{q.question_id}</strong> {q.order ? `(order ${q.order})` : ""}
                </div>
                <div style={{ marginTop: 6, fontWeight: 700 }}>{q.text}</div>
              </div>

              <div style={{ fontSize: 12, color: "#666" }}>
                <div><strong>answerable:</strong> {answerable === undefined ? "—" : String(answerable)}</div>
                <div><strong>confidence:</strong> {conf === undefined ? "—" : conf}</div>
                <div><strong>citations:</strong> {citationsCount}</div>
              </div>
            </div>

            <div style={{ marginTop: 10 }}>
              <div style={{ fontSize: 12, fontWeight: 700 }}>AI Answer</div>
              <div style={{ marginTop: 6, whiteSpace: "pre-wrap", color: aiText ? "#111" : "#999" }}>
                {aiText || "No AI answer yet. Click “Generate All Answers (Async)” then refresh project info."}
              </div>
            </div>

            <div style={{ marginTop: 12, display: "grid", gap: 10 }}>
              <label style={{ display: "grid", gap: 6 }}>
                <span style={{ fontSize: 12, fontWeight: 700 }}>Review Status</span>
                <select
                  value={statusValue}
                  onChange={(e) =>
                    setDraftStatus((p) => ({ ...p, [q.question_id]: e.target.value as UpdateAnswerStatus }))
                  }
                  style={{ padding: 10, border: "1px solid #ddd", borderRadius: 8 }}
                >
                  {STATUSES.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </label>

              <label style={{ display: "grid", gap: 6 }}>
                <span style={{ fontSize: 12, fontWeight: 700 }}>Manual Answer (editable)</span>
                <textarea
                  value={manualValue}
                  onChange={(e) => setDraftManual((p) => ({ ...p, [q.question_id]: e.target.value }))}
                  rows={4}
                  style={{ padding: 10, border: "1px solid #ddd", borderRadius: 8, resize: "vertical" }}
                />
              </label>

              <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
                <button
                  onClick={() => save(q.question_id)}
                  disabled={!!saving[q.question_id]}
                  style={{
                    padding: "10px 12px",
                    borderRadius: 10,
                    border: "1px solid #111",
                    background: saving[q.question_id] ? "#eee" : "#111",
                    color: saving[q.question_id] ? "#333" : "#fff",
                    cursor: saving[q.question_id] ? "not-allowed" : "pointer",
                    fontWeight: 600,
                  }}
                >
                  {saving[q.question_id] ? "Saving..." : "Save Review"}
                </button>

                {msg[q.question_id] && (
                  <span style={{ fontSize: 12, color: msg[q.question_id] === "Saved." ? "#2b6" : "crimson" }}>
                    {msg[q.question_id]}
                  </span>
                )}
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
