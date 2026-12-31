import { readFileSync } from 'node:fs';
import { defineConfig, loadEnv } from 'vite';

const icons = JSON.parse(readFileSync(new URL('./src/icons.json', import.meta.url)));
// {{icon:name}} in index.html becomes an inline SVG at build time.
const inlineIcons = {
  name: 'inline-icons',
  transformIndexHtml: (html) => html.replace(/\{\{icon:([\w-]+)\}\}/g, (_, name) => `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">${icons[name]}</svg>`),
};

// robots.txt and sitemap.xml need absolute URLs, so write them from the same setting as the page.
const seoFiles = (url) => ({
  name: 'seo-files',
  generateBundle() {
    this.emitFile({ type: 'asset', fileName: 'robots.txt', source: `User-agent: *\nAllow: /\n\nSitemap: ${url}/sitemap.xml\n` });
    this.emitFile({
      type: 'asset', fileName: 'sitemap.xml',
      source: `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n  <url><loc>${url}/</loc></url>\n</urlset>\n`,
    });
  },
});

// Tell main.js the hashed names of the 3D scene's files so it can prefetch them.
const sceneFiles = {
  name: 'scene-files',
  generateBundle(_, bundle) {
    const files = Object.values(bundle).filter((f) => /assets\/scene-.*\.(js|glb)$/.test(f.fileName)).map((f) => `/${f.fileName}`);
    for (const f of Object.values(bundle)) if (f.type === 'chunk') f.code = f.code.replace('__SCENE_FILES__', files.join('|'));
  },
};

export default defineConfig(({ mode }) => ({
  plugins: [inlineIcons, sceneFiles, seoFiles(loadEnv(mode, process.cwd()).VITE_SITE_URL)],
  assetsInclude: ['**/*.glb'],
  build: { target: 'es2022', chunkSizeWarningLimit: 800 },
}));
