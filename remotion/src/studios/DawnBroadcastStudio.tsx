import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';

/** Dawn broadcast: a warm saffron-to-indigo morning sky kept dark enough for light text, a slowly rising sun disc,
 *  layered hill silhouettes (the Sahyadri) and drifting light rays. Original SVG. */
export const DawnBroadcastStudio: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const t = frame / fps;
  const sunY = height * 0.62 - Math.min(t, 40) * 2.2;
  const rays = Array.from({length: 9}, (_, i) => {
    const a = (-70 + i * 17.5 + Math.sin(t * 0.25 + i) * 2) * (Math.PI / 180);
    const len = height * 1.2;
    return <line key={i} x1={width * 0.7} y1={sunY} x2={width * 0.7 + Math.sin(a) * len} y2={sunY - Math.cos(a) * len} stroke="#FDBA74" strokeOpacity={0.07} strokeWidth={60} />;
  });
  const hill = (base: number, amp: number, seed: number, fill: string, drift: number) => {
    const pts = Array.from({length: 14}, (_, i) => {
      const x = (i / 13) * (width + 200) - 100 - ((t * drift) % 40);
      const y = base + Math.sin(i * 0.9 + seed) * amp + Math.sin(i * 2.1 + seed * 2) * amp * 0.4;
      return `${x},${y}`;
    });
    return <polygon points={`-100,${height} ${pts.join(' ')} ${width + 100},${height}`} fill={fill} />;
  };
  return (
    <AbsoluteFill style={{background: 'linear-gradient(180deg, #1E1B4B 0%, #4C1D3D 45%, #7C2D12 100%)'}}>
      <svg width={width} height={height} style={{position: 'absolute', left: 0, top: 0}}>
        {rays}
        <circle cx={width * 0.7} cy={sunY} r={Math.min(width, height) * 0.16} fill="#FB923C" opacity={0.55} />
        <circle cx={width * 0.7} cy={sunY} r={Math.min(width, height) * 0.24} fill="#FDBA74" opacity={0.12} />
        {hill(height * 0.72, 34, 1, '#2B1236', 6)}
        {hill(height * 0.82, 40, 3, '#1A0B26', 10)}
        {hill(height * 0.92, 28, 5, '#0F0618', 14)}
      </svg>
      <AbsoluteFill style={{background: 'linear-gradient(180deg, rgba(8,6,24,0.55) 0%, rgba(8,6,24,0.15) 55%, rgba(8,6,24,0.5) 100%)'}} />
    </AbsoluteFill>
  );
};
