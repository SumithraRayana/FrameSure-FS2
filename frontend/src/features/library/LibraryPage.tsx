/** The start page: every video with its facts, plus upload. */
import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, Film, Loader2, RefreshCw, Trash2 } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { useToast } from "../../components/Toast";
import * as api from "../../services/api";
import type { Video } from "../../types";
import { formatBytes, formatFps, formatSeconds } from "../../utils/format";
import { UploadPanel } from "./UploadPanel";

const KIND_LABEL: Record<Video["kind"], string> = {
  upload: "Upload", test_cfr: "Test clip", test_vfr: "Test clip", demo: "Demo",
};

export function LibraryPage() {
  const [videos, setVideos] = useState<Video[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();
  const toast = useToast();

  const load = useCallback(() => {
    setError(null);
    api.listVideos().then(setVideos, (reason) => setError(reason instanceof Error ? reason.message : "Could not load videos."));
  }, []);
  useEffect(load, [load]);

  const remove = async (video: Video) => {
    if (!window.confirm(`Delete "${video.original_filename}" and all its boxes? This cannot be undone.`)) return;
    try {
      await api.deleteVideo(video.id);
      toast("success", `Deleted ${video.original_filename}`);
      load();
    } catch (reason) {
      toast("error", reason instanceof Error ? reason.message : "Delete failed.");
    }
  };

  return (
    <div className="library">
      <header className="library-header">
        <div className="brand">
          <img src="/favicon.svg" alt="" width={28} height={28} />
          <div>
            <h1>FrameSure</h1>
            <span className="muted">Frame-accurate video annotation</span>
          </div>
        </div>
        <button className="button" onClick={load} title="Reload the list"><RefreshCw size={15} /> Refresh</button>
      </header>

      <UploadPanel onUploaded={(video) => {
        toast("success", `${video.original_filename}: ${video.frame_count} frames indexed`);
        navigate(`/videos/${video.id}`);
      }} />

      <section className="library-list">
        <h2>Videos {videos && <span className="count">{videos.length}</span>}</h2>
        {error && (
          <div className="page-message is-inline" role="alert">
            <AlertTriangle size={22} /> <span>{error}</span>
            <button className="button" onClick={load}>Try again</button>
          </div>
        )}
        {!error && videos === null && <div className="page-message is-inline"><Loader2 size={20} className="spin" /> Loading…</div>}
        {!error && videos?.length === 0 && (
          <div className="page-message is-inline">
            <Film size={22} /> <span>No videos yet. Upload a clip above to start annotating.</span>
          </div>
        )}
        {videos && videos.length > 0 && (
          <table className="data-table video-table">
            <thead>
              <tr>
                <th>Name</th><th>Type</th><th>Frame rate</th><th>Size</th>
                <th className="is-number">Frames</th><th className="is-number">Length</th><th className="is-number">Boxes</th>
                <th>Status</th><th />
              </tr>
            </thead>
            <tbody>
              {videos.map((video) => (
                <tr key={video.id} data-testid={`video-row-${video.kind}`}>
                  <td>
                    {video.processing_status === "ready"
                      ? <Link to={`/videos/${video.id}`} className="video-link">{video.original_filename}</Link>
                      : <span>{video.original_filename}</span>}
                    <div className="muted mono">#{video.id} · {formatBytes(video.file_size)}</div>
                  </td>
                  <td>{KIND_LABEL[video.kind]}</td>
                  <td>
                    {video.frame_rate_mode && <span className={`badge badge-${video.frame_rate_mode}`}>{video.frame_rate_mode.toUpperCase()}</span>}{" "}
                    <span className="mono">{video.processing_status === "ready" ? formatFps(video) : ""}</span>
                  </td>
                  <td className="mono">{video.width ? `${video.width}×${video.height}` : "–"}</td>
                  <td className="mono is-number">{video.frame_count}</td>
                  <td className="mono is-number">{formatSeconds(video.duration)}</td>
                  <td className="mono is-number">{video.box_count ?? 0}</td>
                  <td>
                    <span className={`status status-${video.processing_status}`} title={video.error_message ?? undefined}>
                      {video.processing_status}
                    </span>
                  </td>
                  <td>
                    <div className="row-actions">
                      {video.processing_status === "ready" && <Link className="button is-primary" to={`/videos/${video.id}`}>Open</Link>}
                      <button className="icon-button is-danger" title="Delete video" onClick={() => void remove(video)}><Trash2 size={16} /></button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </div>
  );
}
