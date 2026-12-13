"use client";

import { useEffect, useRef, useState } from "react";
import { getJob } from "@/lib/api";
import type { Job } from "@/lib/types";

export function useJob(jobId: string | null) {
  const [job, setJob] = useState<Job | null>(null);
  const [connectionIssue, setConnectionIssue] = useState<string | null>(null);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    setJob(null);
    setConnectionIssue(null);
    if (!jobId) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | null = null;

    const poll = async () => {
      try {
        const next = await getJob(jobId);
        if (cancelled || !mounted.current) return;
        setJob(next);
        setConnectionIssue(null);
        if (next.status === "completed" || next.status === "failed") return;
      } catch (error) {
        if (cancelled || !mounted.current) return;
        setConnectionIssue(error instanceof Error ? error.message : "連線不穩，正在重試…");
      }
      if (!cancelled) timer = setTimeout(poll, 850);
    };

    void poll();
    return () => {
      cancelled = true;
      mounted.current = false;
      if (timer) clearTimeout(timer);
    };
  }, [jobId]);

  return { job, connectionIssue };
}

