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
// imported as local packs. The name and the numbers on screen are made up; the
// films are public domain, with their pictures from PICTURES_DIR.
const ids = (process.env.THEME_IDS ?? '').split(/\s+/).filter(Boolean);
const packs = process.env.PACKS_DIR ?? '';
const pictures = process.env.PICTURES_DIR ?? '';
if (!pictures) throw new Error('PICTURES_DIR is not set. capture.sh sets it.');
const out = process.env.OUT_DIR ?? join(tmp, '..', 'theme-preview-out');
const W = 1440;
const H = 900;
const NAME = 'Maya Brooks';
const owner = { name: 'mayabrooks', password: 'theme-preview-pw-1' };

const films: [string, number][] = [
	['A Trip to the Moon', 1902],
	['The Navigator', 1924],
	['Way Down East', 1920],
	['The Phantom of the Opera', 1925],
	['My Man Godfrey', 1936],
	['A Star Is Born', 1937],
	['The Great Train Robbery', 1903],
	['Meet John Doe', 1941]
];
// The app asks for a film's picture as if it came from TMDB; prepare() answers with ours, named after the film.
const picture = (n: number) => `https://image.tmdb.org/t/p/w1280/${films[n][0].toLowerCase().replaceAll(' ', '-')}.webp`;

async function prepare(c: BrowserContext) {
	// The films' pictures are ours; title logos and anything else from the metadata side are left out.
	const ours = new Set(readdirSync(pictures));
	await c.route('**/api/v1/artwork/**', (r) => {
		const name = new URL(r.request().url()).pathname.split('/').pop() ?? '';
		if (ours.has(name)) return r.fulfill({ path: join(pictures, name) });
		return r.fulfill({ contentType: 'image/svg+xml', body: '<svg xmlns="http://www.w3.org/2000/svg" width="4" height="4"/>' });
	});
	await c.route(/\/api\/v1\/(auth\/me|my\/profile)(\?|$)/, async (r) => {
		const res = await r.fetch();
		const body = (await res.text()).replaceAll(owner.name, NAME);
		await r.fulfill({ response: res, body });
	});
	// One morning for every run: the greeting and the dates stay the same. Timers still run.
	const now = new Date('2026-06-01T09:30:00');
	await c.clock.setFixedTime(now);
	const at = (days: number) => new Date(now.getTime() + days * 86_400_000).toISOString();
	const card = (n: number, days: number, line?: string) => ({ key: `f${n}`, kind: 'movie', title_id: 9100 + n, name: films[n][0], year: films[n][1], line, href: '/', backdrop: picture(n), poster: picture(n), at: at(days) });
	const ask = (n: number) => ({ id: n, kind: 'movie', tmdb_id: String(9100 + n), name: films[n][0], year: films[n][1], poster: picture(n), state: 'asked', state_label: 'Waiting', asked_by: { id: 2, name: 'Sam' }, asked_at: at(-0.1), people: [] });
	const item = (n: number) => ({ kind: 'movie', tmdb_id: 9100 + n, name: films[n][0], year: films[n][1], poster: picture(n), backdrop: picture(n) });
	// The server looks set up and in use: three new films, three on the way, two requests to approve and room on the disk.
	// Each answer starts from the real one, so what these leave out stays as it is.
	const answer = (path: string, change: (real: any, url: URL) => object) =>
		c.route((u) => u.pathname === `/api/v1${path}`, async (r) => {
			if (r.request().method() !== 'GET') return r.fallback();
			const real = await (await r.fetch()).json();
			await r.fulfill({ json: { ...real, ...change(real, new URL(r.request().url())) } });
		});
	await answer('/home', () => ({
		rows: ['attention', 'arrived', 'soon'],
		arrived: [card(0, -0.1), card(1, -1), card(2, -2)],
		new_seasons: [],
		following: [],
		soon: [card(3, 1, 'Digital release'), card(4, 2, 'Digital release'), card(5, 4, 'Digital release')],
		library: {
			movie: { titles: 412, parts: 412, items: 412, on_disk: 398, missing: 14, downloading: 0, size: 3.1e12 },
			show: { titles: 86, parts: 301, items: 4120, on_disk: 4010, missing: 110, downloading: 0, size: 2.4e12 }
		}
	}));
	await answer('/library-folders', (real) => ({ library_folders: real.library_folders.map((f: object) => ({ ...f, free_space: 2.2e12, health: 'ok', health_reason: '' })) }));
	await answer('/health', () => ({ ok: true, sources: [{ name: 'Internet Archive', state: 'ok' }], downloaders: [{ name: 'qBittorrent', state: 'ok' }] }));
	await answer('/health/checks', () => ({ checks: [], worst: 'ok' }));
	await answer('/asks', (_real, url) => (url.searchParams.get('state') === 'asked' ? { asks: [ask(6), ask(7)], total: 2 } : { asks: [] }));
	await c.route((u) => u.pathname.endsWith('/explore/new'), (r) =>
		r.fulfill({ json: { type: 'all', page: 0, more: false, building: false, hero: [item(1)], rail: [{ day: '2026-06-01', items: [3, 4].map((n) => ({ ...item(n), what: 'Premiere', following: false, upcoming: true })) }], rows: [] } })
	);
	await c.addInitScript(() => {
		// The side menu folded, as in every preview.
		localStorage.setItem('holyarrs.sidebar', 'collapsed');
		localStorage.removeItem('holyarrs-theme-v2');
		localStorage.removeItem('holyarrs-theme');
		// From 1.4.5 Home's big picture slides on to the next film. Hold it on the first, so only the theme moves.
		const still = new CSSStyleSheet();
		// The room HolyArrs keeps for the scrollbar would show as an empty strip down the right side.
		still.replaceSync(`.slides .bars .on i { animation: none !important; background: linear-gradient(90deg, #fff 60%, rgb(255 255 255 / 30%) 60%) !important; }
			html, body, * { scrollbar-gutter: auto !important; scrollbar-width: none !important; }`);
		document.adoptedStyleSheets = [...document.adoptedStyleSheets, still];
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

// 8 seconds of the page as it moves; encode.py makes the 6 s loop from it.
async function record(c: BrowserContext, p: Page, dir: string) {
	const cdp = await c.newCDPSession(p);
	const frames: { t: number; d: string }[] = [];
	cdp.on('Page.screencastFrame', (f) => {
		frames.push({ t: f.metadata.timestamp ?? 0, d: f.data });
		cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
	});
	await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 95, maxWidth: W, maxHeight: H, everyNthFrame: 1 });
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
