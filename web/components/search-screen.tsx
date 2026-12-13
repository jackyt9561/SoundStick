"use client";

import { useState } from "react";
import {
  ArrowLeft,
  Clapperboard,
  Clock3,
  FlaskConical,
  LoaderCircle,
  Play,
  RefreshCw,
  SearchX,
  Sparkles,
  Youtube,
} from "lucide-react";
import { apiUrl } from "@/lib/api";
import type { Candidate } from "@/lib/types";

interface SearchScreenProps {
  prompt: string;
  candidates: Candidate[];
  queriesUsed: string[];
  providersUsed: string[];
  isMock: boolean;
  loading: boolean;
  error: string | null;
  onBack: () => void;
  onPick: (candidate: Candidate) => void;
  onRetry: () => void;
  onSwitchAI: () => void;
}

const PROVIDER_LABELS: Record<string, string> = {
  youtube: "YouTube",
  tenor: "Tenor",
  demo_library: "示範片庫",
};

function formatDuration(seconds: number): string {
  const rounded = Math.max(0, Math.round(seconds));
  const minutes = Math.floor(rounded / 60);
  const rest = rounded % 60;
  return `${minutes}:${rest.toString().padStart(2, "0")}`;
}

export default function SearchScreen({
  prompt,
  candidates,
  queriesUsed,
  providersUsed,
  isMock,
  loading,
  error,
  onBack,
  onPick,
  onRetry,
  onSwitchAI,
}: SearchScreenProps) {
  return (
    <main className="safe-top pb-12">
      <header className="safe-top-bar sticky top-0 z-20 border-b border-white/[0.06] bg-[#090b0a]/85 px-5 pb-3 backdrop-blur-xl">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onBack}
            className="focus-lime flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-white/10 bg-white/[0.04] text-cream/75 transition active:scale-95"
            aria-label="回到輸入"
          >
            <ArrowLeft className="h-4 w-4" />
          </button>
          <div className="min-w-0 flex-1">
            <p className="label-mono text-cream/30">web clip finder</p>
            <p className="mt-1 truncate text-[12px] font-semibold text-cream/75">{prompt}</p>
          </div>
          <span
            className={`flex h-7 items-center gap-1.5 rounded-full border px-2.5 text-[9px] font-bold uppercase tracking-[0.12em] ${
              loading
                ? "border-white/10 bg-white/[0.04] text-cream/45"
                : isMock
                ? "border-coral/25 bg-coral/10 text-[#ffad99]"
                : "border-acid/20 bg-acid/10 text-acid"
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                loading ? "animate-pulse bg-cream/40" : isMock ? "bg-coral" : "bg-acid"
              }`}
            />
            {loading ? "Searching" : isMock ? "Demo" : "Live"}
          </span>
        </div>
      </header>

      <section className="px-5 pt-5">
        <p className="label-mono text-acid/75">pick a moment</p>
        <div className="mt-2 flex items-end justify-between gap-3">
          <h1 className="text-[32px] font-black leading-[1.05] tracking-[-0.055em] text-cream">
            挑一段，
            <br />
            剪 <span className="text-acid">3 秒</span>。
          </h1>
          <div className="mb-1 flex flex-col items-end">
            <span className="font-display text-[28px] font-bold leading-none tracking-[-0.06em] text-cream/80">
              {loading ? "…" : String(candidates.length).padStart(2, "0")}
            </span>
            <span className="mt-1 text-[8px] font-bold uppercase tracking-[0.16em] text-cream/30">clips found</span>
          </div>
        </div>
        <p className="mt-3 max-w-[350px] text-[12px] leading-5 text-cream/40">
          平行搜尋 YouTube 與迷因片庫。點選片段後，挑出最有力的 1–5 秒。
        </p>

        {queriesUsed.length > 0 && (
          <div className="no-scrollbar mt-4 flex gap-2 overflow-x-auto pb-1">
            {queriesUsed.slice(0, 3).map((query) => (
              <span
                key={query}
                className="shrink-0 rounded-full border border-white/[0.08] bg-white/[0.035] px-3 py-1.5 text-[10px] text-cream/45"
              >
                {query}
              </span>
            ))}
          </div>
        )}

        <div className="mt-3 flex items-center gap-2">
          {providersUsed.map((provider) => (
            <span
              key={provider}
              className="flex items-center gap-1.5 text-[9px] font-bold uppercase tracking-[0.1em] text-cream/30"
            >
              {provider === "youtube" ? (
                <Youtube className="h-3 w-3 text-[#ff4e45]" />
              ) : provider === "tenor" ? (
                <Clapperboard className="h-3 w-3 text-[#f7a35c]" />
              ) : (
                <FlaskConical className="h-3 w-3 text-acid/70" />
              )}
              {PROVIDER_LABELS[provider] || provider}
            </span>
          ))}
          <span className="h-3 w-px bg-white/10" />
          <span className="text-[9px] text-cream/25">短片優先 · 5 分鐘內</span>
        </div>

        {isMock && (
          <div className="mt-4 flex items-start gap-2.5 rounded-2xl border border-acid/15 bg-acid/[0.055] px-3.5 py-3">
            <FlaskConical className="mt-0.5 h-3.5 w-3.5 shrink-0 text-acid/70" />
            <p className="text-[10px] leading-4 text-cream/50">
              零金鑰示範模式：目前顯示內建的動態片庫，整條剪輯與封裝流程仍是真的。
              在 <code className="text-acid/70">.env</code> 設 <code className="text-acid/70">SEARCH_MODE=live</code>{" "}
              可切換真實 YouTube 搜尋。
            </p>
          </div>
        )}
      </section>

      <section className="px-5 pt-5">
        {loading && (
          <div className="grid grid-cols-2 gap-3">
            {Array.from({ length: 6 }).map((_, index) => (
              <div
                key={index}
                className="aspect-[4/5] overflow-hidden rounded-[20px] border border-white/[0.06]"
              >
                <div className="skeleton h-full w-full" />
              </div>
            ))}
          </div>
        )}

        {!loading && error && (
          <div className="panel flex flex-col items-center rounded-[26px] px-6 py-10 text-center">
            <span className="flex h-12 w-12 items-center justify-center rounded-2xl border border-coral/20 bg-coral/10 text-coral">
              <SearchX className="h-5 w-5" />
            </span>
            <h2 className="mt-4 text-[16px] font-bold text-cream">搜尋卡住了</h2>
            <p className="mt-2 text-[12px] leading-5 text-cream/40">{error}</p>
            <button
              type="button"
              onClick={onRetry}
              className="focus-lime mt-5 flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.06] px-4 py-2.5 text-[11px] font-semibold text-cream/80"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              重新搜尋
            </button>
          </div>
        )}

        {!loading && !error && candidates.length === 0 && (
          <div className="panel flex flex-col items-center rounded-[26px] px-6 py-10 text-center">
            <span className="flex h-12 w-12 items-center justify-center rounded-2xl border border-white/10 bg-white/[0.04] text-cream/35">
              <SearchX className="h-5 w-5" />
            </span>
            <h2 className="mt-4 text-[16px] font-bold text-cream">片海無涯，這次沒撈到</h2>
            <p className="mt-2 text-[12px] leading-5 text-cream/40">換個更具體的名詞，或直接讓 AI 幫你畫一張。</p>
            <button
              type="button"
              onClick={onSwitchAI}
              className="focus-lime mt-5 flex items-center gap-2 rounded-full bg-acid px-4 py-2.5 text-[11px] font-bold text-ink"
            >
              <Sparkles className="h-3.5 w-3.5" />
              改用 AI 生成
            </button>
          </div>
        )}

        {!loading && !error && candidates.length > 0 && (
          <>
            <div className="grid grid-cols-2 gap-3">
              {candidates.map((candidate, index) => (
                <CandidateCard
                  key={candidate.id}
                  candidate={candidate}
                  index={index}
                  onClick={() => onPick(candidate)}
                />
              ))}
            </div>
            <p className="mt-5 text-center text-[9px] leading-4 text-cream/25">
              片段版權屬於原創作者。請只使用你有權使用的素材。
              <br />
              點選卡片即可開啟剪輯器預覽。
            </p>
          </>
        )}
      </section>

      {!loading && (
        <div className="px-5 pt-7">
          <button
            type="button"
            onClick={onSwitchAI}
            className="focus-lime flex w-full items-center justify-between rounded-[20px] border border-white/[0.08] bg-white/[0.03] px-4 py-3.5 text-left transition hover:bg-white/[0.05]"
          >
            <span className="flex items-center gap-3">
              <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-acid/10 text-acid">
                <Sparkles className="h-4 w-4" />
              </span>
              <span>
                <span className="block text-[12px] font-semibold text-cream/80">找不到那張？讓 AI 直接畫</span>
                <span className="mt-0.5 block text-[10px] text-cream/30">同一句話，換一條路</span>
              </span>
            </span>
            <ArrowLeft className="h-4 w-4 rotate-180 text-cream/25" />
          </button>
        </div>
      )}
    </main>
  );
}

function CandidateCard({
  candidate,
  index,
  onClick,
}: {
  candidate: Candidate;
  index: number;
  onClick: () => void;
}) {
  const [imageFailed, setImageFailed] = useState(false);
  const [imageLoaded, setImageLoaded] = useState(false);
  return (
    <button
      type="button"
      onClick={onClick}
      data-testid="candidate-card"
      className="focus-lime group relative aspect-[4/5] overflow-hidden rounded-[20px] border border-white/[0.09] bg-[#111511] text-left transition active:scale-[0.98]"
      style={{ animationDelay: `${Math.min(index, 6) * 45}ms` }}
    >
      {!imageFailed && !imageLoaded && <span className="skeleton absolute inset-0" />}
      {!imageFailed ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={apiUrl(candidate.thumbnail_url)}
          alt=""
          loading="lazy"
          onError={() => setImageFailed(true)}
          onLoad={() => setImageLoaded(true)}
          className={`absolute inset-0 h-full w-full object-cover transition duration-500 group-hover:scale-[1.04] ${
            imageLoaded ? "opacity-100" : "opacity-0"
          }`}
        />
      ) : (
        <div className="absolute inset-0 flex items-center justify-center bg-[radial-gradient(circle_at_30%_20%,rgba(200,255,77,.16),transparent_60%)]">
          <Clapperboard className="h-8 w-8 text-cream/20" />
        </div>
      )}
      <span className="absolute inset-0 bg-gradient-to-t from-black via-black/10 to-black/30" />

      <span className="absolute left-2.5 top-2.5 flex items-center gap-1 rounded-full border border-white/15 bg-black/45 px-2 py-1 text-[8px] font-bold uppercase tracking-[0.1em] text-cream/80 backdrop-blur-md">
        {candidate.source === "youtube" ? (
          <Youtube className="h-2.5 w-2.5 text-[#ff6259]" />
        ) : (
          <Sparkles className="h-2.5 w-2.5 text-acid" />
        )}
        {candidate.source === "youtube" ? "YouTube" : "Meme"}
      </span>
      <span className="absolute right-2.5 top-2.5 flex items-center gap-1 rounded-full border border-white/10 bg-black/55 px-2 py-1 font-mono text-[9px] font-semibold text-cream/80 backdrop-blur-md">
        <Clock3 className="h-2.5 w-2.5" />
        {formatDuration(candidate.duration_sec)}
      </span>

      <span className="absolute bottom-3 left-3 right-3">
        <span className="line-clamp-2 block text-[11px] font-bold leading-[1.4] tracking-[-0.01em] text-cream drop-shadow">
          {candidate.title}
        </span>
        <span className="mt-1.5 flex items-center gap-1 text-[8px] font-semibold uppercase tracking-[0.1em] text-cream/45">
          <Play className="h-2.5 w-2.5 fill-current" />
          tap to trim
        </span>
      </span>
      <span className="absolute right-3 top-1/2 flex h-9 w-9 -translate-y-1/2 items-center justify-center rounded-full border border-white/20 bg-black/35 text-cream opacity-0 backdrop-blur-md transition group-hover:opacity-100">
        <Play className="ml-0.5 h-3.5 w-3.5 fill-current" />
      </span>
    </button>
  );
}

export function SearchLoadingLabel() {
  return (
    <span className="flex items-center gap-2 text-[10px] text-cream/35">
      <LoaderCircle className="h-3 w-3 animate-spin" />
      正在搜尋全網片段…
    </span>
  );
}
