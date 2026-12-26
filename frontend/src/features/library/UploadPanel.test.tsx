import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import * as api from "../../services/api";
import { UploadPanel, validateFile } from "./UploadPanel";

afterEach(() => vi.restoreAllMocks());

const file = (name: string, content = "data", type = "video/mp4") => new File([content], name, { type });

describe("UploadPanel", () => {
  it("accepts video extensions and rejects everything else before uploading", () => {
    expect(validateFile(file("clip.mp4"))).toBeNull();
    expect(validateFile(file("CLIP.MOV"))).toBeNull();
    expect(validateFile(file("notes.txt", "x", "text/plain"))).toContain("not a supported video");
    expect(validateFile(file("noextension"))).toContain("not a supported video");
    expect(validateFile(file("empty.mp4", ""))).toContain("is empty");
  });

  it("shows a clear error for a wrong file type and never calls the API", async () => {
    const upload = vi.spyOn(api, "uploadVideo");
    render(<UploadPanel onUploaded={vi.fn()} />);
    await userEvent.setup({ applyAccept: false }).upload(screen.getByTestId("upload-input"), file("notes.txt", "x", "text/plain"));
    expect(screen.getByRole("alert")).toHaveTextContent('"notes.txt" is not a supported video');
    expect(upload).not.toHaveBeenCalled();
  });

  it("shows upload progress, then the processing phase, then reports the new video", async () => {
    let finish: (video: unknown) => void = () => {};
    let report: (fraction: number) => void = () => {};
    vi.spyOn(api, "uploadVideo").mockImplementation((_file, onProgress) => {
      report = onProgress;
      return new Promise((resolve) => {
        finish = resolve as (video: unknown) => void;
      });
    });
    const onUploaded = vi.fn();
    render(<UploadPanel onUploaded={onUploaded} />);
    await userEvent.setup().upload(screen.getByTestId("upload-input"), file("clip.mp4"));

    report(0.4);
    await screen.findByText("40%");
    report(1);
    await screen.findByText(/Extracting frames from clip.mp4/);
    finish({ id: 9, frame_count: 450 });
    await waitFor(() => expect(onUploaded).toHaveBeenCalledWith({ id: 9, frame_count: 450 }));
  });

  it("shows the server's message when the upload is rejected", async () => {
    vi.spyOn(api, "uploadVideo").mockRejectedValue(new api.ApiError(422, "The file could not be read as a video (it may be corrupted or not a video at all)."));
    render(<UploadPanel onUploaded={vi.fn()} />);
    await userEvent.setup().upload(screen.getByTestId("upload-input"), file("broken.mp4"));
    expect(await screen.findByTestId("upload-error")).toHaveTextContent("could not be read as a video");
  });
});
