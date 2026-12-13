import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SoundStick — 一句話，變成有聲貼圖",
  description:
    "輸入一句話，AI 直接生成或從全網精彩片段剪出 512×512 的 WhatsApp 有聲貼圖。",
  applicationName: "SoundStick",
  manifest: "/manifest.webmanifest",
  appleWebApp: {
    capable: true,
    statusBarStyle: "black-translucent",
    title: "SoundStick",
  },
  icons: {
    icon: [
      { url: "/icons/icon-192.png", sizes: "192x192", type: "image/png" },
      { url: "/icons/icon-512.png", sizes: "512x512", type: "image/png" },
    ],
    apple: [{ url: "/icons/apple-touch-icon.png", sizes: "180x180" }],
  },
  openGraph: {
    title: "SoundStick — 一句話，變成有聲貼圖",
    description: "AI 生成 × 全網搜片。3 秒做一張會說話的 WhatsApp 貼圖。",
    type: "website",
  },
};

export const viewport: Viewport = {
  themeColor: "#090B0A",
  width: "device-width",
  initialScale: 1,
  maximumScale: 1,
  viewportFit: "cover",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="zh-Hant">
      <body>{children}</body>
    </html>
  );
}

