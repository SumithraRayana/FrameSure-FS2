/**
 * Seek Lab: a measurement, not a feature.
 *
 * It plays the ORIGINAL video file in a normal <video> element and tries the
 * usual ways of "jumping to frame N" by time. After each seek it photographs
 * what the browser really shows and asks the API to read the number drawn on
 * the picture. The result shows, in the reviewer's own browser, how often
 * time-based seeking lands on a different frame than the one requested, next
 * to the index-based approach this tool uses for annotation.
 */
import { useEffect, useRef, useState } from "react";
import { ArrowLeft, Download, Loader2, Play } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import * as api from "../../services/api";
import type { FrameManifest, Video } from "../../types";

interface Strategy {
  id: string;
  name: string;
  formula: string;
  /** Seconds to assign to video.currentTime for frame n. */
  timeFor: (n: number, video: Video, manifest: FrameManifest) => number;
}

export const STRATEGIES: Strategy[] = [
  {
    id: "index_over_fps", name: "frame ÷ fps", formula: "currentTime = n / average_fps",
    timeFor: (n, video) => n / (video.average_fps || 30),
  },
  {
    id: "exact_pts", name: "exact frame timestamp", formula: "currentTime = pts[n] × time_base",
    timeFor: (n, _video, manifest) => manifest.timestamps[n],
  },
  {
    id: "mid_frame", name: "middle of the frame", formula: "currentTime = (t[n] + t[n+1]) / 2",
    timeFor: (n, _video, manifest) => {
      const start = manifest.timestamps[n];
      const end = n + 1 < manifest.frame_count ? manifest.timestamps[n + 1] : start + (manifest.timestamps[n] - manifest.timestamps[n - 1]);
      return (start + end) / 2;
    },
  },
];

interface Row {
  requested: number;
  /** strategy id -> frame number read from the picture (null = unreadable) */
  shown: Record<string, number | null>;
  indexed: number | null;
}

const SEEK_TIMEOUT_MS = 3000;
const FRAME_PRESENT_TIMEOUT_MS = 300;

function waitForEvent(target: EventTarget, name: string, timeoutMs: number): Promise<void> {
  return new Promise((resolve) => {
    const done = () => {
      target.removeEventListener(name, done);
      window.clearTimeout(timer);
      resolve();
    };
    const timer = window.setTimeout(done, timeoutMs);
    target.addEventListener(name, done, { once: true });
  });
}

/** Seek, wait until the browser has presented a frame, and return a PNG of it. */
async function seekAndCapture(video: HTMLVideoElement, canvas: HTMLCanvasElement, seconds: number): Promise<Blob> {
  const seeked = waitForEvent(video, "seeked", SEEK_TIMEOUT_MS);
  video.currentTime = seconds;
  await seeked;
  await new Promise<void>((resolve) => {
    const timer = window.setTimeout(resolve, FRAME_PRESENT_TIMEOUT_MS);
    // Fires when a new frame has been handed to the compositor (not on every browser).
    video.requestVideoFrameCallback?.(() => {
      window.clearTimeout(timer);
      resolve();
    });
  });
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext("2d")!.drawImage(video, 0, 0);
  return new Promise((resolve, reject) => canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("capture failed"))), "image/png"));
}

function tally(rows: Row[], pick: (row: Row) => number | null) {
  let correct = 0, offByOne = 0, offByMore = 0;
  for (const row of rows) {
    const shown = pick(row);
    const distance = shown === null ? Infinity : Math.abs(shown - row.requested);
    if (distance === 0) correct++;
    else if (distance === 1) offByOne++;
    else offByMore++;
  }
  return { correct, offByOne, offByMore };
}

/** One table cell: the frame that was really shown, with its distance from the requested one. */
function Shown({ requested, shown }: { requested: number; shown: number | null }) {
  if (shown === null) return <td className="is-miss-cell">unreadable</td>;
  const delta = shown - requested;
  return <td className={delta === 0 ? "" : "is-miss-cell"}>{shown}{delta !== 0 && ` (${delta > 0 ? "+" : ""}${delta})`}</td>;
}

export function SeekLabPage() {
  const videoId = Number(useParams().videoId);
  const [video, setVideo] = useState<Video | null>(null);
  const [manifest, setManifest] = useState<FrameManifest | null>(null);
  const [rows, setRows] = useState<Row[]>([]);
  const [state, setState] = useState<"idle" | "running" | "done">("idle");
  const [error, setError] = useState<string | null>(null);
  const [seed, setSeed] = useState(2026);
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    Promise.all([api.getVideo(videoId), api.getManifest(videoId)]).then(
      ([loadedVideo, loadedManifest]) => {
        setVideo(loadedVideo);
        setManifest(loadedManifest);
      },
      (reason) => setError(reason instanceof Error ? reason.message : "Could not load the video."),
    );
  }, [videoId]);

  const supported = video?.kind === "test_cfr" || video?.kind === "test_vfr";

  const run = async () => {
    const element = videoRef.current;
    const canvas = canvasRef.current;
    if (!video || !manifest || !element || !canvas) return;
    setState("running");
    setError(null);
    setRows([]);
    try {
      if (element.readyState < 1) await waitForEvent(element, "loadedmetadata", 10000);
      // The same seeded jumps the API check uses; its result is our "indexed" column.
      const indexed = await api.runAccuracyCheck(video.id, 20, seed);
      const collected: Row[] = [];
      for (const jump of indexed.results) {
        const row: Row = { requested: jump.requested_frame, shown: {}, indexed: jump.burned_in_number };
        for (const strategy of STRATEGIES) {
          const snapshot = await seekAndCapture(element, canvas, strategy.timeFor(jump.requested_frame, video, manifest));
          row.shown[strategy.id] = (await api.readFrameNumber(snapshot)).number;
        }
        collected.push(row);
        setRows([...collected]);
      }
      setState("done");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "The measurement failed.");
      setState("idle");
    }
  };

  const report = {
    video: video?.original_filename, frame_rate_mode: video?.frame_rate_mode, seed, user_agent: navigator.userAgent,
    strategies: Object.fromEntries(STRATEGIES.map((strategy) => [strategy.id, { formula: strategy.formula, ...tally(rows, (row) => row.shown[strategy.id] ?? null) }])),
    indexed_frames: tally(rows, (row) => row.indexed),
    jumps: rows,
  };

  const download = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `seek_lab_${video?.kind ?? "video"}.json`;
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="library seek-lab">
      <header className="library-header">
        <div className="brand">
          <Link to={`/videos/${videoId}`} className="icon-button" aria-label="Back to workspace"><ArrowLeft size={18} /></Link>
          <div>
            <h1>Seek Lab</h1>
            <span className="muted">{video?.original_filename ?? "…"} · what does a &lt;video&gt; element show after a time-based seek?</span>
          </div>
        </div>
      </header>

      {error && <p className="text-error" role="alert">{error}</p>}
      {video && !supported && (
        <p className="page-message is-inline">This measurement needs a clip with the frame number drawn on every picture. Open one of the two test clips.</p>
      )}
      {video && supported && (
        <>
          <div className="seek-lab-top">
            <video ref={videoRef} src={api.originalFileUrl(video.id)} muted playsInline preload="auto" className="seek-lab-video" />
            <div>
              <p className="muted">
                For 20 random frame numbers, each strategy sets <code>video.currentTime</code>, waits for the seek to finish, and the number
                on the displayed picture is read back. The last column is this tool's own path: the frame image requested by index.
              </p>
              <div className="inline-form">
                <label htmlFor="lab-seed" className="muted">Random seed</label>
                <input id="lab-seed" className="input seed-input" type="number" value={seed} onChange={(event) => setSeed(Number(event.target.value) || 0)} />
                <button className="button is-primary" onClick={() => void run()} disabled={state === "running"} data-testid="seek-lab-run">
                  {state === "running" ? <Loader2 size={15} className="spin" /> : <Play size={15} />} Run 20 jumps
                </button>
                <button className="button" onClick={download} disabled={state !== "done"}><Download size={15} /> Save result</button>
              </div>
            </div>
          </div>
          <canvas ref={canvasRef} hidden />

          {rows.length > 0 && (
            <div className="table-scroll" data-testid="seek-lab-table" data-state={state}>
              <table className="data-table mono">
                <thead>
                  <tr>
                    <th>requested</th>
                    {STRATEGIES.map((strategy) => <th key={strategy.id} title={strategy.formula}>{strategy.name}</th>)}
                    <th>indexed frame (this tool)</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => (
                    <tr key={row.requested}>
                      <td>{row.requested}</td>
                      {STRATEGIES.map((strategy) => <Shown key={strategy.id} requested={row.requested} shown={row.shown[strategy.id] ?? null} />)}
                      <Shown requested={row.requested} shown={row.indexed} />
                    </tr>
                  ))}
                </tbody>
                {state === "done" && (
                  <tfoot>
                    {(["correct", "offByOne", "offByMore"] as const).map((key) => (
                      <tr key={key}>
                        <th>{{ correct: "correct frame", offByOne: "off by one", offByMore: "off by more" }[key]}</th>
                        {STRATEGIES.map((strategy) => <td key={strategy.id}>{tally(rows, (row) => row.shown[strategy.id] ?? null)[key]} / {rows.length}</td>)}
                        <td>{tally(rows, (row) => row.indexed)[key]} / {rows.length}</td>
                      </tr>
                    ))}
                  </tfoot>
                )}
              </table>
            </div>
          )}
          {state === "done" && <pre hidden data-testid="seek-lab-json">{JSON.stringify(report)}</pre>}
        </>
      )}
    </div>
  );
}
