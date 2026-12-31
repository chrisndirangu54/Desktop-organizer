import icons from './icons.json';
import { CATEGORIES, TOTAL } from './categories.js';

const FONT = '"Barlow Semi Condensed", "Arial Narrow", sans-serif';
const canvas = (w, h) => Object.assign(document.createElement('canvas'), { width: w, height: h });

const iconCache = new Map();
/** Rasterise a Lucide icon once per colour and size. */
async function loadIcon(name, color, size) {
  const key = name + color + size;
  if (!iconCache.has(key)) {
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="${color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${icons[name]}</svg>`;
    const image = new Image();
    image.src = `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
    await image.decode();
    iconCache.set(key, image);
  }
  return iconCache.get(key);
}

export async function labelCanvas(category) {
  const c = canvas(512, 116), g = c.getContext('2d');
  g.fillStyle = '#fff'; g.fillRect(0, 0, 512, 116);
  g.fillStyle = '#17251F'; g.font = `600 88px ${FONT}`; g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillText(category.name, 256, 62, 480);
  return c;
}

/** White icon printed on the front of a folder. */
export async function faceCanvas(category) {
  const c = canvas(256, 256);
  c.getContext('2d').drawImage(await loadIcon(category.icon, '#ffffff', 200), 28, 28);
  return c;
}

export async function sheetCanvas(category) {
  const c = canvas(256, 336), g = c.getContext('2d');
  g.fillStyle = '#FBFCFB'; g.fillRect(0, 0, 256, 336);
  g.fillStyle = category.color; g.fillRect(0, 236, 256, 100);
  g.drawImage(await loadIcon(category.icon, category.color, 128), 64, 74);
  g.fillStyle = '#fff'; g.font = `600 68px ${FONT}`; g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillText(category.ext, 128, 288);
  return c;
}

/** Draws the laptop display: a cluttered desktop that turns into the app. */
export async function createScreen() {
  const W = 1024, H = 627, c = canvas(W, H), g = c.getContext('2d');
  const small = [], large = [];
  for (const cat of CATEGORIES) {
    small.push(await loadIcon(cat.icon, cat.color, 40));
    large.push(await loadIcon(cat.icon, cat.color, 30));
  }
  let seed = 7;
  const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const clutter = [];
  CATEGORIES.forEach((cat, k) => { for (let i = 0; i < cat.count; i++) clutter.push({ k, sort: random() }); });
  clutter.sort((a, b) => a.sort - b.sort).forEach((f, i) => {
    f.x = 50 + (i % 9) * 108 + random() * 34; f.y = 34 + Math.floor(i / 9) * 92 + random() * 26; f.r = (random() - 0.5) * 0.5;
  });

  function desktop(left) {
    g.fillStyle = '#CFE0D7'; g.fillRect(0, 0, W, H);
    for (const f of clutter.slice(0, left)) {
      g.save(); g.translate(f.x + 28, f.y + 34); g.rotate(f.r);
      g.fillStyle = '#fff'; g.fillRect(-29, -36, 58, 72);
      g.drawImage(small[f.k], -20, -26);
      g.fillStyle = CATEGORIES[f.k].color; g.fillRect(-29, 24, 58, 12);
      g.restore();
    }
    g.fillStyle = '#17251F'; g.fillRect(0, H - 40, W, 40);
    g.fillStyle = '#F2B544'; g.fillRect(W / 2 - 13, H - 30, 26, 20);
  }

  function app(done) {
    const sum = done.reduce((a, b) => a + b, 0);
    g.fillStyle = '#EDF1EF'; g.fillRect(0, 0, W, H);
    g.textAlign = 'left'; g.textBaseline = 'middle';
    g.fillStyle = '#17251F'; g.font = `600 46px ${FONT}`; g.fillText('Downloads', 34, 52);
    g.fillStyle = '#A9B6AF'; g.fillRect(34, 104, W - 68, 5);
    const w = (W - 68) / 9;
    CATEGORIES.forEach((cat, k) => {
      const x = 34 + k * w + 5, bw = w - 10;
      g.fillStyle = cat.color; g.beginPath(); g.moveTo(x, 156); g.lineTo(x, 118); g.lineTo(x + bw - 24, 118); g.lineTo(x + bw - 10, 156); g.fill();
      g.fillStyle = '#fff'; g.font = `600 17px ${FONT}`; g.fillText(cat.name, x + 8, 138, bw - 34);
      g.fillRect(x, 156, bw, 108);
      g.globalAlpha = 0.26; g.fillStyle = cat.color;
      const fill = 108 * done[k] / cat.count; g.fillRect(x, 264 - fill, bw, fill); g.globalAlpha = 1;
      g.fillStyle = '#17251F'; g.font = `600 44px ${FONT}`; g.fillText(String(done[k]), x + 12, 212);
      g.drawImage(large[k], x + bw - 38, 196);
    });
    g.fillStyle = '#fff'; g.fillRect(34, 288, W - 68, 222);
    for (let i = 0; i < 5; i++) {
      const cat = CATEGORIES[(i * 2 + Math.floor(sum / 6)) % 9], y = 312 + i * 40;
      g.drawImage(cat && large[CATEGORIES.indexOf(cat)], 52, y - 6, 24, 24);
      g.fillStyle = '#C3CEC8'; g.fillRect(92, y, 210 + (i * 67) % 120, 11);
      g.fillStyle = '#17251F'; g.font = `500 22px ${FONT}`; g.fillText(cat.name, 640, y + 7);
    }
    g.fillStyle = '#CBD4CF'; g.fillRect(34, 526, W - 68, 7);
    g.fillStyle = '#1C6B4A'; g.fillRect(34, 526, (W - 68) * sum / TOTAL, 7);
    g.fillRect(W - 334, 550, 300, 58);
    g.fillStyle = '#fff'; g.font = `600 27px ${FONT}`; g.textAlign = 'center';
    g.fillText(sum === TOTAL ? `Organized ${TOTAL} files` : sum ? 'Organizing…' : `Organize ${TOTAL} files`, W - 184, 580);
  }

  let last = '';
  return {
    canvas: c,
    /** Returns true when the picture changed and needs uploading. */
    draw(left, done, showApp) {
      const key = showApp ? `a${done}` : `d${left}`;
      if (key === last) return false;
      last = key;
      if (showApp) app(done); else desktop(left);
      return true;
    },
  };
}
