import {PromoProps} from '../promo/types';
export type BulletinPhoto = {
  src: string; // path inside remotion/public
  width: number;
  height: number;
  credit: string;
  is_figure: boolean;
};

export type BulletinItem = {
  category: string; // metadata only: never drawn on screen
  headline: string;
  context: string;
  audio: string; // path inside remotion/public
  seconds: number;
  start: number;
  lead_seconds: number;
  photo?: BulletinPhoto | null;
  highlight?: string; // key figure for the no-photo panel
};

export type BulletinProps = {
  items: BulletinItem[];
  outro_seconds: number;
  /** Base hue rotation of the item backgrounds; each bulletin gets its own look. */
  bg_hue?: number;
  /** Which background family this bulletin uses (lightlines, skyline, newsprint, signal, radar, mosaic, ribbon). */
  bg_style?: string;
  outro_start: number;
  total_seconds: number;
  credits: string[];
  promo?: PromoProps;
  /** 'news' = the white-panel frame (scripts/news_frame.py), with its colour variant. */
  frame?: 'news';
  frame_variant?: string;
};
