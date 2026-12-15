import React from 'react';
import {AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {fontFamily} from './fonts';
import {fitByMeasure, makeCanvasMeasure} from './fitText';
import {Palette} from './theme';
import {PromoProps} from './promo/types';

/**
 * The white-panel broadcast frame (owner's own artwork, public/frames/news-*.jpg, logo and "मुख्य बातमी" tab are part of
 * the picture, so the usual logo layer is NOT drawn on top of it). News text lives inside the white panel in dark type;
 * on 16:9 the captions sit in the middle section of the red bar and the book strip in its right section.
 * Coordinates are in output pixels (1920x1080 and 1080x1920), measured from the artwork.
 */
export type Rect = {left: number; top: number; width: number; height: number};

export type FrameGeometry = {
  src: string;
  /** Where the story text goes (inside the white panel, clear of the label tab). */
  /** The story area: the headline on top, the context lines stacked right under it. */
  story: Rect & {headlineMaxH: number; bulletSize: number; visible: number};
  captions: Rect & {size: number; plate: boolean};
  /** Book promotion: landscape = the right section of the red bar (white text), portrait = a card inside the panel. */
  promo: Rect & {size: number; inPanel: boolean};
  /** Floating cover chip (landscape only: on a phone the top-right corner sits under the app buttons). */
  chip: {right: number; top: number; height: number} | null;
  /** Landscape: the free column left of the white panel, used for a big book cover with the price (null on portrait). */
  side: Rect | null;
};

export const FRAME_LANDSCAPE: FrameGeometry = {
  src: 'frames/news-landscape.jpg',
  story: {left: 296, top: 215, width: 1534, height: 710, headlineMaxH: 400, bulletSize: 42, visible: 3},
  captions: {left: 480, top: 954, width: 700, height: 84, size: 36, plate: false},
  promo: {left: 1210, top: 950, width: 650, height: 92, size: 30, inPanel: false},
  chip: null,
  side: {left: 12, top: 235, width: 246, height: 560},
};

// Portrait: everything stays inside the white panel and above y=1535 (the app's caption/username sit lower, the buttons on the right).
export const FRAME_PORTRAIT: FrameGeometry = {
  src: 'frames/news-portrait.jpg',
  story: {left: 215, top: 425, width: 650, height: 840, headlineMaxH: 450, bulletSize: 38, visible: 2},
  captions: {left: 215, top: 1268, width: 650, height: 172, size: 40, plate: false},
  promo: {left: 215, top: 1520, width: 650, height: 175, size: 30, inPanel: true},
  chip: null,
  side: null,
};

/** Accent colour of each frame variant (the artwork is recoloured by scripts/make_frame_variants.py). */
export const VARIANT_ACCENT: Record<string, string> = {red: '#D01218', blue: '#1D4ED8', green: '#15803D', saffron: '#D45500', purple: '#7E22CE'};

export const frameFor = (width: number, height: number, variant = 'red'): FrameGeometry => {
  const base = width >= height ? FRAME_LANDSCAPE : FRAME_PORTRAIT;
  return variant && variant !== 'red' ? {...base, src: base.src.replace('.jpg', `-${variant}.jpg`)} : base;
};

/** Largest headline size (px) that fits the rectangle, estimated from the character count (Marathi bold, about 0.43 em per character because matras take no width). */
const estimateHeadline = (text: string, width: number, height: number, max: number, min: number): number => {
  for (let size = max; size > min; size -= 4) {
    const perLine = Math.max(4, Math.floor(width / (size * 0.43)));
    const words = text.split(/\s+/);
    let lines = 1;
    let used = 0;
    for (const w of words) {
      const len = w.length;
      if (used === 0) used = len;
      else if (used + 1 + len <= perLine) used += 1 + len;
      else {
        lines += 1;
        used = len;
      }
    }
    if (lines * size * 1.36 <= height) return size;
  }
  return min;
};

/**
 * Headline size: the character-count estimate above, then (in the browser, where the loaded font can be measured) never larger
 * than what really fits: no word wider than the panel, no more lines than the box holds. A short headline keeps its old size;
 * a long one, or one with a very long word ("आसनसोलमध्ये"), shrinks just enough to fit.
 */
export const fitHeadline = (text: string, width: number, height: number, max = 150, min = 56): number => {
  const estimate = estimateHeadline(text, width, height, max, min);
  const measure = makeCanvasMeasure(fontFamily);
  return measure ? Math.min(estimate, fitByMeasure(text, width, height, measure, max)) : estimate;
};

/** Dark type on the white panel; red accent; captions on the white panel (portrait) or red bar (landscape). */
export const framePalette = (base: Palette, landscape: boolean, variant = 'red'): Palette => ({
  ...base,
  isLight: true,
  textPrimary: '#0B1B3A',
  textSecondary: '#334155',
  accent: VARIANT_ACCENT[variant] ?? '#D01218',
  accent2: '#0B1B3A',
  cardBackground: 'rgba(11,27,58,0.05)',
  cardBorder: 'rgba(11,27,58,0.18)',
  cardBlur: 0,
  captionActive: landscape ? '#FFE08A' : VARIANT_ACCENT[variant] ?? '#D01218',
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

const keyWordIndex = (words: string[]): number => {
  const fig = words.findIndex((w) => /[0-9\u0966-\u096F]/.test(w));
  if (fig >= 0) return fig;
  let best = -1;
  let len = 4;
  words.forEach((w, i) => {
    if (w.length > len) {
      len = w.length;
      best = i;
    }
  });
  return best;
};

const fadeUp = (frame: number, start: number, dur = 14) => {
  const t = interpolate(frame, [start, start + dur], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return 1 - Math.pow(1 - t, 3);
};

type StoryScene = {headline: string; description: string};

/**
 * The whole panel in one piece: the big headline at the top (about half of the text area, from the first scene), then the
 * context lines stacked one under another as each scene is reached (the last few stay), captions are drawn separately.
 */
export const FrameStory: React.FC<{scenes: StoryScene[]; starts: number[]; geometry: FrameGeometry; palette: Palette}> = ({scenes, starts, geometry, palette}) => {
  const frame = useCurrentFrame();
  const headline = (scenes[0]?.headline ?? '').trim();
  const {story: sb} = geometry;
  const size = fitHeadline(headline, sb.width - 36, sb.headlineMaxH);
  const words = headline.split(/\s+/);
  const key = keyWordIndex(words);
  const items = scenes
    .map((s, i) => ({text: (s.description || s.headline || '').trim(), start: starts[i] ?? 0, i}))
    .filter((it) => it.text && frame >= it.start);
  const shown = items.slice(-sb.visible);
  const current = shown.length ? shown[shown.length - 1].i : -1;
  return (
    <AbsoluteFill style={{fontFamily, pointerEvents: 'none'}}>
      <div style={{position: 'absolute', left: sb.left, top: sb.top - 24, width: sb.width, height: sb.height + 24, paddingTop: 24, boxSizing: 'border-box', display: 'flex', flexDirection: 'column', gap: Math.round(size * 0.3), overflow: 'hidden'}}>
        <div style={{display: 'flex', gap: 22, alignItems: 'stretch'}}>
          <div style={{width: 12, background: palette.accent, borderRadius: 6, transformOrigin: 'top', transform: `scaleY(${fadeUp(frame, 0, 16)})`}} />
          <div style={{flex: 1, display: 'flex', flexWrap: 'wrap', columnGap: Math.round(size * 0.22), alignContent: 'flex-start'}}>
            {words.map((w, i) => (
              <span key={i} style={{fontSize: size, lineHeight: 1.3, fontWeight: 800, color: i === key ? palette.accent : palette.textPrimary, opacity: fadeUp(frame, 2 + i * 3), transform: `translateY(${(1 - fadeUp(frame, 2 + i * 3)) * 22}px)`, display: 'inline-block'}}>
                {w}
              </span>
            ))}
          </div>
        </div>
        <div style={{display: 'flex', flexDirection: 'column', gap: 10}}>
          {shown.map((it) => {
            const p = fadeUp(frame, it.start);
            const active = it.i === current;
            return (
              <div key={it.i} style={{display: 'flex', gap: 16, alignItems: 'flex-start', padding: '8px 14px 10px', borderRadius: 12, background: active ? 'rgba(208,18,24,0.07)' : 'transparent', borderBottom: active ? 'none' : '2px dotted rgba(11,27,58,0.18)', opacity: p, transform: `translateX(${(1 - p) * -40}px)`}}>
                <svg width={sb.bulletSize * 0.8} height={sb.bulletSize * 0.8} viewBox="0 0 24 24" style={{flexShrink: 0, marginTop: sb.bulletSize * 0.22}}>
                  <path d="M8 4l8 8-8 8" fill="none" stroke={palette.accent} strokeWidth={4} strokeLinecap="round" strokeLinejoin="round" />
                </svg>
                <span style={{fontSize: sb.bulletSize, lineHeight: 1.32, fontWeight: active ? 700 : 600, color: active ? palette.textPrimary : palette.textSecondary}}>{it.text}</span>
              </div>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};

/**
 * The book promotion, designed to be noticed. Landscape: a BIG cover (with a "९०% सूट" sticker and the price under it) in the free
 * column left of the white panel, plus short human lines in the red bar. Portrait: a navy card INSIDE the white panel (the corners
 * and the bottom of a phone screen are covered by the app) with a large cover that breaks out of the card's top edge.
 * Lines (promo.frame_lines) rotate every 4 s; the offer line is drawn with a struck-through old price and a gold price chip.
 */
export const FramePromo: React.FC<{promo: PromoProps; geometry: FrameGeometry; frames: number}> = ({promo, geometry, frames}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const lines = promo.frame_lines && promo.frame_lines.length ? promo.frame_lines : [[promo.name, promo.tagline]];
  const appear = interpolate(frame, [fps * 0.6, fps * 1.4], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const endFade = interpolate(frame, [frames - 12, frames], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const o = appear * endFade;
  const period = fps * 4;
  const idx = Math.floor(frame / period) % lines.length;
  const swap = interpolate(frame % period, [0, 8, period - 8, period], [0, 1, 1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const gold = '#FFD66B';
  const red = '#E11D24';
  const {promo: pb, side} = geometry;
  const [l1, l2 = ''] = lines[idx];
  const offer = promo.offer;
  const isOfferLine = Boolean(offer && l2.includes(offer.mrp));
  const float = Math.sin(frame / 22) * 5;
  const pulse = 1 + Math.sin(frame / 7) * 0.05;
  const shine = ((frame % (fps * 3.5)) / (fps * 3.5)) * 240 - 60; // a light band crossing the cover every 3.5 s
  const slide = interpolate(frame, [fps * 0.6, fps * 1.5], [-60, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});

  const popT = interpolate(frame, [fps * 0.6, fps * 1.3], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const pop = popT < 1 ? 0.55 + 0.45 * popT + Math.sin(popT * Math.PI) * 0.18 : 1; // grows in with a small overshoot
  const Cover: React.FC<{width: number; tilt: number}> = ({width, tilt}) => (
    <div style={{position: 'relative', width, height: Math.round(width * 1.415), transform: `rotate(${tilt + Math.sin(frame / 26) * 2.2}deg) translateY(${float}px) scale(${pop})`, filter: `drop-shadow(0 0 ${14 + Math.sin(frame / 12) * 8}px rgba(255,214,107,0.65)) drop-shadow(0 16px 24px rgba(0,0,0,0.6))`}}>
      <div style={{position: 'absolute', inset: 0, borderRadius: 8, overflow: 'hidden', border: `3px solid ${gold}`}}>
        <Img src={staticFile(promo.cover)} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
        <div style={{position: 'absolute', top: 0, bottom: 0, left: `${shine}%`, width: '28%', background: 'linear-gradient(100deg, transparent, rgba(255,255,255,0.45), transparent)', transform: 'skewX(-12deg)'}} />
      </div>
      {offer ? (
        <div style={{position: 'absolute', right: -Math.round(width * 0.03), bottom: Math.round(width * 0.1), width: Math.round(width * 0.58), height: Math.round(width * 0.58), borderRadius: '50%', background: red, border: `3px solid ${gold}`, color: '#fff', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', lineHeight: 1.02, fontWeight: 800, transform: `scale(${pulse})`, boxShadow: '0 6px 16px rgba(0,0,0,0.5)'}}>
          <span style={{fontSize: Math.round(width * 0.2)}}>{offer.off.split(' ')[0]}</span>
          <span style={{fontSize: Math.round(width * 0.13)}}>{offer.off.split(' ')[1] ?? ''}</span>
        </div>
      ) : null}
    </div>
  );

  const offerLine = (size: number) =>
    offer ? (
      <div style={{display: 'flex', alignItems: 'center', flexWrap: 'wrap', columnGap: size * 0.28, rowGap: 2, color: '#fff', fontWeight: 700, fontSize: size}}>
        <span style={{textDecoration: 'line-through', textDecorationThickness: 3, opacity: 0.75}}>{offer.mrp}</span>
        <span>फक्त</span>
        <span style={{background: gold, color: '#1a1204', fontWeight: 800, fontSize: size * 1.25, padding: '0 12px 3px', borderRadius: 10}}>{offer.price}/-</span>
        <span>({offer.off})</span>
      </div>
    ) : null;

  const text = (size: number) => (
    <div style={{display: 'flex', flexDirection: 'column', gap: 4, opacity: swap, minWidth: 0}}>
      <span style={{color: gold, fontWeight: 800, fontSize: size + 2, lineHeight: 1.2}}>{l1}</span>
      {isOfferLine ? offerLine(size) : !l2 ? null : <span style={{color: '#FFFFFF', fontWeight: 700, fontSize: size, lineHeight: 1.2}}>{l2}</span>}
    </div>
  );

  return (
    <AbsoluteFill style={{pointerEvents: 'none', fontFamily, opacity: o}}>
      {pb.inPanel ? (
        <div style={{position: 'absolute', left: pb.left, top: pb.top, width: pb.width, height: pb.height, borderRadius: 20, background: 'linear-gradient(135deg, #0B1B3A, #14305F)', border: `3px solid ${gold}`, boxShadow: '0 10px 28px rgba(11,27,58,0.35)', display: 'flex', alignItems: 'center', gap: 22, padding: '0 18px 0 26px', boxSizing: 'border-box'}}>
          <div style={{marginTop: -66, marginLeft: 0, marginRight: 14, flexShrink: 0}}>
            <Cover width={180} tilt={-5} />
          </div>
          <div style={{flex: 1, minWidth: 0}}>{text(pb.size)}</div>
        </div>
      ) : (
        <>
          {side ? (
            <div style={{position: 'absolute', left: side.left, top: side.top, width: side.width, height: side.height, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 18, transform: `translateX(${slide}px)`}}>
              <div style={{marginLeft: -6, marginTop: 14}}>
                <Cover width={218} tilt={-4} />
              </div>
              {offer ? (
                <div style={{display: 'flex', flexDirection: 'column', alignItems: 'center', lineHeight: 1.05, marginTop: 14, padding: '8px 12px 12px', borderRadius: 16, background: 'rgba(5,8,18,0.72)', border: `2px solid ${gold}`}}>
                  <span style={{color: '#fff', fontWeight: 700, fontSize: 34, textDecoration: 'line-through', textDecorationThickness: 4, opacity: 0.8}}>{offer.mrp}</span>
                  <span style={{color: gold, fontWeight: 800, fontSize: 76, transform: `scale(${1 + Math.sin(frame / 9) * 0.03})`}}>{offer.price}/-</span>
                  <span style={{color: '#fff', fontWeight: 700, fontSize: 24}}>{offer.note}</span>
                </div>
              ) : null}
            </div>
          ) : null}
          <div style={{position: 'absolute', left: pb.left, top: pb.top, width: pb.width, height: pb.height, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>{text(pb.size)}</div>
        </>
      )}
    </AbsoluteFill>
  );
};

type BulletinFrameItem = {headline: string; context: string; photo?: {src: string} | null; highlight?: string};

/** One bulletin item in the white panel: big headline (and the photo to the right when there is one), the context line under it. */
export const FrameBulletinItem: React.FC<{item: BulletinFrameItem; geometry: FrameGeometry; palette: Palette}> = ({item, geometry, palette}) => {
  const frame = useCurrentFrame();
  const {story: sb} = geometry;
  const photo = item.photo?.src ?? null;
  const textW = photo ? Math.round(sb.width * 0.62) : sb.width;
  const size = fitHeadline(item.headline, textW - 36, sb.headlineMaxH);
  const words = item.headline.trim().split(/\s+/);
  const key = keyWordIndex(words);
  const ctx = fadeUp(frame, 14 + words.length * 3);
  const wipe = interpolate(frame, [0, 14], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{fontFamily, pointerEvents: 'none'}}>
      <div style={{position: 'absolute', left: sb.left, top: sb.top - 24, width: textW, height: sb.height + 24, paddingTop: 24, boxSizing: 'border-box', display: 'flex', flexDirection: 'column', gap: Math.round(size * 0.3), overflow: 'hidden'}}>
        <div style={{display: 'flex', gap: 22, alignItems: 'stretch'}}>
          <div style={{width: 12, background: palette.accent, borderRadius: 6, transformOrigin: 'top', transform: `scaleY(${fadeUp(frame, 0, 16)})`}} />
          <div style={{flex: 1, display: 'flex', flexWrap: 'wrap', columnGap: Math.round(size * 0.22), alignContent: 'flex-start'}}>
            {words.map((w, i) => (
              <span key={i} style={{fontSize: size, lineHeight: 1.3, fontWeight: 800, color: i === key ? palette.accent : palette.textPrimary, opacity: fadeUp(frame, 2 + i * 3), transform: `translateY(${(1 - fadeUp(frame, 2 + i * 3)) * 22}px)`, display: 'inline-block'}}>
                {w}
              </span>
            ))}
          </div>
        </div>
        {item.context ? (
          <div style={{display: 'flex', gap: 16, alignItems: 'flex-start', padding: '8px 14px 10px', borderRadius: 12, background: 'rgba(11,27,58,0.05)', opacity: ctx, transform: `translateY(${(1 - ctx) * 24}px)`}}>
            <span style={{fontSize: 46, lineHeight: 1.35, fontWeight: 700, color: palette.textPrimary}}>{item.context}</span>
          </div>
        ) : null}
      </div>
      {photo ? (
        <div style={{position: 'absolute', left: sb.left + textW + 30, top: sb.top, width: sb.width - textW - 30, height: sb.height, borderRadius: 18, overflow: 'hidden', opacity: fadeUp(frame, 6), boxShadow: '0 10px 30px rgba(11,27,58,0.25)'}}>
          <Img src={staticFile(photo)} style={{width: '100%', height: '100%', objectFit: 'cover', transform: `scale(${1.04 + frame / 900})`}} />
        </div>
      ) : item.highlight ? (
        <div style={{position: 'absolute', right: 40, bottom: 20, fontSize: 150, fontWeight: 800, color: palette.accent, opacity: 0.16}}>{item.highlight}</div>
      ) : null}
      {wipe < 1 ? <div style={{position: 'absolute', top: sb.top - 10, bottom: 1080 - (sb.top + sb.height) - 10, left: sb.left + (sb.width + 40) * wipe, width: 10, background: palette.accent, boxShadow: `0 0 24px ${palette.accent}`}} /> : null}
    </AbsoluteFill>
  );
};

/** Next headlines scrolling in the middle of the red bar (white on red), a short label in its left section. */
export const FrameTicker: React.FC<{headlines: string[]; label: string; geometry: FrameGeometry}> = ({headlines, label, geometry}) => {
  const frame = useCurrentFrame();
  const c = geometry.captions;
  const line = headlines.join('   ◆   ');
  return (
    <AbsoluteFill style={{fontFamily, pointerEvents: 'none'}}>
      <div style={{position: 'absolute', left: 215, top: c.top, width: 240, height: c.height, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#FFE08A', fontWeight: 800, fontSize: 30}}>{label}</div>
      <div style={{position: 'absolute', left: c.left, top: c.top, width: c.width, height: c.height, overflow: 'hidden'}}>
        <div style={{position: 'absolute', top: 0, bottom: 0, display: 'flex', alignItems: 'center', whiteSpace: 'nowrap', color: '#FFFFFF', fontWeight: 700, fontSize: 34, transform: `translateX(${c.width - frame * 3}px)`}}>
          {line}   ◆   {line}
        </div>
      </div>
    </AbsoluteFill>
  );
};
