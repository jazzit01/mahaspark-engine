import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';

/** Four more quiz studios (original SVG, dark, deterministic; kept calm behind the options and countdown). */
const useT = () => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  return {t: frame / fps, width, height};
};
const Frame: React.FC<{from: string; to: string; children: React.ReactNode}> = ({from, to, children}) => (
  <AbsoluteFill style={{background: `linear-gradient(170deg, ${from} 0%, ${to} 100%)`}}>
    {children}
    <AbsoluteFill style={{background: 'radial-gradient(ellipse at center, rgba(0,0,0,0) 45%, rgba(0,0,0,0.5) 100%)'}} />
  </AbsoluteFill>
);
const Svg: React.FC<{width: number; height: number; children: React.ReactNode}> = ({width, height, children}) => (
  <svg width={width} height={height} style={{position: 'absolute', left: 0, top: 0}}>{children}</svg>
);

/** Arcade grid: a neon perspective floor scrolling toward a glowing horizon. */
export const ArcadeGridStudio: React.FC = () => {
  const {t, width, height} = useT();
  const horizon = height * 0.55;
  const scroll = (t * 0.35) % 1;
  return (
    <Frame from="#12062B" to="#1E0B3F">
      <AbsoluteFill style={{background: `radial-gradient(900px 260px at 50% ${(horizon / height) * 100}%, rgba(255,80,180,0.28), transparent 70%)`}} />
      <Svg width={width} height={height}>
        {Array.from({length: 13}, (_, i) => {
          const x = (i - 6) * 260;
          return <line key={`v${i}`} x1={width / 2 + x * 0.12} y1={horizon} x2={width / 2 + x * 1.6} y2={height} stroke="#F472B6" strokeOpacity={0.22} strokeWidth={2} />;
        })}
        {Array.from({length: 9}, (_, i) => {
          const p = ((i + scroll) / 9) ** 2;
          const y = horizon + p * (height - horizon);
          return <line key={`h${i}`} x1={0} y1={y} x2={width} y2={y} stroke="#67E8F9" strokeOpacity={0.12 + p * 0.2} strokeWidth={2} />;
        })}
      </Svg>
    </Frame>
  );
};

/** Confetti: slow, dim confetti pieces drifting down and turning. */
export const ConfettiStudio: React.FC = () => {
  const {t, width, height} = useT();
  const colors = ['#F5C451', '#6FA8FF', '#F472B6', '#34D399', '#FB923C'];
  return (
    <Frame from="#0E1330" to="#171B45">
      <Svg width={width} height={height}>
        {Array.from({length: 46}, (_, i) => {
          const x = ((i * 193) % 1000) / 1000 * width + Math.sin(t * 0.6 + i) * 30;
          const y = (((t * (28 + (i % 5) * 9)) + i * 97) % (height + 120)) - 60;
          const rot = t * (40 + (i % 4) * 25) + i * 40;
          return <rect key={i} x={x - 9} y={y - 5} width={18} height={10} rx={2} fill={colors[i % colors.length]} opacity={0.22} transform={`rotate(${rot} ${x} ${y})`} />;
        })}
      </Svg>
    </Frame>
  );
};

/** Stage spotlights: two soft spotlight cones sweeping across a dark stage floor. */
export const SpotlightStageStudio: React.FC = () => {
  const {t, width, height} = useT();
  const cone = (x0: number, phase: number, color: string) => {
    const a = Math.sin(t * 0.4 + phase) * 0.35;
    const len = height * 1.25;
    const spread = 0.2;
    const pts = [`${x0},0`, `${x0 + Math.sin(a - spread) * len},${Math.cos(a - spread) * len}`, `${x0 + Math.sin(a + spread) * len},${Math.cos(a + spread) * len}`];
    return <polygon points={pts.join(' ')} fill={color} opacity={0.09} />;
  };
  return (
    <Frame from="#0A0A1C" to="#140F2E">
      <Svg width={width} height={height}>
        {cone(width * 0.25, 0, '#FDE68A')}
        {cone(width * 0.75, 2.2, '#93C5FD')}
        <ellipse cx={width / 2} cy={height * 0.94} rx={width * 0.42} ry={36} fill="#FFFFFF" opacity={0.04} />
      </Svg>
    </Frame>
  );
};

/** Buzzer rings: concentric rings pulsing outward from the middle, like a buzzer being hit. */
export const BuzzerRingsStudio: React.FC = () => {
  const {t, width, height} = useT();
  return (
    <Frame from="#071B22" to="#0B2A33">
      <Svg width={width} height={height}>
        {Array.from({length: 6}, (_, i) => {
          const p = (t * 0.2 + i / 6) % 1;
          return <circle key={i} cx={width * 0.5} cy={height * 0.5} r={60 + p * Math.min(width, height) * 0.9} fill="none" stroke="#5EEAD4" strokeWidth={4} strokeOpacity={0.22 * (1 - p)} />;
        })}
        <circle cx={width * 0.5} cy={height * 0.5} r={46} fill="#5EEAD4" opacity={0.10} />
      </Svg>
    </Frame>
  );
};
