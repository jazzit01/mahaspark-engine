import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';

/** Control room: a wall of dark monitor panels that light up one after another, thin scan lines and a soft blue
 *  cast from the screens. Original SVG, deterministic (no random). */
export const ControlRoomStudio: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const t = frame / fps;
  const cols = 6;
  const rows = 4;
  const gap = 14;
  const cw = (width - gap * (cols + 1)) / cols;
  const ch = (height - gap * (rows + 1)) / rows;
  const panels = Array.from({length: cols * rows}, (_, i) => {
    const c = i % cols;
    const r = Math.floor(i / cols);
    const phase = (t * 0.18 + ((i * 7) % 13) / 13) % 1;
    const glow = Math.max(0, Math.sin(phase * Math.PI * 2)) ** 3;
    const barW = (0.25 + 0.6 * (((i * 5) % 9) / 9)) * (cw - 40);
    return (
      <g key={i} transform={`translate(${gap + c * (cw + gap)} ${gap + r * (ch + gap)})`}>
        <rect width={cw} height={ch} rx={10} fill="#0B1730" stroke="#38BDF8" strokeOpacity={0.14 + 0.22 * glow} />
        <rect x={20} y={ch - 36} width={barW} height={8} rx={4} fill="#38BDF8" opacity={0.10 + 0.30 * glow} />
        <rect x={20} y={20} width={cw * 0.35} height={6} rx={3} fill="#E0F2FE" opacity={0.06 + 0.12 * glow} />
      </g>
    );
  });
  const scan = ((t * 0.12) % 1) * height;
  return (
    <AbsoluteFill style={{background: 'linear-gradient(180deg, #050B18 0%, #07142B 100%)'}}>
      <svg width={width} height={height} style={{position: 'absolute', left: 0, top: 0}}>
        {panels}
        <rect x={0} y={scan} width={width} height={120} fill="url(#scanfade)" opacity={0.5} />
        <defs>
          <linearGradient id="scanfade" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#38BDF8" stopOpacity={0} />
            <stop offset="50%" stopColor="#38BDF8" stopOpacity={0.12} />
            <stop offset="100%" stopColor="#38BDF8" stopOpacity={0} />
          </linearGradient>
        </defs>
      </svg>
      <AbsoluteFill style={{background: 'radial-gradient(ellipse at center, rgba(5,11,24,0.25) 30%, rgba(5,11,24,0.78) 100%)'}} />
    </AbsoluteFill>
  );
};
