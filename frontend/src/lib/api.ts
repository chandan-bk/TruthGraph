import type {
  HealthResponse,
  Investigation,
  InvestigationHistoryResponse,
  InputType,
  VersionRole,
} from "@/types/investigation";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") ||
  "http://localhost:8000";

export interface DemoPreset {
  label: string;
  type: InputType;
  language: string;
  text: string;
  reference_text: string;
  official_domain: string;
}

export interface CreateInvestigationInput {
  type: InputType;
  language: string;
  raw_text: string;
  reference_text?: string;
  official_domain?: string;
  source_url?: string;
  use_demo_reference?: boolean;
  file?: File | null;
}

export interface VersionDraftInput {
  label: string;
  role: VersionRole;
  type: InputType;
  language: string;
  raw_text: string;
}

export interface CreateMultiVersionInput {
  versions: VersionDraftInput[];
  official_domain?: string;
  source_url?: string;
  use_demo_reference?: boolean;
}

export interface AddVersionInput {
  label: string;
  role: VersionRole;
  type: InputType;
  language: string;
  raw_text: string;
  official_domain?: string;
  source_url?: string;
  file?: File | null;
}

export interface ChallengeInput {
  claim_id?: string | null;
  challenger_note: string;
  supplied_reference_text?: string;
  supplied_source_title?: string;
  supplied_source_url?: string;
  official_domain?: string;
}

async function parseErrorMessage(res: Response): Promise<string> {
  try {
    const data = await res.json();
    if (typeof data?.detail === "string") return data.detail;
    if (Array.isArray(data?.detail)) {
      return data.detail
        .map((d: { msg?: string }) => d.msg || String(d))
        .join("; ");
    }
    return `Request failed with status ${res.status}`;
  } catch {
    return `Request failed with status ${res.status}`;
  }
}

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE}/api/health`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function fetchDemoSample(): Promise<Investigation> {
  const res = await fetch(`${API_BASE}/api/demo/sample`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function fetchDemoPresets(): Promise<Record<string, DemoPreset>> {
  const res = await fetch(`${API_BASE}/api/demo/presets`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function fetchInvestigationHistory(
  limit = 15,
  offset = 0
): Promise<InvestigationHistoryResponse> {
  const res = await fetch(
    `${API_BASE}/api/investigations?limit=${limit}&offset=${offset}`,
    { cache: "no-store" }
  );
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function createInvestigation(
  payload: CreateInvestigationInput
): Promise<Investigation> {
  const formData = new FormData();
  formData.append("type", payload.type);
  formData.append("language", payload.language);
  formData.append("raw_text", payload.raw_text);
  if (payload.reference_text) {
    formData.append("reference_text", payload.reference_text);
  }
  if (payload.official_domain) {
    formData.append("official_domain", payload.official_domain);
  }
  if (payload.source_url) {
    formData.append("source_url", payload.source_url);
  }
  formData.append(
    "use_demo_reference",
    payload.use_demo_reference ? "true" : "false"
  );
  if (payload.file) {
    formData.append("file", payload.file);
  }

  const res = await fetch(`${API_BASE}/api/investigations`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function createMultiVersionInvestigation(
  payload: CreateMultiVersionInput
): Promise<Investigation> {
  const res = await fetch(`${API_BASE}/api/investigations/multi`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function addInvestigationVersion(
  investigationId: string,
  payload: AddVersionInput
): Promise<Investigation> {
  const formData = new FormData();
  formData.append("label", payload.label);
  formData.append("role", payload.role);
  formData.append("type", payload.type);
  formData.append("language", payload.language);
  formData.append("raw_text", payload.raw_text);
  if (payload.official_domain) {
    formData.append("official_domain", payload.official_domain);
  }
  if (payload.source_url) {
    formData.append("source_url", payload.source_url);
  }
  if (payload.file) {
    formData.append("file", payload.file);
  }

  const res = await fetch(
    `${API_BASE}/api/investigations/${encodeURIComponent(investigationId)}/versions`,
    {
      method: "POST",
      body: formData,
    }
  );
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function fetchInvestigation(
  investigationId: string
): Promise<Investigation> {
  const res = await fetch(
    `${API_BASE}/api/investigations/${encodeURIComponent(investigationId)}`,
    { cache: "no-store" }
  );
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}

export async function submitChallenge(
  investigationId: string,
  payload: ChallengeInput
): Promise<Investigation> {
  const res = await fetch(
    `${API_BASE}/api/investigations/${encodeURIComponent(investigationId)}/challenge`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }
  );
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return res.json();
}
