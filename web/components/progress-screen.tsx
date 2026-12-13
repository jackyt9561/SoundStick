"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  Check,
  Clapperboard,
  Download,
  Film,
  LoaderCircle,
  Mic2,
  PackageCheck,
  RefreshCw,
  Sparkles,
  WandSparkles,
} from "lucide-react";
import type { Job, Mode } from "@/lib/types";

const AI_STEPS = [
  { key: "planning", label: "構思腳本", note: "把一句話變成畫面與台詞", icon: Sparkles },
  { key: "image", label: "生成貼圖畫面", note: "1:1 插畫與貼圖構圖", icon: Film },
  { key: "audio", label: "合成語音音效", note: "TTS 配音 ＋ 迷因音效", icon: Mic2 },
  { key: "packaging", label: "封裝 WhatsApp 格式", note: "512×512 · H.264 · AAC", icon: PackageCheck },
] as const;

const CLIP_STEPS = [
  { key: "downloading", label: "取得網頁片段", note: "只下載需要的區段", icon: Download },
  { key: "trimming", label: "剪出精彩 3 秒", note: "避開片頭與廢話", icon: Clapperboard },
  { key: "packaging", label: "套用字幕與裁切", note: "中心裁切或模糊補邊", icon: WandSparkles },
  { key: "finalizing", label: "封裝 WhatsApp 格式", note: "壓到 480 KB 以內", icon: PackageCheck },
] as const;

interface ProgressScreenProps {
  mode: Mode;
  prompt: string;
  job: Job | null;
  jobId: string | null;
  starting: boolean;
  startError: string | null;
  connectionIssue: string | null;
  onBack: () => void;
  onRetry: () => void;
}

export default function ProgressScreen({
  mode,
  prompt,
  job,
  jobId,
  starting,
  startError,
  connectionIssue,
  onBack,
  onRetry,
}: ProgressScreenProps) {
  const steps = mode === "ai" ? AI_STEPS : CLIP_STEPS;
  const [elapsed, setElapsed] = useState(0);
  const startRef = useRef(Date.now());
  const failed = job?.status === "failed" || Boolean(startError);
  const completed = job?.status === "completed";

  useEffect(() => {
    startRef.current = Date.now();
    const timer = setInterval(() => setElapsed(Math.floor((Date.now() - startRef.current) / 1000)), 1000);
    return () => clearInterval(timer);
  }, []);

  const activeIndex = useMemo(() => {
    if (completed) return steps.length;
    if (!job) return 0;
    if (job.step === "planning") return 0;
    if (job.step === "image") return 1;
    if (job.step === "audio" || job.step === "motion") return mode === "ai" ? 2 : 0;
    if (job.step === "downloading") return 0;
    if (job.step === "trimming") return 1;
    if (job.step === "packaging") return mode === "ai" ? 3 : 2;
    if (job.step === "done") return steps.length;
    return 0;
  }, [completed, job, mode, steps.length]);

  const progress = completed ? 100 : Math.max(4, job?.progress ?? (starting ? 4 : 0));
  const errorMessage = startError || job?.error;

  return (
    <main className="safe-top safe-bottom flex min-h-dvh flex-col px-5 pb-8">
      <header className="flex items-center justify-between">
        <button
          type="button"
          onClick={onBack}
          className="focus-lime flex h-9 w-9 items-center justify-center rounded-full border border-white/10 bg-white/[0.04] text-cream/70 transition active:scale-95"
          aria-label="返回"
        >
          <ArrowLeft className="h-4 w-4" />
        </button>
        <span className="label-mono flex items-center gap-2 text-cream/35">
          <span className={`h-1.5 w-1.5 rounded-full ${failed ? "bg-coral" : "animate-pulse bg-acid"}`} />
          {failed ? "pipeline stopped" : completed ? "pipeline complete" : "pipeline running"}
        </span>
        <span className="font-mono text-[10px] text-cream/30">{elapsed.toString().padStart(2, "0")}s</span>
      </header>

      <section className="flex flex-1 flex-col items-center pt-8 text-center">
        <div className="relative mx-auto flex h-[190px] w-[190px] items-center justify-center">
          <div
            className="absolute inset-0 rounded-full opacity-90 transition-[background] duration-700"
            style={{
              background: failed
                ? "conic-gradient(#FF7A59 0deg, rgba(255,122,89,.08) 0deg)"
                : `conic-gradient(#C8FF4D ${progress * 3.6}deg, rgba(255,255,255,.065) 0deg)`,
              mask: "radial-gradient(farthest-side, transparent calc(100% - 9px), #000 calc(100% - 8px))",
              WebkitMask: "radial-gradient(farthest-side, transparent calc(100% - 9px), #000 calc(100% - 8px))",
            }}
          />
          <div className="absolute inset-[26px] rounded-full border border-white/[0.07] bg-[#0c0f0c] shadow-[inset_0_1px_0_rgba(255,255,255,.06)]" />
          <div className="absolute inset-[34px] animate-spin-slow rounded-full border border-dashed border-white/10" />

          <div className="relative flex flex-col items-center">
            {failed ? (
              <span className="flex h-14 w-14 items-center justify-center rounded-[20px] border-2 border-coral/40 bg-coral/10 text-coral">
                <AlertTriangle className="h-6 w-6" />
              </span>
            ) : (
              <>
                <span className="font-display text-[44px] font-bold leading-none tracking-[-0.08em] text-cream">
                  {progress}
                  <span className="text-[18px] text-cream/35">%</span>
                </span>
                <span className="mt-2 flex items-center gap-1.5 text-[9px] font-bold uppercase tracking-[0.16em] text-acid/80">
                  <LoaderCircle className="h-2.5 w-2.5 animate-spin" />
                  {completed ? "ready" : "cooking"}
                </span>
              </>
            )}
          </div>

          <span className="absolute -right-1 top-2 flex h-8 w-8 items-center justify-center rounded-full border border-white/10 bg-[#141914] text-acid shadow-lg">
            <Sparkles className="h-3.5 w-3.5" />
          </span>
          <span className="absolute -bottom-1 left-0 flex h-7 items-center gap-1 rounded-full border border-white/10 bg-[#141914] px-2.5 font-display text-[8px] font-bold tracking-wider text-cream/45 shadow-lg">
            <span className="h-1 w-1 rounded-full bg-acid" />
            512×512
          </span>
        </div>

        <p className="mt-7 label-mono text-cream/30">{mode === "ai" ? "ai direct generation" : "clip to sticker"}</p>
        <h1 className="mt-2 text-[26px] font-black leading-tight tracking-[-0.045em] text-cream">
          {failed ? "這次卡住了。" : completed ? "貼圖已完成。" : mode === "ai" ? "正在把你的話變成貼圖。" : "正在剪出最有力的那 3 秒。"}
        </h1>
        <p className="mt-2.5 max-w-[320px] text-[12px] leading-5 text-cream/40">
          {failed ? "可能是片段來源或 AI 供應商暫時出錯，換條路再試一次。" : "可以離開這一頁，生成會在背景繼續。完成後回來就能下載。"}
        </p>

        <div className="mt-5 w-full rounded-2xl border border-white/[0.07] bg-white/[0.03] px-4 py-3 text-left">
          <p className="label-mono text-cream/25">your line</p>
          <p className="mt-1 line-clamp-2 text-[12px] font-semibold leading-5 text-cream/65">「{prompt}」</p>
        </div>
      </section>

      <section className="mt-8">
        <div className="space-y-0">
          {steps.map((step, index) => {
            const isDone = activeIndex > index || completed;
            const isActive = !failed && activeIndex === index && !completed;
            const isFailed = Boolean(failed) && activeIndex === index;
            const Icon = step.icon;
            return (
              <div key={step.key} className="relative flex gap-3.5 pb-5 last:pb-0">
                {index < steps.length - 1 && (
                  <span
                    className={`absolute left-[17px] top-9 h-[calc(100%-20px)] w-px ${
                      isDone ? "bg-acid/40" : "bg-white/[0.08]"
                    }`}
                  />
                )}
                <span
                  className={`relative z-10 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border transition-all ${
                    isFailed
                      ? "border-coral/40 bg-coral/10 text-coral"
                      : isDone
                        ? "border-acid/40 bg-acid text-ink"
                        : isActive
                          ? "border-acid/60 bg-acid/10 text-acid shadow-[0_0_22px_rgba(200,255,77,.13)]"
                          : "border-white/[0.08] bg-white/[0.025] text-cream/25"
                  }`}
                >
                  {isFailed ? (
                    <AlertTriangle className="h-4 w-4" />
                  ) : isDone ? (
                    <Check className="h-4 w-4" strokeWidth={3} />
                  ) : isActive ? (
                    <LoaderCircle className="h-4 w-4 animate-spin" />
                  ) : (
                    <Icon className="h-4 w-4" />
                  )}
                </span>
                <div className="flex min-w-0 flex-1 items-start justify-between gap-2 pt-1.5">
                  <div>
                    <p
                      className={`text-[12px] font-semibold transition ${
                        isDone ? "text-cream/75" : isActive ? "text-cream" : "text-cream/30"
                      }`}
                    >
                      {step.label}
                    </p>
                    <p className="mt-0.5 text-[10px] text-cream/25">{step.note}</p>
                  </div>
                  {isActive && (
                    <span className="shrink-0 rounded-full bg-acid/10 px-2 py-1 font-mono text-[8px] font-bold tracking-wider text-acid/80">
                      NOW
                    </span>
                  )}
                  {isDone && <span className="font-mono text-[8px] tracking-wider text-acid/45">DONE</span>}
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {connectionIssue && !failed && (
        <p className="mt-4 text-center text-[10px] text-cream/30">{connectionIssue}，自動重試中…</p>
      )}

      {failed && (
        <section className="mt-6 rounded-[22px] border border-coral/20 bg-coral/[0.07] p-4">
          <p className="flex items-center gap-2 text-[11px] font-bold text-[#ffb5a3]">
            <AlertTriangle className="h-3.5 w-3.5" />
            錯誤原因
          </p>
          <p className="mt-2 break-words text-[10px] leading-5 text-[#ffb5a3]/70">
            {errorMessage || "未能完成封裝，請再試一次。"}
          </p>
          <div className="mt-4 grid grid-cols-2 gap-2">
            <button
              type="button"
              onClick={onRetry}
              className="focus-lime flex items-center justify-center gap-2 rounded-xl bg-coral px-3 py-2.5 text-[11px] font-bold text-ink"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              再試一次
            </button>
            <button
              type="button"
              onClick={onBack}
              className="focus-lime rounded-xl border border-white/10 bg-white/[0.04] px-3 py-2.5 text-[11px] font-semibold text-cream/70"
            >
              回到首頁
            </button>
          </div>
        </section>
      )}

      {!failed && (
        <div className="mt-6 flex items-center justify-center gap-2 text-[9px] text-cream/25">
          <span className="h-1 w-1 rounded-full bg-acid/50" />
          {jobId ? "正在即時更新進度" : "正在建立任務"}
          <span className="h-1 w-1 rounded-full bg-white/20" />
          平均 15–30 秒
        </div>
      )}
    </main>
  );
}

