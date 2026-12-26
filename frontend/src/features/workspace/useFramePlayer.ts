/**
 * The player: which frame is requested, which frame is really on screen.
 *
 * Two different pieces of state on purpose:
 *   requested  - the frame index the reviewer asked for (A/D, jump, timeline);
 *   displayed  - the frame whose picture has been downloaded, verified and
 *                decoded. Boxes are ALWAYS attached to `displayed`, never to
 *                `requested`, so a box cannot be saved on a frame that is
 *                still loading.
 *
 * There is no <video> element and no currentTime anywhere: frames are
 * addressed by their zero-based index only.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiError, fetchFrame, FrameIdentityError } from "../../services/api";
import type { FrameManifest, LoadedFrame, Video } from "../../types";
import { clamp } from "../../utils/geometry";
import { cacheCapacityFor, FrameCache } from "./frameCache";

export const PLAYBACK_SPEEDS = [0.25, 0.5, 1, 2];
const PREFETCH_AHEAD_PAUSED = 3;
const PREFETCH_BEHIND_PAUSED = 2;
const PREFETCH_AHEAD_PLAYING = 8;

export interface FramePlayer {
  requested: number;
  displayed: LoadedFrame | null;
  /** true while the picture on screen is not (yet) the requested frame. */
  loading: boolean;
  error: string | null;
  playing: boolean;
  speed: number;
  frameCount: number;
  goTo: (frameIndex: number) => void;
  setPlaying: (playing: boolean) => void;
  setSpeed: (speed: number) => void;
  retry: () => void;
}

export function useFramePlayer(video: Video | null, manifest: FrameManifest | null): FramePlayer {
  const [requested, setRequested] = useState(0);
  const [displayed, setDisplayed] = useState<LoadedFrame | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [retryCount, setRetryCount] = useState(0);
  const shownAt = useRef(0);

  const videoId = video?.id ?? null;
  const frameCount = manifest?.frame_count ?? 0;
  const capacity = cacheCapacityFor(video?.width ?? 0, video?.height ?? 0);

  const cache = useMemo(
    () => (videoId === null ? null : new FrameCache((index) => fetchFrame(videoId, index), capacity)),
    [videoId, capacity],
  );
  useEffect(() => () => cache?.clear(), [cache]);

  // Load the requested frame. If the reviewer asks for another frame before
  // this one arrives, `cancelled` makes the late answer a no-op: only the
  // LATEST request may change what is on screen.
  useEffect(() => {
    if (!cache || frameCount === 0) return;
    let cancelled = false;
    cache.get(requested).then(
      (frame) => {
        if (cancelled) return;
        shownAt.current = performance.now();
        setDisplayed(frame);
        setError(null);
        const ahead = playing ? PREFETCH_AHEAD_PLAYING : PREFETCH_AHEAD_PAUSED;
        const neighbours: number[] = [];
        for (let step = 1; step <= ahead; step++) neighbours.push(requested + step);
        if (!playing) for (let step = 1; step <= PREFETCH_BEHIND_PAUSED; step++) neighbours.push(requested - step);
        cache.prefetch(neighbours.filter((index) => index >= 0 && index < frameCount));
      },
      (reason) => {
        if (cancelled) return;
        setPlaying(false);
        setError(reason instanceof ApiError || reason instanceof FrameIdentityError
          ? reason.message : `Frame ${requested} could not be loaded.`);
      },
    );
    return () => {
      cancelled = true;
    };
    // `playing` only changes how much we prefetch; it must not restart the load.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cache, frameCount, requested, retryCount]);

  // Playback: show the next frame after the REAL gap between the two frames'
  // timestamps. On a variable-frame-rate clip the gaps differ, so a fixed
  // 1/fps timer would play it at the wrong rhythm.
  useEffect(() => {
    if (!playing || !manifest || !displayed || displayed.index !== requested) return;
    const index = displayed.index;
    if (index >= frameCount - 1) {
      setPlaying(false);
      return;
    }
    const gapMs = ((manifest.timestamps[index + 1] - manifest.timestamps[index]) * 1000) / speed;
    const alreadyShownMs = performance.now() - shownAt.current;
    const timer = window.setTimeout(() => setRequested(index + 1), Math.max(0, gapMs - alreadyShownMs));
    return () => window.clearTimeout(timer);
  }, [playing, manifest, displayed, requested, frameCount, speed]);

  const goTo = useCallback((frameIndex: number) => {
    if (frameCount === 0 || !Number.isFinite(frameIndex)) return;
    setRequested(clamp(Math.round(frameIndex), 0, frameCount - 1));
  }, [frameCount]);

  const retry = useCallback(() => {
    setError(null);
    setRetryCount((count) => count + 1);
  }, []);

  return {
    requested, displayed, error, playing, speed, frameCount, goTo, setPlaying, setSpeed, retry,
    loading: error === null && displayed?.index !== requested,
  };
}
