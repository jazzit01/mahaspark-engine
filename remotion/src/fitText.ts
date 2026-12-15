/**
 * Fitting a headline to its box by MEASURING the real text, not by guessing from the character count.
 * A Marathi word such as "आसनसोलमध्ये" is far wider than its length suggests (conjuncts and half letters take full width),
 * so a size chosen from the character count let the first word run past the edge of the panel and get cut off.
 * `fitByMeasure` is pure (the measuring function is passed in) so it is testable without a browser.
 */
export type Measure = (text: string, size: number) => number;

const widths = new Map<string, number>();
let canvas: CanvasRenderingContext2D | null | undefined;

/** Measures text with the real, already loaded font through a canvas (HarfBuzz shaping, same as the page). null outside a browser. */
export const makeCanvasMeasure = (fontFamily: string, weight = 800): Measure | null => {
  if (canvas === undefined) {
    try {
      canvas = typeof document === 'undefined' ? null : document.createElement('canvas').getContext('2d');
    } catch {
      canvas = null;
    }
  }
  const ctx = canvas;
  if (!ctx) return null;
  const REF = 100;
  return (text, size) => {
    const key = `${fontFamily}|${weight}|${text}`;
    let w = widths.get(key);
    if (w === undefined) {
      ctx.font = `${weight} ${REF}px "${fontFamily}"`;
      w = ctx.measureText(text).width;
      widths.set(key, w);
    }
    return (w * size) / REF;
  };
};

/**
 * Largest size (px, steps of 2, from `max` down to `min`) at which every word fits the width AND the wrapped lines fit the height.
 * Never returns a size at which the longest word is wider than the box, even if that means going below `min` (down to 24).
 */
export const fitByMeasure = (
  text: string,
  width: number,
  height: number,
  measure: Measure,
  max = 150,
  min = 40,
  lineHeight = 1.3,
  gapEm = 0.22,
  margin = 0.96,
): number => {
  const words = text.split(/\s+/).filter(Boolean);
  if (!words.length) return max;
  const unit = words.map((w) => measure(w, 100) / 100);
  const avail = width * margin;
  for (let size = max; size >= min; size -= 2) {
    if (unit.some((u) => u * size > avail)) continue;
    let lines = 1;
    let used = 0;
    for (const u of unit) {
      const w = u * size;
      if (used === 0) used = w;
      else if (used + gapEm * size + w <= avail) used += gapEm * size + w;
      else {
        lines += 1;
        used = w;
      }
    }
    if (lines * size * lineHeight <= height) return size;
  }
  const widest = Math.max(...unit);
  return Math.max(24, Math.min(min, Math.floor(avail / widest)));
};
