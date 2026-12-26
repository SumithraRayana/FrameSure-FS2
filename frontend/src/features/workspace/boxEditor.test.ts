import { describe, expect, it } from "vitest";
import type { DraftBox } from "../../types";
import { editorReducer, initialEditorState, type EditorAction, type EditorState } from "./boxEditor";

const box = (key: string, x = 10): DraftBox => ({ key, label: "boat", x, y: 10, width: 50, height: 40 });

function run(actions: EditorAction[], start: EditorState = initialEditorState): EditorState {
  return actions.reduce(editorReducer, start);
}

const onFrame7 = run([{ type: "frameChanged", frameIndex: 7 }, { type: "loaded", frameIndex: 7, boxes: [box("b1")] }]);

describe("box editor reducer", () => {
  it("adds a box, selects it and can undo/redo the add", () => {
    const added = run([{ type: "add", box: box("new-1", 99) }], onFrame7);
    expect(added.boxes.map((b) => b.key)).toEqual(["b1", "new-1"]);
    expect(added.selectedKey).toBe("new-1");

    const undone = editorReducer(added, { type: "undo" });
    expect(undone.boxes.map((b) => b.key)).toEqual(["b1"]);
    expect(undone.selectedKey).toBeNull();          // the selected box no longer exists

    const redone = editorReducer(undone, { type: "redo" });
    expect(redone.boxes).toEqual(added.boxes);
  });

  it("undoes a move back to the exact previous rectangle", () => {
    const moved = run([{ type: "setRect", key: "b1", rect: { x: 200, y: 100, width: 50, height: 40 } }], onFrame7);
    expect(moved.boxes[0].x).toBe(200);
    expect(editorReducer(moved, { type: "undo" }).boxes[0]).toEqual(box("b1"));
  });

  it("does not create a history entry when nothing changed", () => {
    const same = run([
      { type: "setRect", key: "b1", rect: { x: 10, y: 10, width: 50, height: 40 } },
      { type: "setLabel", key: "b1", label: "boat" },
      { type: "remove", key: "does-not-exist" },
    ], onFrame7);
    expect(same.past).toHaveLength(0);
  });

  it("undoes delete and relabel in reverse order", () => {
    const edited = run([{ type: "setLabel", key: "b1", label: "buoy" }, { type: "remove", key: "b1" }], onFrame7);
    expect(edited.boxes).toEqual([]);
    const afterOneUndo = editorReducer(edited, { type: "undo" });
    expect(afterOneUndo.boxes[0].label).toBe("buoy");
    expect(editorReducer(afterOneUndo, { type: "undo" }).boxes[0].label).toBe("boat");
  });

  it("clears redo history after a new edit", () => {
    const state = run([{ type: "add", box: box("n1") }, { type: "undo" }, { type: "add", box: box("n2") }], onFrame7);
    expect(state.future).toEqual([]);
    expect(editorReducer(state, { type: "redo" })).toBe(state);
  });

  it("drops boxes and history when the frame changes", () => {
    const edited = run([{ type: "add", box: box("n1") }], onFrame7);
    const next = editorReducer(edited, { type: "frameChanged", frameIndex: 8 });
    expect(next).toMatchObject({ frameIndex: 8, loaded: false, boxes: [], past: [], future: [] });
    expect(editorReducer(next, { type: "undo" })).toBe(next);   // cannot undo into frame 7
  });

  it("ignores boxes that arrive for a frame that is no longer shown", () => {
    const onFrame8 = editorReducer(onFrame7, { type: "frameChanged", frameIndex: 8 });
    const late = editorReducer(onFrame8, { type: "loaded", frameIndex: 7, boxes: [box("b1")] });
    expect(late.boxes).toEqual([]);
    expect(late.loaded).toBe(false);
  });

  it("adds several boxes as one undo step (paste)", () => {
    const pasted = run([{ type: "addMany", boxes: [box("n1"), box("n2")] }], onFrame7);
    expect(pasted.boxes).toHaveLength(3);
    expect(editorReducer(pasted, { type: "undo" }).boxes).toHaveLength(1);
  });
});
