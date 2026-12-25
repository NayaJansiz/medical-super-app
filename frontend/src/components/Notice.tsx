import type { ReactNode } from "react";

const TONES = {
  error: "border-rose-700 bg-rose-50 text-rose-900",
  success: "border-accent bg-paper text-ink",
  info: "border-ink bg-beige text-ink",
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
