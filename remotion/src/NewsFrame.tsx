import React from 'react';
import {AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {fontFamily} from './fonts';
import {Palette} from './theme';
import {PromoProps} from './promo/types';

/**
 * The white-panel broadcast frame (owner's own artwork, public/frames/news-*.jpg, logo and "मुख्य बातमी" tab are part of
 * the picture, so the usual logo layer is NOT drawn on top of it). News text lives inside the white panel in dark type;
 * on 16:9 the captions sit in the middle section of the red bar and the book strip in its right section.
 * Coordinates are in output pixels (1920x1080 and 1080x1920), measured from the artwork.
 */
export type FrameGeometry = {
  src: string;
  /** Where scene cards go (inside the white panel, clear of the label tab). */
  box: {left: number; top: number; right: number; bottom: number};
  /** Type scale against the studio layout. */
  scale: number;
  captions: {left: number; top: number; width: number; height: number; size: number; plate: boolean};
  /** Book strip (price + call to action). */
  strip: {left: number; top: number; width: number; height: number; size: number};
  /** Floating cover chip (top-right, in the dark area). */
  chip: {right: number; top: number; height: number};
};

export const FRAME_LANDSCAPE: FrameGeometry = {
  src: 'frames/news-landscape.jpg',
  box: {left: 270, top: 215, right: 1920 - 1830, bottom: 1080 - 925},
  scale: 0.8,
  captions: {left: 480, top: 954, width: 700, height: 84, size: 36, plate: false},
  strip: {left: 1210, top: 954, width: 650, height: 84, size: 34},
  chip: {right: 40, top: 8, height: 100},
};

export const FRAME_PORTRAIT: FrameGeometry = {
  src: 'frames/news-portrait.jpg',
  box: {left: 215, top: 450, right: 1080 - 870, bottom: 1920 - 1540},
  scale: 0.68,
  captions: {left: 215, top: 1560, width: 650, height: 200, size: 44, plate: false},
  strip: {left: 150, top: 1815, width: 780, height: 84, size: 34},
  chip: {right: 40, top: 40, height: 170},
};

export const frameFor = (width: number, height: number): FrameGeometry => (width >= height ? FRAME_LANDSCAPE : FRAME_PORTRAIT);

/** Dark type on the white panel; red accent; captions on the white panel (portrait) or red bar (landscape). */
export const framePalette = (base: Palette, landscape: boolean): Palette => ({
  ...base,
  isLight: true,
  textPrimary: '#0B1B3A',
  textSecondary: '#334155',
  accent: '#D01218',
  accent2: '#0B1B3A',
  cardBackground: 'rgba(11,27,58,0.05)',
  cardBorder: 'rgba(11,27,58,0.18)',
  cardBlur: 0,
  captionActive: landscape ? '#FFE08A' : '#D01218',
  captionSpoken: landscape ? '#FFFFFF' : '#0B1B3A',
  captionUpcoming: landscape ? 'rgba(255,255,255,0.62)' : '#64748B',
  captionPlate: 'transparent',
  textShadow: 'none',
  logoPlate: null,
});

/** The frame picture with a slow light sweep over its dark border zones (the white panel stays clean). */
export const FrameBackground: React.FC<{geometry: FrameGeometry}> = ({geometry}) => {
  const frame = useCurrentFrame();
  const {fps, width} = useVideoConfig();
  const cycle = fps * 7;
  const x = interpolate(frame % cycle, [0, cycle], [-40, 140]);
  return (
    <AbsoluteFill style={{background: '#050507'}}>
      <Img src={staticFile(geometry.src)} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
      <AbsoluteFill style={{mixBlendMode: 'screen', opacity: 0.16, background: `linear-gradient(105deg, transparent ${x - 12}%, rgba(255,70,70,0.9) ${x}%, transparent ${x + 12}%)`}} />
      <AbsoluteFill style={{opacity: 0.05 + 0.03 * Math.sin(frame / 18), background: `radial-gradient(${width * 0.7}px at 50% 50%, transparent 60%, rgba(255,40,40,0.5) 100%)`, mixBlendMode: 'screen'}} />
    </AbsoluteFill>
  );
};

/** Per-scene entrance: the content wipes in from the left under a thin red edge. Mount inside the scene's Sequence. */
export const FrameReveal: React.FC<{children: React.ReactNode; box: FrameGeometry['box']; first: boolean}> = ({children, box, first}) => {
  const frame = useCurrentFrame();
  const t = interpolate(frame, [0, first ? 12 : 16], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const eased = 1 - Math.pow(1 - t, 3);
  const {width} = useVideoConfig();
  const edgeX = box.left + (width - box.left - box.right) * eased;
  return (
    <AbsoluteFill style={{clipPath: `inset(0 ${100 - eased * 100}% 0 0)`}}>
      {children}
      {t < 1 ? <div style={{position: 'absolute', left: edgeX - 6, top: box.top, bottom: box.bottom, width: 6, background: '#D01218', boxShadow: '0 0 24px rgba(208,18,24,0.8)'}} /> : null}
    </AbsoluteFill>
  );
};

/** Book promotion in the frame: a floating cover chip in the dark corner and a strip with the price and the call to action. */
export const FramePromo: React.FC<{promo: PromoProps; geometry: FrameGeometry; frames: number}> = ({promo, geometry, frames}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const appear = interpolate(frame, [fps, fps * 1.6], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const endFade = interpolate(frame, [frames - 12, frames], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const o = appear * endFade;
  const float = Math.sin(frame / 22) * 4;
  const {chip, strip} = geometry;
  // The strip alternates every 4 s: the price, then the call to action.
  const phase = Math.floor(frame / (fps * 4)) % 2;
  const swap = interpolate(frame % (fps * 4), [0, 8, fps * 4 - 8, fps * 4], [0, 1, 1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const offer = promo.offer;
  const gold = '#FFD66B';
  const bob = Math.sin(frame / 5) * 3;
  return (
    <AbsoluteFill style={{pointerEvents: 'none', fontFamily, opacity: o}}>
      <Img src={staticFile(promo.cover)} style={{position: 'absolute', right: chip.right, top: chip.top + float, height: chip.height, borderRadius: 6, border: `3px solid ${gold}`, boxShadow: '0 10px 30px rgba(0,0,0,0.6)', transform: 'rotate(3deg)'}} />
      <div style={{position: 'absolute', left: strip.left, top: strip.top, width: strip.width, height: strip.height, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 16, opacity: swap, color: '#FFFFFF', fontWeight: 800, fontSize: strip.size, whiteSpace: 'nowrap'}}>
        {phase === 0 && offer ? (
          <>
            <span style={{color: gold}}>{promo.name}</span>
            <span style={{textDecoration: 'line-through', opacity: 0.7, fontWeight: 700}}>{offer.mrp}</span>
            <span style={{background: gold, color: '#1a1204', padding: '0 14px 4px', borderRadius: 10, fontSize: strip.size + 8}}>{offer.price}</span>
            <span>{offer.off}</span>
          </>
        ) : (
          <>
            <span style={{color: gold}}>{promo.name}</span>
            <span style={{fontWeight: 700}}>{offer ? offer.note : promo.cta}</span>
            <svg width={strip.size} height={strip.size} viewBox="0 0 24 24" style={{transform: `translateY(${bob}px)`}}>
              <path d="M5 8l7 7 7-7" fill="none" stroke={gold} strokeWidth={3.4} strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </>
        )}
      </div>
    </AbsoluteFill>
  );
};
