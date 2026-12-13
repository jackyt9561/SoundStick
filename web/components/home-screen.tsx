"use client";

import { useState } from "react";
import type { ReactElement, ReactNode } from "react";
import {
  AlertCircle,
  ArrowUpRight,
  ChevronDown,
  Clapperboard,
  LoaderCircle,
  Mic2,
  Search,
  SlidersHorizontal,
  Sparkles,
  Waves,
  Zap,
} from "lucide-react";
import { StickerDoodle, Wordmark } from "@/components/brand";
import type { Mode, MotionPreset } from "@/lib/types";

const EXAMPLES = ["老闆又叫我加班了", "我真的謝了", "今天不想努力了", "再睡五分鐘"];

const VOICES = [
  { key: "cute", label: "可愛" },
  { key: "drama", label: "綜藝" },
  { key: "deadpan", label: "冷面" },
];

const MOTIONS: { key: MotionPreset; label: string }[] = [
  { key: "pop", label: "彈跳" },
  { key: "zoom", label: "推進" },
  { key: "shake", label: "震動" },
];

interface HomeScreenProps {
  prompt: string;
  mode: Mode;
  caption: string;
  voiceStyle: string;
  motionPreset: MotionPreset;
  includeCaption: boolean;
  busy: boolean;
  error: string | null;
  onPromptChange: (value: string) => void;
  onModeChange: (value: Mode) => void;
  onCaptionChange: (value: string) => void;
  onVoiceChange: (value: string) => void;
  onMotionChange: (value: MotionPreset) => void;
  onIncludeCaptionChange: (value: boolean) => void;
  onSubmit: () => void;
}

export default function HomeScreen({
  prompt,
  mode,
  caption,
  voiceStyle,
  motionPreset,
  includeCaption,
  busy,
  error,
  onPromptChange,
  onModeChange,
  onCaptionChange,
  onVoiceChange,
  onMotionChange,
  onIncludeCaptionChange,
  onSubmit,
}: HomeScreenProps) {
  const [showOptions, setShowOptions] = useState(false);
  const canSubmit = prompt.trim().length > 0 && !busy;

  return (
    <main className="safe-top safe-bottom px-5 pb-12">
      <header className="flex items-center justify-between">
        <Wordmark />
        <span className="flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.035] px-3 py-1.5 text-[9px] font-bold uppercase tracking-[0.15em] text-cream/70">
          <span className="relative flex h-1.5 w-1.5">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-acid opacity-75" />
            <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-acid" />
          </span>
          AI Sticker Lab
        </span>
      </header>

      <section className="relative pb-2 pt-9">
        <p className="label-mono flex items-center gap-2 text-acid/80">
          <span className="h-px w-5 bg-acid/50" />
          one line in, one sticker out
        </p>
        <div className="relative mt-4">
          <StickerDoodle />
          <h1 className="max-w-[335px] text-[42px] font-black leading-[1.03] tracking-[-0.06em] text-cream">
            一句話，
            <br />
            變成
            <span className="relative mx-1 inline-block">
              <span className="absolute inset-x-0 bottom-1 h-2 -rotate-1 bg-acid/80" aria-hidden="true" />
              <span className="relative">會說話</span>
            </span>
            <br />
            的貼圖。
          </h1>
        </div>
        <p className="mt-5 max-w-[360px] text-[14px] leading-6 text-cream/55">
          AI 幫你畫、幫你配音，或從全網迷因海裡撈出那 3 秒。
          <span className="text-cream/85"> 不用剪片，直接傳進 WhatsApp。</span>
        </p>
      </section>

      <form
        className="mt-7"
        onSubmit={(event) => {
          event.preventDefault();
          onSubmit();
        }}
      >
        <div className="panel rounded-[28px] p-2">
          <div className="rounded-[22px] border border-white/[0.055] bg-[#0b0e0b] p-4 transition-colors focus-within:border-acid/35">
            <div className="flex items-center justify-between">
              <span className="label-mono text-cream/40">your one sentence</span>
              <span className={`font-mono text-[10px] ${prompt.length > 60 ? "text-coral" : "text-cream/30"}`}>
                {prompt.length}/280
              </span>
            </div>
            <textarea
              value={prompt}
              onChange={(event) => onPromptChange(event.target.value.slice(0, 280))}
              rows={3}
              autoFocus={false}
              className="mt-2.5 min-h-[86px] w-full bg-transparent text-[17px] font-semibold leading-7 text-cream outline-none placeholder:text-cream/25"
              placeholder="輸入一句話，例如：老闆又叫我加班了 / 我真的謝了"
              aria-label="輸入一句話"
              maxLength={280}
            />
            <div className="mt-1 flex items-center gap-2 border-t border-white/[0.06] pt-3 text-[10px] text-cream/35">
              <Sparkles className="h-3.5 w-3.5 text-acid/70" />
              越像你平常講的話，成品越好笑
            </div>
          </div>

          <div className="px-2 pb-1 pt-3.5">
            <div className="mb-2.5 flex items-center justify-between">
              <span className="text-[10px] font-semibold tracking-wide text-cream/35">試一句</span>
              {prompt && (
                <button
                  type="button"
                  onClick={() => onPromptChange("")}
                  className="focus-lime text-[10px] font-semibold text-cream/35 transition hover:text-cream"
                >
                  清除
                </button>
              )}
            </div>
            <div className="no-scrollbar -mx-1 flex gap-2 overflow-x-auto px-1 pb-1">
              {EXAMPLES.map((example) => (
                <button
                  type="button"
                  key={example}
                  onClick={() => onPromptChange(example)}
                  className={`focus-lime shrink-0 rounded-full border px-3 py-2 text-[11px] font-medium transition active:scale-[0.98] ${
                    prompt === example
                      ? "border-acid/60 bg-acid text-ink"
                      : "border-white/10 bg-white/[0.04] text-cream/65 hover:border-white/20 hover:text-cream"
                  }`}
                >
                  {example}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="mt-5 grid grid-cols-2 gap-3" role="tablist" aria-label="生成模式">
          <ModeCard
            selected={mode === "ai"}
            onClick={() => onModeChange("ai")}
            index="01"
            title="AI 直接生成"
            subtitle="畫 ＋ 配音 ＋ 動態"
            icon={<Sparkles className="h-5 w-5" strokeWidth={2.2} />}
          />
          <ModeCard
            selected={mode === "search"}
            onClick={() => onModeChange("search")}
            index="02"
            title="全網搜片挑選"
            subtitle="找梗 ＋ 剪 3 秒"
            icon={<Clapperboard className="h-5 w-5" strokeWidth={2.2} />}
          />
        </div>

        {mode === "ai" && (
          <div className="mt-3">
            <button
              type="button"
              onClick={() => setShowOptions((value) => !value)}
              className="focus-lime flex w-full items-center justify-between rounded-2xl border border-white/[0.07] bg-white/[0.025] px-4 py-3 text-left transition hover:bg-white/[0.045]"
              aria-expanded={showOptions}
            >
              <span className="flex items-center gap-2.5">
                <SlidersHorizontal className="h-4 w-4 text-acid/80" />
                <span className="text-[12px] font-semibold text-cream/70">微調字幕、聲音與動態</span>
              </span>
              <ChevronDown
                className={`h-4 w-4 text-cream/35 transition-transform ${showOptions ? "rotate-180" : ""}`}
              />
            </button>
            {showOptions && (
              <div className="mt-2 animate-fade-up rounded-2xl border border-white/[0.07] bg-[#0c0f0c] p-4">
                <div className="flex items-center justify-between">
                  <label htmlFor="caption" className="label-mono text-cream/45">
                    自訂字幕
                  </label>
                  <span className="font-mono text-[10px] text-cream/30">{caption.length}/24</span>
                </div>
                <input
                  id="caption"
                  value={caption}
                  maxLength={24}
                  onChange={(event) => onCaptionChange(event.target.value)}
                  placeholder="留空讓 AI 自己發揮"
                  className="mt-2 w-full rounded-xl border border-white/10 bg-white/[0.04] px-3.5 py-3 text-[13px] text-cream outline-none transition placeholder:text-cream/25 focus:border-acid/45"
                />
                <div className="mt-4 grid grid-cols-[1fr_auto] items-center gap-3">
                  <span className="flex items-center gap-2 text-[11px] font-semibold text-cream/55">
                    <Zap className="h-3.5 w-3.5 text-acid/70" />
                    燒字幕進貼圖
                  </span>
                  <button
                    type="button"
                    role="switch"
                    aria-checked={includeCaption}
                    onClick={() => onIncludeCaptionChange(!includeCaption)}
                    className={`relative h-6 w-11 rounded-full border transition ${
                      includeCaption ? "border-acid bg-acid" : "border-white/15 bg-white/10"
                    }`}
                  >
                    <span
                      className={`absolute top-0.5 h-[18px] w-[18px] rounded-full transition-all ${
                        includeCaption ? "left-[21px] bg-ink" : "left-0.5 bg-cream/60"
                      }`}
                    />
                    <span className="sr-only">燒字幕進貼圖</span>
                  </button>
                </div>

                <div className="mt-4 border-t border-white/[0.06] pt-4">
                  <div className="mb-2 flex items-center gap-2">
                    <Mic2 className="h-3.5 w-3.5 text-cream/35" />
                    <span className="text-[10px] font-semibold tracking-wide text-cream/35">聲音個性</span>
                  </div>
                  <div className="grid grid-cols-3 gap-2">
                    {VOICES.map((voice) => (
                      <button
                        type="button"
                        key={voice.key}
                        onClick={() => onVoiceChange(voice.key)}
                        className={`focus-lime rounded-xl border px-2 py-2 text-[11px] font-semibold transition ${
                          voiceStyle === voice.key
                            ? "border-acid/50 bg-acid/12 text-acid"
                            : "border-white/10 bg-white/[0.03] text-cream/50"
                        }`}
                      >
                        {voice.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="mt-4">
                  <div className="mb-2 flex items-center gap-2">
                    <Waves className="h-3.5 w-3.5 text-cream/35" />
                    <span className="text-[10px] font-semibold tracking-wide text-cream/35">動態節奏</span>
                  </div>
                  <div className="grid grid-cols-3 gap-2">
                    {MOTIONS.map((motion) => (
                      <button
                        type="button"
                        key={motion.key}
                        onClick={() => onMotionChange(motion.key)}
                        className={`focus-lime rounded-xl border px-2 py-2 text-[11px] font-semibold transition ${
                          motionPreset === motion.key
                            ? "border-acid/50 bg-acid/12 text-acid"
                            : "border-white/10 bg-white/[0.03] text-cream/50"
                        }`}
                      >
                        {motion.label}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {error && (
          <div className="mt-3 flex items-start gap-2.5 rounded-2xl border border-coral/25 bg-coral/10 px-4 py-3 text-[12px] leading-5 text-[#ffb5a3]">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <button
          type="submit"
          disabled={!canSubmit}
          className="focus-lime group mt-4 flex w-full items-center justify-between rounded-[20px] bg-acid px-5 py-4 text-left text-ink shadow-acid transition active:scale-[0.985] disabled:cursor-not-allowed disabled:bg-white/10 disabled:text-cream/30 disabled:shadow-none"
        >
          <span>
            <span className="block text-[15px] font-black tracking-[-0.02em]">
              {mode === "ai" ? "生成我的有聲貼圖" : "開始全網搜片"}
            </span>
            <span className={`mt-0.5 block text-[10px] font-semibold ${canSubmit ? "text-ink/55" : "text-cream/25"}`}>
              {mode === "ai" ? "大約 15–30 秒 · 自動套用 WhatsApp 規格" : "YouTube ＋ 迷因片庫 · 並行搜尋"}
            </span>
          </span>
          <span
            className={`flex h-10 w-10 items-center justify-center rounded-full transition-transform group-hover:translate-x-0.5 ${
              canSubmit ? "bg-ink text-acid" : "bg-white/10 text-cream/25"
            }`}
          >
            {busy ? (
              <LoaderCircle className="h-5 w-5 animate-spin" />
            ) : mode === "ai" ? (
              <ArrowUpRight className="h-5 w-5" strokeWidth={2.4} />
            ) : (
              <Search className="h-5 w-5" strokeWidth={2.4} />
            )}
          </span>
        </button>
      </form>

      <section className="mt-9 grid grid-cols-3 divide-x divide-white/[0.07] rounded-2xl border border-white/[0.07] bg-white/[0.025] py-4">
        <MiniFeature icon={<Sparkles />} title="AI 畫面" note="插畫・動態" />
        <MiniFeature icon={<Mic2 />} title="聲音演出" note="TTS・音效" />
        <MiniFeature icon={<Zap />} title="直接可用" note="512・MP4" />
      </section>

      <p className="mt-6 text-center text-[10px] leading-5 text-cream/25">
        為 WhatsApp 貼圖而生的 1:1 有聲 MP4。
        <br />
        SoundStick 不會替你發送任何訊息。
      </p>
    </main>
  );
}

function ModeCard({
  selected,
  onClick,
  title,
  subtitle,
  index,
  icon,
}: {
  selected: boolean;
  onClick: () => void;
  title: string;
  subtitle: string;
  index: string;
  icon: ReactNode;
}) {
  return (
    <button
      type="button"
      role="tab"
      aria-selected={selected}
      onClick={onClick}
      className={`focus-lime relative flex min-h-[132px] flex-col items-start overflow-hidden rounded-[22px] border p-4 text-left transition active:scale-[0.985] ${
        selected
          ? "border-acid bg-acid text-ink shadow-acid"
          : "border-white/10 bg-white/[0.035] text-cream hover:border-white/20 hover:bg-white/[0.055]"
      }`}
    >
      <span
        className={`absolute right-3 top-3 font-display text-[9px] font-bold tracking-[0.14em] ${
          selected ? "text-ink/45" : "text-cream/25"
        }`}
      >
        {index}
      </span>
      <span
        className={`mb-4 flex h-9 w-9 items-center justify-center rounded-xl ${
          selected ? "bg-ink text-acid" : "border border-white/10 bg-white/[0.05] text-acid/80"
        }`}
      >
        {icon}
      </span>
      <span className="text-[13px] font-black leading-tight tracking-[-0.02em]">{title}</span>
      <span className={`mt-1 text-[10px] font-medium ${selected ? "text-ink/55" : "text-cream/35"}`}>{subtitle}</span>
      {selected && (
        <span className="absolute bottom-3.5 right-3.5 flex h-4 w-4 items-center justify-center rounded-full bg-ink">
          <span className="h-1.5 w-1.5 rounded-full bg-acid" />
        </span>
      )}
    </button>
  );
}

function MiniFeature({ icon, title, note }: { icon: ReactElement; title: string; note: string }) {
  return (
    <div className="flex flex-col items-center gap-1.5 px-2 text-center">
      <span className="text-acid/75 [&>svg]:h-4 [&>svg]:w-4">{icon}</span>
      <span className="text-[10px] font-bold text-cream/65">{title}</span>
      <span className="text-[9px] text-cream/28">{note}</span>
    </div>
  );
}
