const API_BASE = "http://127.0.0.1:8000";

export type RequestStatus = "QUEUED" | "RUNNING" | "SUCCEEDED" | "FAILED";

export type RequestInfo = {
  request_id: string;
  status: RequestStatus;
  created_at: string;
  updated_at: string;
  result?: any;
  error?: string | null;
};

export type CreateProjectPayload = {
  name: string;
  questionnaire_uri: string;
  scope: "ALL_DOCS" | "SELECTED_DOCS";
  config: Record<string, any>;
};

export type IndexDocumentPayload = {
  filename: string;
  storage_uri: string;
  mime_type: string;
};

export type GenerateAllAnswersPayload = {
  project_id: string;
};

export type GenerateSingleAnswerPayload = {
  project_id: string;
  question_id: string;
};

export type AnswerResponse = {
  answer: {
    answer_id: string;
    project_id: string;
    question_id: string;
    ai_answer_text: string;
    ai_is_answerable: boolean;
    ai_confidence: number;
    ai_citations: any[];
    status: string;
    manual_answer_text?: string | null;
    manual_citations?: any[] | null;
    version: number;
    stale: boolean;
  };
};

async function http<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });

  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${res.status} ${res.statusText} - ${text}`);
  }
  return (await res.json()) as T;
}

export async function createProjectAsync(payload: CreateProjectPayload): Promise<{ request_id: string }> {
  return http<{ request_id: string }>("/create-project-async", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function indexDocumentAsync(payload: IndexDocumentPayload): Promise<{ request_id: string }> {
  return http<{ request_id: string }>("/index-document-async", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getRequestStatus(requestId: string): Promise<RequestInfo> {
  const q = new URLSearchParams({ request_id: requestId }).toString();
  return http<RequestInfo>(`/get-request-status?${q}`);
}

export async function getProjectInfo(projectId: string): Promise<any> {
  const q = new URLSearchParams({ project_id: projectId }).toString();
  return http<any>(`/get-project-info?${q}`);
}

export async function getProjectStatus(projectId: string): Promise<any> {
  const q = new URLSearchParams({ project_id: projectId }).toString();
  return http<any>(`/get-project-status?${q}`);
}

export async function generateAllAnswers(payload: GenerateAllAnswersPayload): Promise<{ request_id: string }> {
  return http<{ request_id: string }>("/generate-all-answers", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function generateSingleAnswer(payload: GenerateSingleAnswerPayload): Promise<AnswerResponse> {
  return http<AnswerResponse>("/generate-single-answer", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export type ProjectInfoResponse = {
  project: {
    project_id: string;
    name: string;
    questionnaire_uri: string;
    scope?: "ALL_DOCS" | "SELECTED_DOCS";
    status?: "ACTIVE" | "OUTDATED" | "PROCESSING";
    outdated_reason?: string | null;

    questions?: Array<{
      question_id: string;
      order: number;
      text: string;
    }>;

    answers?: Array<{
      question_id: string;
      ai_answer_text?: string;
      ai_is_answerable?: boolean;
      ai_confidence?: number;
      ai_citations?: any[];
      status?: string;
      manual_answer_text?: string | null;
      manual_citations?: any[] | null;
    }>;
  };
};



export type UpdateAnswerPayload = {
  project_id: string;
  question_id: string;
  status: "CONFIRMED" | "REJECTED" | "MANUAL_UPDATED" | "MISSING_DATA";
  manual_answer_text?: string | null;
  manual_citations?: any[] | null;

};

export async function updateAnswer(payload: UpdateAnswerPayload): Promise<{ ok: boolean }> {
  return http<{ ok: boolean }>("/update-answer", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}


export type ProjectStatusResponse = {
  project_id: string;
  status: "ACTIVE" | "OUTDATED" | "PROCESSING";
  outdated_reason?: string | null;
};
