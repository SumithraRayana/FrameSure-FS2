/**
 * The scrub bar. One horizontal position = one frame INDEX (not a time), so
 * every frame gets the same width even on a variable-frame-rate clip.
 * Small ticks mark frames that have saved boxes.
 */
import { useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import { clamp } from "../../utils/geometry";

interface Props {
  frameCount: number;
  current: number;
  /** frame index -> number of boxes */
  counts: Map<number, number>;
  onSeek: (frameIndex: number) => void;
}

const MARKER_COLOR = "#2dd4bf";

export function Timeline({ frameCount, current, counts, onSeek }: Props) {
  const trackRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [hover, setHover] = useState<{ frame: number; left: number } | null>(null);
  const [scrubbing, setScrubbing] = useState(false);
  const lastFrame = Math.max(frameCount - 1, 1);

  const frameAt = (clientX: number): { frame: number; left: number } => {
    const rect = trackRef.current!.getBoundingClientRect();
    const ratio = clamp((clientX - rect.left) / rect.width, 0, 1);
    return { frame: Math.round(ratio * lastFrame), left: ratio * rect.width };
  };

  // Draw the annotation markers on a canvas: cheap even for thousands of frames.
  useEffect(() => {
    const canvas = canvasRef.current;
    const track = trackRef.current;
    if (!canvas || !track) return;
    const draw = () => {
      const width = track.clientWidth;
      const ratio = window.devicePixelRatio || 1;
      canvas.width = Math.max(1, Math.round(width * ratio));
      canvas.height = Math.round(6 * ratio);
      const context = canvas.getContext("2d");
      if (!context) return;
      context.clearRect(0, 0, canvas.width, canvas.height);
      context.fillStyle = MARKER_COLOR;
      for (const frame of counts.keys()) {
        const x = (frame / lastFrame) * (canvas.width - 2 * ratio);
        context.fillRect(Math.round(x), 0, Math.max(2 * ratio, 1), canvas.height);
      }
    };
    draw();
    const observer = new ResizeObserver(draw);
    observer.observe(track);
    return () => observer.disconnect();
  }, [counts, lastFrame]);

  const onPointerDown = (event: ReactPointerEvent<HTMLDivElement>) => {
    event.currentTarget.setPointerCapture(event.pointerId);
    setScrubbing(true);
    onSeek(frameAt(event.clientX).frame);
  };
  const onPointerMove = (event: ReactPointerEvent<HTMLDivElement>) => {
    const position = frameAt(event.clientX);
    setHover(position);
    if (scrubbing) onSeek(position.frame);
  };

  return (
    <div className="timeline">
      <div
        className="timeline-track" ref={trackRef} data-testid="timeline"
        role="slider" aria-label="Frame" aria-valuemin={0} aria-valuemax={frameCount - 1} aria-valuenow={current}
        onPointerDown={onPointerDown} onPointerMove={onPointerMove}
        onPointerUp={() => setScrubbing(false)} onPointerLeave={() => setHover(null)}
      >
        <canvas ref={canvasRef} className="timeline-markers" />
        <div className="timeline-rail">
          <div className="timeline-progress" style={{ width: `${(current / lastFrame) * 100}%` }} />
        </div>
        <div className="timeline-playhead" style={{ left: `${(current / lastFrame) * 100}%` }} />
        {hover && <div className="timeline-tooltip" style={{ left: hover.left }}>{hover.frame}</div>}
      </div>
    </div>
  );
}
