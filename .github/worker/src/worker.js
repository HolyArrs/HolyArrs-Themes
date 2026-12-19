// Themes: api.holyarrs.com/addons/themes/ - themes.json, the theme files and stats.json.
// The name of the theme comes from its download address. Counts live in
// holyarrs-counter's Counter class (names "themes" and "themes-seen"; moved there
// from the old ThemeCounter class on 2026-12-19 with all history).
import { countDownload, addonsPath, served } from '../../shared/core.js';

const RE = /^\/themes\/([a-z0-9][a-z0-9-]{0,63})-[0-9][^/]*\.theme$/;

export function classify(path) {
  const m = path.match(RE);
  return m ? { key: m[1] } : null;
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const sub = addonsPath(url, 'themes');
    if (sub === null) return new Response('Not found', { status: 404 });
    // stats.json is built by holyarrs-counter (service binding, no public route of its own).
    if (sub === '/stats.json') return env.STATS.fetch(request);
    if (sub === '/themes.json') return served(env.THEME_FILES, 'themes.json', request, ctx, false);
    if (!/^\/themes\/[^/]+\.(?:holy)?theme$/.test(sub)) return new Response('Not found', { status: 404 });
    // <id>-<ver>.holytheme is a same-bytes alias of the .theme file.
    url.pathname = sub.replace(/\.holytheme$/, '.theme');
    const res = await served(env.THEME_FILES, url.pathname.slice(1), request, ctx, true);
    const hit = res.status === 200 && classify(url.pathname);
    if (hit) {
      await countDownload({ request, url, env, seen: [env.COUNTER, 'themes-seen'], store: [env.COUNTER, 'themes'], key: hit.key }).catch(() => {});
    }
    return res;
  },
};
