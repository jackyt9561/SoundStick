"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import HomeScreen from "@/components/home-screen";
import ProgressScreen from "@/components/progress-screen";
import ResultScreen from "@/components/result-screen";
import SearchScreen from "@/components/search-screen";
import TrimSheet from "@/components/trim-sheet";
import { ApiError, apiUrl, generateAI, generateFromClip, searchClips } from "@/lib/api";
import type {
  Candidate,
  CropMode,
  GenerateClipInput,
  Job,
  Mode,
  MotionPreset,
  SearchResponse,
} from "@/lib/types";
import { useJob } from "@/lib/use-job";

type Screen = "home" | "progress" | "search" | "result";

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "發生未預期的錯誤，請再試一次。";
}

export default function SoundStickApp() {
  const [screen, setScreen] = useState<Screen>("home");
  const [mode, setMode] = useState<Mode>("ai");
  const [prompt, setPrompt] = useState("");
  const [caption, setCaption] = useState("");
  const [voiceStyle, setVoiceStyle] = useState("cute");
  const [motionPreset, setMotionPreset] = useState<MotionPreset>("pop");
  const [includeCaption, setIncludeCaption] = useState(true);

  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [jobMode, setJobMode] = useState<Mode>("ai");
  const [lastClipInput, setLastClipInput] = useState<GenerateClipInput | null>(null);
  const [result, setResult] = useState<Job | null>(null);
  const { job, connectionIssue } = useJob(jobId);

  const [searchState, setSearchState] = useState<SearchResponse | null>(null);
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [selectedCandidate, setSelectedCandidate] = useState<Candidate | null>(null);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [clipBusy, setClipBusy] = useState(false);
  const requestSeq = useRef(0);

  const promptTrimmed = useMemo(() => prompt.trim(), [prompt]);

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, [screen]);

  useEffect(() => {
    // Wake a sleeping free-tier API before the user finishes choosing a mode.
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 45_000);
    fetch(apiUrl("/api/health"), { cache: "no-store", signal: controller.signal })
      .catch(() => undefined)
      .finally(() => clearTimeout(timer));
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, []);

  useEffect(() => {
    if (!job || job.status !== "completed") return;
    setResult((current) => (current?.job_id === job.job_id ? current : job));
    setScreen("result");
  }, [job]);

  const resetToHome = useCallback(() => {
    requestSeq.current += 1;
    setScreen("home");
    setJobId(null);
    setResult(null);
    setStarting(false);
    setStartError(null);
    setSearchState(null);
    setSearchError(null);
    setSelectedCandidate(null);
    setSheetOpen(false);
    setClipBusy(false);
    setLastClipInput(null);
  }, []);

  const startAI = useCallback(async () => {
    if (!promptTrimmed || starting) return;
    setMode("ai");
    setJobMode("ai");
    setStarting(true);
    setStartError(null);
    setResult(null);
    setJobId(null);
    setScreen("progress");
    const seq = ++requestSeq.current;
    try {
      const response = await generateAI({
        prompt: promptTrimmed,
        caption_text: caption.trim() || null,
        voice_style: voiceStyle,
        motion_preset: motionPreset,
        include_caption: includeCaption,
      });
      if (seq === requestSeq.current) setJobId(response.job_id);
    } catch (error) {
      if (seq === requestSeq.current) setStartError(errorMessage(error));
    } finally {
      if (seq === requestSeq.current) setStarting(false);
    }
  }, [caption, includeCaption, motionPreset, promptTrimmed, starting, voiceStyle]);

  const runSearch = useCallback(async () => {
    if (!promptTrimmed) return;
    setScreen("search");
    setSearchLoading(true);
    setSearchError(null);
    setSearchState(null);
    try {
      const response = await searchClips(promptTrimmed);
      setSearchState(response);
    } catch (error) {
      setSearchError(errorMessage(error));
    } finally {
      setSearchLoading(false);
    }
  }, [promptTrimmed]);

  const startClipJob = useCallback(
    async (input: GenerateClipInput) => {
      if (clipBusy) return;
      setClipBusy(true);
      setStartError(null);
      setJobMode("search");
      setStarting(true);
      setResult(null);
      setJobId(null);
      setSheetOpen(false);
      setSelectedCandidate(null);
      setLastClipInput(input);
      setScreen("progress");
      const seq = ++requestSeq.current;
      try {
        const response = await generateFromClip(input);
        if (seq === requestSeq.current) setJobId(response.job_id);
      } catch (error) {
        if (seq === requestSeq.current) setStartError(errorMessage(error));
      } finally {
        if (seq === requestSeq.current) {
          setStarting(false);
          setClipBusy(false);
        }
      }
    },
    [clipBusy],
  );

  const handleHomeSubmit = useCallback(() => {
    if (!promptTrimmed) return;
    if (mode === "ai") void startAI();
    else void runSearch();
  }, [mode, promptTrimmed, runSearch, startAI]);

  const handlePickCandidate = (candidate: Candidate) => {
    setSelectedCandidate(candidate);
    setSheetOpen(true);
  };

  const handleSheetSubmit = ({
    candidate,
    start,
    duration,
    cropMode,
    caption: clipCaption,
  }: {
    candidate: Candidate;
    start: number;
    duration: number;
    cropMode: CropMode;
    caption: string;
  }) => {
    if (!candidate.source_url) {
      setStartError("這個片段缺少來源資訊，請重新搜尋。");
      return;
    }
    void startClipJob({
      candidate_id: candidate.id,
      source_url: candidate.source_url,
      start_sec: start,
      duration_sec: duration,
      crop_mode: cropMode,
      caption_text: clipCaption || null,
    });
  };

  const handleRetry = () => {
    if (jobMode === "ai") {
      void startAI();
    } else if (lastClipInput) {
      void startClipJob(lastClipInput);
    } else {
      setMode("search");
      resetToHome();
    }
  };

  const goHomeFromProgress = () => {
    resetToHome();
  };

  const switchToAI = () => {
    setMode("ai");
    setScreen("home");
  };

  return (
    <div className="app-shell">
      <div className="relative z-10">
        {screen === "home" && (
          <HomeScreen
            prompt={prompt}
            mode={mode}
            caption={caption}
            voiceStyle={voiceStyle}
            motionPreset={motionPreset}
            includeCaption={includeCaption}
            busy={starting}
            error={startError}
            onPromptChange={(value) => {
              setPrompt(value);
              if (startError) setStartError(null);
            }}
            onModeChange={(value) => {
              setMode(value);
              setStartError(null);
            }}
            onCaptionChange={setCaption}
            onVoiceChange={setVoiceStyle}
            onMotionChange={setMotionPreset}
            onIncludeCaptionChange={setIncludeCaption}
            onSubmit={handleHomeSubmit}
          />
        )}

        {screen === "search" && (
          <SearchScreen
            prompt={promptTrimmed}
            candidates={searchState?.candidates ?? []}
            queriesUsed={searchState?.queries_used ?? []}
            providersUsed={searchState?.providers_used ?? []}
            isMock={searchState?.is_mock ?? false}
            loading={searchLoading}
            error={searchError}
            onBack={() => setScreen("home")}
            onPick={handlePickCandidate}
            onRetry={() => void runSearch()}
            onSwitchAI={switchToAI}
          />
        )}

        {screen === "progress" && (
          <ProgressScreen
            mode={jobMode}
            prompt={promptTrimmed}
            job={job}
            jobId={jobId}
            starting={starting}
            startError={startError}
            connectionIssue={connectionIssue}
            onBack={goHomeFromProgress}
            onRetry={handleRetry}
          />
        )}

        {screen === "result" && result && (
          <ResultScreen job={result} prompt={promptTrimmed} onReset={resetToHome} />
        )}
      </div>

      <TrimSheet
        candidate={selectedCandidate}
        open={sheetOpen}
        busy={clipBusy}
        onClose={() => setSheetOpen(false)}
        onSubmit={handleSheetSubmit}
      />
    </div>
  );
}
