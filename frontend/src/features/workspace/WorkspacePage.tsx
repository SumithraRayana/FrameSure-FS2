/**
 * The annotation workspace. This component only WIRES things together:
 *   useFramePlayer  -> which frame is on screen
 *   useFrameBoxes   -> that frame's boxes, undo/redo, saving
 *   useShortcuts    -> keyboard
 * and hands the results to presentational components.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, Gauge, Loader2 } from "lucide-react";
import { Link } from "react-router-dom";
import { useToast } from "../../components/Toast";
import * as api from "../../services/api";
import type { Category, FrameManifest, Rect, Video } from "../../types";
import { labelColor } from "../../utils/format";
import { clamp, moveRect } from "../../utils/geometry";
import { BoxOverlay } from "./BoxOverlay";
import { DiagnosticsDialog } from "./DiagnosticsDialog";
import { ShortcutsDialog } from "./ShortcutsDialog";
import { SidePanel } from "./SidePanel";
import { Timeline } from "./Timeline";
import { Toolbar } from "./Toolbar";
import { Transport } from "./Transport";
import { useFrameBoxes } from "./useFrameBoxes";
import { useFramePlayer } from "./useFramePlayer";
import { useShortcuts, type ShortcutMap } from "./useShortcuts";
import { Viewer } from "./Viewer";

/** How far A/D move. (A classic live-change request: make this 5.) */
export const FRAME_STEP = 1;
export const BIG_FRAME_STEP = 10;
const MIN_ZOOM = 1;
const MAX_ZOOM = 8;
const PASTE_OFFSET_PX = 12;

export function WorkspacePage({ videoId }: { videoId: number }) {
  const toast = useToast();
  const [video, setVideo] = useState<Video | null>(null);
  const [manifest, setManifest] = useState<FrameManifest | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [pageError, setPageError] = useState<string | null>(null);
  const [activeLabel, setActiveLabel] = useState("");
  const [zoom, setZoom] = useState(1);
  const [dialog, setDialog] = useState<"shortcuts" | "diagnostics" | null>(null);
  const [exporting, setExporting] = useState(false);
  const jumpInputRef = useRef<HTMLInputElement>(null);
  const clipboard = useRef<(Rect & { label: string }) | null>(null);

  // Load the video, its frame timeline and the labels.
  useEffect(() => {
    let cancelled = false;
    setVideo(null);
    setManifest(null);
    setPageError(null);
    if (!Number.isInteger(videoId)) {
      setPageError("This address does not point to a video.");
      return;
    }
    Promise.all([api.getVideo(videoId), api.getManifest(videoId), api.listCategories()]).then(
      ([loadedVideo, loadedManifest, loadedCategories]) => {
        if (cancelled) return;
        setVideo(loadedVideo);
        setManifest(loadedManifest);
        setCategories(loadedCategories);
        setActiveLabel((current) => current || loadedCategories[0]?.name || "object");
      },
      (reason) => !cancelled && setPageError(reason instanceof Error ? reason.message : "The video could not be loaded."),
    );
    return () => {
      cancelled = true;
    };
  }, [videoId]);

  const player = useFramePlayer(video, manifest);
  const boxes = useFrameBoxes(video?.id ?? null, player.displayed, player.frameCount);
  const { displayed, requested, frameCount, playing, goTo, setPlaying } = player;
  const { flush } = boxes;

  const image = useMemo(
    () => ({ width: displayed?.width ?? video?.width ?? 16, height: displayed?.height ?? video?.height ?? 9 }),
    [displayed, video],
  );
  const labelNames = useMemo(() => categories.map((category) => category.name), [categories]);
  const colorOf = useCallback((label: string) => labelColor(label, labelNames), [labelNames]);
  /** Editing is allowed only on a still frame whose boxes are loaded. */
  const editable = !playing && !player.loading && boxes.ready;

  // Report save problems once, when they happen.
  useEffect(() => {
    if (boxes.saveStatus === "error" && boxes.saveMessage) toast("error", boxes.saveMessage);
  }, [boxes.saveStatus, boxes.saveMessage, toast]);

  // Warn before closing the tab with unsaved work.
  useEffect(() => {
    if (!boxes.dirty) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [boxes.dirty]);

  // After a MOUSE click on a button, give keyboard focus back to the page.
  // Otherwise Space would both run the play/pause shortcut and "press" the
  // focused button again. (event.detail is 0 for keyboard-triggered clicks.)
  useEffect(() => {
    const releaseFocus = (event: MouseEvent) => {
      const active = document.activeElement;
      if (event.detail > 0 && active instanceof HTMLButtonElement) active.blur();
    };
    document.addEventListener("click", releaseFocus);
    return () => document.removeEventListener("click", releaseFocus);
  }, []);

  /**
   * Every way of changing the frame goes through here: first save the
   * current frame; only if that worked, move. Unsaved boxes are never left
   * behind on a frame the reviewer can no longer see.
   */
  const navigate = useCallback(async (frameIndex: number) => {
    if (await flush()) goTo(frameIndex);
  }, [flush, goTo]);

  const togglePlay = useCallback(async () => {
    if (playing) return setPlaying(false);
    if (!(await flush())) return;
    if (requested >= frameCount - 1) goTo(0);       // at the end: play again from the start
    setPlaying(true);
  }, [playing, flush, requested, frameCount, goTo, setPlaying]);

  const annotatedFrames = useMemo(() => [...boxes.counts.keys()].sort((a, b) => a - b), [boxes.counts]);
  const goToAnnotated = useCallback((direction: 1 | -1) => {
    const target = direction === 1
      ? annotatedFrames.find((frame) => frame > requested)
      : [...annotatedFrames].reverse().find((frame) => frame < requested);
    if (target === undefined) toast("info", direction === 1 ? "No annotated frame after this one." : "No annotated frame before this one.");
    else void navigate(target);
  }, [annotatedFrames, requested, navigate, toast]);

  const pickLabel = useCallback((label: string) => {
    setActiveLabel(label);
    if (editable && boxes.selectedKey) boxes.setLabel(boxes.selectedKey, label);
  }, [editable, boxes]);

  const addLabel = useCallback(async (name: string) => {
    try {
      const created = await api.createCategory(name);
      setCategories((current) => (current.some((category) => category.id === created.id) ? current : [...current, created]));
      setActiveLabel(created.name);
    } catch (reason) {
      toast("error", reason instanceof Error ? reason.message : "The label could not be added.");
    }
  }, [toast]);

  const exportCoco = useCallback(async () => {
    if (!video) return;
    setExporting(true);
    try {
      if (!(await flush())) return;      // never export something the server does not have yet
      const { count, fileName } = await api.downloadCoco(video.id);
      toast("success", `Exported ${count} box${count === 1 ? "" : "es"} to ${fileName}`);
    } catch (reason) {
      toast("error", reason instanceof Error ? reason.message : "Export failed.");
    } finally {
      setExporting(false);
    }
  }, [video, flush, toast]);

  const removeSelected = useCallback(() => {
    if (editable && boxes.selectedKey) boxes.remove(boxes.selectedKey);
  }, [editable, boxes]);

  const copySelected = useCallback(() => {
    const selected = boxes.boxes.find((box) => box.key === boxes.selectedKey);
    if (!selected) return;
    clipboard.current = { label: selected.label, x: selected.x, y: selected.y, width: selected.width, height: selected.height };
    toast("info", "Box copied. Go to another frame and press V.");
  }, [boxes.boxes, boxes.selectedKey, toast]);

  const paste = useCallback(() => {
    const copied = clipboard.current;
    if (!editable || !copied) return;
    // If an identical box is already here (pasting on the same frame), nudge the copy so both are visible.
    const overlaps = boxes.boxes.some((box) => box.x === copied.x && box.y === copied.y);
    const rect = overlaps ? moveRect(copied, PASTE_OFFSET_PX, PASTE_OFFSET_PX, image) : copied;
    boxes.addBoxes([{ ...rect, label: copied.label }]);
  }, [editable, boxes, image]);

  const repeatPrevious = useCallback(async () => {
    if (!editable || !displayed || displayed.index === 0) return;
    const previous = await boxes.savedBoxesOf(displayed.index - 1);
    if (previous.length === 0) return toast("info", `Frame ${displayed.index - 1} has no saved boxes to repeat.`);
    boxes.addBoxes(previous.map(({ label, x, y, width, height }) => ({ label, x, y, width, height })));
  }, [editable, displayed, boxes, toast]);

  const zoomTo = useCallback((value: number) => setZoom(clamp(Math.round(value * 100) / 100, MIN_ZOOM, MAX_ZOOM)), []);
  const zoomBy = useCallback((factor: number) => setZoom((current) => clamp(Math.round(current * factor * 100) / 100, MIN_ZOOM, MAX_ZOOM)), []);

  const shortcuts: ShortcutMap = {
    " ": () => void togglePlay(),
    a: () => void navigate(requested - FRAME_STEP),
    arrowleft: () => void navigate(requested - FRAME_STEP),
    d: () => void navigate(requested + FRAME_STEP),
    arrowright: () => void navigate(requested + FRAME_STEP),
    "shift+a": () => void navigate(requested - BIG_FRAME_STEP),
    "shift+d": () => void navigate(requested + BIG_FRAME_STEP),
    home: () => void navigate(0),
    end: () => void navigate(frameCount - 1),
    n: () => goToAnnotated(1),
    p: () => goToAnnotated(-1),
    g: () => jumpInputRef.current?.focus(),
    delete: removeSelected,
    backspace: removeSelected,
    escape: () => (dialog ? setDialog(null) : boxes.select(null)),
    "mod+z": () => editable && boxes.undo(),
    "mod+shift+z": () => editable && boxes.redo(),
    "mod+y": () => editable && boxes.redo(),
    s: () => void flush(),
    c: copySelected,
    v: paste,
    r: () => void repeatPrevious(),
    "+": () => zoomBy(1.25),
    "=": () => zoomBy(1.25),
    "shift++": () => zoomBy(1.25),
    "-": () => zoomBy(1 / 1.25),
    "0": () => setZoom(1),
    "shift+?": () => setDialog("shortcuts"),
    "?": () => setDialog("shortcuts"),
  };
  labelNames.slice(0, 9).forEach((label, position) => {
    shortcuts[String(position + 1)] = () => pickLabel(label);
  });
  // While a dialog is open only Escape works, so typing "a" cannot move the frame behind it.
  useShortcuts(dialog ? { escape: shortcuts.escape } : shortcuts, video !== null);

  if (pageError) {
    return (
      <div className="page-message" role="alert">
        <AlertTriangle size={28} />
        <h2>Cannot open this video</h2>
        <p>{pageError}</p>
        <Link className="button is-primary" to="/">Back to library</Link>
      </div>
    );
  }
  if (!video || !manifest) {
    return <div className="page-message"><Loader2 size={24} className="spin" /> Loading video…</div>;
  }
  if (video.processing_status !== "ready" || frameCount === 0) {
    return (
      <div className="page-message" role="alert">
        <AlertTriangle size={28} />
        <h2>This video is not ready</h2>
        <p>{video.error_message ?? `Status: ${video.processing_status}`}</p>
        <Link className="button is-primary" to="/">Back to library</Link>
      </div>
    );
  }

  return (
    <div className="workspace">
      <Toolbar
        video={video} saveStatus={boxes.saveStatus} saveMessage={boxes.saveMessage}
        canUndo={editable && boxes.canUndo} canRedo={editable && boxes.canRedo} exporting={exporting}
        onUndo={boxes.undo} onRedo={boxes.redo} onSave={() => void flush()} onExport={() => void exportCoco()}
        onShowShortcuts={() => setDialog("shortcuts")}
      />
      <main className="workspace-main">
        <div className="viewer-column">
          <div className="frame-hud mono" aria-live="off">
            <span>frame <strong data-testid="hud-frame">{displayed ? displayed.index : "–"}</strong></span>
            <button className="hud-button" onClick={() => setDialog("diagnostics")} title="Check frame accuracy on this video" data-testid="open-diagnostics">
              <Gauge size={13} /> accuracy
            </button>
          </div>
          <Viewer
            frame={displayed} image={image} zoom={zoom} loading={player.loading} error={player.error}
            onRetry={player.retry} onZoomBy={zoomBy}
          >
            {(scale) => (
              <BoxOverlay
                image={image} scale={scale} boxes={boxes.boxes} selectedKey={boxes.selectedKey} interactive={editable}
                colorOf={colorOf} onCreate={(rect) => boxes.addBox(rect, activeLabel)} onChange={boxes.setRect} onSelect={boxes.select}
              />
            )}
          </Viewer>
          <Timeline frameCount={frameCount} current={requested} counts={boxes.counts} onSeek={(frame) => void navigate(frame)} />
          <Transport
            frameCount={frameCount} requested={requested} displayed={displayed} manifest={manifest}
            playing={playing} speed={player.speed} zoom={zoom} hasAnnotatedFrames={annotatedFrames.length > 0}
            onStep={(delta) => void navigate(requested + delta * FRAME_STEP)} onJump={(frame) => void navigate(frame)}
            onTogglePlay={() => void togglePlay()} onSpeed={player.setSpeed} onAnnotated={goToAnnotated}
            onZoom={zoomTo} jumpInputRef={jumpInputRef}
          />
        </div>
        <SidePanel
          categories={categories} activeLabel={activeLabel} colorOf={colorOf} onPickLabel={pickLabel} onAddLabel={addLabel}
          boxes={boxes.boxes} boxesReady={boxes.ready} boxesError={boxes.loadError} selectedKey={boxes.selectedKey}
          savedBox={boxes.savedBox} editable={editable} onSelect={boxes.select} onLabel={boxes.setLabel} onRemove={boxes.remove}
          frame={displayed} manifest={manifest} image={image}
        />
      </main>
      {dialog === "shortcuts" && <ShortcutsDialog onClose={() => setDialog(null)} />}
      {dialog === "diagnostics" && <DiagnosticsDialog video={video} onClose={() => setDialog(null)} />}
    </div>
  );
}
