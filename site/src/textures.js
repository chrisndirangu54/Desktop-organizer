import icons from './icons.json';
import hillsUrl from './img/hills.webp';
import { CATEGORIES, TOTAL } from './categories.js';

const FONT = '"Quicksand", "Segoe UI", sans-serif';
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

/** Icon and name printed on the front of a folder. */
export async function faceCanvas(category) {
  const c = canvas(512, 262), g = c.getContext('2d');
  g.drawImage(await loadIcon(category.icon, '#ffffff', 128), 192, 16);
  g.fillStyle = '#fff'; g.font = `700 74px ${FONT}`; g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillText(category.name, 256, 202, 490);
  return c;
}

export async function sheetCanvas(category) {
  const c = canvas(256, 332), g = c.getContext('2d');
  g.fillStyle = '#FFFEF8'; g.fillRect(0, 0, 256, 332);
  g.fillStyle = category.pop; g.fillRect(0, 226, 256, 106);
  g.drawImage(await loadIcon(category.icon, category.pop, 132), 58, 66);
  g.fillStyle = '#fff'; g.font = `700 68px ${FONT}`; g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillText(category.ext, 128, 278, 220);
  // The curled corner samples this patch.
  g.fillStyle = '#DDE8D6'; g.fillRect(238, 0, 18, 26);
  return c;
}

/** Draws the laptop display: a cluttered desktop, then the app, then a tidy desktop. */
export async function createScreen() {
  const W = 1024, H = 627, c = canvas(W, H), g = c.getContext('2d');
  const small = [], large = [], white = [];
  const hills = new Image();
  hills.src = hillsUrl; await hills.decode();
  for (const cat of CATEGORIES) {
    small.push(await loadIcon(cat.icon, cat.pop, 40));
    large.push(await loadIcon(cat.icon, cat.color, 30));
    white.push(await loadIcon(cat.icon, '#ffffff', 56));
  }
  let seed = 7;
  const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const clutter = [];
  CATEGORIES.forEach((cat, k) => { for (let i = 0; i < cat.count; i++) clutter.push({ k, sort: random() }); });
  clutter.sort((a, b) => a.sort - b.sort).forEach((f, i) => {
    f.x = 50 + (i % 9) * 108 + random() * 34; f.y = 34 + Math.floor(i / 9) * 92 + random() * 26; f.r = (random() - 0.5) * 0.5;
  });

  const box = (x, y, w, h, r) => { g.beginPath(); g.roundRect(x, y, w, h, r); g.fill(); };
  function wallpaper() {
    g.drawImage(hills, 0, 0, W, H);
    g.fillStyle = 'rgb(9 26 19 / 0.85)'; box(W / 2 - 120, H - 60, 240, 48, 20);
    ['#B7F34A', '#FFD84A', '#2F7BFF', '#F5325F'].forEach((color, i) => { g.fillStyle = color; box(W / 2 - 98 + i * 52, H - 53, 34, 34, 11); });
  }
  function desktop(left) {
    wallpaper();
    for (const f of clutter.slice(0, left)) {
      g.save(); g.translate(f.x + 28, f.y + 34); g.rotate(f.r);
      g.beginPath(); g.roundRect(-30, -37, 60, 74, 13); g.clip();
      g.fillStyle = '#fff'; g.fillRect(-30, -37, 60, 74);
      g.drawImage(small[f.k], -20, -28);
      g.fillStyle = CATEGORIES[f.k].pop; g.fillRect(-30, 20, 60, 18);
      g.restore();
    }
  }
  function tidy(count) {
    wallpaper();
    CATEGORIES.slice(0, count).forEach((cat, k) => {
      const x = 232 + (k % 3) * 200, y = 40 + Math.floor(k / 3) * 172;
      g.fillStyle = cat.color; box(x, y, 76, 60, 18); box(x, y + 14, 160, 90, 22);
      g.fillStyle = cat.pop; box(x, y + 30, 160, 96, 24);
      g.drawImage(white[k], x + 52, y + 50);
    });
  }

  function app(done) {
    const sum = done.reduce((a, b) => a + b, 0);
    g.fillStyle = '#EDF1EF'; g.fillRect(0, 0, W, H);
    g.textAlign = 'left'; g.textBaseline = 'middle';
    g.fillStyle = '#17251F'; g.font = `700 46px ${FONT}`; g.fillText('Downloads', 34, 52);
        const w = (W - 68) / 9;
    CATEGORIES.forEach((cat, k) => {
      const x = 34 + k * w + 5, bw = w - 10;
      g.fillStyle = '#fff'; box(x, 112, bw, 152, 18);
      g.fillStyle = cat.color; g.beginPath(); g.roundRect(x, 112, bw, 44, [18, 18, 0, 0]); g.fill();
      g.fillStyle = '#fff'; g.font = `700 17px ${FONT}`; g.fillText(cat.name, x + 11, 136, bw - 22);
      g.save(); g.beginPath(); g.roundRect(x, 112, bw, 152, 18); g.clip();
      g.globalAlpha = 0.26; g.fillStyle = cat.color;
      const fill = 108 * done[k] / cat.count; g.fillRect(x, 264 - fill, bw, fill); g.restore();
      g.fillStyle = '#17251F'; g.font = `700 44px ${FONT}`; g.fillText(String(done[k]), x + 12, 212);
      g.drawImage(large[k], x + bw - 38, 196);
    });
    g.fillStyle = '#fff'; box(34, 288, W - 68, 222, 24);
    for (let i = 0; i < 5; i++) {
      const cat = CATEGORIES[(i * 2 + Math.floor(sum / 6)) % 9], y = 312 + i * 40;
      g.drawImage(cat && large[CATEGORIES.indexOf(cat)], 52, y - 6, 24, 24);
      g.fillStyle = '#C3CEC8'; box(92, y, 210 + (i * 67) % 120, 11, 6);
      g.fillStyle = '#17251F'; g.font = `700 22px ${FONT}`; g.fillText(cat.name, 640, y + 7);
    }
    g.fillStyle = '#CBD4CF'; box(34, 526, W - 68, 10, 5);
    g.fillStyle = '#1C6B4A'; if (sum) box(34, 526, (W - 68) * sum / TOTAL, 10, 5);
    box(W - 334, 550, 300, 58, 29);
    g.fillStyle = '#fff'; g.font = `700 27px ${FONT}`; g.textAlign = 'center';
    g.fillText(sum === TOTAL ? `Organized ${TOTAL} files` : sum ? 'Organizing…' : `Organize ${TOTAL} files`, W - 184, 580);
  }

  let last = '';
  return {
    canvas: c,
    /** Returns true when the picture changed and needs uploading. */
    draw(left, done, showApp, stored) {
      const key = stored ? `t${stored}` : showApp ? `a${done}` : `d${left}`;
      if (key === last) return false;
      last = key;
      if (stored) tidy(stored); else if (showApp) app(done); else desktop(left);
      return true;
    },
  };
}
