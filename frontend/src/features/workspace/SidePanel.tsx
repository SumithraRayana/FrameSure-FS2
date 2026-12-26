/** Right-hand panel: labels, boxes on this frame, selected box, frame identity. */
import { useState, type FormEvent } from "react";
import { Plus, Trash2 } from "lucide-react";
import type { Box, Category, DraftBox, FrameManifest, LoadedFrame, Size } from "../../types";
import { formatNumber, formatSeconds } from "../../utils/format";

interface Props {
  categories: Category[];
  activeLabel: string;
  colorOf: (label: string) => string;
  onPickLabel: (label: string) => void;
  onAddLabel: (name: string) => Promise<void>;

  boxes: DraftBox[];
  boxesReady: boolean;
  boxesError: string | null;
  selectedKey: string | null;
  savedBox: (key: string) => Box | undefined;
  editable: boolean;
  onSelect: (key: string | null) => void;
  onLabel: (key: string, label: string) => void;
  onRemove: (key: string) => void;

  frame: LoadedFrame | null;
  manifest: FrameManifest | null;
  image: Size;
}

export function SidePanel(props: Props) {
  const { categories, boxes, selectedKey, frame, manifest } = props;
  const [newLabel, setNewLabel] = useState("");
  const [adding, setAdding] = useState(false);
  const selected = boxes.find((box) => box.key === selectedKey) ?? null;
  const saved = selected ? props.savedBox(selected.key) : undefined;

  const submitLabel = async (event: FormEvent) => {
    event.preventDefault();
    const name = newLabel.trim();
    if (!name || adding) return;
    setAdding(true);
    try {
      await props.onAddLabel(name);
      setNewLabel("");
    } finally {
      setAdding(false);
    }
  };

  const gapToNext = frame && manifest && frame.index + 1 < manifest.frame_count
    ? (manifest.timestamps[frame.index + 1] - manifest.timestamps[frame.index]) * 1000 : null;

  return (
    <aside className="side-panel">
      <section className="panel-section">
        <h3>Label for new boxes</h3>
        <div className="label-grid">
          {categories.map((category, position) => (
            <button
              key={category.id} data-testid={`label-${category.name}`}
              className={category.name === props.activeLabel ? "label-chip is-active" : "label-chip"}
              onClick={() => props.onPickLabel(category.name)}
            >
              <span className="swatch" style={{ background: props.colorOf(category.name) }} />
              <span className="label-name">{category.name}</span>
              {position < 9 && <kbd>{position + 1}</kbd>}
            </button>
          ))}
        </div>
        <form className="inline-form" onSubmit={submitLabel}>
          <input className="input" placeholder="Add a label…" maxLength={50} value={newLabel} aria-label="New label name"
            onChange={(event) => setNewLabel(event.target.value)} />
          <button className="icon-button" type="submit" disabled={!newLabel.trim() || adding} title="Add label"><Plus size={16} /></button>
        </form>
      </section>

      <section className="panel-section panel-grow">
        <h3>Boxes on this frame <span className="count" data-testid="box-count">{props.boxesReady ? boxes.length : "…"}</span></h3>
        {props.boxesError && <p className="text-error" role="alert">{props.boxesError}</p>}
        {props.boxesReady && boxes.length === 0 && (
          <p className="empty-hint">No boxes here yet. Drag on the picture to draw one.</p>
        )}
        <ul className="box-list">
          {boxes.map((box) => (
            <li key={box.key} className={box.key === selectedKey ? "box-row is-selected" : "box-row"} onClick={() => props.onSelect(box.key)}>
              <span className="swatch" style={{ background: props.colorOf(box.label) }} />
              <select
                className="input" value={box.label} disabled={!props.editable} aria-label="Label of this box"
                onClick={(event) => event.stopPropagation()} onChange={(event) => props.onLabel(box.key, event.target.value)}
              >
                {!categories.some((category) => category.name === box.label) && <option value={box.label}>{box.label}</option>}
                {categories.map((category) => <option key={category.id} value={category.name}>{category.name}</option>)}
              </select>
              <span className="mono muted box-size">{Math.round(box.width)}×{Math.round(box.height)}</span>
              <button className="icon-button is-danger" title="Delete box (Delete)" disabled={!props.editable}
                onClick={(event) => {
                  event.stopPropagation();
                  props.onRemove(box.key);
                }}>
                <Trash2 size={15} />
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section className="panel-section">
        <h3>Selected box</h3>
        {selected ? (
          <dl className="facts mono" data-testid="selected-box">
            <dt>x, y</dt><dd>{formatNumber(selected.x)}, {formatNumber(selected.y)}</dd>
            <dt>size</dt><dd>{formatNumber(selected.width)} × {formatNumber(selected.height)}</dd>
            <dt>right, bottom</dt><dd>{formatNumber(selected.x + selected.width)}, {formatNumber(selected.y + selected.height)}</dd>
            <dt>saved as</dt><dd>{saved ? `#${saved.id} (v${saved.version})` : "not saved yet"}</dd>
          </dl>
        ) : <p className="empty-hint">Click a box to see its exact image-pixel coordinates.</p>}
      </section>

      <section className="panel-section">
        <h3>Frame identity</h3>
        {frame ? (
          <dl className="facts mono">
            <dt>index</dt><dd data-testid="frame-index">{frame.index}</dd>
            <dt>pts</dt><dd>{frame.pts} <span className="muted">× {manifest?.time_base ?? "?"} s</span></dd>
            <dt>time</dt><dd>{formatSeconds(frame.timestampSeconds)}</dd>
            <dt>next in</dt><dd>{gapToNext === null ? "last frame" : `${gapToNext.toFixed(2)} ms`}</dd>
            <dt>size</dt><dd>{props.image.width} × {props.image.height}</dd>
            <dt>sha-256</dt><dd title={frame.checksum}>{frame.checksum.slice(0, 12)}…</dd>
          </dl>
        ) : <p className="empty-hint">No frame loaded.</p>}
      </section>
    </aside>
  );
}
