const story = document.getElementById('story');
const canvas = document.getElementById('scene');
const beats = [...document.querySelectorAll('.beat')].map((el) => ({ el, from: +el.dataset.from, to: +el.dataset.to }));
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
const debug = import.meta.env.DEV ? new URLSearchParams(location.search).get('p') : null;

const target = () => {
  const range = story.offsetHeight - innerHeight;
  return range > 0 ? Math.min(Math.max((scrollY - story.offsetTop) / range, 0), 1) : 0;
};

// Split headings into words so each can rise on its own. Spaces stay as text, so it still reads and copies normally.
if (!reducedMotion) {
  for (const heading of document.querySelectorAll('.beat h2, .words')) {
    const words = heading.textContent.trim().split(/\s+/);
    heading.replaceChildren(...words.flatMap((word, i) => {
      const span = Object.assign(document.createElement('span'), { className: 'word', textContent: word });
      span.style.setProperty('--i', i);
      return i ? [' ', span] : [span];
    }));
  }
  const seen = new IntersectionObserver((entries) => entries.forEach(({ isIntersecting, target: el }) => {
    if (isIntersecting) { el.classList.add('seen'); seen.unobserve(el); }
  }), { rootMargin: '0px 0px -12% 0px' });
  document.querySelectorAll('.words, .rail, .promises dl').forEach((el) => { el.classList.add('wait'); seen.observe(el); });
}

const counter = document.getElementById('sorted'), tally = counter.closest('.tally');
let shown = beats[0];
function showBeat(p) {
  const current = beats.find((b) => p >= b.from && p < b.to) ?? null;
  if (current === shown) return;
  shown?.el.classList.remove('on');
  current?.el.classList.add('on');
  shown = current;
}

if (!reducedMotion) {
  if (scrollY > 0) showBeat(target());
  // Captions work even if the 3D scene never loads.
  addEventListener('scroll', () => showBeat(target()), { passive: true });
}

async function start() {
  const { createStage, isStill } = await import('./scene.js');
  const stage = await createStage(canvas, { reducedMotion });
  let visible = true, frame = 0, last = 0, p = target(), drawn = -1, slow = 0, tick = 0, sorted = -1;
  const aim = { x: 0, y: 0 }, layers = [...document.querySelectorAll('.aurora')];
  if (!reducedMotion && matchMedia('(hover: hover) and (pointer: fine)').matches) {
    addEventListener('pointermove', (e) => { aim.x = e.clientX / innerWidth * 2 - 1; aim.y = e.clientY / innerHeight * 2 - 1; }, { passive: true });
  }
  const show = (time) => {
    const count = stage.render(p, time);
    if (count !== sorted) { sorted = count; counter.textContent = count; }
    tally.classList.toggle('on', p > 0.44 && p < 0.83);
  };

  const draw = (now) => {
    const elapsed = now - last;
    last = now;
    // Ease towards the scroll position so wheel steps feel continuous.
    p += (target() - p) * (1 - Math.exp(-Math.min(elapsed / 1000, 0.1) * 9));
    if (Math.abs(target() - p) < 0.0002) p = target();
    // Parallax: the scene leans towards the pointer while the light behind slides the other way.
    const follow = 1 - Math.exp(-Math.min(elapsed / 1000, 0.1) * 5), { pointer } = stage;
    pointer.x += (aim.x - pointer.x) * follow; pointer.y += (aim.y - pointer.y) * follow;
    layers.forEach((el, i) => { el.style.transform = `translate3d(${-pointer.x * (14 + i * 22)}px, ${-pointer.y * (8 + i * 14) - p * (60 + i * 110)}px, 0)`; });
    if (p !== drawn || !isStill(p) || ++tick % 2) {
      show(now / 1000);
      drawn = p;
      slow = elapsed > 24 && elapsed < 200 ? slow + 1 : Math.max(slow - 0.25, 0);
      if (slow > 12) { slow = 0; stage.lowerQuality(); }
    }
    frame = visible ? requestAnimationFrame(draw) : 0;
  };
  // Resizing clears the canvas, so redraw straight away.
  const resize = () => { stage.layout(); if (reducedMotion) stage.render(0.8); else show(last / 1000); };

  if (debug !== null) { p = +debug; showBeat(p); window.pose = (v) => { p = v; show(0); showBeat(v); }; }
  if (reducedMotion) stage.render(0.8); else show(0);
  new ResizeObserver(resize).observe(canvas);
  if (debug === null && !reducedMotion) {
    new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      if (visible && !frame) { last = performance.now(); frame = requestAnimationFrame(draw); }
    }).observe(story);
  }
  story.classList.add('ready');
}

/* The still image matches the opening frame, so the 3D scene can wait. Its files are fetched
   once the page is idle and it starts on the visitor's first move, usually before they notice. */
function scheduleScene() {
  const signals = ['pointermove', 'pointerdown', 'touchstart', 'wheel', 'scroll', 'keydown'];
  let started = false;
  const begin = () => {
    if (started) return;
    started = true;
    signals.forEach((type) => removeEventListener(type, begin));
    start().catch((error) => console.warn('3D scene unavailable, showing the still image.', error));
  };
  if (debug !== null || scrollY > 0) return begin();
  signals.forEach((type) => addEventListener(type, begin, { passive: true }));
  const idle = window.requestIdleCallback ?? ((run) => setTimeout(run, 1200));
  // Wait a moment so this never competes with the page's own text, fonts and images.
  setTimeout(() => idle(() => {
    if (started) return;
    for (const href of '__SCENE_FILES__'.split('|').filter((file) => file.startsWith('/'))) document.head.append(Object.assign(document.createElement('link'), { rel: 'prefetch', href, as: href.endsWith('.js') ? 'script' : 'fetch', crossOrigin: 'anonymous' }));
  }), 2000);
}
if (!navigator.connection?.saveData) {
  if (document.readyState === 'complete') scheduleScene(); else addEventListener('load', scheduleScene, { once: true });
}

const copy = document.getElementById('copy');
let reset;
copy.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(document.getElementById('command').textContent);
    copy.textContent = 'Copied';
  } catch {
    getSelection().selectAllChildren(document.getElementById('command'));
    copy.textContent = 'Selected';
  }
  clearTimeout(reset);
  reset = setTimeout(() => { copy.textContent = 'Copy'; }, 2000);
});
