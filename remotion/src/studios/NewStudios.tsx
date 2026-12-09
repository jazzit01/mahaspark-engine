import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';

/**
 * Seven more studios, original SVG/CSS written for this project (deterministic, dark so the light text stays readable).
 * Reels: SwissGrid, NeonTubes, Telestrator (FieldRows has its own file). Explainer: Oscilloscope, IsometricBlocks, NewsreelGrain.
 * Style ideas only (generic looks); no code, prompt or asset of another project is used (licensing rule).
 */
const useT = () => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  return {t: frame / fps, width, height};
};
const Shell: React.FC<{from: string; to: string; children: React.ReactNode}> = ({from, to, children}) => (
  <AbsoluteFill style={{background: `linear-gradient(165deg, ${from} 0%, ${to} 100%)`}}>
    {children}
    <AbsoluteFill style={{background: 'radial-gradient(ellipse at center, rgba(0,0,0,0) 42%, rgba(0,0,0,0.5) 100%)'}} />
  </AbsoluteFill>
);
const Svg: React.FC<{width: number; height: number; children: React.ReactNode}> = ({width, height, children}) => (
  <svg width={width} height={height} style={{position: 'absolute', left: 0, top: 0}}>{children}</svg>
);

/** Swiss grid: a strict column grid with thin rules and a few solid bars that slide in steps (clean news package). */
export const SwissGridStudio: React.FC = () => {
  const {t, width, height} = useT();
  const cols = 8;
  const cw = width / cols;
  return (
    <Shell from="#0B1020" to="#121A33">
      <Svg width={width} height={height}>
        {Array.from({length: cols + 1}, (_, i) => (
          <line key={i} x1={i * cw} y1={0} x2={i * cw} y2={height} stroke="#FFFFFF" strokeOpacity={0.06} strokeWidth={1.5} />
        ))}
        {Array.from({length: 4}, (_, i) => {
          const step = Math.floor(t / 2.4 + i * 1.3) % cols;
          const ease = Math.min(1, ((t / 2.4 + i * 1.3) % 1) * 3);
          const y = height * (0.18 + i * 0.22);
          const x = ((step - 1 + ease + cols) % cols) * cw;
          return <rect key={i} x={x} y={y} width={cw * (1 + (i % 2))} height={14} fill={i % 2 ? '#E63946' : '#F5C451'} opacity={0.2} />;
        })}
      </Svg>
    </Shell>
  );
};

/** Neon tubes: long glowing tube lines that breathe slowly. */
export const NeonTubesStudio: React.FC = () => {
  const {t, width, height} = useT();
  const tubes = [
    {c: '#38BDF8', y: 0.25, amp: 40}, {c: '#F472B6', y: 0.5, amp: 70}, {c: '#A78BFA', y: 0.72, amp: 50},
  ];
  return (
    <Shell from="#07060F" to="#10102A">
      <Svg width={width} height={height}>
        {tubes.map((tb, i) => {
          const pts: string[] = [];
          for (let x = -20; x <= width + 40; x += 40) {
            pts.push(`${x},${(height * tb.y + Math.sin(x / 300 + t * 0.4 + i * 2) * tb.amp).toFixed(1)}`);
          }
          const glow = 0.28 + 0.1 * Math.sin(t * 0.8 + i);
          return (
            <g key={i}>
              <polyline points={pts.join(' ')} fill="none" stroke={tb.c} strokeWidth={18} strokeLinecap="round" opacity={glow * 0.35} />
              <polyline points={pts.join(' ')} fill="none" stroke={tb.c} strokeWidth={5} strokeLinecap="round" opacity={glow + 0.2} />
            </g>
          );
        })}
      </Svg>
    </Shell>
  );
};

/** Telestrator: a dark pitch-green board where arrows and circles draw themselves like a replay analysis. */
export const TelestratorStudio: React.FC = () => {
  const {t, width, height} = useT();
  const cycle = (t / 6) % 1;
  const draw = Math.min(1, cycle * 2.2);
  const fade = cycle > 0.8 ? 1 - (cycle - 0.8) / 0.2 : 1;
  const cx = width * 0.5;
  const cy = height * 0.5;
  const len = 900;
  return (
    <Shell from="#06201A" to="#0A2F27">
      <Svg width={width} height={height}>
        <rect x={width * 0.06} y={height * 0.12} width={width * 0.88} height={height * 0.76} fill="none" stroke="#FFFFFF" strokeOpacity={0.07} strokeWidth={3} />
        <line x1={width * 0.5} y1={height * 0.12} x2={width * 0.5} y2={height * 0.88} stroke="#FFFFFF" strokeOpacity={0.07} strokeWidth={3} />
        <circle cx={cx} cy={cy} r={Math.min(width, height) * 0.13} fill="none" stroke="#FFFFFF" strokeOpacity={0.07} strokeWidth={3} />
        <g opacity={0.35 * fade}>
          <circle cx={width * 0.3} cy={height * 0.4} r={70} fill="none" stroke="#F5C451" strokeWidth={6} strokeDasharray={len} strokeDashoffset={len * (1 - draw)} />
          <path d={`M ${width * 0.34} ${height * 0.46} Q ${cx} ${height * 0.7} ${width * 0.74} ${height * 0.36}`} fill="none" stroke="#FFFFFF" strokeWidth={6} strokeDasharray={len * 2} strokeDashoffset={len * 2 * (1 - draw)} strokeLinecap="round" />
        </g>
      </Svg>
    </Shell>
  );
};

/** Oscilloscope: green-cyan sine traces on a faint scope graticule (data and science topics). */
export const OscilloscopeStudio: React.FC = () => {
  const {t, width, height} = useT();
  const trace = (f: number, ph: number, amp: number, yc: number) => {
    const pts: string[] = [];
    for (let x = 0; x <= width; x += 12) pts.push(`${x},${(yc + Math.sin(x / f + t * ph) * amp * Math.sin(x / 700 + t * 0.3)).toFixed(1)}`);
    return pts.join(' ');
  };
  return (
    <Shell from="#04120F" to="#071C1C">
      <Svg width={width} height={height}>
        {Array.from({length: 13}, (_, i) => <line key={`v${i}`} x1={(i * width) / 12} y1={0} x2={(i * width) / 12} y2={height} stroke="#5EEAD4" strokeOpacity={0.05} />)}
        {Array.from({length: 8}, (_, i) => <line key={`h${i}`} x1={0} y1={(i * height) / 7} x2={width} y2={(i * height) / 7} stroke="#5EEAD4" strokeOpacity={0.05} />)}
        <polyline points={trace(90, 1.1, 120, height * 0.38)} fill="none" stroke="#5EEAD4" strokeWidth={4} opacity={0.3} />
        <polyline points={trace(140, -0.7, 160, height * 0.66)} fill="none" stroke="#FDE68A" strokeWidth={3} opacity={0.22} />
      </Svg>
    </Shell>
  );
};

/** Isometric blocks: a field of isometric cubes whose heights rise and fall in a slow wave. */
export const IsometricBlocksStudio: React.FC = () => {
  const {t, width, height} = useT();
  const size = 70;
  const cells: React.ReactNode[] = [];
  for (let gy = -2; gy < 14; gy++) {
    for (let gx = -2; gx < 20; gx++) {
      const x = width * 0.5 + (gx - gy) * size;
      const y = height * 0.15 + (gx + gy) * size * 0.5;
      const h = 14 + 22 * (0.5 + 0.5 * Math.sin(t * 0.7 + gx * 0.5 + gy * 0.4));
      const top = `${x},${y - h} ${x + size},${y - h + size / 2} ${x},${y - h + size} ${x - size},${y - h + size / 2}`;
      const left = `${x - size},${y - h + size / 2} ${x},${y - h + size} ${x},${y + size} ${x - size},${y + size / 2}`;
      const right = `${x + size},${y - h + size / 2} ${x},${y - h + size} ${x},${y + size} ${x + size},${y + size / 2}`;
      cells.push(
        <g key={`${gx}-${gy}`} opacity={0.5}>
          <polygon points={left} fill="#1E3A8A" opacity={0.45} />
          <polygon points={right} fill="#172554" opacity={0.5} />
          <polygon points={top} fill="#60A5FA" opacity={0.14 + h / 300} stroke="#93C5FD" strokeOpacity={0.12} />
        </g>,
      );
    }
  }
  return (
    <Shell from="#060B1E" to="#0B1634">
      <Svg width={width} height={height}>{cells}</Svg>
    </Shell>
  );
};

/** Newsreel grain: sepia-toned dark film with slow flicker, grain specks and a rare vertical scratch (history topics). */
export const NewsreelGrainStudio: React.FC = () => {
  const frame = useCurrentFrame();
  const {t, width, height} = useT();
  const flicker = 0.04 + 0.03 * Math.sin(frame * 1.7) * Math.sin(frame * 0.31);
  const rnd = (n: number) => {
    const s = Math.sin(n * 12.9898 + 78.233) * 43758.5453;
    return s - Math.floor(s);
  };
  const stage = Math.floor(t * 12); // grain changes 12 times a second, deterministic
  const scratchX = rnd(Math.floor(t / 1.7) + 3) * width;
  return (
    <Shell from="#17120C" to="#241B10">
      <AbsoluteFill style={{background: `rgba(255,236,200,${flicker})`}} />
      <Svg width={width} height={height}>
        {Array.from({length: 120}, (_, i) => (
          <circle key={i} cx={rnd(stage * 131 + i) * width} cy={rnd(stage * 71 + i * 3.1) * height} r={0.8 + rnd(i + stage) * 1.6} fill="#F3E2C0" opacity={0.12} />
        ))}
        {(t / 1.7) % 1 < 0.15 ? <line x1={scratchX} y1={0} x2={scratchX + 6} y2={height} stroke="#F3E2C0" strokeOpacity={0.16} strokeWidth={2} /> : null}
      </Svg>
    </Shell>
  );
};
