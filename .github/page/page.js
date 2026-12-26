// holyarrs.com/add-ons/themes/: the page itself belongs to the website (HolyArrs-Site). This Worker puts the themes
// from the "published" branch into its list, so a theme shows up once it is published. If anything goes wrong,
// people get the website's page as it is.

const BASE = "/add-ons/themes/";
const PUBLISHED = "https://raw.githubusercontent.com/HolyArrs/HolyArrs-Themes/published/assets";
const STATS = "https://api.holyarrs.com/addons/themes/stats.json";
// Themes the website has a video of (true: a close-up too). Every other theme shows its published pictures.
const MOVING = { christmas: true, glass: false, matrix: false, ocean: false, retro: false };
const PICTURE = /^pic\/([a-z0-9][a-z0-9-]{0,39})-(light|dark)(-full)?\.webp$/;

export default {
  async fetch(request, env) {
    const path = new URL(request.url).pathname;
    if (request.method !== "GET" || !path.startsWith(BASE)) return fetch(request);
    const sub = path.slice(BASE.length);
    if (sub === "") return page(request, env);
    if (sub === "live.js") return new Response(LIVE, { headers: { "content-type": "text/javascript; charset=utf-8", "cache-control": "public, max-age=3600" } });
    const pic = sub.match(PICTURE);
    return pic ? picture(env, pic) : fetch(request);
  },
};

const cached = (url) => fetch(url, { cf: { cacheEverything: true, cacheTtlByStatus: { "200-299": 300, "300-599": -1 } }, signal: AbortSignal.timeout(3000) });

async function picture(env, [, id, mode, full]) {
  const r = await cached(`${env.PUBLISHED || PUBLISHED}/${full ? "previews" : "cards"}/${id}-${mode}.webp`).catch(() => null);
  if (!r || !r.ok) return new Response("Not found", { status: 404 });
  return new Response(r.body, { headers: { "content-type": "image/webp", "cache-control": "public, max-age=300", "x-content-type-options": "nosniff" } });
}

async function page(request, env) {
  // The website's own tag says nothing about our list, so a browser must never get "not changed" from it.
  const plain = new Request(request);
  plain.headers.delete("if-none-match");
  plain.headers.delete("if-modified-since");
  const [site, cards] = await Promise.all([fetch(plain), list(env).catch(() => "")]);
  if (!cards || site.status !== 200 || !(site.headers.get("content-type") || "").includes("text/html")) return site;
  const res = new Response(site.body, site);
  res.headers.delete("etag");
  res.headers.delete("last-modified");
  let lede = "";
  return new HTMLRewriter()
    .on("head", { element(el) { el.append(`<script src="${BASE}live.js?v=1" defer></script>`, { html: true }); } })
    .on("#list .th-grid", { element(el) { el.prepend(cards, { html: true }); } })
    .on("#list .th-grid > li.th-card:not(.th-card--make)", { element(el) { el.remove(); } })
    // Community themes are not made by us.
    .on(".tv-stage__copy .tv-lede", {
      text(t) {
        lede += t.text;
        if (t.lastInTextNode) { t.replace(lede.replace("made and signed by us", "checked and signed by us"), { html: true }); lede = ""; } else t.remove();
      },
    })
    .transform(res);
}

async function list(env) {
  const [themes, stats] = await Promise.all([
    cached(`${env.PUBLISHED || PUBLISHED}/site.json`).then((r) => (r.ok ? r.json() : null)),
    // The page swaps in the live numbers itself; these are for the first look.
    (env.STATS ? env.STATS.fetch(STATS, { signal: AbortSignal.timeout(3000) }) : cached(STATS)).then((r) => (r.ok ? r.json() : {})).catch(() => ({})),
  ]);
  return (themes || []).map((t) => card(t, stats[t.id]?.downloads)).join("");
}

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const size = (n) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`);

function card(t, downloads) {
  const n = Number(downloads) || 0;
  return `<li class="pl-card th-card"><div class="pl-card__link">${view(t, "light")}${view(t, "dark")}`
    + `<span class="pl-card__name">${esc(t.name)}</span><span class="pl-card__by">By ${esc(t.author)}</span>`
    + `<span class="pl-card__tags"><i>v${esc(t.version)}</i><i>${size(t.size)}</i><i>Requires HolyArrs ${esc(t.needs)}</i></span>`
    + `<span class="pl-card__sum">${esc(t.description)}</span>`
    + `<span class="pl-card__badge pixel"><span data-dl="${esc(t.id)}">${n.toLocaleString("en-US")}</span> ${n === 1 ? "download" : "downloads"}</span></div></li>`;
}

// The same markup as the website's own cards, so its styles and its full-size view fit.
function view(t, mode) {
  const id = esc(t.id), name = esc(t.name);
  const open = `<button type="button" class="th-view th-view--${mode}" data-id="${id}" data-mode="${mode}" data-name="${name}"`;
  const img = (src, big) => `<img class="th-pic" src="${src}"${big ? ` srcset="${src} 1x, ${big} 2x"` : ""} width="1440" height="900" alt="${name} theme, ${mode}" loading="lazy">`;
  const end = `<span class="th-zoom">View full size</span></button>`;
  if (Object.hasOwn(MOVING, t.id)) {
    const base = `/img/themes/${id}-${mode}`;
    return `${open} data-closeup="${MOVING[t.id] ? 1 : 0}" aria-label="View ${name} full size">${img(`${base}.webp?v=3`, `${base}.2x.webp?v=3`)}`
      + `<video class="th-vid" muted loop playsinline preload="none" poster="${base}.poster.webp?v=3" data-src="${base}" aria-hidden="true" tabindex="-1"></video>${end}`;
  }
  const small = `${BASE}pic/${id}-${mode}.webp?v=${esc(t.version)}`;
  const big = t.full ? `${BASE}pic/${id}-${mode}-full.webp?v=${esc(t.version)}` : "";
  return `${open} data-full="${big || small}" aria-label="View ${name} full size">${img(small, big)}${end}`;
}

// The website's full-size view plays a video. Themes without one show their picture in it instead.
const LIVE = `(function () {
  var dlg = document.getElementById('th-dialog');
  if (!dlg || !dlg.showModal) return;
  var vid = dlg.querySelector('.th-dialog__vid'), img = dlg.querySelector('.th-dialog__still');
  document.addEventListener('click', function (ev) {
    var b = ev.target.closest && ev.target.closest('.th-view');
    if (!b) return;
    var full = b.dataset.full;
    vid.style.display = full ? 'none' : '';
    img.style.display = full ? 'block' : '';
    if (!full) return;
    ev.stopPropagation();
    img.src = full;
    img.alt = b.dataset.name + ' theme, ' + b.dataset.mode;
    dlg.querySelector('.th-dialog__name').textContent = b.dataset.name;
    dlg.querySelector('.th-dialog__tabs').hidden = true;
    dlg.showModal();
  }, true);
})();
`;
