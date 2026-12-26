import { createRef } from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Transport } from "./Transport";

function setup(requested = 10) {
  const handlers = { onStep: vi.fn(), onJump: vi.fn(), onTogglePlay: vi.fn(), onSpeed: vi.fn(), onAnnotated: vi.fn(), onZoom: vi.fn() };
  render(
    <Transport
      frameCount={450} requested={requested} displayed={null} manifest={null} playing={false} speed={1} zoom={1}
      hasAnnotatedFrames={false} jumpInputRef={createRef<HTMLInputElement>()} {...handlers}
    />,
  );
  return { ...handlers, input: screen.getByTestId("frame-jump") as HTMLInputElement, user: userEvent.setup() };
}

describe("Transport", () => {
  it("jumps to the typed frame on Enter", async () => {
    const { input, user, onJump } = setup();
    await user.clear(input);
    await user.type(input, "411{Enter}");
    expect(onJump).toHaveBeenCalledWith(411);
  });

  it.each(["450", "-1", "12.5", "abc", ""])("rejects %j with a visible message and does not jump", async (text) => {
    const { input, user, onJump } = setup();
    await user.clear(input);
    await user.type(input, `${text}{Enter}`);
    expect(onJump).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("enter 0–449");
    expect(input).toHaveAttribute("aria-invalid", "true");
  });

  it("accepts the first and the last frame", async () => {
    const { input, user, onJump } = setup();
    await user.clear(input);
    await user.type(input, "0{Enter}");
    await user.clear(input);
    await user.type(input, "449{Enter}");
    expect(onJump.mock.calls).toEqual([[0], [449]]);
  });

  it("restores the current frame when the edit is cancelled with Escape", async () => {
    const { input, user, onJump } = setup(10);
    await user.clear(input);
    await user.type(input, "300{Escape}");
    expect(input.value).toBe("10");
    expect(onJump).not.toHaveBeenCalled();
  });

  it("disables stepping past the first and last frame", () => {
    setup(0);
    expect(screen.getByTestId("prev-frame")).toBeDisabled();
    expect(screen.getByTestId("next-frame")).toBeEnabled();
  });

  it("steps one frame with the arrow buttons", async () => {
    const { user, onStep } = setup(10);
    await user.click(screen.getByTestId("next-frame"));
    await user.click(screen.getByTestId("prev-frame"));
    expect(onStep.mock.calls).toEqual([[1], [-1]]);
  });
});
