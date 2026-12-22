export interface DemoStep {
  label: string;
  tool: string;
  params: Record<string, unknown>;
}

export interface DemoDraft {
  name: string;
  description: string;
  sample?: string;
  input_path?: string;
  steps: DemoStep[];
}

export interface Demo extends DemoDraft {
  id: string;
  builtin: boolean;
  error?: string;
}

export interface DemoList {
  demos: Demo[];
  samples: string[];
  saved_dir: string;
}

export interface DemoRun {
  run_id: string;
  demo: Demo;
  output_dir: string;
  image: string;
}

export interface StepResult {
  index: number;
  success: boolean;
  error: string | null;
  result: Record<string, unknown>;
  before: string | null;
  after: string | null;
  seconds: number;
}

export interface ToolInfo {
  name: string;
  inputSchema: { properties?: Record<string, { description?: string }>; required?: string[] };
}

/** Send a request and return the JSON answer. Throws with the reason the server gives. */
async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await fetch(path, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const answer = await response.json().catch(() => null);
  if (!response.ok || !answer) {
    throw new Error(answer?.error || `The server answered with HTTP ${response.status}`);
  }
  return answer as T;
}

const at = (id: string) => `/api/demos/${encodeURIComponent(id)}`;

export const demosApi = {
  list: () => request<DemoList>("GET", "/api/demos"),
  tools: () => request<{ tools: ToolInfo[] }>("GET", "/api/tools"),
  save: (draft: DemoDraft, id?: string) =>
    request<{ demo: Demo }>(id ? "PUT" : "POST", id ? at(id) : "/api/demos", draft),
  duplicate: (id: string) => request<{ demo: Demo }>("POST", `${at(id)}/duplicate`),
  remove: (id: string) => request("DELETE", at(id)),
  start: (id: string) => request<DemoRun>("POST", "/api/demos/runs", { demo_id: id }),
  step: (runId: string, index: number) => request<StepResult>("POST", `/api/demos/runs/${runId}/step`, { index }),
  sendToDepot: (runId: string) => request<{ filename: string }>("POST", `/api/demos/runs/${runId}/depot`),
  resultUrl: (runId: string) => `/api/demos/runs/${runId}/result`,
  sampleUrl: (name: string) => `/api/demos/samples/${encodeURIComponent(name)}`,
};
