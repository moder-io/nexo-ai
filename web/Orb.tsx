import { useEffect, useRef } from "react";
export default function Orb() {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const ctx = ref.current!.getContext("2d")!;
    let frame = 0;
    function render(t: number) {
      ctx.clearRect(0, 0, 500, 500);
      ctx.globalCompositeOperation = "lighter";
      for (let j = 0; j < 52; j++) {
        const phi = (j / 52) * Math.PI * 2 + t * 0.00014;
        for (let i = 0; i < 120; i++) {
          const a = (i / 120) * Math.PI * 2;
          const r =
            164 +
            16 * Math.sin(3 * a + phi * 2 + t * 0.0005) +
            6 * Math.cos(8 * a + phi);
          const x = r * Math.cos(a),
            y = r * Math.sin(a) * Math.cos(phi),
            z = r * Math.sin(a) * Math.sin(phi);
          const s = 1.5 + z / 160;
          ctx.fillStyle =
            "rgba(" +
            Math.floor(18 + s * 15) +
            "," +
            Math.floor(122 + s * 48) +
            ",255," +
            (0.2 + s * 0.17) +
            ")";
          ctx.fillRect(
            250 + 0.88 * x - 0.47 * y,
            250 + 0.47 * x + 0.88 * y,
            s,
            s,
          );
        }
      }
      if (!matchMedia("(prefers-reduced-motion: reduce)").matches)
        frame = requestAnimationFrame(render);
    }
    render(0);
    return () => cancelAnimationFrame(frame);
  }, []);
  return <canvas aria-hidden ref={ref} width="500" height="500" />;
}
