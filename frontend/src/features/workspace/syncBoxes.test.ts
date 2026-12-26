import { describe, expect, it, vi } from "vitest";
import type { Box, DraftBox } from "../../types";
import { baselineFromServer, draftFromBaseline, isDirty, serverKey, syncBoxes, type BoxApi } from "./syncBoxes";

const frame = { videoId: 3, frameIndex: 411, checksum: "abc" };

function savedBox(id: number, overrides: Partial<Box> = {}): Box {
  return {
    id, video_id: 3, frame_index: 411, label: "boat", category_id: 1, x: 10, y: 20, width: 30, height: 40,
    version: 1, frame_pts: 0, frame_timestamp_seconds: 0, frame_checksum: "abc", ...overrides,
  };
}

function fakeApi(): BoxApi & { calls: string[] } {
  let nextId = 100;
  const calls: string[] = [];
  return {
    calls,
    createBox: vi.fn(async (_video, frameIndex, checksum, label, rect) => {
      calls.push(`POST frame=${frameIndex} checksum=${checksum}`);
      return savedBox(nextId++, { label, x: rect.x, y: rect.y, width: rect.width, height: rect.height });
    }),
    updateBox: vi.fn(async (_video, id, version, label, rect) => {
      calls.push(`PATCH id=${id} version=${version}`);
      return savedBox(id, { label, x: rect.x, y: rect.y, width: rect.width, height: rect.height, version: version + 1 });
    }),
    deleteBox: vi.fn(async (_video, id) => {
      calls.push(`DELETE id=${id}`);
    }),
  };
}

describe("syncBoxes", () => {
  it("sends nothing when the draft equals the baseline", async () => {
    const api = fakeApi();
    const baseline = baselineFromServer([savedBox(1), savedBox(2)]);
    const draft = draftFromBaseline(baseline);
    expect(isDirty(draft, baseline)).toBe(false);
    await syncBoxes(api, frame, baseline, draft);
    expect(api.calls).toEqual([]);
  });

  it("creates, updates and deletes exactly the differences", async () => {
    const api = fakeApi();
    const baseline = baselineFromServer([savedBox(1), savedBox(2), savedBox(3)]);
    const draft: DraftBox[] = [
      { key: serverKey(1), label: "boat", x: 10, y: 20, width: 30, height: 40 },    // unchanged
      { key: serverKey(2), label: "buoy", x: 99, y: 20, width: 30, height: 40 },    // moved + relabelled
      { key: "new-1", label: "ship", x: 1, y: 2, width: 3, height: 4 },             // new; box 3 was removed
    ];
    expect(isDirty(draft, baseline)).toBe(true);
    const next = await syncBoxes(api, frame, baseline, draft);
    expect(api.calls).toEqual(["DELETE id=3", "PATCH id=2 version=1", "POST frame=411 checksum=abc"]);
    expect([...next.keys()]).toEqual([serverKey(1), serverKey(2), "new-1"]);
    expect(next.get(serverKey(2))).toMatchObject({ x: 99, label: "buoy", version: 2 });
    expect(isDirty(draft, next)).toBe(false);
  });

  it("always saves on the frame captured at the start, with that frame's checksum", async () => {
    const api = fakeApi();
    await syncBoxes(api, frame, new Map(), [{ key: "new-1", label: "boat", x: 1, y: 1, width: 5, height: 5 }]);
    expect(api.createBox).toHaveBeenCalledWith(3, 411, "abc", "boat", expect.objectContaining({ x: 1 }));
  });

  it("patches (not re-creates) a box that was created earlier in the session", async () => {
    const api = fakeApi();
    const draft: DraftBox[] = [{ key: "new-1", label: "boat", x: 1, y: 1, width: 5, height: 5 }];
    const afterCreate = await syncBoxes(api, frame, new Map(), draft);
    const moved = [{ ...draft[0], x: 50 }];
    await syncBoxes(api, frame, afterCreate, moved);
    expect(api.calls).toEqual(["POST frame=411 checksum=abc", "PATCH id=100 version=1"]);
  });

  it("uses the server's current version after an undo, so we never conflict with ourselves", async () => {
    const api = fakeApi();
    const original = draftFromBaseline(baselineFromServer([savedBox(1)]));
    let baseline = baselineFromServer([savedBox(1)]);
    baseline = await syncBoxes(api, frame, baseline, [{ ...original[0], x: 77 }]);   // move -> version 2
    await syncBoxes(api, frame, baseline, original);                                 // undo -> old rect
    expect(api.calls).toEqual(["PATCH id=1 version=1", "PATCH id=1 version=2"]);
  });

  it("re-creates a box when an undo brings back something already deleted on the server", async () => {
    const api = fakeApi();
    const original = draftFromBaseline(baselineFromServer([savedBox(1)]));
    const afterDelete = await syncBoxes(api, frame, baselineFromServer([savedBox(1)]), []);
    const afterUndo = await syncBoxes(api, frame, afterDelete, original);
    expect(api.calls).toEqual(["DELETE id=1", "POST frame=411 checksum=abc"]);
    expect(afterUndo.get(serverKey(1))?.id).toBe(100);     // same key, new server row
  });

  it("reports partial progress when a later request fails", async () => {
    const api = fakeApi();
    api.updateBox = vi.fn(async () => {
      throw new Error("409");
    });
    const baseline = baselineFromServer([savedBox(1), savedBox(2)]);
    const draft: DraftBox[] = [{ key: serverKey(2), label: "boat", x: 500, y: 20, width: 30, height: 40 }];
    const progress = vi.fn();
    await expect(syncBoxes(api, frame, baseline, draft, progress)).rejects.toThrow("409");
    const lastKnown = progress.mock.calls[progress.mock.calls.length - 1][0] as Map<string, Box>;
    expect([...lastKnown.keys()]).toEqual([serverKey(2)]);   // the delete of box 1 is remembered
  });
});
