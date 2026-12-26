import { describe, expect, it, vi } from "vitest";
import type { LoadedFrame } from "../../types";
import { cacheCapacityFor, FrameCache } from "./frameCache";

const frame = (index: number): LoadedFrame => ({ index, pts: index * 1001, timestampSeconds: index / 30, checksum: `c${index}`, bitmap: {} as ImageBitmap, width: 640, height: 360 });

describe("FrameCache", () => {
  it("downloads a frame once and reuses it", async () => {
    const load = vi.fn(async (index: number) => frame(index));
    const cache = new FrameCache(load, 4, () => {});
    await cache.get(5);
    await cache.get(5);
    expect(load).toHaveBeenCalledTimes(1);
  });

  it("evicts the least recently used frame and releases its bitmap", async () => {
    const released: number[] = [];
    const cache = new FrameCache(async (index) => frame(index), 3, (f) => released.push(f.index));
    await cache.get(1);
    await cache.get(2);
    await cache.get(3);
    await cache.get(1);          // 1 is now the most recently used
    await cache.get(4);          // capacity exceeded -> 2 is the oldest
    await Promise.resolve();
    expect(released).toEqual([2]);
    expect(cache.size).toBe(3);
  });

  it("does not keep a failed download, so the frame can be retried", async () => {
    let attempt = 0;
    const cache = new FrameCache(async (index) => {
      attempt += 1;
      if (attempt === 1) throw new Error("network down");
      return frame(index);
    }, 4, () => {});
    await expect(cache.get(9)).rejects.toThrow("network down");
    await expect(cache.get(9)).resolves.toMatchObject({ index: 9 });
  });

  it("prefetch never throws and skips frames already cached", async () => {
    const load = vi.fn(async (index: number) => {
      if (index === 2) throw new Error("boom");
      return frame(index);
    });
    const cache = new FrameCache(load, 8, () => {});
    await cache.get(1);
    cache.prefetch([1, 2, 3]);
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(load).toHaveBeenCalledTimes(3);
  });

  it("sizes itself from a memory budget: fewer frames for bigger pictures", () => {
    expect(cacheCapacityFor(640, 360)).toBe(64);        // small frames: capped at the maximum
    expect(cacheCapacityFor(1920, 1080)).toBe(24);      // 8.3 MB each -> 24 frames in 192 MB
    expect(cacheCapacityFor(7680, 4320)).toBe(12);      // never below the minimum needed for prefetch
  });
});
