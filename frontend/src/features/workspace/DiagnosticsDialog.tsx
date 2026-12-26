/** "Prove it" dialog: run random jumps on this video and list every miss. */
import { useState } from "react";
import { FlaskConical, Loader2, Play, X } from "lucide-react";
import { Link } from "react-router-dom";
import * as api from "../../services/api";
import type { AccuracyCheck, Video } from "../../types";
import { formatSeconds } from "../../utils/format";

export function DiagnosticsDialog({ video, onClose }: { video: Video; onClose: () => void }) {
  const [result, setResult] = useState<AccuracyCheck | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [seed, setSeed] = useState(2026);
  const hasBurnedInNumbers = video.kind === "test_cfr" || video.kind === "test_vfr";

  const run = async () => {
    setRunning(true);
    setError(null);
    try {
      setResult(await api.runAccuracyCheck(video.id, 20, seed));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "The check failed to run.");
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="dialog-backdrop" onClick={onClose}>
      <div className="dialog is-wide" role="dialog" aria-modal="true" aria-label="Frame accuracy" onClick={(event) => event.stopPropagation()}>
        <div className="dialog-header">
          <h2>Frame accuracy check</h2>
          <button className="icon-button" onClick={onClose} aria-label="Close"><X size={18} /></button>
        </div>
        <p className="muted">
          Requests 20 random frames by index and checks, for each one, the index the server reports, the SHA-256 of the
          returned picture against the value stored at extraction
          {hasBurnedInNumbers ? ", and the number drawn on the picture itself." : ". This clip has no number drawn on its pictures, so that third check is skipped."}
        </p>
        <div className="inline-form">
          <label htmlFor="seed" className="muted">Random seed</label>
          <input id="seed" className="input seed-input" type="number" value={seed} onChange={(event) => setSeed(Number(event.target.value) || 0)} />
          <button className="button is-primary" onClick={run} disabled={running} data-testid="run-accuracy">
            {running ? <Loader2 size={15} className="spin" /> : <Play size={15} />} Run 20 jumps
          </button>
          {hasBurnedInNumbers && (
            <Link className="button" to={`/videos/${video.id}/seek-lab`}>
              <FlaskConical size={15} /> Compare with &lt;video&gt; seeking
            </Link>
          )}
        </div>
        {error && <p className="text-error" role="alert">{error}</p>}
        {result && (
          <>
            <div className="stat-row" data-testid="accuracy-summary">
              <div className="stat"><span>{result.summary.jumps_tested}</span>jumps tested</div>
              <div className="stat is-good"><span>{result.summary.correct_frame}</span>correct frame</div>
              <div className={result.summary.off_by_one ? "stat is-bad" : "stat"}><span>{result.summary.off_by_one}</span>off by one</div>
              <div className={result.summary.off_by_more ? "stat is-bad" : "stat"}><span>{result.summary.off_by_more}</span>off by more</div>
            </div>
            <div className="table-scroll">
              <table className="data-table mono">
                <thead>
                  <tr><th>#</th><th>requested</th><th>returned</th><th>on picture</th><th>time</th><th>checksum</th><th>result</th></tr>
                </thead>
                <tbody>
                  {result.results.map((row) => (
                    <tr key={row.jump} className={row.correct ? "" : "is-miss"}>
                      <td>{row.jump}</td>
                      <td>{row.requested_frame}</td>
                      <td>{row.returned_frame}</td>
                      <td>{result.burned_in_numbers_checked ? row.burned_in_number ?? "unreadable" : "n/a"}</td>
                      <td>{formatSeconds(row.timestamp_seconds)}</td>
                      <td>{row.checksum_ok ? "match" : "MISMATCH"}</td>
                      <td>{row.correct ? "correct" : `MISS (${row.error_frames ?? "?"})`}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
