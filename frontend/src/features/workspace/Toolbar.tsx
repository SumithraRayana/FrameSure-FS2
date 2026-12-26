/** Top bar of the workspace: where am I, is my work saved, undo/redo, export. */
import { AlertTriangle, ArrowLeft, Check, Download, Keyboard, Loader2, PencilLine, Redo2, Undo2 } from "lucide-react";
import { Link } from "react-router-dom";
import type { Video } from "../../types";
import { formatFps } from "../../utils/format";
import type { SaveStatus } from "./useFrameBoxes";

interface Props {
  video: Video;
  saveStatus: SaveStatus;
  saveMessage?: string;
  canUndo: boolean;
  canRedo: boolean;
  exporting: boolean;
  onUndo: () => void;
  onRedo: () => void;
  onSave: () => void;
  onExport: () => void;
  onShowShortcuts: () => void;
}

const SAVE_LABEL: Record<SaveStatus, string> = {
  saved: "All changes saved",
  dirty: "Unsaved changes",
  saving: "Saving…",
  error: "Not saved",
};

export function Toolbar(props: Props) {
  const { video, saveStatus } = props;
  const saveIcon = {
    saved: <Check size={14} />, dirty: <PencilLine size={14} />,
    saving: <Loader2 size={14} className="spin" />, error: <AlertTriangle size={14} />,
  }[saveStatus];

  return (
    <header className="toolbar">
      <Link to="/" className="icon-button" title="Back to library" aria-label="Back to library">
        <ArrowLeft size={18} />
      </Link>
      <div className="toolbar-title">
        <strong title={video.original_filename}>{video.original_filename}</strong>
        <span className="muted">
          {video.width}×{video.height} · {video.frame_count} frames · {formatFps(video)}
        </span>
      </div>
      <span className={`badge badge-${video.frame_rate_mode}`} title={
        video.frame_rate_mode === "vfr"
          ? `Variable frame rate: gaps between frames range from ${video.min_frame_gap_ms?.toFixed(1)} to ${video.max_frame_gap_ms?.toFixed(1)} ms`
          : "Constant frame rate: every gap between frames is equal"
      }>
        {video.frame_rate_mode?.toUpperCase()}
      </span>

      <div className="toolbar-spacer" />

      <button
        className={`save-status save-${saveStatus}`} data-testid="save-status" data-status={saveStatus}
        title={saveStatus === "error" ? `${props.saveMessage ?? ""} Click or press S to retry.` : "Save now (S)"}
        onClick={props.onSave}
      >
        {saveIcon} {SAVE_LABEL[saveStatus]}
      </button>
      <div className="toolbar-divider" />
      <button className="icon-button" title="Undo (Ctrl/Cmd+Z)" data-testid="undo" disabled={!props.canUndo} onClick={props.onUndo}><Undo2 size={17} /></button>
      <button className="icon-button" title="Redo (Ctrl/Cmd+Shift+Z)" data-testid="redo" disabled={!props.canRedo} onClick={props.onRedo}><Redo2 size={17} /></button>
      <div className="toolbar-divider" />
      <button className="icon-button" title="Keyboard shortcuts (?)" onClick={props.onShowShortcuts}><Keyboard size={17} /></button>
      <button className="button is-primary" data-testid="export" disabled={props.exporting} onClick={props.onExport}>
        {props.exporting ? <Loader2 size={15} className="spin" /> : <Download size={15} />} Export COCO
      </button>
    </header>
  );
}
