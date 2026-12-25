import {
  createContext,
  useCallback,
  useContext,
  useState,
  type ReactNode,
} from "react";
import { useTranslation } from "react-i18next";

interface Toast {
  id: number;
  tone: "success" | "error";
  textKey: string;
}

type ShowToast = (tone: Toast["tone"], textKey: string) => void;

const ToastContext = createContext<ShowToast | null>(null);
const VISIBLE_MS = 6000;
let nextId = 0;

/**
 * Short confirmations. A success leaves by itself; an error stays until it is
 * closed. Mistakes in a form belong next to the form, not here.
 */
export function ToastProvider({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  const [toasts, setToasts] = useState<Toast[]>([]);

  const close = useCallback((id: number) => {
    setToasts((current) => current.filter((toast) => toast.id !== id));
  }, []);

  const show = useCallback<ShowToast>(
    (tone, textKey) => {
      const id = nextId++;
      // The same message twice would only repeat itself.
      setToasts((current) => [
        ...current.filter((toast) => toast.textKey !== textKey),
        { id, tone, textKey },
      ]);
      if (tone === "success") setTimeout(() => close(id), VISIBLE_MS);
    },
    [close],
  );

  return (
    <ToastContext.Provider value={show}>
      {children}
      <div
        role="status"
        className="pointer-events-none fixed inset-x-4 bottom-4 z-20 flex flex-col items-center gap-2 sm:items-end"
      >
        {toasts.map((toast) => (
          <div
            key={toast.id}
            className={`on-dark pointer-events-auto flex w-full max-w-sm items-center justify-between gap-3 rounded-lg py-1 pe-1 ps-4 text-white shadow-lg ${
              toast.tone === "error" ? "bg-rose-800" : "bg-brand-900"
            }`}
          >
            <span>{t(toast.textKey)}</span>
            <button
              type="button"
              onClick={() => close(toast.id)}
              className="min-h-11 rounded-md px-3 text-sm underline"
            >
              {t("common.close")}
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ShowToast {
  const show = useContext(ToastContext);
  if (!show) throw new Error("useToast must be used inside ToastProvider");
  return show;
}
