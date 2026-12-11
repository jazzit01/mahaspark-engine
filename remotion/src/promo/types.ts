/** The book promotion (scripts/promo.py writes it into story.json / bulletin.json / long.json; absent = no promotion). */
export type PromoProps = {
  name: string;
  tagline: string;
  /** Two different hook lines: one for the first window, one for the second. */
  hooks: string[];
  cta: string;
  /** Path of the cover under public/. */
  cover: string;
  /** Who the book is for, shown as pills on the end card. */
  audiences?: string[];
};
