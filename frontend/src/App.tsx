import { BrowserRouter, Link, Route, Routes, useParams } from "react-router-dom";
import { ToastProvider } from "./components/Toast";
import { LibraryPage } from "./features/library/LibraryPage";
import { SeekLabPage } from "./features/seeklab/SeekLabPage";
import { WorkspacePage } from "./features/workspace/WorkspacePage";

/** `key` makes React build a fresh workspace (frame 0, empty history) for every video. */
function WorkspaceRoute() {
  const { videoId } = useParams();
  return <WorkspacePage key={videoId} videoId={Number(videoId)} />;
}

function NotFound() {
  return (
    <div className="page-message">
      <h2>Page not found</h2>
      <Link className="button is-primary" to="/">Back to library</Link>
    </div>
  );
}

export function App() {
  return (
    <ToastProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LibraryPage />} />
          <Route path="/videos/:videoId" element={<WorkspaceRoute />} />
          <Route path="/videos/:videoId/seek-lab" element={<SeekLabPage />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </BrowserRouter>
    </ToastProvider>
  );
}
