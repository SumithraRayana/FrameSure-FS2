/**
 * The drawing layer: an SVG placed exactly on top of the frame.
 *
 * The SVG's viewBox is the image size (e.g. "0 0 640 360"), so everything in
 * here is expressed in IMAGE PIXELS. The browser scales the SVG together
 * with the picture; we never convert box coordinates for display.
 * Only the mouse position needs converting (clientToImage).
 */
import { useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import type { DraftBox, Point, Rect, Size } from "../../types";
import {
  clientToImage, handlePosition, HANDLES, MIN_BOX_SIZE, moveRect, normalizeRect, rectFromPoints, resizeRect,
  type Handle,
} from "../../utils/geometry";

/** Sizes that must look the same at every zoom level, in screen pixels. */
const HANDLE_SCREEN_PX = 9;
const LABEL_FONT_SCREEN_PX = 12;
const MIN_DRAW_SCREEN_PX = 4;

const HANDLE_CURSOR: Record<Handle, string> = {
  nw: "nwse-resize", se: "nwse-resize", ne: "nesw-resize", sw: "nesw-resize",
  n: "ns-resize", s: "ns-resize", e: "ew-resize", w: "ew-resize",
};

type Drag =
  | { mode: "draw"; start: Point; rect: Rect }
  | { mode: "move"; key: string; start: Point; original: Rect; rect: Rect }
  | { mode: "resize"; key: string; handle: Handle; rect: Rect };

interface Props {
  image: Size;
  /** Screen pixels per image pixel (changes with window size and zoom). */
  scale: number;
  boxes: DraftBox[];
  selectedKey: string | null;
  /** false while playing or loading: boxes are shown but cannot be edited. */
  interactive: boolean;
  colorOf: (label: string) => string;
  onCreate: (rect: Rect) => void;
  onChange: (key: string, rect: Rect) => void;
  onSelect: (key: string | null) => void;
}

export function BoxOverlay({ image, scale, boxes, selectedKey, interactive, colorOf, onCreate, onChange, onSelect }: Props) {
  const svgRef = useRef<SVGSVGElement>(null);
  const [drag, setDrag] = useState<Drag | null>(null);

  // Escape abandons the gesture in progress; nothing is created or changed.
  useEffect(() => {
    if (!drag) return;
    const onKeyDown = (event: KeyboardEvent) => event.key === "Escape" && setDrag(null);
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [drag]);

  // If editing gets disabled mid-gesture (e.g. playback starts), drop the gesture.
  useEffect(() => {
    if (!interactive) setDrag(null);
  }, [interactive]);

  const toImage = (event: ReactPointerEvent): Point =>
    clientToImage({ x: event.clientX, y: event.clientY }, svgRef.current!.getBoundingClientRect(), image);

  const onPointerDown = (event: ReactPointerEvent<SVGSVGElement>) => {
    if (!interactive || event.button !== 0) return;
    const target = event.target as Element;
    const point = toImage(event);
    const handle = target.getAttribute("data-handle") as Handle | null;
    const boxKey = target.closest("[data-box-key]")?.getAttribute("data-box-key") ?? null;
    const box = boxes.find((candidate) => candidate.key === boxKey);

    if (handle && box) {
      setDrag({ mode: "resize", key: box.key, handle, rect: box });
    } else if (box) {
      onSelect(box.key);
      setDrag({ mode: "move", key: box.key, start: point, original: box, rect: box });
    } else {
      onSelect(null);
      setDrag({ mode: "draw", start: point, rect: { ...point, width: 0, height: 0 } });
    }
    // Keep receiving move/up events even if the pointer leaves the picture.
    event.currentTarget.setPointerCapture(event.pointerId);
    event.preventDefault();
  };

  const onPointerMove = (event: ReactPointerEvent<SVGSVGElement>) => {
    if (!drag) return;
    const point = toImage(event);
    if (drag.mode === "draw") {
      setDrag({ ...drag, rect: rectFromPoints(drag.start, point) });
    } else if (drag.mode === "move") {
      setDrag({ ...drag, rect: moveRect(drag.original, point.x - drag.start.x, point.y - drag.start.y, image) });
    } else {
      const box = boxes.find((candidate) => candidate.key === drag.key);
      if (box) setDrag({ ...drag, rect: resizeRect(box, drag.handle, point, image) });
    }
  };

  const onPointerUp = (event: ReactPointerEvent<SVGSVGElement>) => {
    if (event.currentTarget.hasPointerCapture(event.pointerId)) event.currentTarget.releasePointerCapture(event.pointerId);
    if (!drag) return;
    setDrag(null);
    if (drag.mode === "draw") {
      const minimum = Math.max(MIN_DRAW_SCREEN_PX / scale, MIN_BOX_SIZE);
      // A plain click (or a tiny accidental drag) on empty space only deselects.
      if (drag.rect.width >= minimum && drag.rect.height >= minimum) onCreate(normalizeRect(drag.rect, image));
    } else {
      onChange(drag.key, normalizeRect(drag.rect, image));
    }
  };

  const handleSize = HANDLE_SCREEN_PX / scale;
  const fontSize = LABEL_FONT_SCREEN_PX / scale;
  const rectOf = (box: DraftBox): Rect => (drag && drag.mode !== "draw" && drag.key === box.key ? drag.rect : box);

  return (
    <svg
      ref={svgRef}
      className={`box-overlay ${interactive ? "is-interactive" : ""}`}
      viewBox={`0 0 ${image.width} ${image.height}`}
      preserveAspectRatio="none"
      data-testid="box-overlay"
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      onPointerCancel={() => setDrag(null)}
    >
      {boxes.map((box) => {
        const rect = rectOf(box);
        const color = colorOf(box.label);
        const selected = box.key === selectedKey;
        const tagWidth = (box.label.length * 7 + 12) / scale;
        const tagHeight = (LABEL_FONT_SCREEN_PX + 6) / scale;
        // The tag sits above the box, or inside it when the box touches the top edge.
        const tagY = rect.y >= tagHeight ? rect.y - tagHeight : rect.y;
        return (
          <g key={box.key} data-box-key={box.key} className={selected ? "box is-selected" : "box"}>
            <rect
              x={rect.x} y={rect.y} width={rect.width} height={rect.height}
              fill={color} fillOpacity={selected ? 0.22 : 0.1}
              stroke={color} strokeWidth={selected ? 2.5 : 1.75} vectorEffect="non-scaling-stroke"
              style={{ cursor: interactive ? "move" : "default" }}
            />
            <rect x={rect.x} y={tagY} width={tagWidth} height={tagHeight} fill={color} pointerEvents="none" />
            <text x={rect.x + 6 / scale} y={tagY + tagHeight - 5 / scale} fontSize={fontSize} className="box-tag" pointerEvents="none">
              {box.label}
            </text>
            {selected && interactive && HANDLES.map((handle) => {
              const position = handlePosition(rect, handle);
              return (
                <rect
                  key={handle} data-handle={handle} className="box-handle"
                  x={position.x - handleSize / 2} y={position.y - handleSize / 2} width={handleSize} height={handleSize}
                  stroke={color} vectorEffect="non-scaling-stroke" style={{ cursor: HANDLE_CURSOR[handle] }}
                />
              );
            })}
          </g>
        );
      })}
      {drag?.mode === "draw" && (
        <rect
          x={drag.rect.x} y={drag.rect.y} width={drag.rect.width} height={drag.rect.height}
          className="box-drawing" vectorEffect="non-scaling-stroke" pointerEvents="none"
        />
      )}
    </svg>
  );
}
