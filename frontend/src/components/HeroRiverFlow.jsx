import React, { useEffect, useRef } from "react";

const CANVAS_W = 672;
const CANVAS_H = 378;
const LOOP_DURATION_SEC = 18;
const TAU = Math.PI * 2;

// Exact river water polygon matching /hero-city.jpg (1344x756 -> 16:9 normalized coords)
const RIVER_POLYGON = [
  [0.453, 0.626],
  [0.514, 0.626],
  [0.580, 0.638],
  [0.652, 0.652],
  [0.748, 0.682],
  [0.835, 0.692],
  [1.000, 0.708],
  [1.000, 1.000],
  [0.440, 1.000],
  [0.372, 0.916],
  [0.296, 0.862],
  [0.233, 0.813],
  [0.320, 0.768],
  [0.392, 0.730],
  [0.450, 0.690],
  [0.415, 0.655],
];

// Gentle boat exclusions so water flows around boats without smearing hulls
const BOAT_EXCLUSIONS = [
  { x: 0.476, y: 0.642, rx: 0.013, ry: 0.012 },
  { x: 0.618, y: 0.683, rx: 0.025, ry: 0.021 },
  { x: 0.876, y: 0.678, rx: 0.040, ry: 0.029 },
];

// Vertical light reflection corridors aligned to scene features in /hero-city.jpg
const REFLECTION_COLUMNS = [
  { x: 0.34, spread: 0.09, color: "169, 139, 255", alpha: 0.16, freq: 2 }, // Left purple foliage
  { x: 0.48, spread: 0.075, color: "248, 224, 255", alpha: 0.28, freq: 3 }, // Center sunlit horizon
  { x: 0.65, spread: 0.055, color: "186, 210, 255", alpha: 0.17, freq: 2 }, // Left city towers
  { x: 0.74, spread: 0.055, color: "253, 224, 170", alpha: 0.20, freq: 3 }, // Illuminated pavilion & windows
  { x: 0.82, spread: 0.060, color: "196, 175, 255", alpha: 0.18, freq: 2 }, // Tall twin skybridges
  { x: 0.91, spread: 0.055, color: "147, 197, 253", alpha: 0.16, freq: 3 }, // Right skyline glow
];

// Deterministic seeded glints along current lines
const GLINTS = Array.from({ length: 44 }, (_, idx) => {
  const s1 = Math.sin(idx * 12.9898) * 43758.5453;
  const s2 = Math.sin(idx * 78.233) * 19341.123;
  const s3 = Math.sin(idx * 39.425) * 28411.713;
  const r1 = s1 - Math.floor(s1);
  const r2 = s2 - Math.floor(s2);
  const r3 = s3 - Math.floor(s3);
  return {
    uOffset: r1,
    vBase: r2,
    speedCycles: 1 + (idx % 3),
    twinkleCycles: 2 + (idx % 3),
    phase: r3 * TAU,
    widthScale: 0.7 + r2 * 1.1,
  };
});

function createFeatheredRiverMask() {
  const maskCanvas = document.createElement("canvas");
  maskCanvas.width = CANVAS_W;
  maskCanvas.height = CANVAS_H;
  const mctx = maskCanvas.getContext("2d");
  if (!mctx) return maskCanvas;

  mctx.clearRect(0, 0, CANVAS_W, CANVAS_H);
  mctx.save();
  mctx.filter = "blur(3.5px)";
  mctx.fillStyle = "#ffffff";
  mctx.beginPath();
  RIVER_POLYGON.forEach(([nx, ny], idx) => {
    const px = nx * CANVAS_W;
    const py = ny * CANVAS_H;
    if (idx === 0) mctx.moveTo(px, py);
    else mctx.lineTo(px, py);
  });
  mctx.closePath();
  mctx.fill();

  // Subtract soft ovals over the boats so water ripples pass cleanly behind/around them
  mctx.globalCompositeOperation = "destination-out";
  BOAT_EXCLUSIONS.forEach((b) => {
    mctx.beginPath();
    mctx.ellipse(b.x * CANVAS_W, b.y * CANVAS_H, b.rx * CANVAS_W, b.ry * CANVAS_H, 0, 0, TAU);
    mctx.fill();
  });
  mctx.restore();

  return maskCanvas;
}

export default function HeroRiverFlow() {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return undefined;
    const ctx = canvas.getContext("2d");
    if (!ctx) return undefined;

    const maskCanvas = createFeatheredRiverMask();
    const reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let rafId = 0;
    const startTime = performance.now();

    function drawFrame(nowMs) {
      const elapsed = ((nowMs - startTime) / 1000) % LOOP_DURATION_SEC;
      const phi = elapsed / LOOP_DURATION_SEC; // Seamless 0 -> 1 loop

      ctx.clearRect(0, 0, CANVAS_W, CANVAS_H);

      const topY = CANVAS_H * 0.625;
      const spanY = CANVAS_H - topY;

      // 1. Subtle moving city/purple/blue reflection bands broken across horizontal ripples
      REFLECTION_COLUMNS.forEach((col) => {
        const cx = col.x * CANVAS_W;
        const baseW = col.spread * CANVAS_W;
        const bands = 16;

        for (let i = 0; i < bands; i++) {
          // Perspective progression from horizon (p=0) toward foreground (p=1)
          const rawPhase = (i / bands + phi) % 1;
          const persp = rawPhase * rawPhase; // Closer = faster & wider spacing
          const py = topY + persp * spanY;
          const sway = Math.sin(TAU * (col.freq * phi + i * 0.37)) * (2.5 + persp * 7);
          const bandW = baseW * (0.28 + persp * 1.15);
          const bandH = 1.4 + persp * 3.8;
          const shimmer = 0.55 + 0.45 * Math.sin(TAU * (2 * phi + i * 0.51));
          const fade = Math.sin(rawPhase * Math.PI); // Smooth enter at horizon, smooth exit at foreground

          ctx.fillStyle = `rgba(${col.color}, ${(col.alpha * shimmer * fade).toFixed(3)})`;
          ctx.beginPath();
          ctx.ellipse(cx + sway, py, bandW * 0.5, bandH * 0.5, 0, 0, TAU);
          ctx.fill();
        }
      });

      // 2. Continuous downstream horizontal ripples & gentle undulating current lines
      const rippleRows = 26;
      for (let i = 0; i < rippleRows; i++) {
        const rawT = (i / rippleRows + phi * 2) % 1; // 2 seamless downstream cycles per 18s loop
        const persp = rawT * rawT;
        const py = topY + persp * spanY;
        const fade = Math.sin(rawT * Math.PI);
        const driftX = Math.sin(TAU * (phi + i * 0.19)) * (6 + persp * 16);

        const rowAlpha = (0.06 + persp * 0.12) * fade;
        const isWarm = i % 3 === 0;
        ctx.strokeStyle = isWarm
          ? `rgba(243, 226, 255, ${rowAlpha.toFixed(3)})`
          : `rgba(147, 197, 253, ${(rowAlpha * 0.92).toFixed(3)})`;
        ctx.lineWidth = 0.7 + persp * 1.65;

        const leftBound = (0.44 - persp * 0.21) * CANVAS_W;
        const rightBound = (0.53 + persp * 0.47) * CANVAS_W;
        const waveAmp = 1.1 + persp * 2.8;

        ctx.beginPath();
        const segs = 12;
        for (let s = 0; s <= segs; s++) {
          const frac = s / segs;
          const wx = leftBound + (rightBound - leftBound) * frac + driftX;
          const wy =
            py +
            Math.sin(frac * Math.PI * 3.5 + TAU * phi * 3 + i * 0.8) * waveAmp;
          if (s === 0) ctx.moveTo(wx, wy);
          else ctx.lineTo(wx, wy);
        }
        ctx.stroke();
      }

      // 3. Soft shimmering water glints drifting downstream along the central channel
      GLINTS.forEach((g) => {
        const travel = (g.vBase + phi * g.speedCycles) % 1;
        const persp = travel * travel;
        const gy = topY + persp * spanY;
        const minX = 0.445 - persp * 0.19;
        const maxX = 0.525 + persp * 0.44;
        const gx = (minX + (maxX - minX) * g.uOffset) * CANVAS_W + Math.sin(TAU * phi + g.phase) * 4;

        const twinkle = 0.5 + 0.5 * Math.sin(TAU * (phi * g.twinkleCycles) + g.phase);
        const fade = Math.sin(travel * Math.PI);
        const alpha = 0.22 * twinkle * fade;
        if (alpha < 0.015) return;

        const rx = (5 + persp * 18) * g.widthScale;
        const ry = 0.8 + persp * 1.6;
        ctx.fillStyle = `rgba(255, 248, 255, ${alpha.toFixed(3)})`;
        ctx.beginPath();
        ctx.ellipse(gx, gy, rx, ry, 0, 0, TAU);
        ctx.fill();
      });

      // 4. Strictly confine all animation inside the feathered river water polygon
      ctx.globalCompositeOperation = "destination-in";
      ctx.drawImage(maskCanvas, 0, 0);
      ctx.globalCompositeOperation = "source-over";
    }

    function tick(nowMs) {
      if (!document.hidden) {
        drawFrame(nowMs);
      }
      if (!reducedMotion) {
        rafId = window.requestAnimationFrame(tick);
      }
    }

    drawFrame(startTime);
    if (!reducedMotion) {
      rafId = window.requestAnimationFrame(tick);
    }

    return () => {
      if (rafId) window.cancelAnimationFrame(rafId);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      width={CANVAS_W}
      height={CANVAS_H}
      className="hero-river-canvas"
      aria-hidden="true"
    />
  );
}
