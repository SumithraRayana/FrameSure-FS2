/**
 * The ONE place where screen coordinates and image coordinates meet.
 *
 * Three coordinate spaces exist in the app:
 *   1. client (CSS) pixels  - where the mouse is, as reported by the browser;
 *   2. image pixels         - positions on the original frame (e.g. 640x360);
 *   3. nothing else. Boxes are stored, sent and exported in image pixels.
 *
 * The frame is drawn in a "stage" element whose on-screen rectangle is
 * exactly the picture (no padding, no letterbox bars inside it). So the
 * conversion is a pure proportion and does not care about window size,
 * zoom level or device pixel ratio.
 */
import type { Point, Rect, Size } from "../types";

export type Handle = "nw" | "n" | "ne" | "e" | "se" | "s" | "sw" | "w";
export const HANDLES: Handle[] = ["nw", "n", "ne", "e", "se", "s", "sw", "w"];

/** Smallest box the tool will create or keep, in image pixels (the API enforces >= 1). */
export const MIN_BOX_SIZE = 2;

export function clamp(value: number, min: number, max: number): number {
  return Math.min(Math.max(value, min), max);
}

/** Mouse position (client px) -> position on the frame (image px), clamped to the frame. */
export function clientToImage(client: Point, stage: Pick<DOMRect, "left" | "top" | "width" | "height">, image: Size): Point {
  const x = ((client.x - stage.left) / stage.width) * image.width;
  const y = ((client.y - stage.top) / stage.height) * image.height;
  return { x: clamp(x, 0, image.width), y: clamp(y, 0, image.height) };
}

/** Position on the frame (image px) -> position on screen (client px). Used by tests and the e2e script. */
export function imageToClient(point: Point, stage: Pick<DOMRect, "left" | "top" | "width" | "height">, image: Size): Point {
  return {
    x: stage.left + (point.x / image.width) * stage.width,
    y: stage.top + (point.y / image.height) * stage.height,
  };
}

/** Rectangle spanned by two corner points, whichever way the user dragged. */
export function rectFromPoints(a: Point, b: Point): Rect {
  return { x: Math.min(a.x, b.x), y: Math.min(a.y, b.y), width: Math.abs(a.x - b.x), height: Math.abs(a.y - b.y) };
}

/** Shift a box by (dx, dy) but never let any part leave the frame. Size is preserved. */
export function moveRect(rect: Rect, dx: number, dy: number, image: Size): Rect {
  return {
    ...rect,
    x: clamp(rect.x + dx, 0, image.width - rect.width),
    y: clamp(rect.y + dy, 0, image.height - rect.height),
  };
}

/**
 * Drag one of the eight handles to `pointer`. The opposite edge/corner stays
 * fixed. Dragging past the opposite edge stops at MIN_BOX_SIZE (no flipping).
 */
export function resizeRect(rect: Rect, handle: Handle, pointer: Point, image: Size): Rect {
  let left = rect.x;
  let top = rect.y;
  let right = rect.x + rect.width;
  let bottom = rect.y + rect.height;
  const px = clamp(pointer.x, 0, image.width);
  const py = clamp(pointer.y, 0, image.height);
  if (handle.includes("w")) left = Math.min(px, right - MIN_BOX_SIZE);
  if (handle.includes("e")) right = Math.max(px, left + MIN_BOX_SIZE);
  if (handle.includes("n")) top = Math.min(py, bottom - MIN_BOX_SIZE);
  if (handle.includes("s")) bottom = Math.max(py, top + MIN_BOX_SIZE);
  return { x: left, y: top, width: right - left, height: bottom - top };
}

/** Where a handle sits on a box, in image px. */
export function handlePosition(rect: Rect, handle: Handle): Point {
  const x = handle.includes("w") ? rect.x : handle.includes("e") ? rect.x + rect.width : rect.x + rect.width / 2;
  const y = handle.includes("n") ? rect.y : handle.includes("s") ? rect.y + rect.height : rect.y + rect.height / 2;
  return { x, y };
}

const round2 = (value: number) => Math.round(value * 100) / 100;

/**
 * Round to 1/100 of an image pixel and force the box inside the frame.
 * Called once, when an edit is committed, so stored numbers are short and
 * can never be rejected by the API's bounds check.
 */
export function normalizeRect(rect: Rect, image: Size): Rect {
  const width = clamp(round2(rect.width), MIN_BOX_SIZE, image.width);
  const height = clamp(round2(rect.height), MIN_BOX_SIZE, image.height);
  return {
    x: clamp(round2(rect.x), 0, round2(image.width - width)),
    y: clamp(round2(rect.y), 0, round2(image.height - height)),
    width,
    height,
  };
}

/** Largest scale at which the whole image fits in the container ("fit to view"). */
export function fitScale(container: Size, image: Size): number {
  if (container.width <= 0 || container.height <= 0 || image.width <= 0 || image.height <= 0) return 1;
  return Math.min(container.width / image.width, container.height / image.height);
}

export function sameRect(a: Rect, b: Rect): boolean {
  return a.x === b.x && a.y === b.y && a.width === b.width && a.height === b.height;
}
