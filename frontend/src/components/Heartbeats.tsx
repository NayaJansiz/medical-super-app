import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";

const NIGHT = "18, 16, 13";
const FRAME_MS = 33;

/** One heartbeat on an ECG, centred on 0. */
function beat(position: number): number {
  const wave = (centre: number, width: number, height: number) =>
    height * Math.exp(-((position - centre) ** 2) / (2 * width * width));
  return (
    wave(-0.16, 0.025, 0.13) +
    wave(-0.035, 0.009, -0.16) +
    wave(0, 0.011, 1) +
    wave(0.036, 0.011, -0.27) +
    wave(0.2, 0.04, 0.24)
  );
}

function fade(
  context: CanvasRenderingContext2D,
  line: [number, number, number, number],
  stops: [number, number][],
) {
  const gradient = context.createLinearGradient(...line);
  for (const [at, alpha] of stops) {
    gradient.addColorStop(at, `rgba(${NIGHT}, ${alpha})`);
  }
  context.fillStyle = gradient;
  context.fillRect(0, 0, context.canvas.width, context.canvas.height);
}

/** Rows of heartbeats, each drawn in front of the last, like hills. */
function draw(
  canvas: HTMLCanvasElement,
  seconds: number,
  rtl: boolean,
  horizon: number,
) {
  const context = canvas.getContext("2d");
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  if (!context || !width || !height) return;

  const density = Math.min(window.devicePixelRatio || 1, 2);
  const pixelWidth = Math.round(width * density);
  const pixelHeight = Math.round(height * density);
  if (canvas.width !== pixelWidth || canvas.height !== pixelHeight) {
    canvas.width = pixelWidth;
    canvas.height = pixelHeight;
  }
  context.setTransform(density, 0, 0, density, 0, 0);
  context.clearRect(0, 0, width, height);

  const small = width < 700;
  const rows = small ? 26 : 38;
  const top = height * (small ? horizon + 0.14 : horizon);
  const middle = width * (small ? 0.5 : rtl ? 0.32 : 0.68);

  for (let row = 0; row < rows; row++) {
    const near = row / (rows - 1);
    const base = top + (height * 1.04 - top) * near ** 1.45;
    const size = height * 0.26 * (0.32 + 0.68 * near);
    const spread = width * (small ? 0.42 : 0.27) * (0.62 + 0.5 * near);
    const swell = 0.55 + 0.45 * Math.sin(seconds * 1.5 - row * 0.24);
    const drift = Math.sin(row * 0.55 + seconds * 0.35) * 0.07;

    context.beginPath();
    for (let x = -4; x <= width + 4; x += small ? 2 : 3) {
      const u = (x - middle) / spread;
      const envelope = Math.exp(-u * u * 1.5);
      let sum = 0;
      for (let n = -2; n <= 2; n++) {
        sum += beat((u - n * 0.62 - drift) * 0.62) * (1 - 0.2 * Math.abs(n));
      }
      const ripple =
        Math.sin(x * 0.021 + row * 1.7 + seconds * 0.5) * 0.022 +
        Math.sin(x * 0.053 - row * 2.3) * 0.012;
      const y =
        base - size * (envelope * sum * swell + ripple * (1 + envelope));
      if (x < 0) context.moveTo(x, y);
      else context.lineTo(x, y);
    }
    // Hide the rows behind this one.
    context.lineTo(width + 4, height + 40);
    context.lineTo(-4, height + 40);
    context.closePath();
    context.fillStyle = `rgb(${NIGHT})`;
    context.fill();

    const blue = row % 9 === 5;
    const alpha = 0.16 + 0.7 * near;
    const edge = `rgba(165, 146, 115, ${alpha * 0.3})`;
    const stroke = context.createLinearGradient(
      middle - spread * 1.5,
      0,
      middle + spread * 1.5,
      0,
    );
    stroke.addColorStop(0, edge);
    stroke.addColorStop(
      0.5,
      blue
        ? `rgba(92, 136, 255, ${Math.min(1, alpha + 0.3)})`
        : `rgba(240, 224, 196, ${alpha})`,
    );
    stroke.addColorStop(1, edge);
    context.strokeStyle = stroke;
    context.lineWidth = blue ? 1.8 : 1.05;
    context.stroke();
  }

  // Quiet areas, so the words on top stay easy to read.
  if (!small) {
    fade(
      context,
      [rtl ? width : 0, 0, rtl ? width * 0.36 : width * 0.64, 0],
      [
        [0, 0.96],
        [0.6, 0.85],
        [1, 0],
      ],
    );
  }
  fade(
    context,
    [0, height * (small ? 0.7 : 0.6), 0, height],
    [
      [0, 0],
      [1, 0.9],
    ],
  );
}

/**
 * The app's picture. Decoration only: hidden from screen readers, still for
 * people who ask for less motion, and paused while it is off the screen.
 * `horizon` is how far down the furthest row sits, from 0 to 1.
 */
export default function Heartbeats({ horizon = 0.26 }: { horizon?: number }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const { i18n } = useTranslation();
  const rtl = i18n.language === "ar";

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas || typeof IntersectionObserver === "undefined") return;

    const calm = window.matchMedia("(prefers-reduced-motion: reduce)");
    let request = 0;
    let last = 0;
    const paint = (now: number) =>
      draw(canvas, calm.matches ? 1.15 : now / 1000, rtl, horizon);
    const loop = (now: number) => {
      if (now - last >= FRAME_MS) {
        last = now;
        paint(now);
      }
      request = requestAnimationFrame(loop);
    };
    const start = (visible: boolean) => {
      cancelAnimationFrame(request);
      if (!visible) return;
      if (calm.matches) paint(0);
      else request = requestAnimationFrame(loop);
    };

    let visible = false;
    const seen = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      start(visible);
    });
    const resized = new ResizeObserver(() => paint(performance.now()));
    const calmChanged = () => start(visible);
    seen.observe(canvas);
    resized.observe(canvas);
    calm.addEventListener("change", calmChanged);
    return () => {
      cancelAnimationFrame(request);
      seen.disconnect();
      resized.disconnect();
      calm.removeEventListener("change", calmChanged);
    };
  }, [rtl, horizon]);

  return (
    <canvas
      ref={ref}
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 h-full w-full print:hidden"
    />
  );
}
