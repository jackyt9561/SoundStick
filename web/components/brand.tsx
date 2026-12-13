import { AudioLines } from "lucide-react";

export function BrandMark({ size = 38 }: { size?: number }) {
  const barHeights = [8, 15, 22, 12, 18, 9];
  return (
    <span
      className="relative inline-flex shrink-0 items-center justify-center overflow-hidden rounded-[13px] bg-acid text-ink shadow-acid"
      style={{ width: size, height: size }}
      aria-hidden="true"
    >
      <span className="flex items-center gap-[2px]">
        {barHeights.map((height, index) => (
          <span
            key={index}
            className="w-[2.5px] rounded-full bg-ink"
            style={{ height: (height / 38) * size }}
          />
        ))}
      </span>
      <span className="absolute right-1.5 top-1.5 h-1 w-1 rounded-full bg-coral" />
    </span>
  );
}

export function Wordmark({ compact = false }: { compact?: boolean }) {
  return (
    <span className="flex items-center gap-2.5">
      <BrandMark size={compact ? 32 : 38} />
      <span className="flex flex-col leading-none">
        <span className="font-display text-[16px] font-bold tracking-[-0.035em] text-cream">
          SoundStick
          <span className="text-acid">.</span>
        </span>
        {!compact && (
          <span className="mt-1 text-[8px] font-bold uppercase tracking-[0.18em] text-muted">
            audio sticker lab
          </span>
        )}
      </span>
    </span>
  );
}

export function StickerDoodle() {
  return (
    <div
      className="pointer-events-none absolute -right-1 top-0 h-[86px] w-[86px] rotate-[7deg] animate-float-slow"
      aria-hidden="true"
    >
      <div className="absolute inset-0 rounded-[25px] border-[5px] border-[#f5f2e8] bg-acid shadow-[0_14px_30px_rgba(0,0,0,.35)]" />
      <div className="absolute inset-[13px] flex items-center justify-center rounded-[15px] border-2 border-ink/90 bg-[#f5f2e8]">
        <AudioLines className="h-7 w-7 text-ink" strokeWidth={2.6} />
      </div>
      <span className="absolute -right-1 -top-3 flex h-6 w-7 items-center justify-center rounded-full border-[3px] border-ink bg-coral font-display text-[8px] font-bold text-ink">
        512
      </span>
      <span className="absolute -bottom-2 left-3 h-3 w-3 rounded-full border-2 border-ink bg-cream" />
    </div>
  );
}
