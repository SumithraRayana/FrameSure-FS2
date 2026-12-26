/** Drag-and-drop / file-picker upload with progress and clear error messages. */
import { useRef, useState, type DragEvent } from "react";
import { AlertTriangle, Loader2, UploadCloud } from "lucide-react";
import * as api from "../../services/api";
import type { Video } from "../../types";

/** Mirrors backend ALLOWED_EXTENSIONS: a fast, friendly first check. The server decides for real. */
export const ACCEPTED_EXTENSIONS = [".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi"];

type Phase =
  | { name: "idle" }
  | { name: "uploading"; fileName: string; fraction: number }
  | { name: "processing"; fileName: string }
  | { name: "error"; message: string };

export function validateFile(file: File): string | null {
  const extension = file.name.includes(".") ? file.name.slice(file.name.lastIndexOf(".")).toLowerCase() : "";
  if (!ACCEPTED_EXTENSIONS.includes(extension)) {
    return `"${file.name}" is not a supported video. Use one of: ${ACCEPTED_EXTENSIONS.join(", ")}.`;
  }
  if (file.size === 0) return `"${file.name}" is empty.`;
  return null;
}

export function UploadPanel({ onUploaded }: { onUploaded: (video: Video) => void }) {
  const [phase, setPhase] = useState<Phase>({ name: "idle" });
  const [dragOver, setDragOver] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const busy = phase.name === "uploading" || phase.name === "processing";

  const start = async (file: File | undefined) => {
    if (!file || busy) return;
    const problem = validateFile(file);
    if (problem) return setPhase({ name: "error", message: problem });
    setPhase({ name: "uploading", fileName: file.name, fraction: 0 });
    try {
      const video = await api.uploadVideo(file, (fraction) => {
        setPhase(fraction < 1 ? { name: "uploading", fileName: file.name, fraction } : { name: "processing", fileName: file.name });
      });
      setPhase({ name: "idle" });
      onUploaded(video);
    } catch (reason) {
      setPhase({ name: "error", message: reason instanceof Error ? reason.message : "Upload failed." });
    } finally {
      if (inputRef.current) inputRef.current.value = "";     // allow picking the same file again
    }
  };

  const onDrop = (event: DragEvent) => {
    event.preventDefault();
    setDragOver(false);
    void start(event.dataTransfer.files[0]);
  };

  return (
    <div
      className={`upload-panel ${dragOver ? "is-drag-over" : ""} ${busy ? "is-busy" : ""}`}
      onDragOver={(event) => {
        event.preventDefault();
        setDragOver(true);
      }}
      onDragLeave={() => setDragOver(false)}
      onDrop={onDrop}
      data-testid="upload-panel"
    >
      <input
        ref={inputRef} type="file" hidden accept={[...ACCEPTED_EXTENSIONS, "video/*"].join(",")} data-testid="upload-input"
        onChange={(event) => void start(event.target.files?.[0])}
      />
      {phase.name === "uploading" && (
        <div className="upload-status" role="status">
          <Loader2 size={20} className="spin" />
          <div>
            <strong>Uploading {phase.fileName}</strong>
            <div className="progress"><div style={{ width: `${Math.round(phase.fraction * 100)}%` }} /></div>
            <span className="muted">{Math.round(phase.fraction * 100)}%</span>
          </div>
        </div>
      )}
      {phase.name === "processing" && (
        <div className="upload-status" role="status">
          <Loader2 size={20} className="spin" />
          <div>
            <strong>Extracting frames from {phase.fileName}</strong>
            <div className="progress is-indeterminate"><div /></div>
            <span className="muted">Every frame is decoded once and indexed. A short clip takes a few seconds.</span>
          </div>
        </div>
      )}
      {!busy && (
        <>
          <UploadCloud size={26} />
          <div>
            <strong>Drop a video here</strong> <span className="muted">or</span>{" "}
            <button className="button is-primary" onClick={() => inputRef.current?.click()}>Choose a file</button>
            <div className="muted upload-hint">{ACCEPTED_EXTENSIONS.join("  ")} · short clips (under a few minutes)</div>
          </div>
        </>
      )}
      {phase.name === "error" && (
        <div className="upload-error" role="alert" data-testid="upload-error">
          <AlertTriangle size={16} /> {phase.message}
        </div>
      )}
    </div>
  );
}
