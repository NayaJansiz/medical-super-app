import qrcode from "qrcode-generator";
import { useMemo } from "react";

// Scanners need four empty squares around the code.
const MARGIN = 4;

export default function QrCode({
  text,
  label,
}: {
  text: string;
  label: string;
}) {
  const { size, path } = useMemo(() => {
    const code = qrcode(0, "M");
    code.addData(text);
    code.make();
    const count = code.getModuleCount();
    let squares = "";
    for (let row = 0; row < count; row++) {
      for (let column = 0; column < count; column++) {
        if (code.isDark(row, column)) {
          squares += `M${column + MARGIN} ${row + MARGIN}h1v1h-1z`;
        }
      }
    }
    return { size: count + 2 * MARGIN, path: squares };
  }, [text]);

  return (
    <svg
      role="img"
      aria-label={label}
      viewBox={`0 0 ${size} ${size}`}
      shapeRendering="crispEdges"
      className="w-full rounded-2xl bg-white"
    >
      <path d={path} className="fill-black" />
    </svg>
  );
}
