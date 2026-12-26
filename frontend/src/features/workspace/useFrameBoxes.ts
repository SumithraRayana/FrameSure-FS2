/**
 * Boxes of the frame that is on screen: loading, editing, undo/redo, saving.
 *
 * - `store` remembers, per frame index, what the server holds (the baseline).
 *   It is filled in chunks of CHUNK_SIZE frames so playback does not need one
 *   request per frame, and a long video never loads all its boxes at once.
 * - the reducer in boxEditor.ts holds the draft the reviewer is editing.
 * - `flush()` saves the difference between the two (see syncBoxes.ts).
 */
import { useCallback, useEffect, useMemo, useReducer, useRef, useState } from "react";
import * as api from "../../services/api";
import { ApiError } from "../../services/api";
import type { Box, DraftBox, LoadedFrame, Rect } from "../../types";
import { editorReducer, initialEditorState, newBoxKey } from "./boxEditor";
import { baselineFromServer, draftFromBaseline, isDirty, syncBoxes, type Baseline } from "./syncBoxes";

export const CHUNK_SIZE = 120;
export const AUTOSAVE_DELAY_MS = 700;
const EMPTY_BASELINE: Baseline = new Map();

export type SaveStatus = "saved" | "dirty" | "saving" | "error";

export function useFrameBoxes(videoId: number | null, frame: LoadedFrame | null, frameCount: number) {
  const [editor, dispatch] = useReducer(editorReducer, initialEditorState);
  const [save, setSave] = useState<{ status: SaveStatus; message?: string }>({ status: "saved" });
  const [loadError, setLoadError] = useState<string | null>(null);
  /** frame index -> number of saved boxes, for the timeline markers. */
  const [counts, setCounts] = useState<Map<number, number>>(new Map());

  const store = useRef(new Map<number, Baseline>());
  const chunks = useRef(new Map<number, Promise<void>>());
  const saveChain = useRef<Promise<boolean>>(Promise.resolve(true));
  // Always-current copies for code that runs later (inside promises).
  const latest = useRef({ editor, frame });
  latest.current = { editor, frame };

  const frameIndex = frame?.index ?? null;

  // A different video: forget everything.
  useEffect(() => {
    store.current = new Map();
    chunks.current = new Map();
    setCounts(new Map());
    if (videoId === null) return;
    let cancelled = false;
    api.getBoxSummary(videoId).then(
      (summary) => !cancelled && setCounts(new Map(summary.map((entry) => [entry.frame_index, entry.count]))),
      () => {},   // markers are a convenience; box loading reports real errors
    );
    return () => {
      cancelled = true;
    };
  }, [videoId]);

  /** Make sure the baseline of `index` (and its whole chunk) is in the store. */
  const ensureLoaded = useCallback((index: number): Promise<void> => {
    if (videoId === null) return Promise.resolve();
    const chunk = Math.floor(index / CHUNK_SIZE);
    let pending = chunks.current.get(chunk);
    if (!pending) {
      const start = chunk * CHUNK_SIZE;
      const end = Math.min(start + CHUNK_SIZE, frameCount) - 1;
      pending = api.listBoxesInRange(videoId, start, end).then((boxes) => {
        const byFrame = new Map<number, Box[]>();
        for (const box of boxes) byFrame.set(box.frame_index, [...(byFrame.get(box.frame_index) ?? []), box]);
        for (let f = start; f <= end; f++) {
          // Never overwrite a frame we already hold: it may contain newer saves.
          if (!store.current.has(f)) store.current.set(f, baselineFromServer(byFrame.get(f) ?? []));
        }
      });
      chunks.current.set(chunk, pending);
      pending.catch(() => chunks.current.delete(chunk));   // allow a retry
    }
    return pending;
  }, [videoId, frameCount]);

  // The frame on screen changed: show that frame's boxes.
  useEffect(() => {
    if (frameIndex === null) return;
    dispatch({ type: "frameChanged", frameIndex });
    setLoadError(null);
    const cached = store.current.get(frameIndex);
    if (cached) {
      dispatch({ type: "loaded", frameIndex, boxes: draftFromBaseline(cached) });
    } else {
      ensureLoaded(frameIndex).then(
        () => dispatch({ type: "loaded", frameIndex, boxes: draftFromBaseline(store.current.get(frameIndex) ?? EMPTY_BASELINE) }),
        (reason) => setLoadError(reason instanceof ApiError ? reason.message : "Boxes could not be loaded."),
      );
    }
    // Warm the next chunk shortly before playback reaches it.
    if (frameIndex % CHUNK_SIZE > CHUNK_SIZE - 20 && frameIndex + 20 < frameCount) {
      ensureLoaded(frameIndex + 20).catch(() => {});
    }
  }, [frameIndex, ensureLoaded, frameCount]);

  /** Boxes may only be shown/edited when the editor holds THIS frame's boxes. */
  const ready = frameIndex !== null && editor.frameIndex === frameIndex && editor.loaded;
  const baseline = (frameIndex !== null && store.current.get(frameIndex)) || EMPTY_BASELINE;
  const dirty = ready && isDirty(editor.boxes, baseline);

  /**
   * Save the current frame's changes. Resolves true when the server matches
   * the draft. Saves are chained, so two never run at the same time.
   */
  const flush = useCallback((): Promise<boolean> => {
    saveChain.current = saveChain.current.then(async () => {
      const { editor: draft, frame: target } = latest.current;
      if (videoId === null || !target || !draft.loaded || draft.frameIndex !== target.index) return true;
      const current = store.current.get(target.index) ?? EMPTY_BASELINE;
      if (!isDirty(draft.boxes, current)) return true;
      setSave({ status: "saving" });
      // The identity is captured HERE. Whatever the reviewer does while the
      // requests are in flight, these boxes go to this frame.
      const identity = { videoId, frameIndex: target.index, checksum: target.checksum };
      const remember = (next: Baseline) => {
        store.current.set(identity.frameIndex, next);
        setCounts((previous) => {
          const updated = new Map(previous);
          if (next.size > 0) updated.set(identity.frameIndex, next.size);
          else updated.delete(identity.frameIndex);
          return updated;
        });
      };
      try {
        remember(await syncBoxes(api, identity, current, draft.boxes, remember));
        setSave({ status: "saved" });
        return true;
      } catch (reason) {
        if (reason instanceof ApiError && (reason.status === 409 || reason.status === 404)) {
          // Someone else changed/deleted a box. Their version wins; show it.
          try {
            const fresh = baselineFromServer(await api.listBoxesInRange(videoId, identity.frameIndex, identity.frameIndex));
            remember(fresh);
            dispatch({ type: "loaded", frameIndex: identity.frameIndex, boxes: draftFromBaseline(fresh) });
          } catch {
            /* keep the error below */
          }
          setSave({ status: "error", message: `${reason.message} The frame was reloaded from the server.` });
        } else {
          setSave({ status: "error", message: reason instanceof ApiError ? reason.message : "Saving failed." });
        }
        return false;
      }
    });
    return saveChain.current;
  }, [videoId]);

  // Autosave shortly after the last change.
  useEffect(() => {
    if (!dirty) return;
    setSave((current) => (current.status === "saving" ? current : { status: "dirty" }));
    const timer = window.setTimeout(() => void flush(), AUTOSAVE_DELAY_MS);
    return () => window.clearTimeout(timer);
  }, [dirty, editor.boxes, flush]);

  // Leaving the workspace: last chance to save.
  useEffect(() => () => void flush(), [flush]);

  const addBox = useCallback((rect: Rect, label: string) => dispatch({ type: "add", box: { key: newBoxKey(), label, ...rect } }), []);
  const addBoxes = useCallback((boxes: Array<Rect & { label: string }>) => dispatch({
    type: "addMany",
    boxes: boxes.map(({ label, x, y, width, height }): DraftBox => ({ key: newBoxKey(), label, x, y, width, height })),
  }), []);
  const setRect = useCallback((key: string, rect: Rect) => dispatch({ type: "setRect", key, rect }), []);
  const setLabel = useCallback((key: string, label: string) => dispatch({ type: "setLabel", key, label }), []);
  const remove = useCallback((key: string) => dispatch({ type: "remove", key }), []);
  const select = useCallback((key: string | null) => dispatch({ type: "select", key }), []);
  const undo = useCallback(() => dispatch({ type: "undo" }), []);
  const redo = useCallback(() => dispatch({ type: "redo" }), []);

  /** Saved boxes of another frame (for "repeat previous frame"). */
  const savedBoxesOf = useCallback(async (index: number): Promise<Box[]> => {
    await ensureLoaded(index);
    return [...(store.current.get(index) ?? EMPTY_BASELINE).values()];
  }, [ensureLoaded]);

  const boxes = useMemo(() => (ready ? editor.boxes : []), [ready, editor.boxes]);
  const status: SaveStatus = save.status === "saved" && dirty ? "dirty" : save.status;

  return {
    boxes, ready, loadError, dirty,
    selectedKey: ready ? editor.selectedKey : null,
    canUndo: ready && editor.past.length > 0,
    canRedo: ready && editor.future.length > 0,
    saveStatus: status, saveMessage: save.message,
    /** The saved row behind a draft box, if it has been saved. */
    savedBox: (key: string): Box | undefined => baseline.get(key),
    counts, flush, addBox, addBoxes, setRect, setLabel, remove, select, undo, redo, savedBoxesOf,
  };
}

export type FrameBoxes = ReturnType<typeof useFrameBoxes>;
