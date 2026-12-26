/** Small display helpers. No business logic here. */

export function formatSeconds(seconds: number | null | undefined): string {
  if (seconds == null || !Number.isFinite(seconds)) return "--:--.---";
  const minutes = Math.floor(seconds / 60);
  const rest = seconds - minutes * 60;
  return `${String(minutes).padStart(2, "0")}:${rest.toFixed(3).padStart(6, "0")}`;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function formatFps(video: { nominal_fps: string | null; average_fps: number | null; frame_rate_mode: string | null }): string {
  if (video.frame_rate_mode === "vfr") return `~${(video.average_fps ?? 0).toFixed(2)} fps avg`;
  return video.nominal_fps ? `${video.nominal_fps} fps` : "unknown fps";
}

export const formatNumber = (value: number) => (Number.isInteger(value) ? String(value) : value.toFixed(2));

/** Distinct, colour-blind-friendly hues for labels; a label keeps its colour by its position in the list. */
const LABEL_COLORS = ["#2dd4bf", "#fbbf24", "#f472b6", "#60a5fa", "#a3e635", "#fb923c", "#c084fc", "#f87171"];

export function labelColor(label: string, labels: string[]): string {
  const position = labels.indexOf(label);
  return LABEL_COLORS[(position >= 0 ? position : labels.length) % LABEL_COLORS.length];
}
