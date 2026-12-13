"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import {
  AlertCircle,
  Check,
  Crop,
  LoaderCircle,
  Maximize2,
  Pause,
  Play,
  Scissors,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { apiUrl } from "@/lib/api";
import type { Candidate, CropMode } from "@/lib/types";

interface TrimSheetProps {
  candidate: Candidate | null;
  open: boolean;
  busy: boolean;
  onClose: () => void;
  onSubmit: (payload: {
    candidate: Candidate;
    start: number;
    duration: number;
    cropMode: CropMode;
    caption: string;
  }) => void;
}

const MIN_GAP = 1;
const MAX_GAP = 5;

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value));
}

function formatSeconds(value: number) {
  return `${value.toFixed(1)}s`;
}

export default function TrimSheet({ candidate, open, busy, onClose, onSubmit }: TrimSheetProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [start, setStart] = useState(0);
  const [end, setEnd] = useState(3);
  const [caption, setCaption] = useState("");
  const [cropMode, setCropMode] = useState<CropMode>("center_crop");
  const [muted, setMuted] = useState(true);
  const [playing, setPlaying] = useState(false);
  const [previewError, setPreviewError] = useState(false);
  const [videoReady, setVideoReady] = useState(false);
  const [metaDuration, setMetaDuration] = useState<number | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const maxRange = useMemo(() => {
    if (!candidate) return 10;
    const allowed = Math.min(
      metaDuration ?? candidate.preview_duration_sec ?? candidate.duration_sec,
      candidate.duration_sec,
      15,
    );
    return Math.max(1.1, Number(allowed.toFixed(2)));
  }, [candidate, metaDuration]);

  useEffect(() => {
    if (!open || !candidate) return;
    const initialMax = Math.max(
      1.1,
      Math.min(candidate.preview_duration_sec ?? candidate.duration_sec, candidate.duration_sec, 15),
    );
    const nextStart = clamp(candidate.suggested_start_sec, 0, Math.max(0, initialMax - MIN_GAP));
    const nextEnd = clamp(candidate.suggested_end_sec, nextStart + MIN_GAP, Math.min(initialMax, nextStart + MAX_GAP));
    setStart(Number(nextStart.toFixed(2)));
    setEnd(Number(nextEnd.toFixed(2)));
    setCaption("");
    setCropMode("center_crop");
    setMuted(true);
    setPlaying(false);
    setPreviewError(false);
    setVideoReady(false);
    setMetaDuration(null);
    setSubmitError(null);
  }, [candidate, open]);

  useEffect(() => {
    if (!open) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !busy) onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = previous;
      window.removeEventListener("keydown", onKey);
    };
  }, [open, busy, onClose]);

  useEffect(() => {
    const video = videoRef.current;
    if (!video) return;
    video.muted = muted;
  }, [muted]);

  useEffect(() => {
    const video = videoRef.current;
    if (!video) return;
    if (video.currentTime < start || video.currentTime > end) {
      video.currentTime = start;
    }
  }, [start, end]);

  useEffect(() => {
    if (metaDuration === null) return;
    if (end > metaDuration) {
      const nextEnd = Math.max(MIN_GAP, metaDuration);
      setEnd(Number(nextEnd.toFixed(2)));
      setStart(Number(clamp(start, 0, Math.max(0, nextEnd - MIN_GAP)).toFixed(2)));
    } else if (start > Math.max(0, metaDuration - MIN_GAP)) {
      setStart(Number(Math.max(0, metaDuration - MIN_GAP).toFixed(2)));
    }
  }, [metaDuration, end, start]);

  if (!candidate) return null;

  const duration = Math.min(MAX_GAP, Math.max(MIN_GAP, end - start));
  const startPercent = (start / maxRange) * 100;
  const endPercent = (end / maxRange) * 100;
  const selectedPercent = Math.max(0, endPercent - startPercent);

  const togglePlayback = async () => {
    const video = videoRef.current;
    if (!video) return;
    if (video.paused) {
      if (video.currentTime < start || video.currentTime >= end) video.currentTime = start;
      try {
        await video.play();
        setPlaying(true);
      } catch {
        setPreviewError(true);
      }
    } else {
      video.pause();
      setPlaying(false);
    }
  };

  const changeStart = (value: number) => {
    const next = clamp(value, 0, Math.max(0, end - MIN_GAP));
    setStart(Number(next.toFixed(2)));
    if (end - next > MAX_GAP) setEnd(Number((next + MAX_GAP).toFixed(2)));
  };

  const changeEnd = (value: number) => {
    const next = clamp(value, start + MIN_GAP, maxRange);
    setEnd(Number(next.toFixed(2)));
    if (next - start > MAX_GAP) setStart(Number((next - MAX_GAP).toFixed(2)));
  };

  const handleSubmit = () => {
    setSubmitError(null);
    if (!candidate.source_url) {
      setSubmitError("這個片段缺少來源資訊，請重新搜尋。");
      return;
    }
    onSubmit({
      candidate,
      start: Number(start.toFixed(2)),
      duration: Number(duration.toFixed(2)),
      cropMode,
      caption: caption.trim(),
    });
  };

  return (
    <div
      inert={!open}
      className={`fixed inset-0 z-50 transition ${open ? "pointer-events-auto" : "pointer-events-none"}`}
      aria-hidden={!open}
    >
      <button
        type="button"
        onClick={() => !busy && onClose()}
        className={`absolute inset-0 bg-black/70 backdrop-blur-[3px] transition-opacity duration-300 ${
          open ? "opacity-100" : "opacity-0"
        }`}
        aria-label="關閉剪輯器"
      />
      <section
        role="dialog"
        aria-modal="true"
        aria-label="剪輯片段"
        data-testid="trim-sheet"
        className={`absolute bottom-0 left-1/2 flex max-h-[94dvh] w-full max-w-[480px] -translate-x-1/2 flex-col overflow-hidden rounded-t-[30px] border border-b-0 border-white/[0.1] bg-[#0d110d] shadow-[0_-30px_100px_rgba(0,0,0,.7)] transition-transform duration-300 ${
          open ? "translate-y-0" : "translate-y-full"
        }`}
      >
        <div className="flex shrink-0 items-center justify-between border-b border-white/[0.06] bg-[#0d110d]/95 px-4 py-3">
          <div className="flex min-w-0 items-center gap-2.5">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-acid/10 text-acid">
              <Scissors className="h-4 w-4" />
            </span>
            <div className="min-w-0">
              <p className="label-mono text-cream/30">trim to 1–5 sec</p>
              <p className="mt-0.5 truncate text-[12px] font-semibold text-cream/75">{candidate.title}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={busy}
            className="focus-lime ml-2 flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-white/10 bg-white/[0.04] text-cream/60 transition hover:text-cream disabled:opacity-30"
            aria-label="關閉"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 pb-4">
        <div className="mx-auto mt-3 w-full max-w-[330px]">
          <div className="relative aspect-square overflow-hidden rounded-[22px] border border-white/10 bg-black">
            <video
              ref={videoRef}
              src={apiUrl(candidate.preview_url)}
              poster={apiUrl(candidate.thumbnail_url)}
              playsInline
              preload="metadata"
              muted={muted}
              className="h-full w-full object-cover"
              onLoadedMetadata={(event) => {
                const value = event.currentTarget.duration;
                if (Number.isFinite(value) && value > 0.5) {
                  setMetaDuration(Math.min(value, candidate.duration_sec));
                }
              }}
              onLoadedData={() => setVideoReady(true)}
              onCanPlay={() => setVideoReady(true)}
              onTimeUpdate={(event) => {
                if (event.currentTarget.currentTime >= end) {
                  event.currentTarget.currentTime = start;
                }
              }}
              onEnded={() => setPlaying(false)}
              onError={() => {
                setPreviewError(true);
                setVideoReady(false);
              }}
              onClick={togglePlayback}
            />
            <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-black/40 via-transparent to-black/15" />

            {!videoReady && !previewError && (
              <div className="absolute inset-0 z-10 flex flex-col items-center justify-center gap-3 bg-[#0a0d0a]">
                <LoaderCircle className="h-6 w-6 animate-spin text-acid" />
                <span className="text-[10px] font-semibold text-cream/45">正在載入片段預覽…</span>
              </div>
            )}

            <button
              type="button"
              onClick={togglePlayback}
              className={`focus-lime absolute inset-0 flex items-center justify-center ${
                videoReady ? "" : "pointer-events-none opacity-0"
              }`}
              aria-label={playing ? "暫停預覽" : "播放預覽"}
            >
              {!playing && (
                <span className="flex h-14 w-14 items-center justify-center rounded-full border border-white/20 bg-black/45 text-cream shadow-xl backdrop-blur-md">
                  {previewError ? <AlertCircle className="h-5 w-5" /> : <Play className="ml-1 h-5 w-5 fill-current" />}
                </span>
              )}
            </button>

            <div className="absolute bottom-2.5 left-2.5 flex items-center gap-1.5">
              <span className="rounded-full border border-white/10 bg-black/55 px-2 py-1 font-mono text-[9px] text-cream/70 backdrop-blur">
                {formatSeconds(start)} → {formatSeconds(end)}
              </span>
              <span className="rounded-full border border-acid/20 bg-acid/15 px-2 py-1 font-mono text-[9px] font-bold text-acid backdrop-blur">
                {formatSeconds(duration)}
              </span>
            </div>
            <button
              type="button"
              onClick={(event) => {
                event.stopPropagation();
                setMuted((value) => !value);
              }}
              className="focus-lime absolute bottom-2.5 right-2.5 flex h-8 w-8 items-center justify-center rounded-full border border-white/10 bg-black/55 text-cream/80 backdrop-blur"
              aria-label={muted ? "開啟預覽聲音" : "靜音預覽"}
            >
              {muted ? <VolumeX className="h-3.5 w-3.5" /> : <Volume2 className="h-3.5 w-3.5" />}
            </button>
            {playing && (
              <button
                type="button"
                onClick={togglePlayback}
                className="absolute right-2.5 top-2.5 flex h-8 w-8 items-center justify-center rounded-full border border-white/10 bg-black/45 text-cream/80 backdrop-blur"
                aria-label="暫停"
              >
                <Pause className="h-3.5 w-3.5 fill-current" />
              </button>
            )}
          </div>
          {previewError && (
            <p className="mt-2 flex items-start gap-1.5 text-[10px] leading-4 text-coral/80">
              <AlertCircle className="mt-0.5 h-3 w-3 shrink-0" />
              預覽載入失敗，仍可直接製作；伺服器會重新取得片段。
            </p>
          )}
        </div>

        <div className="mt-4">
          <div className="flex items-center justify-between">
            <span className="label-mono text-cream/35">選擇精彩片段</span>
            <span className="font-mono text-[10px] text-cream/35">
              {formatSeconds(start)} – {formatSeconds(end)}
            </span>
          </div>
          <div className="mt-3 rounded-2xl border border-white/[0.07] bg-white/[0.025] p-3.5">
            <div className="relative h-9 select-none">
              <div className="absolute inset-x-0 top-[17px] h-1.5 rounded-full bg-white/10" />
              <div
                className="absolute top-[17px] h-1.5 rounded-full bg-acid/25"
                style={{ left: `${startPercent}%`, width: `${selectedPercent}%` }}
              />
              <div
                className="absolute top-[13px] h-[25px] rounded-[10px] border border-acid/70 bg-acid/20"
                style={{ left: `${startPercent}%`, width: `${selectedPercent}%` }}
              />
              <input
                type="range"
                min={0}
                max={maxRange}
                step={0.1}
                value={start}
                onChange={(event) => changeStart(Number(event.target.value))}
                className="trim-range"
                aria-label="片段開始時間"
              />
              <input
                type="range"
                min={0}
                max={maxRange}
                step={0.1}
                value={end}
                onChange={(event) => changeEnd(Number(event.target.value))}
                className="trim-range"
                aria-label="片段結束時間"
              />
            </div>
            <div className="mt-1 flex items-center justify-between border-t border-white/[0.05] pt-2 font-mono text-[8px] text-cream/25">
              <span>0.0s</span>
              <span>{formatSeconds(maxRange / 2)}</span>
              <span>{formatSeconds(maxRange)}</span>
            </div>
          </div>
          <p className="mt-2 flex items-center gap-1.5 text-[9px] text-cream/30">
            <Maximize2 className="h-2.5 w-2.5" />
            拖動兩側把手，選擇 1–5 秒。目前可預覽 0–{formatSeconds(maxRange)}。
          </p>
        </div>

        <div className="mt-4">
          <div className="flex items-center justify-between">
            <label htmlFor="clip-caption" className="label-mono text-cream/35">
              加一句字幕 <span className="normal-case tracking-normal text-cream/20">（可選）</span>
            </label>
            <span className="font-mono text-[9px] text-cream/25">{caption.length}/24</span>
          </div>
          <input
            id="clip-caption"
            value={caption}
            maxLength={24}
            onChange={(event) => setCaption(event.target.value)}
            placeholder="例：我真的謝了"
            className="mt-2 w-full rounded-xl border border-white/[0.09] bg-white/[0.035] px-3.5 py-3 text-[13px] text-cream outline-none transition placeholder:text-cream/25 focus:border-acid/40"
          />
        </div>

        <div className="mt-4">
          <span className="label-mono text-cream/35">畫面處理</span>
          <div className="mt-2 grid grid-cols-2 gap-2">
            <CropOption
              active={cropMode === "center_crop"}
              icon={<Crop className="h-4 w-4" />}
              title="填滿裁切"
              note="主體更大"
              onClick={() => setCropMode("center_crop")}
            />
            <CropOption
              active={cropMode === "fit_pad"}
              icon={<Maximize2 className="h-4 w-4" />}
              title="完整保留"
              note="模糊補邊"
              onClick={() => setCropMode("fit_pad")}
            />
          </div>
        </div>
        </div>

        <div className="shrink-0 border-t border-white/[0.07] bg-[#0d110d] px-4 pb-[max(16px,env(safe-area-inset-bottom))] pt-3">
          {submitError && (
            <p className="mb-2 flex items-center gap-1.5 text-[11px] text-coral">
              <AlertCircle className="h-3.5 w-3.5" />
              {submitError}
            </p>
          )}
          <button
            type="button"
            onClick={handleSubmit}
            disabled={busy}
            className="focus-lime flex w-full items-center justify-between rounded-[18px] bg-acid px-5 py-4 text-left text-ink shadow-acid transition active:scale-[0.99] disabled:opacity-60"
          >
            <span>
              <span className="block text-[14px] font-black tracking-[-0.02em]">製作成有聲貼圖</span>
              <span className="mt-0.5 block text-[10px] font-semibold text-ink/55">
                {formatSeconds(duration)} · 512×512 · 自動壓縮
              </span>
            </span>
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-ink text-acid">
              {busy ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <Check className="h-4 w-4" strokeWidth={2.5} />}
            </span>
          </button>
        </div>
      </section>
    </div>
  );
}

function CropOption({
  active,
  icon,
  title,
  note,
  onClick,
}: {
  active: boolean;
  icon: ReactNode;
  title: string;
  note: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`focus-lime flex items-center gap-2.5 rounded-xl border px-3 py-2.5 text-left transition ${
        active ? "border-acid/45 bg-acid/10 text-cream" : "border-white/[0.08] bg-white/[0.025] text-cream/55"
      }`}
    >
      <span className={active ? "text-acid" : "text-cream/30"}>{icon}</span>
      <span>
        <span className="block text-[11px] font-semibold">{title}</span>
        <span className="mt-0.5 block text-[9px] text-cream/30">{note}</span>
      </span>
    </button>
  );
}
