import { expect, test, type BrowserContext, type Page } from '@playwright/test';
import { mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { setUpFresh, signIn } from '../helpers/helpers.ts';
import { tmp } from '../helpers/data-folder.ts';

// Captures each theme in THEME_IDS (space separated) on Home, light and dark:
//   <id>-<mode>.png       1440x900 photo
//   <id>-<mode>@2x.png    the same at 2x
//   <id>-<mode>-frames/   8 s of screencast frames and a concat list for ffmpeg
// The packs come from PACKS_DIR (list/themes of the themes checkout) and are
// imported as local packs. Everything on screen is made up here: one name,
// placeholder posters with public-domain titles, no real people or artwork.
const ids = (process.env.THEME_IDS ?? '').split(/\s+/).filter(Boolean);
const packs = process.env.PACKS_DIR ?? '';
const out = process.env.OUT_DIR ?? join(tmp, '..', 'theme-preview-out');
const W = 1440;
const H = 900;
const NAME = 'Maya Brooks';
const owner = { name: 'mayabrooks', password: 'theme-preview-pw-1' };

const titles: [string, string, string][] = [
	['Big Buck Bunny', '#468c3c', '#e6c85a'],
	['Sintel', '#283c6e', '#c8783c'],
	['Tears of Steel', '#1e2832', '#78aac8'],
	['Night of the Living Dead', '#19191e', '#96968c'],
	['The Kid', '#5a4632', '#dcc8aa'],
	['Metropolis', '#3c321e', '#dcb450'],
	['Elephants Dream', '#502846', '#e68c5a'],
	['Nosferatu', '#141e28', '#6e8296']
];
function hash(s: string) {
	let h = 0;
	for (const ch of s) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
	return h;
}
function esc(s: string) {
	return s.replace(/&/g, '&amp;').replace(/</g, '&lt;');
}
// A poster or a wide picture: a gradient, soft circles and the title.
function art(n: number, wide: boolean) {
	const [t, a, b] = titles[n % titles.length];
	const [w, h] = wide ? [1280, 720] : [500, 750];
	let circles = '';
	let s = n + 1;
	const rnd = () => ((s = (s * 16807) % 2147483647) / 2147483647);
	for (let i = 0; i < 6; i++) circles += `<circle cx="${Math.round(rnd() * w)}" cy="${Math.round(rnd() * h)}" r="${Math.round(h / 8 + rnd() * h / 5)}" fill="${b}" opacity="0.35"/>`;
	const words = t.toUpperCase().split(' ');
	const lines = t.length > 14 ? [words.slice(0, Math.ceil(words.length / 2)).join(' '), words.slice(Math.ceil(words.length / 2)).join(' ')] : [t.toUpperCase()];
	const size = Math.round(Math.min(w / (Math.max(...lines.map((l) => l.length)) * 0.68), h / (wide ? 10 : 7)));
	const y0 = h / 2 - ((lines.length - 1) * size * 1.15) / 2 + size * 0.35;
	const text = lines.map((l, i) => `<text x="${w / 2}" y="${Math.round(y0 + i * size * 1.15)}" font-size="${size}">${esc(l)}</text>`).join('');
	return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}"><defs><linearGradient id="g" x2="0" y2="1"><stop stop-color="${a}"/><stop offset="1" stop-color="${b}" stop-opacity="0.7"/></linearGradient><filter id="f"><feGaussianBlur stdDeviation="${h / 14}"/></filter></defs><rect width="${w}" height="${h}" fill="${a}"/><rect width="${w}" height="${h}" fill="url(#g)"/><g filter="url(#f)">${circles}</g><g font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" text-anchor="middle" fill="#faf8f0" stroke="#000" stroke-width="2" paint-order="stroke">${text}</g></svg>`;
}

async function prepare(c: BrowserContext) {
	// Every picture from the metadata side becomes a placeholder; title logos are left out.
	await c.route('**/api/v1/artwork/**', (r) => {
		const u = r.request().url();
		if (/\.png(\?|$)/.test(u)) return r.fulfill({ contentType: 'image/svg+xml', body: '<svg xmlns="http://www.w3.org/2000/svg" width="4" height="4"/>' });
		const wide = !/w(92|154|185|342|500)\b/.test(u);
		return r.fulfill({ contentType: 'image/svg+xml', body: art(hash(u.split('/').pop() ?? ''), wide) });
	});
	await c.route(/\/api\/v1\/(auth\/me|my\/profile)(\?|$)/, async (r) => {
		const res = await r.fetch();
		const body = (await res.text()).replaceAll(owner.name, NAME);
		await r.fulfill({ response: res, body });
	});
	// New & Popular and the Calendar tiles get placeholder art, the same every run.
	const pic = (n: number, wide: boolean) => `data:image/svg+xml,${encodeURIComponent(art(n, wide))}`;
	const item = (n: number) => ({ kind: 'movie', tmdb_id: 9100 + n, name: titles[n][0], year: 1960, poster: pic(n, false), backdrop: pic(n, true) });
	// One morning for every run: the greeting and the dates stay the same. Timers still run.
	await c.clock.setFixedTime(new Date('2026-06-01T09:30:00'));
	const today = '2026-06-01';
	await c.route((u) => u.pathname.endsWith('/explore/new'), (r) =>
		r.fulfill({ json: { type: 'all', page: 0, more: false, building: false, hero: [item(3)], rail: [{ day: today, items: [4, 1].map((n) => ({ ...item(n), what: 'Premiere', following: false, upcoming: true })) }], rows: [] } })
	);
	// The side menu folded, as in every preview.
	await c.addInitScript(() => {
		localStorage.setItem('holyarrs.sidebar', 'collapsed');
		localStorage.removeItem('holyarrs-theme-v2');
		localStorage.removeItem('holyarrs-theme');
	});
}

async function csrf(p: Page) {
	return ((await (await p.request.get('/api/v1/auth/me')).json()) as { csrf: string }).csrf;
}

let state = '';

test.beforeAll(async ({ browser }) => {
	test.setTimeout(300_000);
	mkdirSync(out, { recursive: true });
	const page = await browser.newPage();
	await setUpFresh(page, owner, join(tmp, 'movies'), { invite: true });
	const token = await csrf(page);
	const files = readdirSync(packs).filter((f) => f.endsWith('.theme'));
	for (const id of ids) {
		const f = files.find((x) => x.startsWith(`${id}-`) && /^\d+\.\d+\.\d+\.theme$/.test(x.slice(id.length + 1)));
		expect(f, `no pack for ${id} in ${packs}`).toBeTruthy();
		const res = await page.request.post('/api/v1/theme-packs/import?unsigned=1', { headers: { 'X-CSRF-Token': token }, multipart: { file: { name: f!, mimeType: 'application/zip', buffer: readFileSync(join(packs, f!)) } } });
		expect(res.ok(), await res.text()).toBe(true);
	}
	state = join(out, '.state.json');
	await page.context().storageState({ path: state });
	await page.context().close();
});

for (const mode of ['light', 'dark'] as const) {
	test(`capture ${mode}`, async ({ browser }) => {
		for (const id of ids) {
			const key = `${id}-${mode}`;
			// Pick the theme and the mode for the account.
			let c = await browser.newContext({ storageState: state });
			let p = await c.newPage();
			await p.goto('/');
			const res = await p.request.put('/api/v1/my/theme', { headers: { 'X-CSRF-Token': await csrf(p) }, data: { id, mine: 0, plugin: '', mode } });
			expect(res.ok(), await res.text()).toBe(true);
			await c.close();
			for (const scale of [1, 2]) {
				c = await browser.newContext({ storageState: state, viewport: { width: W, height: H }, deviceScaleFactor: scale, colorScheme: mode, reducedMotion: 'no-preference' });
				await prepare(c);
				p = await c.newPage();
				await p.goto('/');
				await expect(p.locator('html')).toHaveAttribute('data-theme', mode);
				await p.waitForLoadState('networkidle').catch(() => {});
				await p.waitForTimeout(5000);
				await p.mouse.move(W - 10, H - 10);
				await p.screenshot({ path: join(out, `${key}${scale === 2 ? '@2x' : ''}.png`) });
				if (scale === 1) await record(c, p, join(out, `${key}-frames`));
				await c.close();
			}
		}
	});
}

// 8 seconds of the page as it moves; encode.sh makes the 6 s loop from it.
async function record(c: BrowserContext, p: Page, dir: string) {
	const cdp = await c.newCDPSession(p);
	const frames: { t: number; d: string }[] = [];
	cdp.on('Page.screencastFrame', (f) => {
		frames.push({ t: f.metadata.timestamp ?? 0, d: f.data });
		cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
	});
	await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 92, maxWidth: W, maxHeight: H, everyNthFrame: 1 });
	await p.waitForTimeout(8000);
	await cdp.send('Page.stopScreencast');
	mkdirSync(dir, { recursive: true });
	// A still page sends a frame only when something changes: start from a shot, and hold the last frame to 8 s.
	if (!frames.length) frames.push({ t: 0, d: (await p.screenshot({ type: 'jpeg', quality: 92 })).toString('base64') });
	let list = '';
	frames.forEach((f, i) => {
		const name = `${String(i).padStart(5, '0')}.jpg`;
		writeFileSync(join(dir, name), Buffer.from(f.d, 'base64'));
		const dur = i < frames.length - 1 ? frames[i + 1].t - f.t : Math.max(0.04, 8 - (f.t - frames[0].t));
		list += `file '${name}'\nduration ${dur.toFixed(4)}\n`;
	});
	// The concat list repeats the last file so its duration counts.
	writeFileSync(join(dir, 'list.txt'), list + `file '${String(frames.length - 1).padStart(5, '0')}.jpg'\n`);
}
