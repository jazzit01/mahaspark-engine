import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';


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

/** Field rows: curved crop rows in perspective under a rising warm light (farm and rural stories). */
export const FieldRowsStudio: React.FC = () => {
  const {t, width, height} = useT();
  const rows = 14;
  const horizon = height * 0.46;
  return (
    <Shell from="#1B2A12" to="#2E3A14">
      <AbsoluteFill style={{background: `radial-gradient(900px 420px at 50% ${horizon / height * 100}%, rgba(255,190,90,${0.22 + 0.04 * Math.sin(t * 0.4)}), transparent 70%)`}} />
      <Svg width={width} height={height}>
        {Array.from({length: rows}, (_, i) => {
          const spread = (i - rows / 2) / (rows / 2);
          const sway = Math.sin(t * 0.5 + i * 0.6) * 10;
          return <line key={i} x1={width / 2 + spread * 60} y1={horizon} x2={width / 2 + spread * width * 0.9 + sway} y2={height} stroke="#D9E8A5" strokeOpacity={0.12} strokeWidth={3} />;
        })}
        {Array.from({length: 7}, (_, i) => {
          const p = (((t * 0.08 + i / 7) % 1) ** 2);
          return <line key={`h${i}`} x1={0} x2={width} y1={horizon + p * (height - horizon)} y2={horizon + p * (height - horizon)} stroke="#D9E8A5" strokeOpacity={0.06} strokeWidth={2} />;
        })}
      </Svg>
    </Shell>
  );
};
