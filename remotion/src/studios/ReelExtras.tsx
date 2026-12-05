import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';

/** Four more reel/Short studios (original SVG, deterministic, dark so the light text stays readable). */
const useT = () => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  return {t: frame / fps, width, height};
};
const Shell: React.FC<{from: string; to: string; vignette?: boolean; children: React.ReactNode}> = ({from, to, vignette = true, children}) => (
  <AbsoluteFill style={{background: `linear-gradient(165deg, ${from} 0%, ${to} 100%)`}}>
    {children}
    {vignette ? <AbsoluteFill style={{background: 'radial-gradient(ellipse at center, rgba(0,0,0,0) 40%, rgba(0,0,0,0.5) 100%)'}} /> : null}
  </AbsoluteFill>
);
const Svg: React.FC<{width: number; height: number; children: React.ReactNode}> = ({width, height, children}) => (
  <svg width={width} height={height} style={{position: 'absolute', left: 0, top: 0}}>{children}</svg>
);

/** Ticker stream: horizontal bands of blocks drifting at different speeds, like a news crawl without any text. */
export const TickerStreamStudio: React.FC = () => {
  const {t, width, height} = useT();
  const bands = 7;
  return (
    <Shell from="#0A0F24" to="#101A3A">
      <Svg width={width} height={height}>
        {Array.from({length: bands}, (_, b) => {
          const y = (b + 0.5) * (height / bands);
          const dir = b % 2 ? -1 : 1;
          const speed = 40 + b * 13;
          const offset = (t * speed * dir) % 360;
          return Array.from({length: Math.ceil(width / 120) + 5}, (_, i) => {
            const w = 70 + ((i * 37 + b * 11) % 90);
            const x = i * 180 - 360 + offset;
            return <rect key={`${b}-${i}`} x={x} y={y - 9} width={w} height={18} rx={9} fill={b % 3 === 0 ? '#F5C451' : '#6FA8FF'} opacity={b % 3 === 0 ? 0.13 : 0.08} />;
          });
        })}
      </Svg>
    </Shell>
  );
};

/** Paper cut: layered wavy paper sheets with soft shadows, warm indigo to plum. */
export const PaperCutStudio: React.FC = () => {
  const {t, width, height} = useT();
  const layers = [
    {c: '#2A1F5C', y: 0.30}, {c: '#3B2470', y: 0.44}, {c: '#4B2A7A', y: 0.58}, {c: '#5A2F82', y: 0.72}, {c: '#3A1B58', y: 0.86},
  ];
  return (
    <Shell from="#150F33" to="#2A1245">
      <Svg width={width} height={height}>
        <defs>
          <filter id="pcshadow" x="-10%" y="-10%" width="120%" height="140%"><feDropShadow dx="0" dy="-10" stdDeviation="14" floodColor="#000" floodOpacity="0.45" /></filter>
        </defs>
        {layers.map((l, i) => {
          const pts: string[] = [];
          for (let x = -40; x <= width + 80; x += 60) {
            const y = height * l.y + Math.sin(x / 260 + t * (0.25 + i * 0.05) + i * 1.7) * (50 + i * 8);
            pts.push(`${x},${y.toFixed(1)}`);
          }
          return <polygon key={i} points={`-40,${height} ${pts.join(' ')} ${width + 80},${height}`} fill={l.c} opacity={0.88} filter="url(#pcshadow)" />;
        })}
      </Svg>
    </Shell>
  );
};

/** City grid: a top-down street grid with light pulses travelling along the roads. */
export const CityGridStudio: React.FC = () => {
  const {t, width, height} = useT();
  const gx = 150;
  const gy = 150;
  const cols = Math.ceil(width / gx) + 1;
  const rows = Math.ceil(height / gy) + 1;
  return (
    <Shell from="#071420" to="#0B2233">
      <Svg width={width} height={height}>
        {Array.from({length: cols}, (_, c) => <line key={`v${c}`} x1={c * gx} y1={0} x2={c * gx} y2={height} stroke="#7DD3FC" strokeOpacity={0.09} strokeWidth={3} />)}
        {Array.from({length: rows}, (_, r) => <line key={`h${r}`} x1={0} y1={r * gy} x2={width} y2={r * gy} stroke="#7DD3FC" strokeOpacity={0.09} strokeWidth={3} />)}
        {Array.from({length: 9}, (_, i) => {
          const horizontal = i % 2 === 0;
          const lane = ((i * 3) % (horizontal ? rows : cols)) * (horizontal ? gy : gx);
          const p = ((t * (0.06 + (i % 4) * 0.02) + i / 9) % 1) * ((horizontal ? width : height) + 200) - 100;
          return horizontal
            ? <rect key={i} x={p} y={lane - 4} width={90} height={8} rx={4} fill="#FDE68A" opacity={0.5} />
            : <rect key={i} x={lane - 4} y={p} width={8} height={90} rx={4} fill="#7DD3FC" opacity={0.5} />;
        })}
      </Svg>
    </Shell>
  );
};

/** Prism beams: a few soft light beams fanning out of one corner and slowly swinging. */
export const PrismBeamsStudio: React.FC = () => {
  const {t, width, height} = useT();
  const colors = ['#6FA8FF', '#A78BFA', '#F472B6', '#FBBF24', '#34D399'];
  return (
    <Shell from="#0C0820" to="#150B30">
      <Svg width={width} height={height}>
        {colors.map((c, i) => {
          const a = (-62 + i * 11 + Math.sin(t * 0.3 + i) * 5) * (Math.PI / 180);
          const len = Math.hypot(width, height) * 1.2;
          const spread = 0.07;
          const x0 = width * 0.05;
          const y0 = height * 1.05;
          const pts = [`${x0},${y0}`, `${x0 + Math.sin(a - spread) * len},${y0 - Math.cos(a - spread) * len}`, `${x0 + Math.sin(a + spread) * len},${y0 - Math.cos(a + spread) * len}`];
          return <polygon key={i} points={pts.join(' ')} fill={c} opacity={0.075} />;
        })}
      </Svg>
    </Shell>
  );
};
