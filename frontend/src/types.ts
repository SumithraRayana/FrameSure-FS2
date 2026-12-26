/** Shapes of the JSON the API sends. Kept in one file so they are easy to compare with backend/app/schemas. */

export interface Video {
  id: number;
  original_filename: string;
  mime_type: string;
  file_size: number;
  kind: "upload" | "test_cfr" | "test_vfr" | "demo";
  duration: number | null;
  nominal_fps: string | null;
  average_fps: number | null;
  time_base: string | null;
  frame_rate_mode: "cfr" | "vfr" | null;
  min_frame_gap_ms: number | null;
  max_frame_gap_ms: number | null;
  width: number | null;
  height: number | null;
  frame_count: number;
  processing_status: "processing" | "ready" | "failed";
  error_message: string | null;
  created_at: string;
  box_count?: number;
}

export interface FrameManifest {
  video_id: number;
  frame_count: number;
  time_base: string | null;
  pts: number[];
  timestamps: number[];
}

/** A saved box exactly as the server stores it. Coordinates are image pixels. */
export interface Box {
  id: number;
  video_id: number;
  frame_index: number;
  label: string;
  category_id: number;
  x: number;
  y: number;
  width: number;
  height: number;
  version: number;
  frame_pts: number;
  frame_timestamp_seconds: number;
  frame_checksum: string;
}

export interface Category {
  id: number;
  name: string;
}

export interface FrameBoxCount {
  frame_index: number;
  count: number;
}

/** A rectangle in image pixels: (x, y) is the top-left corner. */
export interface Rect {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface Size {
  width: number;
  height: number;
}

export interface Point {
  x: number;
  y: number;
}

/**
 * A box while it is being edited in the browser.
 * `key` is a client-side identity that survives saving: a brand-new box has
 * no server id yet, and undo/redo may bring back a box whose server row was
 * deleted. The mapping key -> server row lives in the baseline (see syncBoxes.ts).
 */
export interface DraftBox extends Rect {
  key: string;
  label: string;
}

/** One frame image the player has downloaded and verified. */
export interface LoadedFrame {
  index: number;
  pts: number;
  timestampSeconds: number;
  checksum: string;
  /** The decoded picture, ready to be painted on a canvas synchronously. */
  bitmap: ImageBitmap;
  width: number;
  height: number;
}

export interface JumpResult {
  jump: number;
  requested_frame: number;
  returned_frame: number;
  burned_in_number: number | null;
  reader_score: number | null;
  pts: number;
  timestamp_seconds: number;
  checksum_ok: boolean;
  error_frames: number | null;
  correct: boolean;
}

export interface AccuracySummary {
  jumps_tested: number;
  correct_frame: number;
  off_by_one: number;
  off_by_more: number;
  misses: JumpResult[];
}

export interface AccuracyCheck {
  video_id: number;
  seed: number;
  burned_in_numbers_checked: boolean;
  summary: AccuracySummary;
  results: JumpResult[];
}
