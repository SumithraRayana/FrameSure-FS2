import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { comboOf, useShortcuts, type ShortcutMap } from "./useShortcuts";

function Harness({ shortcuts }: { shortcuts: ShortcutMap }) {
  useShortcuts(shortcuts);
  return <input data-testid="text" />;
}

describe("useShortcuts", () => {
  it("names key combinations the same way on every platform", () => {
    expect(comboOf(new KeyboardEvent("keydown", { key: "z", ctrlKey: true }))).toBe("mod+z");
    expect(comboOf(new KeyboardEvent("keydown", { key: "Z", metaKey: true, shiftKey: true }))).toBe("mod+shift+z");
    expect(comboOf(new KeyboardEvent("keydown", { key: "Delete" }))).toBe("delete");
    expect(comboOf(new KeyboardEvent("keydown", { key: " " }))).toBe(" ");
  });

  it("runs the handler and prevents the browser default", () => {
    const next = vi.fn();
    render(<Harness shortcuts={{ d: next }} />);
    const notPrevented = fireEvent.keyDown(window, { key: "d" });
    expect(next).toHaveBeenCalledTimes(1);
    expect(notPrevented).toBe(false);
  });

  it("does not fire single-key shortcuts while the user types in an input", () => {
    const next = vi.fn();
    render(<Harness shortcuts={{ d: next, delete: next }} />);
    fireEvent.keyDown(screen.getByTestId("text"), { key: "d" });
    fireEvent.keyDown(screen.getByTestId("text"), { key: "Delete" });
    expect(next).not.toHaveBeenCalled();
  });

  it("always uses the newest handlers without re-attaching the listener", () => {
    const first = vi.fn();
    const second = vi.fn();
    const { rerender } = render(<Harness shortcuts={{ s: first }} />);
    rerender(<Harness shortcuts={{ s: second }} />);
    fireEvent.keyDown(window, { key: "s" });
    expect(first).not.toHaveBeenCalled();
    expect(second).toHaveBeenCalledTimes(1);
  });
});
