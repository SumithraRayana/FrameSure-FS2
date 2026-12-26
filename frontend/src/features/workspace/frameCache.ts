/**
 * A small least-recently-used cache of downloaded frame images.
 *
 * Why: stepping A/D or playing should feel instant, but a clip can have
 * thousands of frames and we must not keep them all in browser memory.
 * The cache keeps at most `capacity` frames; the one used longest ago is
 * dropped and its decoded bitmap is released.
 */
import type { LoadedFrame } from "../../types";

/** Decoded frames cost width*height*4 bytes each; keep the cache under this budget. */
export const FRAME_CACHE_BUDGET_BYTES = 192 * 1024 * 1024;
export const FRAME_CACHE_MIN = 12;
export const FRAME_CACHE_MAX = 64;

/** How many decoded frames of this size fit in the memory budget. */
export function cacheCapacityFor(width: number, height: number): number {
  const bytesPerFrame = Math.max(width * height * 4, 1);
  return Math.min(Math.max(Math.floor(FRAME_CACHE_BUDGET_BYTES / bytesPerFrame), FRAME_CACHE_MIN), FRAME_CACHE_MAX);
}

export class FrameCache {
  /** A Map remembers insertion order, so the first key is the oldest entry. */
  private entries = new Map<number, Promise<LoadedFrame>>();

  constructor(
    private load: (frameIndex: number) => Promise<LoadedFrame>,
    private capacity: number = FRAME_CACHE_MAX,
    private release: (frame: LoadedFrame) => void = (frame) => frame.bitmap.close(),
  ) {}

  get(frameIndex: number): Promise<LoadedFrame> {
    const existing = this.entries.get(frameIndex);
    if (existing) {
      // Re-insert to mark it as most recently used.
      this.entries.delete(frameIndex);
      this.entries.set(frameIndex, existing);
      return existing;
    }
    const pending = this.load(frameIndex);
    this.entries.set(frameIndex, pending);
    // A failed download must not stay cached, or the frame could never be retried.
    pending.catch(() => {
      if (this.entries.get(frameIndex) === pending) this.entries.delete(frameIndex);
    });
    this.evict();
    return pending;
  }

  /** Start downloading frames we expect to need soon. Errors are ignored here; get() will surface them. */
  prefetch(frameIndexes: number[]): void {
    for (const index of frameIndexes) {
      if (!this.entries.has(index)) this.get(index).catch(() => {});
    }
  }

  private evict(): void {
    while (this.entries.size > this.capacity) {
      const [oldestIndex, oldest] = this.entries.entries().next().value as [number, Promise<LoadedFrame>];
      this.entries.delete(oldestIndex);
      oldest.then(this.release, () => {});
    }
  }

  /** Release everything (when the workspace closes). */
  clear(): void {
    for (const pending of this.entries.values()) pending.then(this.release, () => {});
    this.entries.clear();
  }

  get size(): number {
    return this.entries.size;
  }
}
