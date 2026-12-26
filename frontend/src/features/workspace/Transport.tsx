/** Playback and navigation controls under the viewer. */
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight, Pause, Play, ZoomIn, ZoomOut } from "lucide-react";
import type { FrameManifest, LoadedFrame } from "../../types";
import { formatSeconds } from "../../utils/format";
import { PLAYBACK_SPEEDS } from "./useFramePlayer";

interface Props {
  frameCount: number;
  requested: number;
  displayed: LoadedFrame | null;
  manifest: FrameManifest | null;
  playing: boolean;
  speed: number;
  zoom: number;
  hasAnnotatedFrames: boolean;
  onStep: (delta: number) => void;
  onJump: (frameIndex: number) => void;
  onTogglePlay: () => void;
  onSpeed: (speed: number) => void;
  onAnnotated: (direction: 1 | -1) => void;
  onZoom: (zoom: number) => void;
  /** The workspace focuses this input when the reviewer presses G. */
  jumpInputRef: React.RefObject<HTMLInputElement | null>;
}

export function Transport(props: Props) {
  const { frameCount, requested, displayed, manifest, playing, speed, zoom } = props;
  const [text, setText] = useState(String(requested));
  const [invalid, setInvalid] = useState(false);
  const editing = useRef(false);

  // Mirror the current frame into the box unless the reviewer is typing in it.
  useEffect(() => {
    if (!editing.current) setText(String(requested));
  }, [requested]);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const value = Number(text.trim());
    if (text.trim() === "" || !Number.isInteger(value) || value < 0 || value > frameCount - 1) {
      setInvalid(true);
      return;
    }
    setInvalid(false);
    editing.current = false;
    props.onJump(value);
    props.jumpInputRef.current?.blur();
  };

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Escape") {
      editing.current = false;
      setInvalid(false);
      setText(String(requested));
      event.currentTarget.blur();
    }
  };

  const lastTimestamp = manifest && frameCount > 0 ? manifest.timestamps[frameCount - 1] : null;

  return (
    <div className="transport">
      <div className="transport-group">
        <button className="icon-button" title="Previous annotated frame (P)" disabled={!props.hasAnnotatedFrames} onClick={() => props.onAnnotated(-1)}>
          <ChevronsLeft size={18} />
        </button>
        <button className="icon-button" title="Previous frame (A or ←)" data-testid="prev-frame" disabled={requested <= 0} onClick={() => props.onStep(-1)}>
          <ChevronLeft size={18} />
        </button>
        <button className="icon-button is-primary" title="Play / pause (Space)" data-testid="play-toggle" onClick={props.onTogglePlay}>
          {playing ? <Pause size={18} /> : <Play size={18} />}
        </button>
        <button className="icon-button" title="Next frame (D or →)" data-testid="next-frame" disabled={requested >= frameCount - 1} onClick={() => props.onStep(1)}>
          <ChevronRight size={18} />
        </button>
        <button className="icon-button" title="Next annotated frame (N)" disabled={!props.hasAnnotatedFrames} onClick={() => props.onAnnotated(1)}>
          <ChevronsRight size={18} />
        </button>
      </div>

      <form className="transport-group frame-jump" onSubmit={submit} noValidate>
        <label htmlFor="frame-jump">Frame</label>
        <input
          id="frame-jump" ref={props.jumpInputRef} data-testid="frame-jump" inputMode="numeric" autoComplete="off"
          className={invalid ? "input is-invalid" : "input"} value={text}
          aria-invalid={invalid} aria-describedby="frame-jump-hint"
          onFocus={(event) => {
            editing.current = true;
            event.currentTarget.select();
          }}
          onBlur={() => {
            editing.current = false;
            setInvalid(false);
            setText(String(requested));
          }}
          onChange={(event) => {
            setText(event.target.value);
            setInvalid(false);
          }}
          onKeyDown={onKeyDown}
        />
        <span className="muted mono" id="frame-jump-hint">
          {invalid ? <span className="text-error" role="alert">enter 0–{frameCount - 1}</span> : <>/ {Math.max(frameCount - 1, 0)}</>}
        </span>
      </form>

      <div className="transport-group mono" title="Presentation time of the frame on screen / of the last frame">
        <span data-testid="timestamp">{formatSeconds(displayed?.timestampSeconds)}</span>
        <span className="muted">/ {formatSeconds(lastTimestamp)}</span>
      </div>

      <div className="transport-spacer" />

      <div className="transport-group">
        <label htmlFor="speed" className="muted">Speed</label>
        <select id="speed" className="input" value={speed} onChange={(event) => props.onSpeed(Number(event.target.value))}>
          {PLAYBACK_SPEEDS.map((option) => <option key={option} value={option}>{option}×</option>)}
        </select>
      </div>
      <div className="transport-group">
        <button className="icon-button" title="Zoom out (−)" onClick={() => props.onZoom(zoom / 1.25)}><ZoomOut size={16} /></button>
        <button className="button is-ghost mono zoom-readout" title="Fit to view (0)" onClick={() => props.onZoom(1)}>
          {zoom === 1 ? "Fit" : `${Math.round(zoom * 100)}%`}
        </button>
        <button className="icon-button" title="Zoom in (+)" onClick={() => props.onZoom(zoom * 1.25)}><ZoomIn size={16} /></button>
      </div>
    </div>
  );
}
