import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from "react";
import { AlertTriangle, CheckCircle2, Info, X } from "lucide-react";

type ToastKind = "success" | "error" | "info";
interface ToastItem {
  id: number;
  kind: ToastKind;
  message: string;
}

const TOAST_LIFETIME_MS = { success: 3500, info: 4500, error: 8000 };
const ToastContext = createContext<(kind: ToastKind, message: string) => void>(() => {});

/** `const toast = useToast(); toast("error", "Could not save")` */
export const useToast = () => useContext(ToastContext);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const nextId = useRef(1);

  const dismiss = useCallback((id: number) => setItems((current) => current.filter((item) => item.id !== id)), []);
  const push = useCallback((kind: ToastKind, message: string) => {
    const id = nextId.current++;
    setItems((current) => [...current.slice(-3), { id, kind, message }]);
    window.setTimeout(() => dismiss(id), TOAST_LIFETIME_MS[kind]);
  }, [dismiss]);

  const icons = useMemo(() => ({ success: <CheckCircle2 size={16} />, error: <AlertTriangle size={16} />, info: <Info size={16} /> }), []);

  return (
    <ToastContext.Provider value={push}>
      {children}
      <div className="toast-stack" aria-live="polite">
        {items.map((item) => (
          <div key={item.id} className={`toast toast-${item.kind}`} role={item.kind === "error" ? "alert" : "status"}>
            {icons[item.kind]}
            <span>{item.message}</span>
            <button className="icon-button" onClick={() => dismiss(item.id)} aria-label="Dismiss">
              <X size={14} />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}
