import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./lib/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        ink: "#090B0A",
        panel: "#111511",
        acid: "#C8FF4D",
        lime: "#A7F54A",
        cream: "#F5F2E8",
        coral: "#FF7A59",
        muted: "#8D968B",
      },
      fontFamily: {
        sans: [
          "var(--font-body)",
          "SF Pro Text",
          "-apple-system",
          "BlinkMacSystemFont",
          "Segoe UI",
          "Noto Sans TC",
          "PingFang TC",
          "Microsoft JhengHei",
          "sans-serif",
        ],
        display: ["var(--font-display)", "var(--font-body)", "sans-serif"],
        mono: ["SFMono-Regular", "Consolas", "Liberation Mono", "monospace"],
      },
      boxShadow: {
        glow: "0 0 0 1px rgba(200,255,77,.18), 0 18px 60px rgba(0,0,0,.5)",
        card: "0 24px 70px rgba(0,0,0,.38)",
        acid: "0 10px 34px rgba(200,255,77,.18)",
      },
      animation: {
        "float-slow": "float-slow 7s ease-in-out infinite",
        "pulse-soft": "pulse-soft 2.4s ease-in-out infinite",
        "spin-slow": "spin 9s linear infinite",
        "equalizer": "equalizer 1s ease-in-out infinite alternate",
        "sheet-up": "sheet-up .32s cubic-bezier(.22,1,.36,1) both",
        "fade-up": "fade-up .48s cubic-bezier(.22,1,.36,1) both",
        "shimmer": "shimmer 1.8s linear infinite",
        "marquee": "marquee 18s linear infinite",
      },
      keyframes: {
        "float-slow": {
          "0%, 100%": { transform: "translate3d(0,0,0) rotate(-1deg)" },
          "50%": { transform: "translate3d(0,-14px,0) rotate(2deg)" },
        },
        "pulse-soft": {
          "0%, 100%": { opacity: ".45", transform: "scale(.94)" },
          "50%": { opacity: "1", transform: "scale(1.04)" },
        },
        equalizer: {
          from: { transform: "scaleY(.35)" },
          to: { transform: "scaleY(1)" },
        },
        "sheet-up": {
          from: { transform: "translateY(100%)" },
          to: { transform: "translateY(0)" },
        },
        "fade-up": {
          from: { opacity: "0", transform: "translateY(14px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        shimmer: {
          from: { backgroundPosition: "-200% 0" },
          to: { backgroundPosition: "200% 0" },
        },
        marquee: {
          from: { transform: "translateX(0)" },
          to: { transform: "translateX(-50%)" },
        },
      },
    },
  },
  plugins: [],
};

export default config;

