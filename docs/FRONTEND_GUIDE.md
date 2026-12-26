# Frontend guide

React 19, TypeScript, Vite. No state library; plain CSS with design tokens in
`src/styles/global.css`. Fonts (Inter, JetBrains Mono) are bundled from npm,
so no CDN is contacted at run time. Commands are run from `frontend/`.

## Folder map

```
src/
  main.tsx, App.tsx            entry point, routes (/, /videos/:id, /videos/:id/seek-lab)
  types.ts                     shapes of API JSON + editor types
  services/api.ts              every HTTP call; fetchFrame verifies X-Frame-Index
  utils/geometry.ts            screen <-> image coordinates, move/resize/clamp   (tested)
  utils/format.ts              time/size formatting, label colours
  components/Toast.tsx         notifications
  features/library/            LibraryPage, UploadPanel
  features/workspace/
    WorkspacePage.tsx          wiring, navigation, shortcuts
    useFramePlayer.ts          requested vs displayed frame, playback
    frameCache.ts              LRU of decoded frames (memory budget)            (tested)
    useFrameBoxes.ts           chunked loading, draft, autosave
    boxEditor.ts               reducer with undo/redo                           (tested)
    syncBoxes.ts               draft vs baseline -> POST/PATCH/DELETE           (tested)
    Viewer.tsx                 canvas + fit/zoom     BoxOverlay.tsx  SVG box tool (tested)
    Timeline.tsx, Transport.tsx (tested), Toolbar.tsx, SidePanel.tsx
    DiagnosticsDialog.tsx, ShortcutsDialog.tsx, useShortcuts.ts (tested)
  features/seeklab/SeekLabPage.tsx   <video>-seeking measurement
```

## The coordinate system (the only one)

- Boxes are **image pixels** everywhere: reducer, API, database, export.
- The stage element is sized to exactly the displayed picture
  (`image size × scale`), with no padding inside it.
- The overlay is an SVG with `viewBox="0 0 <imageWidth> <imageHeight>"` and
  `preserveAspectRatio="none"` covering the stage. A box at x=100 is written
  as `x="100"` whatever the window size; the browser scales it with the picture.
- Only the mouse position is converted, in one function:
  `clientToImage(point, stageRect, imageSize)` =
  `(client − stage.left) / stage.width × image.width`.
- Handles and label text are sized as `screenPixels / scale` so they look the
  same at every zoom; outlines use `vector-effect: non-scaling-stroke`.

Because nothing about a box is stored in screen pixels, resizing the window,
toggling zoom or changing device pixel ratio cannot move it.

## State

| What | Where | Why there |
|---|---|---|
| requested frame, displayed frame, playing, speed | `useFramePlayer` | one owner for "what is on screen" |
| decoded frames | `FrameCache` (ref) | not render state; bounded memory |
| server's boxes per frame (baseline) | `useFrameBoxes` ref `store` | needed for diffing, not for rendering |
| draft boxes, selection, undo/redo stacks | `boxEditor` reducer | pure and testable |
| save status, per-frame counts | `useFrameBoxes` state | shown in toolbar / timeline |
| active label, zoom, open dialog | `WorkspacePage` state | UI only |

## Undo / redo

The reducer keeps `past` and `future` arrays of whole box lists (at most 100).
Undo swaps the present with the last `past` entry. Nothing network-related
happens in the reducer: after an undo the draft simply differs from the
baseline again and the normal save sends the difference. Drafts are keyed by
a client `key`, and the baseline maps key → saved row, so an undo that
brings back a deleted box results in a `POST` and an undo of a move results
in a `PATCH` with the server's current version. History is cleared when the
frame changes.

## Rendering cost

- Dragging updates local state inside `BoxOverlay` only; the reducer (and
  the side panel) change once, on pointer-up.
- The frame is drawn on a canvas in a layout effect keyed on the frame
  object; boxes are a handful of SVG nodes.
- Timeline markers are painted on a small canvas, not as DOM nodes.
- Handlers passed down are `useCallback`ed where a child depends on identity
  (`flush`, `navigate`, `zoomBy`); nothing is memoised "just in case".
- Listeners (keyboard, wheel, ResizeObserver, timers) are removed in effect cleanups.

## Development

```bash
npm ci
npm run dev          # http://localhost:5173, proxies /api to http://localhost:8000
npm test             # vitest + React Testing Library
npm run typecheck && npm run build
```
