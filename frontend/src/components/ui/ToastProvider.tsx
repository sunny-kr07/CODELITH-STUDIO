import { useCallback, useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { Alert } from "./Alert";
import { ToastContext } from "./toastContext";
import type { ToastInput } from "./toastContext";

type ToastItem = ToastInput & { id: number };

const AUTO_DISMISS_MS = 6000;

/** Errors stay until dismissed so they are not missed; other tones disappear after a few seconds. */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const nextId = useRef(1);
  const timers = useRef(new Map<number, number>());

  const dismiss = useCallback((id: number) => {
    setToasts((current) => current.filter((toast) => toast.id !== id));
    const timer = timers.current.get(id);
    if (timer !== undefined) {
      window.clearTimeout(timer);
      timers.current.delete(id);
    }
  }, []);

  const push = useCallback((input: ToastInput) => {
    const id = nextId.current++;
    setToasts((current) => [...current, { ...input, id }]);
    if (input.tone !== "danger") {
      timers.current.set(id, window.setTimeout(() => dismiss(id), AUTO_DISMISS_MS));
    }
  }, [dismiss]);

  useEffect(() => {
    const active = timers.current;
    return () => active.forEach((timer) => window.clearTimeout(timer));
  }, []);

  return (
    <ToastContext.Provider value={push}>
      {children}
      <div className="cl-toast-region" aria-live="polite">
        {toasts.map((toast) => (
          <Alert key={toast.id} tone={toast.tone} title={toast.title} onDismiss={() => dismiss(toast.id)}>{toast.message}</Alert>
        ))}
      </div>
    </ToastContext.Provider>
  );
}
