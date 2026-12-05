import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';
import {COLORS} from './constants';

/** Six more bulletin backgrounds (original SVG, deterministic, low contrast so the headline and photo stay the focus).
 *  Each takes the same props as LightLines; `hue` rotates the whole look so no two bulletins match. */
type BgProps = {hue: number};

const Base: React.FC<{hue: number; glow?: string; children: React.ReactNode}> = ({hue, glow = 'rgba(40,90,220,0.26)', children}) => (
  <AbsoluteFill style={{background: `linear-gradient(160deg, ${COLORS.bgTop} 0%, ${COLORS.bgBottom} 100%)`, filter: hue ? `hue-rotate(${hue}deg)` : undefined}}>
    <AbsoluteFill style={{background: `radial-gradient(900px 700px at 25% 40%, ${glow}, transparent 70%)`}} />
    {children}
  </AbsoluteFill>
);

const useT = () => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  return {t: frame / fps, width, height};
};

/** Skyline at dusk: building silhouettes along the bottom with windows that light up in turn. */
export const SkylineDusk: React.FC<BgProps> = ({hue}) => {
  const {t, width, height} = useT();
  const buildings = Array.from({length: 16}, (_, i) => {
    const w = 90 + ((i * 53) % 70);
    const h = 160 + ((i * 97) % 260);
    return {x: i * (width / 15) - 30, w, h};
  });
  return (
    <Base hue={hue} glow="rgba(255,140,60,0.18)">
      <svg width={width} height={height} style={{position: 'absolute', left: 0, top: 0}}>
        {buildings.map((b, i) => (
          <g key={i}>
            <rect x={b.x} y={height - b.h - 90} width={b.w} height={b.h + 90} fill="#070E1F" opacity={0.92} />
            {Array.from({length: Math.floor(b.h / 46)}, (_, r) =>
              Array.from({length: Math.floor(b.w / 34)}, (_, c) => {
                const on = Math.sin(t * 0.7 + i * 3.1 + r * 1.7 + c * 2.3) > 0.55;
                return <rect key={`${r}-${c}`} x={b.x + 12 + c * 34} y={height - b.h - 70 + r * 46} width={14} height={20} fill="#FDE68A" opacity={on ? 0.55 : 0.07} />;
              })
            )}
          </g>
        ))}
      </svg>
    </Base>
  );
};

/** Newsprint columns: thin column rules and rows of text-like bars that scroll slowly upward. */
export const NewsprintColumns: React.FC<BgProps> = ({hue}) => {
  const {t, width, height} = useT();
  const cols = 6;
  const colW = width / cols;
  const rowH = 34;
  const shift = (t * 18) % (rowH * 2);
  const bars: React.ReactNode[] = [];
  for (let c = 0; c < cols; c++) {
    for (let r = -2; r < height / rowH + 2; r++) {
      const w = colW * (0.55 + (((c * 7 + r * 13) % 10) / 10) * 0.35);
      bars.push(<rect key={`${c}-${r}`} x={c * colW + 24} y={r * rowH - shift} width={w} height={8} rx={4} fill="#FFFFFF" opacity={0.045} />);
    }
  }
  return (
    <Base hue={hue}>
      <svg width={width} height={height} style={{position: 'absolute', left: 0, top: 0}}>
        {bars}
        {Array.from({length: cols - 1}, (_, i) => (
          <line key={i} x1={(i + 1) * colW} y1={0} x2={(i + 1) * colW} y2={height} stroke="#FFFFFF" strokeOpacity={0.07} strokeWidth={2} />
        ))}
      </svg>
    </Base>
  );
};

/** Signal waves: broadcast rings expanding from the lower-left corner. */
export const SignalWaves: React.FC<BgProps> = ({hue}) => {
  const {t, width, height} = useT();
  return (
    <Base hue={hue}>
      <svg width={width} height={height} style={{position: 'absolute', left: 0, top: 0}}>
        {Array.from({length: 7}, (_, i) => {
          const phase = (t * 0.16 + i / 7) % 1;
          return <circle key={i} cx={0} cy={height} r={120 + phase * width * 0.95} fill="none" stroke="#6FA8FF" strokeWidth={3} strokeOpacity={0.22 * (1 - phase)} />;
        })}
        <circle cx={0} cy={height} r={34} fill="#FFD66B" opacity={0.5} />
      </svg>
    </Base>
  );
};

/** Radar sweep: a faint radar disc on the right with a rotating sweep wedge and range rings. */
export const RadarSweep: React.FC<BgProps> = ({hue}) => {
  const {t, width, height} = useT();
  const cx = width * 0.74;
  const cy = height * 0.5;
  const R = height * 0.62;
  const angle = (t * 40) % 360;
  const rad = (angle * Math.PI) / 180;
  const back = rad - 0.55;
  const p = (a: number) => `${cx + Math.cos(a) * R},${cy + Math.sin(a) * R}`;
  return (
    <Base hue={hue}>
      <svg width={width} height={height} style={{position: 'absolute', left: 0, top: 0}}>
        {[0.25, 0.5, 0.75, 1].map((k) => (
          <circle key={k} cx={cx} cy={cy} r={R * k} fill="none" stroke="#6FEFD0" strokeOpacity={0.14} strokeWidth={2} />
        ))}
        <line x1={cx - R} y1={cy} x2={cx + R} y2={cy} stroke="#6FEFD0" strokeOpacity={0.1} strokeWidth={2} />
        <line x1={cx} y1={cy - R} x2={cx} y2={cy + R} stroke="#6FEFD0" strokeOpacity={0.1} strokeWidth={2} />
        <polygon points={`${cx},${cy} ${p(back)} ${p(rad)}`} fill="#6FEFD0" opacity={0.12} />
        <line x1={cx} y1={cy} x2={cx + Math.cos(rad) * R} y2={cy + Math.sin(rad) * R} stroke="#6FEFD0" strokeOpacity={0.45} strokeWidth={3} />
      </svg>
    </Base>
  );
};

/** Mosaic tiles: a grid of rounded tiles whose brightness ripples diagonally. */
export const MosaicTiles: React.FC<BgProps> = ({hue}) => {
  const {t, width, height} = useT();
  const size = 96;
  const cols = Math.ceil(width / size);
  const rows = Math.ceil(height / size);
  const tiles: React.ReactNode[] = [];
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const wave = 0.5 + 0.5 * Math.sin(t * 0.9 - (c + r) * 0.5);
      tiles.push(<rect key={`${r}-${c}`} x={c * size + 6} y={r * size + 6} width={size - 12} height={size - 12} rx={14} fill="#8AB4FF" opacity={0.025 + 0.07 * wave} />);
    }
  }
  return (
    <Base hue={hue}>
      <svg width={width} height={height} style={{position: 'absolute', left: 0, top: 0}}>{tiles}</svg>
    </Base>
  );
};

/** Ribbon flow: three wide translucent ribbons sweeping slowly across the frame. */
export const RibbonFlow: React.FC<BgProps> = ({hue}) => {
  const {t, width, height} = useT();
  const ribbon = (i: number, color: string, opacity: number) => {
    const base = height * (0.3 + i * 0.22);
    const ph = t * (0.22 + i * 0.07) + i * 2;
    const top: string[] = [];
    const bottom: string[] = [];
    for (let x = 0; x <= width + 80; x += 80) {
      const y = base + Math.sin(x / 330 + ph) * 90 + Math.sin(x / 140 + ph * 1.6) * 22;
      const thick = 46 + Math.sin(x / 400 + ph) * 22;
      top.push(`${x},${y.toFixed(1)}`);
      bottom.unshift(`${x},${(y + thick).toFixed(1)}`);
    }
    return <polygon key={i} points={`${top.join(' ')} ${bottom.join(' ')}`} fill={color} opacity={opacity} />;
  };
  return (
    <Base hue={hue}>
      <svg width={width} height={height} style={{position: 'absolute', left: 0, top: 0}}>
        {ribbon(0, '#6FA8FF', 0.10)}
        {ribbon(1, '#FFD66B', 0.07)}
        {ribbon(2, '#6FEFD0', 0.08)}
      </svg>
    </Base>
  );
};
