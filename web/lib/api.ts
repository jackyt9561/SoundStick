import type {
  Candidate,
  GenerateAIInput,
  GenerateClipInput,
  Job,
  Plan,
  SearchResponse,
} from "@/lib/types";

const API_BASE = (process.env.NEXT_PUBLIC_API_BASE_URL || "").replace(/\/$/, "");

export class ApiError extends Error {
  status: number;

  constructor(message: string, status = 0) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function apiUrl(path: string): string {
  if (/^https?:\/\//i.test(path)) return path;
  return `${API_BASE}${path.startsWith("/") ? path : `/${path}`}`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(apiUrl(path), {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers || {}),
      },
      cache: "no-store",
    });
  } catch {
    throw new ApiError(
      "連不上伺服器。若使用免費雲端後端，它可能正在喚醒，請等 30–60 秒再試。",
    );
  }
  if (!response.ok) {
    let message = `請求失敗（${response.status}）`;
    try {
      const data = await response.json();
      if (typeof data?.detail === "string") {
        message = data.detail;
      } else if (Array.isArray(data?.detail)) {
        message = data.detail.map((item: { msg?: string }) => item?.msg).filter(Boolean).join("、") || message;
      }
    } catch {
      // Keep the status-based message.
    }
    throw new ApiError(message, response.status);
  }
  return (await response.json()) as T;
}

export async function createPlan(prompt: string): Promise<Plan> {
  return request<Plan>("/api/plan", {
    method: "POST",
    body: JSON.stringify({ prompt, language: "auto" }),
  });
}

export async function generateAI(input: GenerateAIInput): Promise<{ job_id: string }> {
  return request<{ job_id: string }>("/api/generate/ai", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function searchClips(prompt: string, queries?: string[]): Promise<SearchResponse> {
  return request<SearchResponse>("/api/search/clips", {
    method: "POST",
    body: JSON.stringify({ prompt, queries, limit: 10 }),
  });
}

export async function generateFromClip(input: GenerateClipInput): Promise<{ job_id: string }> {
  return request<{ job_id: string }>("/api/generate/from-clip", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function getJob(jobId: string): Promise<Job> {
  return request<Job>(`/api/jobs/${encodeURIComponent(jobId)}`);
}

export async function fetchStickerFile(resultUrl: string): Promise<File> {
  const response = await fetch(apiUrl(resultUrl), { cache: "no-store" });
  if (!response.ok) throw new ApiError("無法讀取完成的貼圖檔案。", response.status);
  const blob = await response.blob();
  return new File([blob], "soundstick.mp4", { type: "video/mp4" });
}

export function downloadHref(resultUrl: string): string {
  return apiUrl(`${resultUrl}${resultUrl.includes("?") ? "&" : "?"}download=1`);
}

export type { Candidate };
