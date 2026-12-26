/**
 * The box editor's state machine (a pure reducer, no React, no network).
 *
 * It holds the boxes of ONE frame while the reviewer edits them, plus the
 * undo/redo history. Every change that should be undoable pushes the
 * previous list of boxes onto `past`.
 */
import type { DraftBox, Rect } from "../../types";

export const HISTORY_LIMIT = 100;

export interface EditorState {
  /** Frame these boxes belong to. null = nothing loaded yet. */
  frameIndex: number | null;
  /** false while the boxes of `frameIndex` are still being fetched. */
  loaded: boolean;
  boxes: DraftBox[];
  selectedKey: string | null;
  past: DraftBox[][];
  future: DraftBox[][];
}

export type EditorAction =
  | { type: "frameChanged"; frameIndex: number }
  | { type: "loaded"; frameIndex: number; boxes: DraftBox[] }
  | { type: "add"; box: DraftBox }
  | { type: "addMany"; boxes: DraftBox[] }
  | { type: "setRect"; key: string; rect: Rect }
  | { type: "setLabel"; key: string; label: string }
  | { type: "remove"; key: string }
  | { type: "select"; key: string | null }
  | { type: "undo" }
  | { type: "redo" };

export const initialEditorState: EditorState = {
  frameIndex: null, loaded: false, boxes: [], selectedKey: null, past: [], future: [],
};

let keyCounter = 0;
/** Client-side identity for a box that has no server id yet. */
export function newBoxKey(): string {
  keyCounter += 1;
  return `new-${Date.now().toString(36)}-${keyCounter}`;
}

/** Record `boxes` as the new present, remembering the old present for undo. */
function commit(state: EditorState, boxes: DraftBox[], selectedKey = state.selectedKey): EditorState {
  return {
    ...state,
    boxes,
    selectedKey,
    past: [...state.past, state.boxes].slice(-HISTORY_LIMIT),
    future: [],       // a new edit invalidates anything that could be redone
  };
}

function keepSelection(boxes: DraftBox[], selectedKey: string | null): string | null {
  return boxes.some((box) => box.key === selectedKey) ? selectedKey : null;
}

export function editorReducer(state: EditorState, action: EditorAction): EditorState {
  switch (action.type) {
    case "frameChanged":
      // New frame: forget everything. History never crosses frames, so an
      // undo can never touch a box of a frame that is no longer on screen.
      return { ...initialEditorState, frameIndex: action.frameIndex };
    case "loaded":
      if (action.frameIndex !== state.frameIndex) return state;   // late answer for an old frame
      return { ...state, loaded: true, boxes: action.boxes, past: [], future: [], selectedKey: null };
    case "add":
      return commit(state, [...state.boxes, action.box], action.box.key);
    case "addMany":
      if (action.boxes.length === 0) return state;
      return commit(state, [...state.boxes, ...action.boxes], action.boxes[action.boxes.length - 1].key);
    case "setRect": {
      const current = state.boxes.find((box) => box.key === action.key);
      if (!current) return state;
      const { x, y, width, height } = action.rect;
      if (current.x === x && current.y === y && current.width === width && current.height === height) return state;
      return commit(state, state.boxes.map((box) => (box.key === action.key ? { ...box, x, y, width, height } : box)));
    }
    case "setLabel": {
      const current = state.boxes.find((box) => box.key === action.key);
      if (!current || current.label === action.label) return state;
      return commit(state, state.boxes.map((box) => (box.key === action.key ? { ...box, label: action.label } : box)));
    }
    case "remove":
      if (!state.boxes.some((box) => box.key === action.key)) return state;
      return commit(state, state.boxes.filter((box) => box.key !== action.key), null);
    case "select":
      return state.selectedKey === action.key ? state : { ...state, selectedKey: action.key };
    case "undo": {
      if (state.past.length === 0) return state;
      const previous = state.past[state.past.length - 1];
      return {
        ...state,
        boxes: previous,
        past: state.past.slice(0, -1),
        future: [state.boxes, ...state.future],
        selectedKey: keepSelection(previous, state.selectedKey),
      };
    }
    case "redo": {
      if (state.future.length === 0) return state;
      const next = state.future[0];
      return {
        ...state,
        boxes: next,
        past: [...state.past, state.boxes],
        future: state.future.slice(1),
        selectedKey: keepSelection(next, state.selectedKey),
      };
    }
  }
}
