import { X } from "lucide-react";

/** Single source for the help dialog. Keep in sync with the map in WorkspacePage.tsx. */
export const SHORTCUT_HELP: Array<{ group: string; items: Array<[keys: string, action: string]> }> = [
  { group: "Navigate", items: [
    ["A / ←", "Previous frame"], ["D / →", "Next frame"], ["Shift + A / D", "Jump 10 frames"],
    ["Space", "Play / pause"], ["G, then number, Enter", "Go to frame"], ["Home / End", "First / last frame"],
    ["N / P", "Next / previous annotated frame"],
  ] },
  { group: "Annotate", items: [
    ["Drag on picture", "Draw a box"], ["1 – 9", "Choose label (also relabels the selected box)"],
    ["Delete / Backspace", "Remove selected box"], ["Escape", "Cancel drawing / deselect"],
    ["C / V", "Copy selected box / paste on this frame"], ["R", "Repeat previous frame's boxes here"],
  ] },
  { group: "Edit & view", items: [
    ["Ctrl/Cmd + Z", "Undo"], ["Ctrl/Cmd + Shift + Z", "Redo"], ["S", "Save now"],
    ["+ / −", "Zoom in / out"], ["0", "Fit to view"], ["?", "Show this help"],
  ] },
];

export function ShortcutsDialog({ onClose }: { onClose: () => void }) {
  return (
    <div className="dialog-backdrop" onClick={onClose}>
      <div className="dialog" role="dialog" aria-modal="true" aria-label="Keyboard shortcuts" onClick={(event) => event.stopPropagation()}>
        <div className="dialog-header">
          <h2>Keyboard shortcuts</h2>
          <button className="icon-button" onClick={onClose} aria-label="Close"><X size={18} /></button>
        </div>
        <div className="shortcut-grid">
          {SHORTCUT_HELP.map((section) => (
            <section key={section.group}>
              <h3>{section.group}</h3>
              <dl>
                {section.items.map(([keys, action]) => (
                  <div key={keys}>
                    <dt><kbd>{keys}</kbd></dt>
                    <dd>{action}</dd>
                  </div>
                ))}
              </dl>
            </section>
          ))}
        </div>
      </div>
    </div>
  );
}
