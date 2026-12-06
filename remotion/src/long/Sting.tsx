import React from 'react';
import {AbsoluteFill, Audio, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';

export const STING_SECONDS = 1.35;

/** Signature opener over the first second of a long video: the logo fades in calmly over a dark scrim with a soft sound cue. */
export const Sting: React.FC<{silent?: boolean}> = ({silent}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const total = STING_SECONDS * fps;
  if (frame > total) return null;
  const pop = spring({frame, fps, config: {damping: 200}});
  const fade = interpolate(frame, [total - 10, total], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{opacity: fade, pointerEvents: 'none'}}>
      <AbsoluteFill style={{background: 'rgba(3,6,16,0.72)'}} />
      <AbsoluteFill style={{alignItems: 'center', justifyContent: 'center'}}>
        <Img src={staticFile('logo.png')} style={{height: 330, transform: `scale(${0.94 + 0.06 * pop})`, opacity: Math.min(1, pop * 1.4), filter: 'drop-shadow(0 12px 40px rgba(0,0,0,0.6))'}} />
      </AbsoluteFill>
      {silent ? null : <Audio src={staticFile('sting.wav')} volume={0.35} />}
    </AbsoluteFill>
  );
};
