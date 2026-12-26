/**
 * Shows the current frame at the right size and hosts the box overlay.
 *
 * Layout:  viewport (scrolls when zoomed)  >  stage (exactly the picture)
 *          stage = <canvas> with the frame + <svg> overlay on top.
 */
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { AlertTriangle, Loader2, RotateCcw } from "lucide-react";
import type { LoadedFrame, Size } from "../../types";
import { fitScale } from "../../utils/geometry";

const VIEWPORT_PADDING_PX = 24;

/** Follow an element's size (window resize, side panel toggle, ...). */
function useElementSize(): [React.RefObject<HTMLDivElement | null>, Size] {
  const ref = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState<Size>({ width: 0, height: 0 });
  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    const observer = new ResizeObserver(([entry]) => {
      setSize({ width: entry.contentRect.width, height: entry.contentRect.height });
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  return [ref, size];
}

interface Props {
  frame: LoadedFrame | null;
  image: Size;
  /** 1 = fit to view; 2 = twice that, ... */
  zoom: number;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  onZoomBy: (factor: number) => void;
  /** Receives the current scale (screen px per image px) and renders the overlay. */
  children: (scale: number) => ReactNode;
}

export function Viewer({ frame, image, zoom, loading, error, onRetry, onZoomBy, children }: Props) {
  const [viewportRef, viewport] = useElementSize();
  const canvasRef = useRef<HTMLCanvasElement>(null);

  const available = { width: viewport.width - 2 * VIEWPORT_PADDING_PX, height: viewport.height - 2 * VIEWPORT_PADDING_PX };
  const scale = fitScale(available, image) * zoom;
  const stageWidth = Math.max(image.width * scale, 1);
  const stageHeight = Math.max(image.height * scale, 1);

  // Paint the decoded frame BEFORE the browser shows this render, so the
  // picture, the frame counter and the boxes always change together.
  useLayoutEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !frame) return;
    canvas.width = frame.width;
    canvas.height = frame.height;
    canvas.getContext("2d")?.drawImage(frame.bitmap, 0, 0);
  }, [frame]);

  // Ctrl/Cmd + wheel zooms; a plain wheel scrolls the zoomed picture.
  useEffect(() => {
    const element = viewportRef.current;
    if (!element) return;
    const onWheel = (event: WheelEvent) => {
      if (!event.ctrlKey && !event.metaKey) return;
      event.preventDefault();
      onZoomBy(event.deltaY < 0 ? 1.15 : 1 / 1.15);
    };
    element.addEventListener("wheel", onWheel, { passive: false });
    return () => element.removeEventListener("wheel", onWheel);
  }, [viewportRef, onZoomBy]);

  return (
    <div className="viewer" ref={viewportRef}>
      <div className="viewer-center" style={{ minWidth: stageWidth + 2 * VIEWPORT_PADDING_PX, minHeight: stageHeight + 2 * VIEWPORT_PADDING_PX }}>
        <div
          className="stage"
          style={{ width: stageWidth, height: stageHeight }}
          data-testid="stage"
          data-frame-index={frame?.index ?? ""}
          data-frame-checksum={frame?.checksum ?? ""}
          data-frame-status={error ? "error" : loading ? "loading" : "ready"}
        >
          <canvas ref={canvasRef} className="stage-canvas" data-testid="frame-canvas" aria-label={frame ? `Frame ${frame.index}` : "No frame"} />
          {frame && viewport.width > 0 && children(scale)}
        </div>
      </div>
      {loading && !error && (
        <div className="viewer-badge" role="status">
          <Loader2 size={14} className="spin" /> Loading frame…
        </div>
      )}
      {error && (
        <div className="viewer-error" role="alert">
          <AlertTriangle size={22} />
          <strong>Frame could not be shown</strong>
          <span>{error}</span>
          <button className="button" onClick={onRetry}>
            <RotateCcw size={14} /> Try again
          </button>
        </div>
      )}
    </div>
  );
}
