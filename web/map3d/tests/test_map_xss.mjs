// Regression: hotspot JSON text never becomes HTML in the map, and the
// detail video link only gets an http/https href.
//
// Run from web/map3d:  node tests/test_map_xss.mjs
// Needs the already installed playwright-core (set PLAYWRIGHT_CORE to its
// path if it is not the Homebrew @playwright/cli copy) and local Chrome.
// No server, no port: requests to http://map3d.test/ are answered from
// this directory, and hotspots.json is replaced by the SYNTHETIC fixture
// below. Nothing on disk is written. No em dashes, by team rule.
import { createRequire } from "node:module";
import { existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_CORE ||
  "/opt/homebrew/lib/node_modules/@playwright/cli/node_modules/playwright-core");
const map3d = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

// SYNTHETIC fixture: harmless HTML-looking strings that would set
// window.__xss if they were ever parsed as markup or followed as a link.
const ID = 'HS-<img src=x onerror="window.__xss=1">';
const LABEL = "<script>window.__xss=2</script><b>bold</b>";
const COMMON = "<img src=x onerror=window.__xss=3>";
const DATALABEL = "<i>SYN</i>";
const pin = (id, label, video, species, rate) => ({
  id, label, video, species, dataLabel: DATALABEL,
  lat: 40.0, lon: -88.0, local: { x: 0, y: 0, z: 0 }, radiusM: 5.0,
  locationSource: "sidecar", timestamp: "2026-11-13T19:00:00-06:00",
  activity: { impulsesPerMin: rate, ciLow: null, ciHigh: null, nImpulses: 1, durationS: 60, level: "monitor" },
  photo: null, pairing: null
});
const fixture = {
  version: 1, source: "demo", frame: "ENU",
  origin: { lat: 40.0, lon: -88.0, label: "SYNTHETIC test frame" },
  hotspots: [
    pin(ID, LABEL, "javascript:window.__xss=4", { common: COMMON, scientific: "<u>x</u>", confidence: 0.5, model: "syn" }, 9),
    pin("HS-DATA", "data link", "data:text/html,<script>parent.__xss=5</script>", null, 8),
    pin("HS-CASE", "mixed case", " JaVaScRiPt:window.__xss=6", null, 7),
    pin("HS-REL", "relative", "media/clip.mp4", null, 6),
    pin("HS-HTTPS", "https", "https://example.org/clip.mp4", null, 5)
  ],
  surveyed: [], unlocated: []
};

let fails = 0;
const check = (ok, msg) => { console.log((ok ? "ok: " : "FAIL: ") + msg); if (!ok) fails++; };

const browser = await chromium.launch({ channel: "chrome", headless: true });
try {
  const page = await browser.newPage();
  await page.route("**/*", route => {
    const u = new URL(route.request().url());
    if (u.host !== "map3d.test") return route.abort();
    if (u.pathname === "/hotspots.json") return route.fulfill({ json: fixture });
    const file = path.join(map3d, decodeURIComponent(u.pathname));
    return existsSync(file) ? route.fulfill({ path: file }) : route.fulfill({ status: 404 });
  });
  await page.goto("http://map3d.test/map.html");
  await page.waitForSelector(".hotspot-row");
  await page.waitForTimeout(300);

  const row = await page.evaluate(id => {
    const b = [...document.querySelectorAll(".hotspot-row")].find(e => e.dataset.id === id);
    return b && { text: b.textContent, tags: [...b.querySelectorAll("*")].map(e => e.tagName).join(",") };
  }, ID);
  check(!!row, "row with the HTML-looking id is rendered and keyed by the literal id");
  for (const s of [ID, LABEL, COMMON, DATALABEL]) check(row && row.text.includes(s), "row shows literal text " + JSON.stringify(s));
  check(row && row.tags === "SPAN,SPAN,STRONG,BR,SPAN,SPAN", "row holds only its own markup (got " + (row && row.tags) + ")");

  // Open every detail with the keyboard and collect the video link.
  const links = {};
  for (const id of fixture.hotspots.map(h => h.id)) {
    await page.focus(`.hotspot-row[data-id="${id.replace(/"/g, '\\"')}"]`);
    await page.keyboard.press("Enter");
    links[id] = await page.evaluate(() => {
      const a = document.querySelectorAll("#detail-video a");
      return { n: a.length, text: a[0] && a[0].textContent, href: a[0] && a[0].getAttribute("href"),
        species: document.getElementById("detail-species").textContent,
        current: [...document.querySelectorAll('.hotspot-row[aria-current="true"]')].map(e => e.dataset.id) };
    });
    check(links[id].current.length === 1 && links[id].current[0] === id, `Enter selects ${id} with aria-current`);
  }
  check(links[ID].species.includes(COMMON), "detail species shows literal text");
  for (const [id, want] of [[ID, null], ["HS-DATA", null], ["HS-CASE", null],
    ["HS-REL", "media/clip.mp4"], ["HS-HTTPS", "https://example.org/clip.mp4"]]) {
    const l = links[id];
    const video = fixture.hotspots.find(h => h.id === id).video;
    check(l.n === 1 && l.text === video, `${id} video shown once as literal text`);
    check(l.href === want, `${id} href is ${JSON.stringify(want)} (got ${JSON.stringify(l.href)})`);
  }

  // Click the unsafe link: with no href it must not navigate or run.
  await page.focus(`.hotspot-row[data-id="HS-CASE"]`);
  await page.keyboard.press("Enter");
  await page.click("#detail-video a");
  await page.waitForTimeout(200);
  check(page.url() === "http://map3d.test/map.html", "clicking the unsafe link does not navigate");
  const injected = await page.evaluate(() => ({
    xss: window.__xss,
    stray: document.querySelectorAll("#hotspot-list img, #hotspot-list script, #hotspot-list b, #hotspot-list i, #detail img:not(#detail-photo), #detail script, #detail u").length
  }));
  check(injected.xss === undefined, "no injected script ran (window.__xss " + injected.xss + ")");
  check(injected.stray === 0, "no injected element exists (" + injected.stray + ")");
} finally {
  await browser.close();
}
console.log(fails ? `\n${fails} check(s) FAILED` : "\nAll map XSS checks passed");
process.exit(fails ? 1 : 0);
