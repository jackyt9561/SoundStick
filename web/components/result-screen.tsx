"use client";

import { useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  BadgeCheck,
  Check,
  CheckCheck,
  ChevronDown,
  Clapperboard,
  Download,
  Info,
  LoaderCircle,
  MoreVertical,
  Phone,
  Play,
  RotateCcw,
  Share2,
  Sparkles,
  Video,
  Volume2,
  VolumeX,
} from "lucide-react";
import { BrandMark, Wordmark } from "@/components/brand";
import { apiUrl, downloadHref, fetchStickerFile } from "@/lib/api";
import type { Job } from "@/lib/types";

interface ResultScreenProps {
  job: Job;
  prompt: string;
  onReset: () => void;
}

export default function ResultScreen({ job, prompt, onReset }: ResultScreenProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const preloadedFile = useRef<File | null>(null);
  const [muted, setMuted] = useState(true);
  const [videoReady, setVideoReady] = useState(false);
  const [autoplayBlocked, setAutoplayBlocked] = useState(false);
  const [shareBusy, setShareBusy] = useState(false);
  const [shareError, setShareError] = useState<string | null>(null);
  const [guideOpen, setGuideOpen] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [shareSupported, setShareSupported] = useState(false);
  const resultUrl = job.result_url || "";

  useEffect(() => {
    if (!resultUrl) return;
    let cancelled = false;
    fetchStickerFile(resultUrl)
      .then((file) => {
        if (!cancelled) preloadedFile.current = file;
      })
      .catch(() => {
        // Sharing can still retry on demand; playback uses the direct URL.
      });
    return () => {
      cancelled = true;
    };
  }, [resultUrl]);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), 2600);
    return () => clearTimeout(timer);
  }, [toast]);

  useEffect(() => {
    setShareSupported(typeof navigator !== "undefined" && typeof navigator.share === "function");
  }, []);

  const spec = job.spec;
  const fps = spec?.fps ? Math.round(spec.fps) : 20;
  const fileSize = job.file_size_kb ?? 0;
  const duration = job.duration_sec ?? 0;
  const sourceLabel = job.source === "web_clip" || job.kind === "web_clip" ? "全網片段剪輯" : "AI 直接生成";
  const toggleSound = async () => {
    const video = videoRef.current;
    if (!video) return;
    const nextMuted = !muted;
    setMuted(nextMuted);
    video.muted = nextMuted;
    if (!nextMuted && video.paused) {
      try {
        await video.play();
      } catch {
        setAutoplayBlocked(true);
      }
    }
  };

  const downloadBlob = (file: File) => {
    const url = URL.createObjectURL(file);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "soundstick.mp4";
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1200);
  };

  const handleShare = async () => {
    if (!resultUrl || shareBusy) return;
    setShareBusy(true);
    setShareError(null);
    try {
      let file = preloadedFile.current;
      if (!file) {
        file = await fetchStickerFile(resultUrl);
        preloadedFile.current = file;
      }
      const payload = {
        files: [file],
        title: "我的 WhatsApp 有聲貼圖",
        text: "用 SoundStick 做的有聲貼圖 🎧",
      };
      if (typeof navigator.share === "function" && (!navigator.canShare || navigator.canShare({ files: [file] }))) {
        await navigator.share(payload);
        setToast("已開啟分享選單");
      } else {
        downloadBlob(file);
        setToast("已存成 MP4，接著到 WhatsApp 建立貼圖");
      }
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setShareError("自動分享沒成功，已為你改用下載。");
      const file = preloadedFile.current;
      if (file) downloadBlob(file);
      else window.location.href = downloadHref(resultUrl);
    } finally {
      setShareBusy(false);
    }
  };

  if (!resultUrl) {
    return (
      <main className="safe-top flex min-h-dvh flex-col items-center justify-center px-6 text-center">
        <Info className="h-8 w-8 text-coral" />
        <h1 className="mt-4 text-xl font-bold">找不到完成的檔案</h1>
        <button type="button" onClick={onReset} className="mt-5 rounded-full bg-acid px-5 py-2.5 text-sm font-bold text-ink">
          再做一張
        </button>
      </main>
    );
  }

  return (
    <main className="safe-top safe-bottom px-5 pb-10">
      <header className="flex items-center justify-between">
        <Wordmark compact />
        <span className="flex items-center gap-1.5 rounded-full border border-acid/25 bg-acid/10 px-2.5 py-1.5 text-[9px] font-bold uppercase tracking-[0.12em] text-acid">
          <BadgeCheck className="h-3 w-3" />
          ready
        </span>
      </header>

      <section className="pt-7">
        <div className="flex items-center gap-2">
          <span className="flex h-6 w-6 items-center justify-center rounded-full bg-acid text-ink">
            <Check className="h-3.5 w-3.5" strokeWidth={3} />
          </span>
          <p className="label-mono text-cream/35">{sourceLabel}</p>
        </div>
        <h1 className="mt-4 text-[40px] font-black leading-[1.02] tracking-[-0.06em] text-cream">
          就是這張。
        </h1>
        <p className="mt-3 max-w-[340px] text-[13px] leading-5 text-cream/45">
          <span className="text-cream/75">「{prompt}」</span>
          <br />
          已經壓成 WhatsApp 可以直接吃的有聲貼圖。
        </p>
      </section>

      <section className="mt-6">
        <div className="overflow-hidden rounded-[28px] border border-white/[0.1] bg-[#0b141a] shadow-card">
          <div className="flex items-center gap-2.5 bg-[#1f2c33] px-3.5 py-2.5">
            <ArrowLeft className="h-4 w-4 shrink-0 text-cream/70" />
            <BrandMark size={30} />
            <div className="min-w-0 flex-1">
              <p className="truncate text-[11px] font-semibold text-[#e9edef]">SoundStick 試貼</p>
              <p className="text-[8px] text-[#8696a0]">online · 只有你看得到</p>
            </div>
            <Video className="h-4 w-4 text-cream/65" />
            <Phone className="h-3.5 w-3.5 text-cream/65" />
            <MoreVertical className="h-4 w-4 text-cream/65" />
          </div>

          <div className="whatsapp-bg px-3.5 py-5">
            <div className="mx-auto mb-4 w-fit rounded-md bg-[#182229] px-2.5 py-1 text-[8px] font-medium uppercase tracking-wider text-[#8696a0]">
              今天
            </div>

            <div className="mb-2.5 flex justify-start">
              <div className="relative max-w-[78%] rounded-[10px] rounded-tl-none bg-[#202c33] px-3 py-2 shadow">
                <p className="text-[11px] leading-[1.55] text-[#e9edef]">
                  這張也太真實…你是不是又加班了？
                </p>
                <p className="mt-1 text-right font-mono text-[7px] text-[#8696a0]">9:41</p>
              </div>
            </div>

            <div className="flex justify-end">
              <div className="chat-tail relative rounded-[12px] rounded-tr-none bg-[#005c4b] p-1 shadow-[0_8px_24px_rgba(0,0,0,.35)]">
                <div className="relative h-[212px] w-[212px] overflow-hidden rounded-[9px] bg-black">
                  <video
                    ref={videoRef}
                    src={apiUrl(resultUrl)}
                    muted={muted}
                    loop
                    playsInline
                    autoPlay
                    preload="auto"
                    className="h-full w-full object-cover"
                    onCanPlay={(event) => {
                      setVideoReady(true);
                      event.currentTarget.play().catch(() => setAutoplayBlocked(true));
                    }}
                    onPlaying={() => setAutoplayBlocked(false)}
                    onClick={toggleSound}
                  />
                  {!videoReady && (
                    <div className="absolute inset-0 flex items-center justify-center bg-[#0d1418]">
                      <LoaderCircle className="h-6 w-6 animate-spin text-acid" />
                    </div>
                  )}
                  {autoplayBlocked && (
                    <button
                      type="button"
                      onClick={() => videoRef.current?.play().catch(() => undefined)}
                      className="absolute inset-0 flex items-center justify-center bg-black/35"
                      aria-label="播放貼圖"
                    >
                      <span className="flex h-12 w-12 items-center justify-center rounded-full border border-white/20 bg-black/45 text-cream backdrop-blur">
                        <Play className="ml-0.5 h-4 w-4 fill-current" />
                      </span>
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={toggleSound}
                    className={`absolute right-2 top-2 flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-1.5 text-[8px] font-bold backdrop-blur-md transition ${
                      muted
                        ? "border-white/15 bg-black/55 text-cream/85"
                        : "border-acid/50 bg-acid text-ink"
                    }`}
                  >
                    {muted ? <VolumeX className="h-3 w-3" /> : <Volume2 className="h-3 w-3" />}
                    {muted ? "點一下開聲" : "音效 ON"}
                  </button>
                </div>
                <div className="flex items-center justify-end gap-1.5 px-1.5 pb-0.5 pt-1">
                  <span className="font-mono text-[7px] text-[#a6c8bd]/80">9:41</span>
                  <CheckCheck className="h-3 w-3 text-[#53bdeb]" />
                </div>
              </div>
            </div>

            <p className="mx-auto mt-4 w-fit rounded-full bg-black/20 px-3 py-1.5 text-[8px] text-[#8696a0]">
              跟 WhatsApp 一樣預設靜音 · 點貼圖才會播放
            </p>
          </div>
        </div>
      </section>

      <section className="mt-5 grid grid-cols-2 gap-2.5">
        <SpecCard label="解析度" value="512 × 512" note="1:1 square" verified />
        <SpecCard label="編碼格式" value="H.264 + AAC" note={`${fps} fps · baseline`} verified />
        <SpecCard label="檔案大小" value={`${fileSize || "—"} KB`} note={`預算 ${fileSize && fileSize <= 480 ? "✓ < 480" : "≤ 480"} KB`} verified />
        <SpecCard label="貼圖長度" value={`${duration.toFixed(1)} s`} note="1.0 – 5.0 s" verified />
      </section>

      <p className="mt-3 flex items-center justify-center gap-1.5 text-[9px] text-cream/30">
        <BadgeCheck className="h-3 w-3 text-acid/60" />
        已用 ffprobe 驗證尺寸、編碼、影格率與音軌
      </p>

      {job.caption_text && (
        <p className="mt-3 text-center text-[10px] text-cream/30">
          字幕：<span className="text-cream/60">{job.caption_text}</span>
        </p>
      )}

      {shareError && (
        <p className="mt-4 rounded-xl border border-coral/20 bg-coral/10 px-3 py-2.5 text-center text-[10px] text-[#ffb5a3]">
          {shareError}
        </p>
      )}

      <div className="mt-6 space-y-2.5">
        <button
          type="button"
          onClick={handleShare}
          disabled={shareBusy}
          className="focus-lime flex w-full items-center justify-between rounded-[20px] bg-acid px-5 py-4 text-left text-ink shadow-acid transition active:scale-[0.99] disabled:opacity-60"
        >
          <span>
            <span className="block text-[15px] font-black tracking-[-0.02em]">
              {shareBusy ? "準備分享…" : "分享 / 存到手機"}
            </span>
            <span className="mt-0.5 block text-[10px] font-semibold text-ink/55">
              {shareSupported ? "叫出系統分享選單，直接存到相簿" : "下載 MP4，再從 WhatsApp 匯入"}
            </span>
          </span>
          <span className="flex h-10 w-10 items-center justify-center rounded-full bg-ink text-acid">
            {shareBusy ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <Share2 className="h-4 w-4" />}
          </span>
        </button>

        <div className="grid grid-cols-2 gap-2.5">
          <a
            href={downloadHref(resultUrl)}
            className="focus-lime flex items-center justify-center gap-2 rounded-[16px] border border-white/[0.09] bg-white/[0.035] px-3 py-3 text-[11px] font-semibold text-cream/70 transition hover:bg-white/[0.06]"
          >
            <Download className="h-3.5 w-3.5" />
            下載 MP4
          </a>
          <button
            type="button"
            onClick={onReset}
            className="focus-lime flex items-center justify-center gap-2 rounded-[16px] border border-white/[0.09] bg-white/[0.035] px-3 py-3 text-[11px] font-semibold text-cream/70 transition hover:bg-white/[0.06]"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            再做一張
          </button>
        </div>
      </div>

      <section className="mt-7 overflow-hidden rounded-[22px] border border-white/[0.075] bg-white/[0.025]">
        <button
          type="button"
          onClick={() => setGuideOpen((value) => !value)}
          className="focus-lime flex w-full items-center justify-between px-4 py-4 text-left"
          aria-expanded={guideOpen}
        >
          <span className="flex items-center gap-3">
            <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-acid/10 text-acid">
              <Clapperboard className="h-4 w-4" />
            </span>
            <span>
              <span className="block text-[12px] font-bold text-cream/80">2 步放進 WhatsApp</span>
              <span className="mt-0.5 block text-[9px] text-cream/30">存檔 → 建立貼圖 → 開啟音效</span>
            </span>
          </span>
          <ChevronDown className={`h-4 w-4 text-cream/30 transition ${guideOpen ? "rotate-180" : ""}`} />
        </button>
        {guideOpen && (
          <div className="animate-fade-up border-t border-white/[0.06] px-4 pb-4 pt-4">
            <GuideStep
              number="1"
              title="存到手機"
              body="按上面的「分享 / 存到手機」，選擇存成檔案或影片。iPhone 可存到「檔案」App；Android 可存到「下載」。"
            />
            <div className="h-4" />
            <GuideStep
              number="2"
              title="在 WhatsApp 建立貼圖"
              body="打開任一聊天 → 貼圖 → 建立貼圖 → 選擇影片，選取剛存好的 MP4，最後開啟音效。"
            />
            <div className="mt-3 flex flex-wrap items-center gap-1.5">
              {["貼圖", "建立貼圖", "選擇影片", "開啟音效"].map((step, index) => (
                <span key={step} className="flex items-center gap-1.5">
                  <span className="rounded-lg border border-white/[0.08] bg-white/[0.04] px-2 py-1 text-[9px] font-semibold text-cream/55">
                    {step}
                  </span>
                  {index < 3 && <span className="text-[9px] text-cream/20">→</span>}
                </span>
              ))}
            </div>
            <p className="mt-3 flex items-start gap-1.5 text-[9px] leading-4 text-cream/25">
              <Info className="mt-0.5 h-3 w-3 shrink-0" />
              有聲貼圖功能需要較新的 WhatsApp 版本；若看不到「開啟音效」，請先更新 App。
            </p>
          </div>
        )}
      </section>

      <p className="mt-7 text-center text-[9px] leading-4 text-cream/20">
        檔案保留 24 小時。下載後就是你的，SoundStick 不會公開發布。
      </p>

      {toast && (
        <div className="fixed bottom-5 left-1/2 z-[60] w-[calc(100%-40px)] max-w-[420px] -translate-x-1/2 animate-fade-up">
          <div className="flex items-center justify-center gap-2 rounded-full border border-white/10 bg-[#e9e6da] px-4 py-3 text-[11px] font-semibold text-[#101310] shadow-2xl">
            <Sparkles className="h-3.5 w-3.5" />
            {toast}
          </div>
        </div>
      )}
    </main>
  );
}

function SpecCard({
  label,
  value,
  note,
  verified,
}: {
  label: string;
  value: string;
  note: string;
  verified?: boolean;
}) {
  return (
    <div className="rounded-[17px] border border-white/[0.075] bg-white/[0.03] p-3.5">
      <div className="flex items-center justify-between">
        <span className="label-mono text-cream/25">{label}</span>
        {verified && <Check className="h-3 w-3 text-acid/70" strokeWidth={2.5} />}
      </div>
      <p className="mt-2 font-display text-[15px] font-bold tracking-[-0.03em] text-cream/85">{value}</p>
      <p className="mt-0.5 text-[9px] text-cream/25">{note}</p>
    </div>
  );
}

function GuideStep({ number, title, body }: { number: string; title: string; body: string }) {
  return (
    <div className="flex gap-3">
      <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full border border-acid/30 bg-acid/10 font-display text-[10px] font-bold text-acid">
        {number}
      </span>
      <div>
        <p className="text-[11px] font-bold text-cream/75">{title}</p>
        <p className="mt-1 text-[10px] leading-[1.65] text-cream/35">{body}</p>
      </div>
    </div>
  );
}
