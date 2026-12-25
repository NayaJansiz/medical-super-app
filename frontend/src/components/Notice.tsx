import type { ReactNode } from "react";

const TONES = {
  error: "border-rose-700 bg-rose-50 text-rose-900",
  success: "border-brand-600 bg-brand-50 text-brand-900",
  info: "border-slate-500 bg-slate-100 text-slate-900",
};

/** A message inside the page. Errors interrupt a screen reader. */
export default function Notice({
  tone,
  children,
}: {
  tone: keyof typeof TONES;
  children: ReactNode;
}) {
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={`border-s-4 px-4 py-3 text-sm ${TONES[tone]}`}
    >
      {children}
    </div>
  );
}
