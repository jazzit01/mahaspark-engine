import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';

/** Four more explainer studios (original SVG, dark, deterministic). */
const useT = () => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  return {t: frame / fps, width, height};
};
const Frame: React.FC<{from: string; to: string; children: React.ReactNode}> = ({from, to, children}) => (
  <AbsoluteFill style={{background: `linear-gradient(170deg, ${from} 0%, ${to} 100%)`}}>
    {children}
    <AbsoluteFill style={{background: 'radial-gradient(ellipse at center, rgba(0,0,0,0) 45%, rgba(0,0,0,0.45) 100%)'}} />
  </AbsoluteFill>
);
const Svg: React.FC<{width: number; height: number; children: React.ReactNode}> = ({width, height, children}) => (
  <svg width={width} height={height} style={{position: 'absolute', left: 0, top: 0}}>{children}</svg>
);

/** Notebook: a dark ruled page with a margin line and pencil underlines that draw themselves. */
export const NotebookStudio: React.FC = () => {
  const {t, width, height} = useT();
  const gap = 64;
  const lines = Math.ceil(height / gap);
  return (
    <Frame from="#14231F" to="#0E1A18">
      <Svg width={width} height={height}>
        {Array.from({length: lines}, (_, i) => <line key={i} x1={0} y1={(i + 1) * gap} x2={width} y2={(i + 1) * gap} stroke="#9AE6D2" strokeOpacity={0.09} strokeWidth={2} />)}
        <line x1={150} y1={0} x2={150} y2={height} stroke="#F87171" strokeOpacity={0.22} strokeWidth={3} />
        {[3, 6, 9, 12].map((row, k) => {
          const prog = Math.min(1, Math.max(0, ((t * 0.12 + k * 0.23) % 1.4) / 0.7));
          const y = row * gap - 8;
          const x0 = 220 + ((k * 211) % 500);
          return <path key={k} d={`M ${x0} ${y} q 60 -10 120 0 t 120 0 t 120 0`} fill="none" stroke="#FDE68A" strokeOpacity={0.30} strokeWidth={4} strokeLinecap="round" strokeDasharray={420} strokeDashoffset={420 * (1 - prog)} />;
        })}
      </Svg>
    </Frame>
  );
};

/** Timeline rail: a long horizontal rail with ticks sliding past and a glowing marker. */
export const TimelineRailStudio: React.FC = () => {
  const {t, width, height} = useT();
  const y = height * 0.5;
  const shift = (t * 50) % 140;
  return (
    <Frame from="#0B1226" to="#101C3A">
      <Svg width={width} height={height}>
        <line x1={0} y1={y} x2={width} y2={y} stroke="#6FA8FF" strokeOpacity={0.3} strokeWidth={5} />
        {Array.from({length: Math.ceil(width / 140) + 2}, (_, i) => {
          const x = i * 140 - shift;
          const major = (i + Math.floor((t * 50) / 140)) % 4 === 0;
          return <line key={i} x1={x} y1={y - (major ? 46 : 22)} x2={x} y2={y + (major ? 46 : 22)} stroke={major ? '#F5C451' : '#6FA8FF'} strokeOpacity={major ? 0.5 : 0.25} strokeWidth={major ? 5 : 3} />;
        })}
        <circle cx={width * 0.5} cy={y} r={20 + Math.sin(t * 3) * 3} fill="#F5C451" opacity={0.8} />
        <circle cx={width * 0.5} cy={y} r={46 + Math.sin(t * 3) * 6} fill="none" stroke="#F5C451" strokeOpacity={0.3} strokeWidth={3} />
      </Svg>
    </Frame>
  );
};

/** Mind map: a central node with branches that grow outward, sub-nodes pulsing in turn. */
export const MindMapStudio: React.FC = () => {
  const {t, width, height} = useT();
  const cx = width * 0.74;
  const cy = height * 0.5;
  const arms = 6;
  return (
    <Frame from="#140E2B" to="#1D1240">
      <Svg width={width} height={height}>
        {Array.from({length: arms}, (_, i) => {
          const a = (i / arms) * Math.PI * 2 + t * 0.05;
          const grow = Math.min(1, t / 2.5 + 0.35);
          const r1 = 190 * grow;
          const x1 = cx + Math.cos(a) * r1;
          const y1 = cy + Math.sin(a) * r1 * 0.8;
          const pulse = 0.5 + 0.5 * Math.sin(t * 1.4 + i);
          return (
            <g key={i}>
              <line x1={cx} y1={cy} x2={x1} y2={y1} stroke="#C4B5FD" strokeOpacity={0.3} strokeWidth={4} />
              <circle cx={x1} cy={y1} r={16 + pulse * 6} fill="#C4B5FD" opacity={0.3 + pulse * 0.2} />
              {[-0.5, 0.5].map((d, k) => {
                const a2 = a + d;
                const x2 = x1 + Math.cos(a2) * 120 * grow;
                const y2 = y1 + Math.sin(a2) * 100 * grow;
                return <g key={k}><line x1={x1} y1={y1} x2={x2} y2={y2} stroke="#C4B5FD" strokeOpacity={0.2} strokeWidth={3} /><circle cx={x2} cy={y2} r={9} fill="#FDE68A" opacity={0.45} /></g>;
              })}
            </g>
          );
        })}
        <circle cx={cx} cy={cy} r={34} fill="#F5C451" opacity={0.6} />
      </Svg>
    </Frame>
  );
};

/** Starfield: stars drifting outward from a vanishing point with a faint nebula. */
export const StarfieldStudio: React.FC = () => {
  const {t, width, height} = useT();
  const cx = width * 0.5;
  const cy = height * 0.5;
  return (
    <Frame from="#05060F" to="#0B0F26">
      <AbsoluteFill style={{background: 'radial-gradient(700px 500px at 70% 35%, rgba(120,80,220,0.20), transparent 70%), radial-gradient(600px 420px at 25% 70%, rgba(40,120,220,0.16), transparent 70%)'}} />
      <Svg width={width} height={height}>
        {Array.from({length: 90}, (_, i) => {
          const a = ((i * 137.5) % 360) * (Math.PI / 180);
          const p = ((t * (0.05 + (i % 5) * 0.012) + (i * 0.618)) % 1);
          const r = p * Math.hypot(width, height) * 0.6;
          return <circle key={i} cx={cx + Math.cos(a) * r} cy={cy + Math.sin(a) * r} r={0.8 + p * 3.2} fill="#FFFFFF" opacity={0.15 + p * 0.6} />;
        })}
      </Svg>
    </Frame>
  );
};
