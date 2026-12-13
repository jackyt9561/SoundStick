export type Mode = "ai" | "search";
export type JobStatus = "queued" | "processing" | "completed" | "failed";
export type MotionPreset = "pop" | "zoom" | "shake";
export type CropMode = "center_crop" | "fit_pad";

export interface Plan {
  recommended_mode: "ai_generate" | "web_search";
  visual_prompt: string;
  caption_text: string;
  speech_script: string;
  sfx_keyword: string;
  search_queries: string[];
}

export interface Candidate {
  id: string;
  source: "youtube" | "meme_db";
  title: string;
  thumbnail_url: string;
  preview_url: string;
  duration_sec: number;
  suggested_start_sec: number;
  suggested_end_sec: number;
  preview_duration_sec?: number | null;
  source_url?: string | null;
  attribution?: string | null;
}

export interface SearchResponse {
  queries_used: string[];
  candidates: Candidate[];
  providers_used: string[];
  is_mock: boolean;
}

export interface JobSpec {
  width: number | null;
  height: number | null;
  fps: number;
  video_codec: string | null;
  audio_codec: string | null;
  pix_fmt: string | null;
}

export interface Job {
  job_id: string;
  status: JobStatus;
  step: string;
  progress: number;
  result_url?: string | null;
  file_size_kb?: number | null;
  duration_sec?: number | null;
  error?: string | null;
  spec?: JobSpec | null;
  caption_text?: string | null;
  source?: string | null;
  kind?: string | null;
  created_at?: string | null;
}

export interface GenerateAIInput {
  prompt: string;
  caption_text?: string | null;
  voice_style: string;
  motion_preset: MotionPreset;
  include_caption: boolean;
}

export interface GenerateClipInput {
  candidate_id: string;
  source_url: string;
  start_sec: number;
  duration_sec: number;
  crop_mode: CropMode;
  caption_text?: string | null;
}

