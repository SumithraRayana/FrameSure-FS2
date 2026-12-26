import { describe, expect, it } from "vitest";
import { clientToImage, fitScale, handlePosition, imageToClient, moveRect, normalizeRect, rectFromPoints, resizeRect } from "./geometry";

const image = { width: 640, height: 360 };

describe("clientToImage", () => {
  it("maps the stage corners to the image corners", () => {
    const stage = { left: 100, top: 50, width: 1280, height: 720 };
    expect(clientToImage({ x: 100, y: 50 }, stage, image)).toEqual({ x: 0, y: 0 });
    expect(clientToImage({ x: 1380, y: 770 }, stage, image)).toEqual({ x: 640, y: 360 });
    expect(clientToImage({ x: 740, y: 410 }, stage, image)).toEqual({ x: 320, y: 180 });
  });

  it("clamps points outside the picture onto its edge", () => {
    const stage = { left: 100, top: 50, width: 320, height: 180 };
    expect(clientToImage({ x: 0, y: 0 }, stage, image)).toEqual({ x: 0, y: 0 });
    expect(clientToImage({ x: 9999, y: 9999 }, stage, image)).toEqual({ x: 640, y: 360 });
  });

  it("gives the same image point at every window size and zoom (no drift)", () => {
    // The same spot on the picture, as it would be clicked on five differently sized stages.
    const target = { x: 123.4, y: 287.6 };
    const stages = [
      { left: 0, top: 0, width: 640, height: 360 },          // 100 %
      { left: 37, top: 91, width: 913, height: 513.5625 },   // odd fit-to-view size
      { left: 200, top: 10, width: 320, height: 180 },       // small window
      { left: -500, top: -300, width: 2560, height: 1440 },  // zoomed in and scrolled
      { left: 12.5, top: 7.25, width: 1001, height: 563.0625 },
    ];
    for (const stage of stages) {
      const onScreen = imageToClient(target, stage, image);
      const back = clientToImage(onScreen, stage, image);
      expect(back.x).toBeCloseTo(target.x, 9);
      expect(back.y).toBeCloseTo(target.y, 9);
    }
  });
});

describe("drawing and editing rectangles", () => {
  it("builds the same rectangle whichever direction the user drags", () => {
    const expected = { x: 10, y: 20, width: 30, height: 40 };
    expect(rectFromPoints({ x: 10, y: 20 }, { x: 40, y: 60 })).toEqual(expected);
    expect(rectFromPoints({ x: 40, y: 60 }, { x: 10, y: 20 })).toEqual(expected);
    expect(rectFromPoints({ x: 40, y: 20 }, { x: 10, y: 60 })).toEqual(expected);
  });

  it("moves a box but keeps it fully inside the frame", () => {
    const box = { x: 600, y: 300, width: 30, height: 40 };
    expect(moveRect(box, 5, 5, image)).toEqual({ x: 605, y: 305, width: 30, height: 40 });
    expect(moveRect(box, 500, 500, image)).toEqual({ x: 610, y: 320, width: 30, height: 40 });
    expect(moveRect(box, -5000, -5000, image)).toEqual({ x: 0, y: 0, width: 30, height: 40 });
  });

  it("resizes from a corner while the opposite corner stays fixed", () => {
    const box = { x: 100, y: 100, width: 50, height: 50 };
    expect(resizeRect(box, "se", { x: 200, y: 180 }, image)).toEqual({ x: 100, y: 100, width: 100, height: 80 });
    expect(resizeRect(box, "nw", { x: 80, y: 90 }, image)).toEqual({ x: 80, y: 90, width: 70, height: 60 });
  });

  it("resizes from an edge handle along one axis only", () => {
    const box = { x: 100, y: 100, width: 50, height: 50 };
    expect(resizeRect(box, "e", { x: 300, y: 5 }, image)).toEqual({ x: 100, y: 100, width: 200, height: 50 });
    expect(resizeRect(box, "n", { x: 5, y: 60 }, image)).toEqual({ x: 100, y: 60, width: 50, height: 90 });
  });

  it("never collapses or flips a box and never leaves the frame", () => {
    const box = { x: 100, y: 100, width: 50, height: 50 };
    expect(resizeRect(box, "e", { x: 0, y: 0 }, image)).toEqual({ x: 100, y: 100, width: 2, height: 50 });
    expect(resizeRect(box, "se", { x: 5000, y: 5000 }, image)).toEqual({ x: 100, y: 100, width: 540, height: 260 });
  });

  it("places handles on corners and edge midpoints", () => {
    const box = { x: 10, y: 20, width: 100, height: 60 };
    expect(handlePosition(box, "nw")).toEqual({ x: 10, y: 20 });
    expect(handlePosition(box, "e")).toEqual({ x: 110, y: 50 });
    expect(handlePosition(box, "s")).toEqual({ x: 60, y: 80 });
  });

  it("normalizes to 2 decimals inside the frame", () => {
    expect(normalizeRect({ x: 10.123456, y: 20.987654, width: 30.5049, height: 40.5051 }, image))
      .toEqual({ x: 10.12, y: 20.99, width: 30.5, height: 40.51 });
    const edge = normalizeRect({ x: 630.999, y: 355.999, width: 9.004, height: 4.004 }, image);
    expect(edge.x + edge.width).toBeLessThanOrEqual(640);
    expect(edge.y + edge.height).toBeLessThanOrEqual(360);
  });
});

describe("fitScale", () => {
  it("fits by the tighter dimension (letterbox or pillarbox)", () => {
    expect(fitScale({ width: 1280, height: 1000 }, image)).toBe(2);
    expect(fitScale({ width: 3000, height: 180 }, image)).toBe(0.5);
  });
});
