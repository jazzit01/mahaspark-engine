import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';

/** Print edition: deep maroon-indigo, a halftone dot field that drifts and breathes, thin column rules like a
 *  newspaper page and one gold rule. Original SVG. */
export const PrintEditionStudio: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const t = frame / fps;
  const step = 54;
  const cols = Math.ceil(width / step) + 2;
  const rows = Math.ceil(height / step) + 2;
  const shift = (t * 14) % step;
  const dots: React.ReactNode[] = [];
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const x = c * step - shift + (r % 2 ? step / 2 : 0);
      const y = r * step - shift * 0.5;
      const wave = 0.5 + 0.5 * Math.sin(t * 0.6 + (x + y) / 260);
      const fade = Math.max(0, 1 - Math.abs(x - width * 0.72) / (width * 0.85));
      const radius = 2 + 9 * wave * fade;
      dots.push(<circle key={`${r}-${c}`} cx={x} cy={y} r={radius} fill="#F5C451" opacity={0.10 + 0.12 * fade} />);
    }
  }
  const rules = [0.18, 0.5, 0.82].map((p) => <line key={p} x1={width * p} y1={0} x2={width * p} y2={height} stroke="#FFFFFF" strokeOpacity={0.06} strokeWidth={2} />);
  return (
    <AbsoluteFill style={{background: 'linear-gradient(135deg, #1B0B24 0%, #2A0F2E 55%, #120A1E 100%)'}}>
      <svg width={width} height={height} style={{position: 'absolute', left: 0, top: 0}}>
        {dots}
        {rules}
        <rect x={width * 0.08} y={height * 0.5 - 2} width={width * 0.84} height={4} fill="#F5C451" opacity={0.10} />
      </svg>
      <AbsoluteFill style={{background: 'radial-gradient(ellipse at 25% 50%, rgba(10,5,18,0.62) 0%, rgba(10,5,18,0) 70%)'}} />
    </AbsoluteFill>
  );
};
