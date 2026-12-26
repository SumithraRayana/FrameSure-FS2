/**
 * Every HTTP call the frontend makes lives in this file.
 * Components never call fetch() themselves.
 */
import type { AccuracyCheck, Box, Category, FrameBoxCount, FrameManifest, LoadedFrame, Rect, Video } from "../types";

/** nginx (Docker) and Vite (dev) both forward /api/* to the FastAPI server. */
export const API_BASE: string = import.meta.env.VITE_API_BASE ?? "/api";

export class ApiError extends Error {
  constructor(public status: number, message: string, public code?: string) {
    super(message);
    this.name = "ApiError";
  }
}

/** Thrown when the server returned a different frame than the one we asked for. */
export class FrameIdentityError extends Error {
  constructor(public requested: number, public received: string | null) {
    super(`Asked for frame ${requested} but the server answered with frame ${received ?? "unknown"}.`);
    this.name = "FrameIdentityError";
  }
}

/** Turn any error body the API can send into one readable sentence. */
export async function readError(response: Response): Promise<ApiError> {
  let message = `Request failed (${response.status})`;
  let code: string | undefined;
  try {
    const body = await response.json();
    code = body.code;
    if (typeof body.detail === "string") {
      message = body.detail;
    } else if (Array.isArray(body.detail)) {
      // Validation errors: [{loc: ["body", "width"], msg: "..."}]
      message = body.detail
        .map((problem: { loc?: unknown[]; msg?: string }) => `${(problem.loc ?? []).slice(1).join(".")}: ${problem.msg}`)
        .join("; ");
    }
  } catch {
    // Not JSON (e.g. the proxy's own error page): keep the generic message.
  }
  return new ApiError(response.status, message, code);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, init);
  } catch {
    throw new ApiError(0, "Cannot reach the server. Is the API running?");
  }
  if (!response.ok) throw await readError(response);
  return response.status === 204 ? (undefined as T) : ((await response.json()) as T);
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

// ---------------------------------------------------------------- videos

export const listVideos = () => request<Video[]>("/videos");
export const getVideo = (videoId: number) => request<Video>(`/videos/${videoId}`);
export const deleteVideo = (videoId: number) => request<void>(`/videos/${videoId}`, { method: "DELETE" });
export const getManifest = (videoId: number) => request<FrameManifest>(`/videos/${videoId}/frames`);
export const originalFileUrl = (videoId: number) => `${API_BASE}/videos/${videoId}/file`;

/**
 * Upload with progress. fetch() cannot report upload progress, so this one
 * call uses XMLHttpRequest. `onProgress(1)` means all bytes are sent and the
 * server is now extracting frames.
 */
export function uploadVideo(file: File, onProgress: (fraction: number) => void): Promise<Video> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const form = new FormData();
    form.append("file", file);
    xhr.open("POST", `${API_BASE}/videos`);
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(event.loaded / event.total);
    };
    xhr.upload.onload = () => onProgress(1);
    xhr.onerror = () => reject(new ApiError(0, "Upload failed: cannot reach the server."));
    xhr.onload = () => {
      let body: any = null;
      try {
        body = JSON.parse(xhr.responseText);
      } catch {
        /* handled below */
      }
      if (xhr.status === 201 && body) return resolve(body as Video);
      if (xhr.status === 413 && !body) return reject(new ApiError(413, "The file is too large to upload."));
      const detail = typeof body?.detail === "string" ? body.detail : `Upload failed (${xhr.status}).`;
      reject(new ApiError(xhr.status, detail, body?.code));
    };
    xhr.send(form);
  });
}

// ---------------------------------------------------------------- frames

/**
 * Download one frame image and VERIFY its identity.
 * The server repeats the frame index in the X-Frame-Index header; if it is
 * not the index we asked for, we refuse to show the picture.
 */
export async function fetchFrame(videoId: number, frameIndex: number, signal?: AbortSignal): Promise<LoadedFrame> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}/videos/${videoId}/frames/${frameIndex}/image`, { signal, cache: "no-store" });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(0, "Cannot reach the server. Is the API running?");
  }
  if (!response.ok) throw await readError(response);
  const reported = response.headers.get("X-Frame-Index");
  if (reported === null || Number(reported) !== frameIndex) throw new FrameIdentityError(frameIndex, reported);
  // Decode now, off-screen. The viewer can then paint the picture in the same
  // React commit that changes the frame number, so the two never disagree.
  const bitmap = await createImageBitmap(await response.blob());
  return {
    index: frameIndex,
    pts: Number(response.headers.get("X-Frame-Pts")),
    timestampSeconds: Number(response.headers.get("X-Frame-Timestamp")),
    checksum: response.headers.get("X-Frame-Checksum") ?? "",
    bitmap,
    width: bitmap.width,
    height: bitmap.height,
  };
}

// ---------------------------------------------------------------- boxes

export const listBoxesInRange = (videoId: number, frameStart: number, frameEnd: number) =>
  request<Box[]>(`/videos/${videoId}/boxes?frame_start=${frameStart}&frame_end=${frameEnd}`);

export const getBoxSummary = (videoId: number) => request<FrameBoxCount[]>(`/videos/${videoId}/boxes/summary`);

export const createBox = (videoId: number, frameIndex: number, frameChecksum: string, label: string, rect: Rect) =>
  request<Box>(`/videos/${videoId}/boxes`, json("POST", {
    frame_index: frameIndex,
    label,
    x: rect.x,
    y: rect.y,
    width: rect.width,
    height: rect.height,
    expected_frame_checksum: frameChecksum || undefined,
  }));

export const updateBox = (videoId: number, boxId: number, version: number, label: string, rect: Rect) =>
  request<Box>(`/videos/${videoId}/boxes`, json("PATCH", {
    id: boxId, version, label, x: rect.x, y: rect.y, width: rect.width, height: rect.height,
  }));

export const deleteBox = (videoId: number, boxId: number) =>
  request<void>(`/videos/${videoId}/boxes?box_id=${boxId}`, { method: "DELETE" });

export const listCategories = () => request<Category[]>("/categories");
export const createCategory = (name: string) => request<Category>("/categories", json("POST", { name }));

// ---------------------------------------------------------------- export + diagnostics

/** Fetch the COCO file and hand it to the browser as a download. Returns how many boxes it holds. */
export async function downloadCoco(videoId: number): Promise<{ count: number; fileName: string }> {
  const response = await fetch(`${API_BASE}/videos/${videoId}/export`);
  if (!response.ok) throw await readError(response);
  const fileName = /filename="([^"]+)"/.exec(response.headers.get("Content-Disposition") ?? "")?.[1] ?? `video_${videoId}_coco.json`;
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
  return { count: Number(response.headers.get("X-Annotation-Count") ?? 0), fileName };
}

export const runAccuracyCheck = (videoId: number, jumps = 20, seed = 2026) =>
  request<AccuracyCheck>(`/videos/${videoId}/accuracy-check?jumps=${jumps}&seed=${seed}`, { method: "POST" });

export async function readFrameNumber(snapshot: Blob): Promise<{ number: number | null; digits: string; min_score: number }> {
  const form = new FormData();
  form.append("image", snapshot, "snapshot.png");
  return request("/diagnostics/read-frame-number", { method: "POST", body: form });
}
