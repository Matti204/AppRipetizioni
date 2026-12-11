import { mkdir, copyFile } from "node:fs/promises";

await mkdir("static/vendor", { recursive: true });
const assets = {
  "bootstrap.css": "bootstrap/dist/css/bootstrap.min.css",
  "alpine.js": "alpinejs/dist/cdn.min.js",
  "calendar.js": "fullcalendar/index.global.min.js",
  "calendar-it.js": "@fullcalendar/core/locales/it.global.min.js",
  "chart.js": "chart.js/dist/chart.umd.js",
  "dexie.js": "dexie/dist/dexie.min.js",
};
for (const [target, source] of Object.entries(assets)) {
  await copyFile(`node_modules/${source}`, `static/vendor/${target}`);
}
