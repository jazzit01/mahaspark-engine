import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';

/** World desk: a slowly turning wireframe globe (meridian ellipses and parallels) with light arcs travelling between
 *  points, on deep teal-navy. Original SVG. */
export const GlobeArcsStudio: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const t = frame / fps;
  const cx = width * 0.72;
  const cy = height * 0.52;
  const R = Math.min(width, height) * 0.62;
  const turn = t * 9; // degrees per second
  const meridians = Array.from({length: 8}, (_, i) => {
    const a = ((i * 22.5 + turn) % 180) * (Math.PI / 180);
    return <ellipse key={i} cx={cx} cy={cy} rx={Math.abs(Math.cos(a)) * R} ry={R} fill="none" stroke="#5EEAD4" strokeOpacity={0.16} strokeWidth={2} />;
  });
  const parallels = [-0.6, -0.3, 0, 0.3, 0.6].map((p) => {
    const y = cy + p * R;
    const rx = Math.sqrt(Math.max(0, 1 - p * p)) * R;
    return <ellipse key={p} cx={cx} cy={y} rx={rx} ry={rx * 0.16} fill="none" stroke="#5EEAD4" strokeOpacity={0.13} strokeWidth={2} />;
  });
  const arcs = [0, 1, 2].map((i) => {
    const a1 = (i * 120 + turn * 2) * (Math.PI / 180);
    const a2 = a1 + 1.4;
    const p1 = {x: cx + Math.cos(a1) * R * 0.8, y: cy + Math.sin(a1 * 1.3) * R * 0.45};
    const p2 = {x: cx + Math.cos(a2) * R * 0.8, y: cy + Math.sin(a2 * 1.3) * R * 0.45};
    const mx = (p1.x + p2.x) / 2;
    const my = Math.min(p1.y, p2.y) - R * 0.35;
    const phase = (t * 0.35 + i / 3) % 1;
    const qx = (1 - phase) ** 2 * p1.x + 2 * (1 - phase) * phase * mx + phase ** 2 * p2.x;
    const qy = (1 - phase) ** 2 * p1.y + 2 * (1 - phase) * phase * my + phase ** 2 * p2.y;
    return (
      <g key={i}>
        <path d={`M ${p1.x} ${p1.y} Q ${mx} ${my} ${p2.x} ${p2.y}`} fill="none" stroke="#FDE68A" strokeOpacity={0.28} strokeWidth={3} />
        <circle cx={qx} cy={qy} r={9} fill="#FDE68A" opacity={0.85} />
        <circle cx={p1.x} cy={p1.y} r={6} fill="#5EEAD4" opacity={0.7} />
      </g>
    );
  });
  return (
    <AbsoluteFill style={{background: 'linear-gradient(160deg, #04141C 0%, #072A33 60%, #041018 100%)'}}>
      <svg width={width} height={height} style={{position: 'absolute', left: 0, top: 0}}>
        <circle cx={cx} cy={cy} r={R} fill="rgba(20,184,166,0.05)" stroke="#5EEAD4" strokeOpacity={0.25} strokeWidth={3} />
        {parallels}
        {meridians}
        {arcs}
      </svg>
      <AbsoluteFill style={{background: 'radial-gradient(ellipse at 22% 50%, rgba(4,16,24,0.6) 0%, rgba(4,16,24,0) 65%)'}} />
    </AbsoluteFill>
  );
};
