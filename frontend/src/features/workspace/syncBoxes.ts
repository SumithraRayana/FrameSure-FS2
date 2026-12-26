/**
 * Saving: compare what the reviewer has on screen (draft) with what the
 * server is known to hold (baseline) and send only the differences.
 *
 *   in draft, not in baseline            -> POST   (create)
 *   in both, but rect or label differs   -> PATCH  (update, with version check)
 *   in baseline, not in draft            -> DELETE
 *
 * The baseline is a Map from the client-side `key` to the saved Box, so a
 * box created in this session keeps its key and is PATCHed (not created a
 * second time) on the next save.
 */
import type { Box, DraftBox, Rect } from "../../types";

export type Baseline = Map<string, Box>;

/** The frame a save is bound to. Captured when the save starts and never re-read. */
export interface FrameIdentity {
  videoId: number;
  frameIndex: number;
  checksum: string;
}

/** The subset of services/api.ts that saving needs (injected so tests can fake it). */
export interface BoxApi {
  createBox(videoId: number, frameIndex: number, frameChecksum: string, label: string, rect: Rect): Promise<Box>;
  updateBox(videoId: number, boxId: number, version: number, label: string, rect: Rect): Promise<Box>;
  deleteBox(videoId: number, boxId: number): Promise<void>;
}

export const serverKey = (boxId: number) => `box-${boxId}`;

export function baselineFromServer(boxes: Box[]): Baseline {
  return new Map(boxes.map((box) => [serverKey(box.id), box]));
}

export function draftFromBaseline(baseline: Baseline): DraftBox[] {
  return [...baseline.entries()].map(([key, box]) => ({
    key, label: box.label, x: box.x, y: box.y, width: box.width, height: box.height,
  }));
}

function differs(draft: DraftBox, saved: Box): boolean {
  return draft.label !== saved.label || draft.x !== saved.x || draft.y !== saved.y
    || draft.width !== saved.width || draft.height !== saved.height;
}

export function isDirty(draft: DraftBox[], baseline: Baseline): boolean {
  if (draft.length !== baseline.size) return true;
  return draft.some((box) => {
    const saved = baseline.get(box.key);
    return !saved || differs(box, saved);
  });
}

/**
 * Bring the server in line with `draft`. Returns the new baseline.
 * If a request fails, the error is thrown and `onProgress` has already
 * received every change that DID succeed, so a retry sends only the rest.
 */
export async function syncBoxes(
  api: BoxApi, frame: FrameIdentity, baseline: Baseline, draft: DraftBox[],
  onProgress: (baseline: Baseline) => void = () => {},
): Promise<Baseline> {
  const next: Baseline = new Map(baseline);
  const draftKeys = new Set(draft.map((box) => box.key));

  for (const [key, saved] of baseline) {
    if (!draftKeys.has(key)) {
      await api.deleteBox(frame.videoId, saved.id);
      next.delete(key);
      onProgress(new Map(next));
    }
  }
  for (const box of draft) {
    const saved = next.get(box.key);
    if (!saved) {
      next.set(box.key, await api.createBox(frame.videoId, frame.frameIndex, frame.checksum, box.label, box));
      onProgress(new Map(next));
    } else if (differs(box, saved)) {
      next.set(box.key, await api.updateBox(frame.videoId, saved.id, saved.version, box.label, box));
      onProgress(new Map(next));
    }
  }
  return next;
}
