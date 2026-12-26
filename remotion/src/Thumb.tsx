import React from 'react';
import {AbsoluteFill, Img, staticFile} from 'remotion';
import {fontFamily} from './fonts';
import {COLORS} from './bulletin/constants';
import {fitByMeasure, makeCanvasMeasure} from './fitText';
import {MOTIFS} from './thumbMotifs';

export type ThumbStyle = 'poster' | 'bold' | 'question' | 'figure' | 'alert' | 'spotlight' | 'paper' | 'split' | 'countdown' | 'plate' | 'duotone';

export type ThumbProps = {
  /** The punchy line: at most about 5 words (a question or the hook), never the whole headline. */
  text: string;
  /** One small supporting line (the story's context) shown under the headline when there is no photo. */
  sub?: string | null;
  /** Red strip at the bottom-left (आजची क्विझ, समजून घ्या, ब्रेकिंग, आजच्या १० मोठ्या बातम्या). */
  tag?: string;
  /** The key figure, for example ₹१,२०० कोटी: the focal element of the 'figure' style. */
  figure?: string;
  photo?: {src: string} | null;
  /** Key of the picture in thumbMotifs.ts (water, court, siren ...), chosen from the story text by scripts/thumbnails.py. */
  motif?: string | null;
  style?: ThumbStyle;
  /** Hue rotation of the background so the variants (and the days) do not look alike. */
  hue?: number;
};

export const THUMB_W = 1280;
export const THUMB_H = 720;

const textSize = (t: string, width: 'wide' | 'narrow'): number => {
  const n = t.length;
  const base = n <= 12 ? 220 : n <= 20 ? 190 : n <= 28 ? 164 : n <= 40 ? 134 : n <= 60 ? 110 : 90;
  return width === 'wide' ? base : Math.round(base * 0.88);
};

/** The biggest size at which the real text fits the box (measured with the loaded font); the estimate when no browser canvas. */
const fitSize = (t: string, width: number, height: number, max: number, estimate: number): number => {
  const measure = makeCanvasMeasure(fontFamily, 800);
  if (!measure) return Math.min(estimate, max);
  return Math.min(max, fitByMeasure(t, width, height, measure, max, 56, 1.12, 0.22, 0.94));
};

/** The last one or two words in gold: one clear focus word, the rest white. */
const Words: React.FC<{text: string; size: number}> = ({text, size}) => {
  const words = text.split(' ').filter(Boolean);
  const digit = words.findIndex((w) => /[0-9०-९]/.test(w));
  let key = digit;
  if (digit >= 0 && digit + 1 < words.length) {
    // a figure and its unit ("२५ टक्के") are one gold phrase that never breaks across two lines
    words.splice(digit, 2, `${words[digit]}\u00A0${words[digit + 1]}`);
  }
  if (key < 0) {
    key = 0;
    words.forEach((w, i) => {
      if (w.length > words[key].length) key = i;
    });
  }
  return (
    <div style={{fontWeight: 800, fontSize: size, lineHeight: 1.12, color: COLORS.white, textShadow: '0 6px 30px rgba(0,0,0,0.65)', textWrap: 'balance', WebkitTextStroke: '7px rgba(4,10,24,0.85)', paintOrder: 'stroke fill'} as React.CSSProperties}>
      {words.map((w, i) => (
        <span key={i} style={{color: i === key && words.length > 1 ? COLORS.gold : COLORS.white}}>
          {w}{' '}
        </span>
      ))}
    </div>
  );
};

const Tag: React.FC<{tag?: string}> = ({tag}) =>
  tag ? (
    <>
      {/* red ribbon with an angled right edge and a gold lead-in bar: reads as a news-channel strap, not a label */}
      <div style={{position: 'absolute', left: 0, bottom: 0, height: 112, padding: '0 96px 0 62px', background: COLORS.red, color: COLORS.white, fontWeight: 800, fontSize: 62, display: 'flex', alignItems: 'center', clipPath: 'polygon(0 0, calc(100% - 44px) 0, 100% 100%, 0 100%)'}}>{tag}</div>
      <div style={{position: 'absolute', left: 0, bottom: 0, width: 16, height: 112, background: COLORS.gold}} />
      <div style={{position: 'absolute', left: 0, bottom: 112, width: 820, height: 8, background: COLORS.gold}} />
    </>
  ) : null;

const Backdrop: React.FC<{hue: number; glowX?: string}> = ({hue, glowX = '25%'}) => (
  <AbsoluteFill style={{filter: hue ? `hue-rotate(${hue}deg)` : undefined}}>
    <AbsoluteFill style={{background: `linear-gradient(160deg, ${COLORS.bgTop} 0%, ${COLORS.bgBottom} 100%)`}} />
    <AbsoluteFill style={{background: `radial-gradient(760px 560px at ${glowX} 45%, rgba(40,90,220,0.42), transparent 70%)`}} />
    {/* edge vignette: keeps the eye on the headline and the thumbnail readable when it is shrunk to a phone feed */}
    <AbsoluteFill style={{background: 'radial-gradient(ellipse at 50% 45%, transparent 55%, rgba(2,6,16,0.55) 100%)'}} />
  </AbsoluteFill>
);

const Logo: React.FC = () => <Img src={staticFile('logo.png')} style={{position: 'absolute', left: 40, top: 14, height: 128}} />;

/** Photo (or, with none, rings) behind a gold cut line on the right third. */
const RightVisual: React.FC<{photo?: {src: string} | null; figure?: string}> = ({photo, figure}) => (
  <>
    <div style={{position: 'absolute', right: 0, top: 0, width: 560, height: THUMB_H, clipPath: 'polygon(110px 0, 100% 0, 100% 100%, 0 100%)', background: '#0c1b40', overflow: 'hidden'}}>
      {photo ? <Img src={staticFile(photo.src)} style={{width: '100%', height: '100%', objectFit: 'cover'}} /> : null}
      {!photo && figure ? (
        <div style={{position: 'absolute', inset: 0, paddingLeft: 90, display: 'flex', alignItems: 'center', justifyContent: 'center', textAlign: 'center', color: COLORS.gold, fontWeight: 800, lineHeight: 1.08, fontSize: figure.length <= 6 ? 170 : figure.length <= 10 ? 118 : 88, textShadow: '0 6px 30px rgba(0,0,0,0.6)'}}>{figure}</div>
      ) : null}
      <div style={{position: 'absolute', inset: 0, background: 'linear-gradient(90deg, rgba(5,10,22,0.55) 0%, rgba(5,10,22,0) 45%)'}} />
    </div>
    <svg style={{position: 'absolute', right: 0, top: 0}} width={560} height={THUMB_H}>
      <line x1={110} y1={0} x2={0} y2={THUMB_H} stroke={COLORS.gold} strokeWidth={9} />
    </svg>
  </>
);

const Bold: React.FC<ThumbProps> = ({text, tag, figure, photo, hue = 0}) => {
  if (!photo && !figure) {
    // no photo and no figure: the headline owns the whole frame (an empty decoration panel looked unfinished)
    return (
      <AbsoluteFill style={{fontFamily}}>
        <Backdrop hue={hue} glowX="50%" />
        <Logo />
        <div style={{position: 'absolute', left: 56, right: 56, top: 150, bottom: 130, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 22}}>
          <div style={{width: 150, height: 10, background: COLORS.gold}} />
          <Words text={text} size={fitSize(text, 1168, 400, 250, textSize(text, 'wide'))} />
        </div>
        <Tag tag={tag} />
      </AbsoluteFill>
    );
  }
  return (
    <AbsoluteFill style={{fontFamily}}>
      <Backdrop hue={hue} />
      <RightVisual photo={photo} figure={figure} />
      <Logo />
      <div style={{position: 'absolute', left: 52, top: 150, width: 740, bottom: 130, display: 'flex', alignItems: 'center'}}>
        <Words text={text} size={fitSize(text, 740, 420, 230, textSize(text, 'narrow'))} />
      </div>
      <Tag tag={tag} />
    </AbsoluteFill>
  );
};

/** A giant gold question mark: the cheapest, strongest curiosity signal. */
const Question: React.FC<ThumbProps> = ({text, tag, hue = 0}) => (
  <AbsoluteFill style={{fontFamily}}>
    <Backdrop hue={hue} glowX="78%" />
    <div style={{position: 'absolute', right: 20, top: -60, fontSize: 760, fontWeight: 800, lineHeight: 1, color: COLORS.gold, textShadow: '0 0 90px rgba(245,196,81,0.5), 0 10px 40px rgba(0,0,0,0.6)', opacity: 0.95}}>?</div>
    <Logo />
    <div style={{position: 'absolute', left: 52, top: 150, width: 760, bottom: 150, display: 'flex', alignItems: 'center'}}>
      <Words text={text} size={textSize(text, 'narrow')} />
    </div>
    <Tag tag={tag} />
  </AbsoluteFill>
);

/** The key figure as the hero, the line under it. Falls back to Bold when the story has no figure. */
const Figure: React.FC<ThumbProps> = (props) => {
  const {text, tag, figure, hue = 0} = props;
  if (!figure) return <Bold {...props} />;
  return (
    <AbsoluteFill style={{fontFamily}}>
      <Backdrop hue={hue} glowX="50%" />
      <Logo />
      <div style={{position: 'absolute', left: 0, right: 0, top: 120, display: 'flex', justifyContent: 'center', color: COLORS.gold, fontWeight: 800, fontSize: figure.length <= 6 ? 330 : figure.length <= 10 ? 236 : 170, lineHeight: 1.05, textShadow: '0 0 70px rgba(245,196,81,0.45), 0 10px 40px rgba(0,0,0,0.6)'}}>{figure}</div>
      <div style={{position: 'absolute', left: 60, right: 60, bottom: 150, display: 'flex', justifyContent: 'center', textAlign: 'center'}}>
        <div style={{color: COLORS.white, fontWeight: 800, fontSize: Math.min(textSize(text, 'narrow'), 124), lineHeight: 1.15, textShadow: '0 4px 24px rgba(0,0,0,0.7)'}}>{text}</div>
      </div>
      <Tag tag={tag} />
    </AbsoluteFill>
  );
};

/** News-alert look: red stripes, each line of text on its own black plate. */
const Alert: React.FC<ThumbProps> = ({text, tag, photo, hue = 0}) => {
  const words = text.split(' ').filter(Boolean);
  const lines: string[] = [];
  for (let i = 0; i < words.length; i += 2) lines.push(words.slice(i, i + 2).join(' '));
  return (
    <AbsoluteFill style={{fontFamily, background: '#0b0b0f'}}>
      <AbsoluteFill style={{filter: hue ? `hue-rotate(${hue}deg)` : undefined, background: 'repeating-linear-gradient(115deg, #7f0f1c 0 70px, #4a0912 70px 140px)', opacity: 0.9}} />
      {photo ? <Img src={staticFile(photo.src)} style={{position: 'absolute', right: 0, top: 0, width: 520, height: THUMB_H, objectFit: 'cover', clipPath: 'polygon(90px 0, 100% 0, 100% 100%, 0 100%)'}} /> : null}
      <Logo />
      <div style={{position: 'absolute', left: 40, top: 150, display: 'flex', flexDirection: 'column', gap: 14, alignItems: 'flex-start'}}>
        {lines.slice(0, 4).map((line, i) => (
          <div key={i} style={{background: i === lines.length - 1 ? COLORS.gold : '#000', color: i === lines.length - 1 ? '#111' : '#fff', fontWeight: 800, fontSize: textSize(text, 'narrow') * 0.92, lineHeight: 1.1, padding: '4px 30px 10px', transform: 'skewX(-8deg)', boxShadow: '0 10px 30px rgba(0,0,0,0.5)'}}>{line}</div>
        ))}
      </div>
      <Tag tag={tag} />
    </AbsoluteFill>
  );
};


/** Full-bleed photo of the subject under a dark gradient, the line big at the bottom. Falls back to Bold with no photo. */
const Spotlight: React.FC<ThumbProps> = (props) => {
  const {text, tag, photo} = props;
  if (!photo) return <Bold {...props} />;
  return (
    <AbsoluteFill style={{fontFamily, background: '#050a16'}}>
      <Img src={staticFile(photo.src)} style={{position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover', filter: 'saturate(1.18) contrast(1.08) brightness(1.04)'}} />
      <AbsoluteFill style={{background: 'linear-gradient(180deg, rgba(5,10,22,0.45) 0%, rgba(5,10,22,0) 28%, rgba(5,10,22,0.55) 58%, rgba(5,10,22,0.94) 100%)'}} />
      <Logo />
      <div style={{position: 'absolute', left: 52, right: 52, bottom: 150, display: 'flex', alignItems: 'flex-end'}}>
        <Words text={text} size={Math.min(textSize(text, 'wide'), 190)} />
      </div>
      <Tag tag={tag} />
    </AbsoluteFill>
  );
};

/** Newspaper front-page look: dark masthead band, ivory page, huge black headline with the focus word in red. */
const Paper: React.FC<ThumbProps> = ({text, tag, photo}) => {
  const words = text.split(' ').filter(Boolean);
  const size = Math.min(textSize(text, photo ? 'narrow' : 'wide'), 190);
  return (
    <AbsoluteFill style={{fontFamily, background: '#F4EFE3'}}>
      <div style={{position: 'absolute', left: 0, right: 0, top: 0, height: 150, background: '#0B1530', borderBottom: `10px solid ${COLORS.gold}`}} />
      <Logo />
      <div style={{position: 'absolute', left: 52, top: 190, width: photo ? 700 : 1176, bottom: 150, display: 'flex', alignItems: 'center'}}>
        <div style={{fontWeight: 800, fontSize: size, lineHeight: 1.12, color: '#0B1530', textWrap: 'balance'} as React.CSSProperties}>
          {words.map((w, i) => (
            <span key={i} style={{color: i >= words.length - 1 ? '#C8102E' : '#0B1530', borderBottom: i >= words.length - 1 ? '10px solid #C8102E' : undefined}}>
              {w}{' '}
            </span>
          ))}
        </div>
      </div>
      {photo ? <Img src={staticFile(photo.src)} style={{position: 'absolute', right: 40, top: 190, width: 470, height: 380, objectFit: 'cover', border: '8px solid #0B1530', filter: 'grayscale(0.15) contrast(1.08)'}} /> : null}
      <Tag tag={tag} />
    </AbsoluteFill>
  );
};

/** Photo on the left half, the line on a dark right half behind a gold diagonal. With no photo the figure (or rings) fills the left. */
const Split: React.FC<ThumbProps> = (props) => {
  const {text, tag, figure, photo, hue = 0} = props;
  if (!photo && !figure) return <Bold {...props} />;
  return (
  <AbsoluteFill style={{fontFamily, background: '#07122b'}}>
    <Backdrop hue={hue} glowX="75%" />
    <div style={{position: 'absolute', left: 0, top: 0, width: 640, height: THUMB_H, clipPath: 'polygon(0 0, 100% 0, 78% 100%, 0 100%)', overflow: 'hidden', background: '#0c1b40'}}>
      {photo ? <Img src={staticFile(photo.src)} style={{width: '100%', height: '100%', objectFit: 'cover'}} /> : null}
      {!photo && figure ? <div style={{position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', color: COLORS.gold, fontWeight: 800, fontSize: figure.length <= 6 ? 170 : figure.length <= 10 ? 118 : 88, textShadow: '0 6px 30px rgba(0,0,0,0.6)'}}>{figure}</div> : null}
    </div>
    <svg style={{position: 'absolute', left: 0, top: 0}} width={640} height={THUMB_H}>
      <line x1={640} y1={0} x2={500} y2={THUMB_H} stroke={COLORS.gold} strokeWidth={9} />
    </svg>
    <Logo />
    <div style={{position: 'absolute', left: 600, right: 40, top: 150, bottom: 150, display: 'flex', alignItems: 'center'}}>
      <Words text={text} size={Math.min(textSize(text, 'narrow'), 150)} />
    </div>
    <Tag tag={tag} />
  </AbsoluteFill>
  );
};

/** The key figure inside a big gold badge on the left, the line beside it. Falls back to Bold with no figure. */
const Countdown: React.FC<ThumbProps> = (props) => {
  const {text, tag, figure, hue = 0} = props;
  if (!figure) return <Bold {...props} />;
  return (
    <AbsoluteFill style={{fontFamily}}>
      <Backdrop hue={hue} glowX="25%" />
      <Logo />
      <div style={{position: 'absolute', left: 50, top: 150, width: 470, height: 470, borderRadius: '50%', background: `radial-gradient(circle at 35% 30%, #FFE08A, ${COLORS.gold} 60%, #C58A12)`, boxShadow: '0 0 90px rgba(245,196,81,0.5), 0 14px 50px rgba(0,0,0,0.6)', display: 'flex', alignItems: 'center', justifyContent: 'center', textAlign: 'center', color: '#1a1204', fontWeight: 800, lineHeight: 1.05, fontSize: figure.length <= 4 ? 210 : figure.length <= 8 ? 130 : 88, padding: 30}}>{figure}</div>
      <div style={{position: 'absolute', left: 570, right: 40, top: 150, bottom: 150, display: 'flex', alignItems: 'center'}}>
        <Words text={text} size={Math.min(textSize(text, 'narrow'), 120)} />
      </div>
      <Tag tag={tag} />
    </AbsoluteFill>
  );
};

/** Full-bleed photo with the line on a solid red plate, slightly tilted. Falls back to Bold with no photo. */
const Plate: React.FC<ThumbProps> = (props) => {
  const {text, tag, photo} = props;
  if (!photo) return <Bold {...props} />;
  return (
    <AbsoluteFill style={{fontFamily, background: '#050a16'}}>
      <Img src={staticFile(photo.src)} style={{position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover', filter: 'saturate(1.12) contrast(1.06)'}} />
      <AbsoluteFill style={{background: 'linear-gradient(180deg, rgba(5,10,22,0.35) 0%, rgba(5,10,22,0) 40%)'}} />
      <Logo />
      <div style={{position: 'absolute', left: 50, right: 50, bottom: 170, display: 'flex'}}>
        <div style={{background: '#C8102E', color: '#fff', fontWeight: 800, fontSize: Math.min(textSize(text, 'wide'), 130), lineHeight: 1.12, padding: '10px 46px 18px', transform: 'rotate(-2deg)', boxShadow: '0 16px 44px rgba(0,0,0,0.6)', borderLeft: `18px solid ${COLORS.gold}`}}>{text}</div>
      </div>
      <Tag tag={tag} />
    </AbsoluteFill>
  );
};

/** The photo tinted in brand navy and gold (a duotone) under big outlined text. Falls back to Bold with no photo. */
const Duotone: React.FC<ThumbProps> = (props) => {
  const {text, tag, photo} = props;
  if (!photo) return <Bold {...props} />;
  return (
    <AbsoluteFill style={{fontFamily, background: '#0a1530'}}>
      <Img src={staticFile(photo.src)} style={{position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover', filter: 'grayscale(1) contrast(1.25) brightness(1.05)'}} />
      <AbsoluteFill style={{background: 'linear-gradient(120deg, #0B1E5B 0%, #1B3A8A 55%, #F5C451 140%)', mixBlendMode: 'multiply'}} />
      <AbsoluteFill style={{background: 'linear-gradient(120deg, rgba(245,196,81,0) 55%, rgba(245,196,81,0.35) 100%)', mixBlendMode: 'screen'}} />
      <Logo />
      <div style={{position: 'absolute', left: 52, right: 380, top: 150, bottom: 150, display: 'flex', alignItems: 'center'}}>
        <Words text={text} size={Math.min(textSize(text, 'narrow'), 170)} />
      </div>
      <Tag tag={tag} />
    </AbsoluteFill>
  );
};


/** News poster: the line in big white letters (one gold word) on the left, a bold picture of the topic on the right. */
const Poster: React.FC<ThumbProps> = ({text, tag, figure, motif, hue = 0}) => {
  const m = MOTIFS[motif || 'news'] ?? MOTIFS.news;
  return (
    <AbsoluteFill style={{fontFamily}}>
      <Backdrop hue={hue} glowX="80%" />
      <div style={{position: 'absolute', right: -10, top: 60, width: 640, height: 640, borderRadius: '50%', background: `radial-gradient(circle, ${m.accent}66 0%, ${m.accent}22 45%, transparent 70%)`}} />
      <svg viewBox="0 0 400 400" style={{position: 'absolute', right: 44, top: 118, width: 470, height: 470, filter: 'drop-shadow(0 20px 40px rgba(0,0,0,0.55))'}} dangerouslySetInnerHTML={{__html: m.svg}} />
      {figure ? (
        <div style={{position: 'absolute', right: 34, top: 112, minWidth: 150, height: 150, padding: '0 26px', borderRadius: 80, background: `radial-gradient(circle at 35% 30%, #FFE08A, ${COLORS.gold} 62%, #C58A12)`, boxShadow: '0 0 50px rgba(245,196,81,0.6), 0 10px 30px rgba(0,0,0,0.5)', border: '6px solid #fff', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#1a1204', fontWeight: 800, fontSize: figure.length <= 4 ? 84 : figure.length <= 8 ? 56 : 42, lineHeight: 1.05, transform: 'rotate(6deg)'}}>{figure}</div>
      ) : null}
      <Logo />
      <div style={{position: 'absolute', left: 56, top: 150, width: 690, bottom: 140, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 22}}>
        <Words text={text} size={fitSize(text, 690, 400, 210, textSize(text, 'narrow'))} />
        <div style={{width: 300, height: 16, background: COLORS.red, transform: 'skewX(-24deg)', boxShadow: '0 6px 20px rgba(225,29,46,0.5)'}} />
      </div>
      <Tag tag={tag} />
    </AbsoluteFill>
  );
};

export const MahaSparkThumbnail: React.FC<ThumbProps> = (props) => {
  switch (props.style) {
    case 'poster':
      return <Poster {...props} />;
    case 'question':
      return <Question {...props} />;
    case 'figure':
      return <Figure {...props} />;
    case 'alert':
      return <Alert {...props} />;
    case 'spotlight':
      return <Spotlight {...props} />;
    case 'paper':
      return <Paper {...props} />;
    case 'split':
      return <Split {...props} />;
    case 'countdown':
      return <Countdown {...props} />;
    case 'plate':
      return <Plate {...props} />;
    case 'duotone':
      return <Duotone {...props} />;
    default:
      return <Bold {...props} />;
  }
};
