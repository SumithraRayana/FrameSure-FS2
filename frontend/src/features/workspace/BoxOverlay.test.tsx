import { fireEvent, render, screen } from "@testing-library/react";
import { beforeAll, describe, expect, it, vi } from "vitest";
import type { DraftBox } from "../../types";
import { BoxOverlay } from "./BoxOverlay";

const image = { width: 640, height: 360 };
// The picture is shown at 2x: a 1280x720 stage whose top-left corner is at (100, 50) on screen.
const stageOnScreen = { left: 100, top: 50, width: 1280, height: 720, right: 1380, bottom: 770, x: 100, y: 50, toJSON: () => ({}) };
const existing: DraftBox = { key: "box-1", label: "boat", x: 100, y: 100, width: 80, height: 60 };

beforeAll(() => {
  // jsdom has no layout engine and no pointer capture; provide the two things the overlay asks for.
  SVGElement.prototype.getBoundingClientRect = () => stageOnScreen as DOMRect;
  SVGElement.prototype.setPointerCapture = () => {};
  SVGElement.prototype.releasePointerCapture = () => {};
  SVGElement.prototype.hasPointerCapture = () => false;
});

function setup(props: Partial<Parameters<typeof BoxOverlay>[0]> = {}) {
  const handlers = { onCreate: vi.fn(), onChange: vi.fn(), onSelect: vi.fn() };
  const view = render(
    <BoxOverlay image={image} scale={2} boxes={[existing]} selectedKey={null} interactive colorOf={() => "#2dd4bf"} {...handlers} {...props} />,
  );
  return { ...handlers, svg: screen.getByTestId("box-overlay"), ...view };
}

/** Screen position of an image-pixel point on the 2x stage. */
const at = (x: number, y: number) => ({ clientX: 100 + x * 2, clientY: 50 + y * 2, button: 0, pointerId: 1 });

describe("BoxOverlay", () => {
  it("creates a box in image pixels from a mouse drag in screen pixels", () => {
    const { svg, onCreate } = setup();
    fireEvent.pointerDown(svg, at(300, 200));
    fireEvent.pointerMove(svg, at(350, 230));
    fireEvent.pointerMove(svg, at(420, 280));
    fireEvent.pointerUp(svg, at(420, 280));
    expect(onCreate).toHaveBeenCalledWith({ x: 300, y: 200, width: 120, height: 80 });
  });

  it("clamps a drag that leaves the picture to the picture's edge", () => {
    const { svg, onCreate } = setup();
    fireEvent.pointerDown(svg, at(600, 300));
    fireEvent.pointerMove(svg, at(900, 900));
    fireEvent.pointerUp(svg, at(900, 900));
    expect(onCreate).toHaveBeenCalledWith({ x: 600, y: 300, width: 40, height: 60 });
  });

  it("treats a click without a real drag as 'deselect', not as a new box", () => {
    const { svg, onCreate, onSelect } = setup();
    fireEvent.pointerDown(svg, at(300, 200));
    fireEvent.pointerUp(svg, at(301, 200));
    expect(onCreate).not.toHaveBeenCalled();
    expect(onSelect).toHaveBeenCalledWith(null);
  });

  it("moves an existing box by the drag distance", () => {
    const { container, svg, onChange, onSelect } = setup();
    fireEvent.pointerDown(container.querySelector('[data-box-key="box-1"] rect')!, at(120, 120));
    fireEvent.pointerMove(svg, at(170, 150));
    fireEvent.pointerUp(svg, at(170, 150));
    expect(onSelect).toHaveBeenCalledWith("box-1");
    expect(onChange).toHaveBeenCalledWith("box-1", { x: 150, y: 130, width: 80, height: 60 });
  });

  it("resizes the selected box from its south-east handle", () => {
    const { container, svg, onChange } = setup({ selectedKey: "box-1" });
    expect(container.querySelectorAll("[data-handle]")).toHaveLength(8);
    fireEvent.pointerDown(container.querySelector('[data-handle="se"]')!, at(180, 160));
    fireEvent.pointerMove(svg, at(260, 220));
    fireEvent.pointerUp(svg, at(260, 220));
    expect(onChange).toHaveBeenCalledWith("box-1", { x: 100, y: 100, width: 160, height: 120 });
  });

  it("cancels the gesture on Escape", () => {
    const { svg, onCreate } = setup();
    fireEvent.pointerDown(svg, at(300, 200));
    fireEvent.pointerMove(svg, at(400, 300));
    fireEvent.keyDown(window, { key: "Escape" });
    fireEvent.pointerUp(svg, at(400, 300));
    expect(onCreate).not.toHaveBeenCalled();
  });

  it("is read-only when not interactive (during playback)", () => {
    const { container, svg, onCreate, onChange } = setup({ interactive: false, selectedKey: "box-1" });
    expect(container.querySelectorAll("[data-handle]")).toHaveLength(0);
    fireEvent.pointerDown(svg, at(300, 200));
    fireEvent.pointerMove(svg, at(400, 300));
    fireEvent.pointerUp(svg, at(400, 300));
    expect(onCreate).not.toHaveBeenCalled();
    expect(onChange).not.toHaveBeenCalled();
  });

  it("draws boxes in image units, so its markup does not depend on the window size", () => {
    const small = setup({ scale: 0.5 });
    const rect = small.container.querySelector('[data-box-key="box-1"] rect')!;
    expect(small.svg.getAttribute("viewBox")).toBe("0 0 640 360");
    expect([rect.getAttribute("x"), rect.getAttribute("y"), rect.getAttribute("width"), rect.getAttribute("height")])
      .toEqual(["100", "100", "80", "60"]);
  });
});
