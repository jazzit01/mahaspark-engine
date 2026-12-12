import React from 'react';
import {AbsoluteFill, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {fontFamily} from '../fonts';
import {COLORS} from '../bulletin/constants';
import {PromoProps} from './types';

/**
 * Book promotion, original design for this project.
 *
 * PromoTop (every video, above the scenes, below nothing else): in the top band to the right of the logo, where no
 * headline or caption lives (landscape y < 175, portrait y < 290).
 *   - a small cover chip that floats gently from 1 s to the end of the story, and
 *   - a ribbon that slides in twice (about 3 s in, and at about 60 % of the video) for 6 s with the hook line, the book
 *     name and "link in the description"; between the windows it folds back into the chip.
 * PromoCard (the 8 s outro, 16:9 only): a full end card with the large cover, the name, the hook and the call to action.
 * No income promises: the wording comes from scripts/promo.py. No date or time badge, no category pill.
 */

const WINDOW_SECONDS = 6;
const FIRST_AT = 3;
const MIN_GAP_SECONDS = 4;

/** Start frames of the ribbon windows for a story of ``frames`` frames. */
export const promoWindows = (frames: number, fps: number): number[] => {
  const len = WINDOW_SECONDS * fps;
  const first = FIRST_AT * fps;
  if (frames < first + len + fps) return [];
  const second = Math.round(frames * 0.6);
  return second >= first + len + MIN_GAP_SECONDS * fps && second + len <= frames - fps ? [first, second] : [first];
};

const Chevron: React.FC<{size: number; color: string}> = ({size, color}) => {
  const frame = useCurrentFrame();
  const dy = Math.sin(frame / 5) * 4;
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" style={{transform: `translateY(${dy}px)`}}>
      <path d="M5 8l7 7 7-7" fill="none" stroke={color} strokeWidth={3.2} strokeLinecap="round" strokeLinejoin="round" />
      <path d="M5 14l7 7 7-7" fill="none" stroke={color} strokeWidth={3.2} strokeLinecap="round" strokeLinejoin="round" opacity={0.55} />
    </svg>
  );
};

/** The book cover as a catchy object: gold border, glow, a light band crossing it, a gentle sway and (with an offer) a pulsing red discount sticker. */
const CoverArt: React.FC<{promo: PromoProps; height: number; tilt: number; delay?: number}> = ({promo, height, tilt, delay = 0}) => {
  const frame = useCurrentFrame() - delay;
  const width = Math.round(height / 1.415);
  const shine = (((Math.max(0, frame) % 105) / 105) * 240) - 60;
  const pulse = 1 + Math.sin(frame / 7) * 0.05;
  const d = Math.round(width * 0.62);
  const parts = promo.offer ? promo.offer.off.split(' ') : [];
  return (
    <div style={{position: 'relative', width, height, flexShrink: 0, transform: `rotate(${tilt + Math.sin(frame / 26) * 2}deg)`, filter: `drop-shadow(0 0 ${12 + Math.sin(frame / 12) * 7}px rgba(245,196,81,0.6)) drop-shadow(0 10px 20px rgba(0,0,0,0.55))`}}>
      <div style={{position: 'absolute', inset: 0, borderRadius: 7, overflow: 'hidden', border: `3px solid ${COLORS.gold}`}}>
        <Img src={staticFile(promo.cover)} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
        <div style={{position: 'absolute', top: 0, bottom: 0, left: `${shine}%`, width: '28%', background: 'linear-gradient(100deg, transparent, rgba(255,255,255,0.45), transparent)', transform: 'skewX(-12deg)'}} />
      </div>
      {promo.offer ? (
        <div style={{position: 'absolute', right: -Math.round(width * 0.08), bottom: Math.round(width * 0.1), width: d, height: d, borderRadius: '50%', background: COLORS.red, border: `3px solid ${COLORS.gold}`, color: COLORS.white, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', lineHeight: 1.02, fontWeight: 800, transform: `scale(${pulse})`, boxShadow: '0 6px 16px rgba(0,0,0,0.5)', fontFamily}}>
          <span style={{fontSize: Math.round(d * 0.34)}}>{parts[0]}</span>
          <span style={{fontSize: Math.round(d * 0.22)}}>{parts[1] ?? ''}</span>
        </div>
      ) : null}
    </div>
  );
};

const Ribbon: React.FC<{promo: PromoProps; hook: string; landscape: boolean; windowFrames: number}> = ({promo, hook, landscape, windowFrames}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const inn = spring({frame, fps, config: {damping: 200}});
  const out = interpolate(frame, [windowFrames - 14, windowFrames], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const slide = (1 - inn) * 110 + out * 110; // percent of the ribbon's own width, off to the right
  const textW = promo.offer ? (landscape ? 1000 : 300) : landscape ? 1180 : 440;
  const lines = landscape ? 2 : 3;
  const size = Math.round(Math.max(30, Math.min(landscape ? 46 : 34, (lines * textW) / (hook.length * 0.66))));
  const sweep = interpolate(frame, [18, 52], [-30, 130], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const w = landscape ? 'fit-content' : 660;
  const shimmer = (Math.sin(frame / 9) + 1) / 2;
  return (
    <div
      style={{
        position: 'absolute',
        right: landscape ? 36 : 28,
        top: landscape ? 12 : 36,
        width: w,
        maxWidth: landscape ? 1560 : undefined,
        transform: `translateX(${slide}%)`,
        fontFamily,
        display: 'flex',
        alignItems: 'center',
        gap: landscape ? 28 : 20,
        padding: landscape ? '14px 30px 14px 24px' : '16px 22px 16px 18px',
        borderRadius: 18,
        background: 'linear-gradient(100deg, rgba(8,16,40,0.94) 0%, rgba(12,26,64,0.94) 100%)',
        border: `2px solid rgba(245,196,81,0.55)`,
        borderLeft: `10px solid ${COLORS.gold}`,
        boxShadow: '0 14px 44px rgba(0,0,0,0.5)',
        overflow: 'hidden',
      }}
    >
      {landscape ? (
        <div style={{marginLeft: 6, marginRight: 14}}><CoverArt promo={promo} height={158} tilt={-4} /></div>
      ) : (
        <Img src={staticFile(promo.cover)} style={{height: 150, borderRadius: 6, boxShadow: '0 8px 24px rgba(0,0,0,0.55)', transform: 'rotate(-3deg)', flexShrink: 0}} />
      )}
      <div style={{display: 'flex', flexDirection: 'column', gap: 6, minWidth: 0}}>
        <div style={{color: COLORS.white, fontWeight: 800, fontSize: size, lineHeight: 1.18, opacity: interpolate(frame, [8, 22], [0, 1], {extrapolateRight: 'clamp'}), transform: `translateY(${interpolate(frame, [8, 22], [14, 0], {extrapolateRight: 'clamp'})}px)`}}>{hook}</div>
        <div style={{display: 'flex', alignItems: 'center', gap: 10, color: COLORS.gold, fontWeight: 800, fontSize: landscape ? 32 : 28}}>
          <span>{promo.name}</span>
          <span style={{color: 'rgba(255,255,255,0.45)'}}>·</span>
          {landscape && promo.offer ? (
            <>
              <span style={{color: COLORS.white, fontWeight: 700}}>{promo.offer.note} ऑफर:</span>
              <span style={{color: COLORS.white, fontWeight: 700, textDecoration: 'line-through', textDecorationThickness: 3, opacity: 0.75}}>{promo.offer.mrp}</span>
              <span style={{color: COLORS.white, fontWeight: 700}}>फक्त</span>
              <span style={{background: COLORS.gold, color: '#1a1204', fontWeight: 800, fontSize: 40, padding: '0 14px 4px', borderRadius: 10, boxShadow: `0 0 ${10 + shimmer * 18}px rgba(245,196,81,0.7)`}}>{promo.offer.price}/-</span>
              <span style={{color: COLORS.white, fontWeight: 700}}>({promo.offer.off})</span>
            </>
          ) : (
            <span style={{color: COLORS.white, fontWeight: 600}}>{promo.offer ? promo.offer.note : promo.cta}</span>
          )}
          <Chevron size={landscape ? 34 : 30} color={COLORS.gold} />
        </div>
      </div>
      {promo.offer && !landscape ? (
        <div style={{flexShrink: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', lineHeight: 1.05, padding: landscape ? '8px 22px 12px' : '6px 14px 10px', borderRadius: 14, background: COLORS.gold, color: '#1a1204', boxShadow: `0 0 ${14 + shimmer * 20}px rgba(245,196,81,${0.4 + shimmer * 0.4})`}}>
          <span style={{fontWeight: 700, fontSize: landscape ? 26 : 22, textDecoration: 'line-through', opacity: 0.7}}>{promo.offer.mrp}</span>
          <span style={{fontWeight: 800, fontSize: landscape ? 62 : 48}}>{promo.offer.price}</span>
          <span style={{fontWeight: 800, fontSize: landscape ? 26 : 22}}>{promo.offer.off}</span>
        </div>
      ) : null}
      <div style={{position: 'absolute', top: 0, bottom: 0, left: `${sweep}%`, width: '12%', background: 'linear-gradient(100deg, rgba(255,255,255,0) 0%, rgba(255,255,255,0.12) 50%, rgba(255,255,255,0) 100%)', transform: 'skewX(-18deg)'}} />
    </div>
  );
};

const Chip: React.FC<{promo: PromoProps; landscape: boolean; hiddenWindows: [number, number][]; total: number}> = ({promo, landscape, hiddenWindows, total}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const appear = interpolate(frame, [fps, fps * 1.6], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const gone = hiddenWindows.reduce((acc, [from, to]) => {
    const v = interpolate(frame, [from - 6, from, to - 4, to + 8], [0, 1, 1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
    return Math.max(acc, v);
  }, 0);
  const endFade = interpolate(frame, [total - 12, total], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const opacity = appear * (1 - gone) * endFade;
  const float = Math.sin(frame / 22) * 4;
  const h = landscape ? 128 : 140;
  return (
    <div style={{position: 'absolute', right: landscape ? 52 : 36, top: (landscape ? 2 : 40) + float, opacity, fontFamily, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 6}}>
      {landscape ? (
        <>
          <CoverArt promo={promo} height={142} tilt={3} />
          {promo.offer ? (
            <div style={{position: 'relative', marginTop: -4, display: 'flex', alignItems: 'baseline', gap: 8, padding: '2px 14px 6px', borderRadius: 12, background: 'rgba(8,16,40,0.92)', border: `2px solid ${COLORS.gold}`, boxShadow: '0 6px 18px rgba(0,0,0,0.5)', zIndex: 2}}>
              <span style={{color: COLORS.white, fontWeight: 700, fontSize: 24, textDecoration: 'line-through', opacity: 0.75}}>{promo.offer.mrp}</span>
              <span style={{color: COLORS.gold, fontWeight: 800, fontSize: 44}}>{promo.offer.price}/-</span>
            </div>
          ) : null}
        </>
      ) : (
        <Img src={staticFile(promo.cover)} style={{height: h, borderRadius: 6, border: `3px solid ${COLORS.gold}`, boxShadow: '0 10px 30px rgba(0,0,0,0.55)', transform: 'rotate(3deg)'}} />
      )}
    </div>
  );
};

export const PromoTop: React.FC<{promo: PromoProps; frames: number}> = ({promo, frames}) => {
  const {fps, width, height} = useVideoConfig();
  const landscape = width >= height;
  const starts = promoWindows(frames, fps);
  const len = WINDOW_SECONDS * fps;
  const hooks = promo.hooks.length ? promo.hooks : [promo.tagline];
  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      <Chip promo={promo} landscape={landscape} hiddenWindows={starts.map((s) => [s, s + len] as [number, number])} total={frames} />
      {starts.map((from, i) => (
        <Sequence key={from} from={from} durationInFrames={len} layout="none">
          <Ribbon promo={promo} hook={hooks[i % hooks.length]} landscape={landscape} windowFrames={len} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};

/** The sales end card: large cover on the left, name, hook and the call to action on the right (16:9). */
export const PromoCard: React.FC<{promo: PromoProps}> = ({promo}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const rise = (delay: number) => spring({frame: frame - delay, fps, config: {damping: 200}});
  const tilt = -4 + Math.sin(frame / 40) * 1.2;
  const bob = Math.sin(frame / 26) * 8;
  const shimmer = (Math.sin(frame / 12) + 1) / 2;
  return (
    <AbsoluteFill style={{background: `linear-gradient(160deg, ${COLORS.bgTop} 0%, ${COLORS.bgBottom} 100%)`, fontFamily, flexDirection: 'row', alignItems: 'center'}}>
      <AbsoluteFill style={{background: 'radial-gradient(900px 700px at 25% 50%, rgba(245,196,81,0.22), transparent 70%)'}} />
      <div style={{width: 760, display: 'flex', justifyContent: 'center', alignItems: 'center'}}>
        <Img src={staticFile(promo.cover)} style={{height: 860, borderRadius: 10, transform: `translateY(${bob + (1 - rise(0)) * 80}px) rotate(${tilt}deg)`, opacity: rise(0), boxShadow: '0 40px 100px rgba(0,0,0,0.65), 0 0 90px rgba(245,196,81,0.25)'}} />
      </div>
      <div style={{flex: 1, paddingRight: 90, display: 'flex', flexDirection: 'column', gap: 20}}>
        <div style={{alignSelf: 'flex-start', background: COLORS.red, color: COLORS.white, fontWeight: 800, fontSize: 40, padding: '8px 34px 12px', borderRadius: 999, opacity: rise(6), transform: `translateY(${(1 - rise(6)) * 30}px)`}}>आमचं नवं पुस्तक</div>
        <div style={{color: COLORS.gold, fontWeight: 800, fontSize: 190, lineHeight: 1.02, opacity: rise(12), transform: `translateY(${(1 - rise(12)) * 40}px)`, textShadow: '0 8px 40px rgba(0,0,0,0.55)'}}>{promo.name}</div>
        <div style={{color: COLORS.white, fontWeight: 800, fontSize: 56, lineHeight: 1.12, opacity: rise(18), transform: `translateY(${(1 - rise(18)) * 40}px)`}}>{promo.tagline}</div>
        <div style={{color: COLORS.context, fontWeight: 600, fontSize: 44, lineHeight: 1.25, opacity: rise(26)}}>{promo.hooks[0]}</div>
        {promo.offer ? (
          <div style={{display: 'flex', alignItems: 'center', gap: 26, opacity: rise(30), transform: `translateY(${(1 - rise(30)) * 30}px)`}}>
            <span style={{color: 'rgba(255,255,255,0.6)', fontWeight: 700, fontSize: 64, textDecoration: 'line-through', textDecorationThickness: 5}}>{promo.offer.mrp}</span>
            <span style={{color: COLORS.white, fontWeight: 800, fontSize: 124, lineHeight: 1, textShadow: `0 0 ${24 + shimmer * 26}px rgba(245,196,81,${0.35 + shimmer * 0.3})`}}>{promo.offer.price}</span>
            <div style={{display: 'flex', flexDirection: 'column', gap: 4}}>
              <span style={{background: COLORS.red, color: COLORS.white, fontWeight: 800, fontSize: 44, padding: '2px 22px 8px', borderRadius: 12}}>{promo.offer.off}</span>
              <span style={{color: COLORS.gold, fontWeight: 700, fontSize: 38}}>{promo.offer.note}</span>
            </div>
          </div>
        ) : null}
        <div style={{alignSelf: 'flex-start', marginTop: 14, display: 'flex', alignItems: 'center', gap: 22, background: COLORS.gold, color: '#1a1204', fontWeight: 800, fontSize: 58, padding: '18px 54px 22px', borderRadius: 999, boxShadow: '0 14px 50px rgba(245,196,81,0.35)', opacity: rise(34), transform: `scale(${0.94 + 0.06 * rise(34)})`}}>
          <span>{promo.cta}</span>
          <Chevron size={58} color="#1a1204" />
        </div>
      </div>
    </AbsoluteFill>
  );
};
