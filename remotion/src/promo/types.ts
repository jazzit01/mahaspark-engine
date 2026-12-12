/** The book promotion (scripts/promo.py writes it into story.json / bulletin.json / long.json; absent = no promotion). */
export type PromoProps = {
  name: string;
  tagline: string;
  /** Two different hook lines: one for the first window, one for the second. */
  hooks: string[];
  cta: string;
  /** Path of the cover under public/. */
  cover: string;
  /** Short human lines for the framed look: [line 1, line 2] pairs shown one after another. */
  frame_lines?: string[][];
  /** Launch price, already formatted (Devanagari digits); absent = no price shown. */
  offer?: {price: string; mrp: string; off: string; note: string};
};
