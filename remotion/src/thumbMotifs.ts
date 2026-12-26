/**
 * Original flat illustrations for the "poster" thumbnail: one bold picture per kind of news, so a viewer who sees the
 * thumbnail for a split second gets the topic from the picture and the words together (water drop, gavel, siren ...).
 * Plain SVG strings in a 400x400 box, drawn for this project (no stock art, no logos, no faces). `motif_for` in
 * scripts/thumbnails.py picks the key from the story text, and the names must match MOTIF_KEYS there (a test checks).
 */
export type Motif = {accent: string; svg: string};

const GOLD = '#f5c451';
const GOLD2 = '#ffe08a';
const RED = '#e11d2e';
const CYAN = '#4cc9f0';
const NAVY = '#0a1736';

const defs = (id: string, a: string, b: string, c = ''): string =>
  `<defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient>${c}</defs>`;

const stroke = (d: string, color: string, w: number, extra = ''): string =>
  `<path d="${d}" fill="none" stroke="${color}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" ${extra}/>`;

const rows = (n: number, f: (i: number) => string): string => Array.from({length: n}, (_, i) => f(i)).join('');

const water = `${defs('wa', '#8be9ff', '#1d6fe0')}
<path d="M200 28 C200 28 78 168 78 250 a122 122 0 0 0 244 0 C322 168 200 28 200 28Z" fill="url(#wa)" stroke="#fff" stroke-width="8"/>
${stroke('M130 255 a72 72 0 0 0 52 70', '#ffffff', 16, 'opacity=".75"')}
<ellipse cx="150" cy="170" rx="14" ry="34" fill="#fff" opacity=".55" transform="rotate(28 150 170)"/>
${stroke('M40 372 q40 -26 80 0 t80 0 t80 0 t80 0', '#bfefff', 12)}
<circle cx="338" cy="120" r="15" fill="#8be9ff"/><circle cx="66" cy="150" r="10" fill="#8be9ff"/>`;

const court = `${defs('co', '#ffe08a', '#c58a12')}
<g transform="rotate(-32 200 190)">
<rect x="108" y="70" width="170" height="86" rx="18" fill="url(#co)" stroke="#fff" stroke-width="7"/>
<rect x="136" y="70" width="18" height="86" fill="#8a5a0a"/><rect x="232" y="70" width="18" height="86" fill="#8a5a0a"/>
<rect x="178" y="152" width="30" height="210" rx="14" fill="#e8b23a" stroke="#fff" stroke-width="7"/></g>
<rect x="70" y="322" width="260" height="46" rx="14" fill="url(#co)" stroke="#fff" stroke-width="7"/>
${stroke('M300 118 l34 -18 M312 160 l40 0 M300 202 l34 18', GOLD2, 10)}`;

const siren = `${defs('si', '#ff6a6a', '#b30f1f')}
<path d="M96 262 a104 104 0 0 1 208 0Z" fill="url(#si)" stroke="#fff" stroke-width="8"/>
<path d="M132 250 a68 68 0 0 1 40 -72" fill="none" stroke="#fff" stroke-width="14" stroke-linecap="round" opacity=".7"/>
<rect x="78" y="262" width="244" height="52" rx="12" fill="#26304f" stroke="#fff" stroke-width="7"/>
<rect x="54" y="314" width="292" height="34" rx="10" fill="#3a4670" stroke="#fff" stroke-width="7"/>
${stroke('M200 36 v-8 M92 80 l-22 -20 M308 80 l22 -20 M48 168 h-24 M352 168 h24', GOLD, 12)}`;

const fire = `${defs('fi', '#ffd34d', '#e11d2e')}
<path d="M204 24 C236 104 316 146 316 254 C316 324 262 376 200 376 C138 376 84 324 84 254 C84 200 118 168 142 132 C150 172 172 184 186 178 C168 124 186 76 204 24Z" fill="url(#fi)" stroke="#fff" stroke-width="8"/>
<path d="M200 168 C222 214 262 236 262 290 C262 330 232 356 200 356 C168 356 138 330 138 290 C138 262 154 246 168 226 C176 250 188 254 196 250 C186 222 192 196 200 168Z" fill="#ffe9a3"/>`;

const weather = `${defs('cl', '#ffffff', '#b9c6e6')}
<g stroke="#fff" stroke-width="7" fill="url(#cl)"><circle cx="140" cy="150" r="62"/><circle cx="216" cy="126" r="78"/><circle cx="288" cy="170" r="54"/><rect x="92" y="170" width="250" height="74" rx="37"/></g>
<rect x="100" y="178" width="236" height="62" rx="31" fill="url(#cl)"/>
${rows(5, (i) => stroke(`M${112 + i * 50} 276 l-18 52`, CYAN, 13))}
<polygon points="236,252 178,336 214,336 196,392 270,306 232,306 252,252" fill="${GOLD}" stroke="#fff" stroke-width="5"/>`;

const money = `${defs('mo', '#ffe08a', '#c58a12')}
${rows(3, (i) => `<ellipse cx="318" cy="${330 - i * 26}" rx="62" ry="20" fill="url(#mo)" stroke="#fff" stroke-width="6"/>`)}
<circle cx="190" cy="200" r="142" fill="url(#mo)" stroke="#fff" stroke-width="9"/>
<circle cx="190" cy="200" r="112" fill="none" stroke="#9a6a08" stroke-width="7"/>
${stroke('M130 138 H250 M130 182 H250 M130 138 H182 a44 44 0 0 1 0 88 H130 L236 296', '#7a4f06', 22)}`;

const vote = `${defs('vo', '#4f7cff', '#1b2f86')}
<rect x="130" y="40" width="140" height="170" rx="10" fill="#fff" transform="rotate(-8 200 125)"/>
${stroke('M158 112 l26 28 l52 -62', '#0a8a43', 20, 'transform="rotate(-8 200 125)"')}
<rect x="76" y="190" width="248" height="180" rx="18" fill="url(#vo)" stroke="#fff" stroke-width="8"/>
<rect x="132" y="178" width="136" height="24" rx="10" fill="${NAVY}" stroke="#fff" stroke-width="6"/>
<rect x="126" y="250" width="148" height="72" rx="12" fill="none" stroke="${GOLD}" stroke-width="7" stroke-dasharray="14 10"/>`;

const health = `${defs('he', '#37d6c4', '#0b7f86')}
<circle cx="200" cy="200" r="168" fill="url(#he)" stroke="#fff" stroke-width="9"/>
<rect x="164" y="88" width="72" height="224" rx="22" fill="#fff"/><rect x="88" y="164" width="224" height="72" rx="22" fill="#fff"/>
${stroke('M30 200 H120 L146 150 L186 262 L222 120 L250 200 H370', RED, 15)}`;

const stalk = (x: number, h: number): string =>
  stroke(`M${x} 380 Q${x - 6} ${380 - h / 2} ${x} ${380 - h}`, '#d6a42a', 9) +
  rows(6, (i) => {
    const y = 380 - h + i * 36 + 20;
    return `<ellipse cx="${x - 20}" cy="${y}" rx="11" ry="26" fill="${GOLD}" stroke="#fff" stroke-width="4" transform="rotate(-32 ${x - 20} ${y})"/><ellipse cx="${x + 20}" cy="${y}" rx="11" ry="26" fill="${GOLD}" stroke="#fff" stroke-width="4" transform="rotate(32 ${x + 20} ${y})"/>`;
  }) +
  `<ellipse cx="${x}" cy="${380 - h - 14}" rx="12" ry="30" fill="${GOLD2}" stroke="#fff" stroke-width="4"/>`;
const farm = `${stalk(110, 250)}${stalk(200, 320)}${stalk(290, 250)}`;

const transport = `${defs('tr', '#ffffff', '#aebddc')}
${stroke('M70 392 L170 300 M330 392 L230 300 M110 392 L180 300 M290 392 L220 300', '#7e8fb8', 7)}
<rect x="92" y="40" width="216" height="268" rx="54" fill="url(#tr)" stroke="#fff" stroke-width="8"/>
<rect x="122" y="76" width="156" height="104" rx="24" fill="${NAVY}"/>
<path d="M200 76 V180" stroke="#4a5a8a" stroke-width="6"/>
<rect x="92" y="206" width="216" height="26" fill="${RED}"/>
<circle cx="140" cy="262" r="20" fill="${GOLD}" stroke="#fff" stroke-width="5"/><circle cx="260" cy="262" r="20" fill="${GOLD}" stroke="#fff" stroke-width="5"/>
<rect x="170" y="48" width="60" height="14" rx="7" fill="${RED}"/>`;

const power = `<circle cx="200" cy="200" r="168" fill="none" stroke="${CYAN}" stroke-width="10" stroke-dasharray="26 16" opacity=".8"/>
${defs('po', '#fff1a8', '#f0a800')}
<polygon points="236,30 108,214 188,214 156,372 300,150 216,150" fill="url(#po)" stroke="#fff" stroke-width="9" stroke-linejoin="round"/>`;

const document = `${defs('dc', '#ffffff', '#c9d4ee')}
<rect x="92" y="34" width="216" height="318" rx="16" fill="url(#dc)" stroke="#fff" stroke-width="7"/>
${rows(6, (i) => `<rect x="124" y="${78 + i * 34}" width="${i === 0 ? 100 : 152 - (i % 2) * 28}" height="14" rx="7" fill="${i === 0 ? RED : '#7e8fb8'}"/>`)}
<circle cx="268" cy="300" r="52" fill="none" stroke="${RED}" stroke-width="10" transform="rotate(-14 268 300)"/>
${stroke('M244 300 l18 20 l34 -42', RED, 13, 'transform="rotate(-14 268 300)"')}`;

const building = `${defs('bu', '#6b8bff', '#1d2f7a')}
<rect x="40" y="170" width="100" height="210" rx="6" fill="url(#bu)" stroke="#fff" stroke-width="6"/>
<rect x="150" y="40" width="120" height="340" rx="6" fill="url(#bu)" stroke="#fff" stroke-width="6"/>
<rect x="280" y="130" width="86" height="250" rx="6" fill="url(#bu)" stroke="#fff" stroke-width="6"/>
${rows(8, (i) => `<rect x="170" y="${64 + i * 38}" width="26" height="20" rx="3" fill="${GOLD}"/><rect x="224" y="${64 + i * 38}" width="26" height="20" rx="3" fill="${i % 3 === 0 ? '#2b3c86' : GOLD}"/>`)}
${rows(5, (i) => `<rect x="60" y="${194 + i * 36}" width="22" height="18" rx="3" fill="${GOLD}"/><rect x="98" y="${194 + i * 36}" width="22" height="18" rx="3" fill="${i % 2 ? '#2b3c86' : GOLD}"/>`)}
${rows(4, (i) => `<rect x="298" y="${154 + i * 38}" width="20" height="18" rx="3" fill="${i % 2 ? GOLD : '#2b3c86'}"/><rect x="330" y="${154 + i * 38}" width="20" height="18" rx="3" fill="${GOLD}"/>`)}`;

const trophy = `${defs('tp', '#ffe08a', '#c58a12')}
${stroke('M118 96 H74 q0 90 74 100 M282 96 H326 q0 90 -74 100', GOLD, 16)}
<path d="M110 52 H290 V130 a90 90 0 0 1 -180 0Z" fill="url(#tp)" stroke="#fff" stroke-width="8"/>
<rect x="176" y="222" width="48" height="70" fill="#d99a1c" stroke="#fff" stroke-width="6"/>
<rect x="116" y="292" width="168" height="40" rx="10" fill="url(#tp)" stroke="#fff" stroke-width="7"/>
<rect x="92" y="332" width="216" height="36" rx="10" fill="#8a5a0a" stroke="#fff" stroke-width="7"/>
<polygon points="200,82 212,114 246,116 220,138 229,170 200,152 171,170 180,138 154,116 188,114" fill="#fff" opacity=".9"/>`;

const globe = `${defs('gl', '#5ab0ff', '#173c9e')}
<circle cx="200" cy="200" r="150" fill="url(#gl)" stroke="#fff" stroke-width="9"/>
<ellipse cx="200" cy="200" rx="64" ry="150" fill="none" stroke="#fff" stroke-width="6" opacity=".7"/>
${stroke('M52 200 H348 M70 124 H330 M70 276 H330', '#fff', 6, 'opacity=".7"')}
<path d="M112 140 q40 -30 64 0 q-6 40 -40 50 q-30 -20 -24 -50Z M230 230 q40 -14 62 20 q-22 44 -56 22Z" fill="#3ddc97" opacity=".85"/>
<ellipse cx="200" cy="200" rx="188" ry="56" fill="none" stroke="${GOLD}" stroke-width="8" transform="rotate(-24 200 200)"/>`;

const school = `${defs('sc', '#ffffff', '#cdd8f2')}
<path d="M200 96 C150 66 96 66 52 86 V300 C96 280 150 280 200 310Z" fill="url(#sc)" stroke="#fff" stroke-width="7"/>
<path d="M200 96 C250 66 304 66 348 86 V300 C304 280 250 280 200 310Z" fill="url(#sc)" stroke="#fff" stroke-width="7"/>
${rows(4, (i) => `<rect x="${78 + (i % 2) * 6}" y="${118 + i * 36}" width="96" height="10" rx="5" fill="#7e8fb8"/><rect x="${230 + (i % 2) * 6}" y="${118 + i * 36}" width="96" height="10" rx="5" fill="#7e8fb8"/>`)}
<path d="M200 96 V310" stroke="#b6c3e6" stroke-width="6"/>
<polygon points="200,18 296,62 200,106 104,62" fill="${NAVY}" stroke="${GOLD}" stroke-width="7"/>
${stroke('M296 62 V120', GOLD, 8)}`;

const news = `${defs('ne', '#ff6a6a', '#b30f1f')}
<path d="M84 160 L262 70 V330 L84 240Z" fill="url(#ne)" stroke="#fff" stroke-width="8" stroke-linejoin="round"/>
<rect x="40" y="150" width="56" height="100" rx="14" fill="#26304f" stroke="#fff" stroke-width="7"/>
<path d="M118 250 l22 100 h46 l-18 -84" fill="#26304f" stroke="#fff" stroke-width="7" stroke-linejoin="round"/>
<ellipse cx="262" cy="200" rx="26" ry="130" fill="#e8b23a" stroke="#fff" stroke-width="7"/>
${stroke('M308 130 q34 70 0 140 M340 100 q54 100 0 200', GOLD, 12)}`;

export const MOTIFS: Record<string, Motif> = {
  water: {accent: '#3aa7ff', svg: water},
  court: {accent: '#f5c451', svg: court},
  siren: {accent: '#ff3b4d', svg: siren},
  fire: {accent: '#ff7a1a', svg: fire},
  weather: {accent: '#5aa9ff', svg: weather},
  money: {accent: '#f5c451', svg: money},
  vote: {accent: '#4f7cff', svg: vote},
  health: {accent: '#2fd3c0', svg: health},
  farm: {accent: '#e0b030', svg: farm},
  transport: {accent: '#5aa9ff', svg: transport},
  power: {accent: '#ffd34d', svg: power},
  document: {accent: '#7aa2ff', svg: document},
  building: {accent: '#5b7cff', svg: building},
  trophy: {accent: '#f5c451', svg: trophy},
  globe: {accent: '#3d8bff', svg: globe},
  school: {accent: '#7aa2ff', svg: school},
  news: {accent: '#ff3b4d', svg: news},
};
