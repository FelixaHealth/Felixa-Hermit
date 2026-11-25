# Felixa Hermit app

A single-file version of the Hermit app. It holds the Stage charts (FEM, TEM, DEM), Traction pages, Pattern Map with Pre-toxic and Toxic patterns, Profiles, Radar, the Appendix manuals and the Reports. All data in it is sample data.

## Run it
- **As a file:** open `index.html` in a browser.
- **As an installable app (PWA):** serve this folder over HTTPS, for example with GitHub Pages or any static host. Keep these files together:
  - `index.html` (the app)
  - `manifest.webmanifest` (name, colours, icons)
  - `sw.js` (the offline copy)
  - `icon-192.png`, `icon-512.png`, `icon-512-maskable.png`, `apple-touch-icon.png`
- Open the address in Chrome or Edge and press **Install** in the left menu (or the install icon in the address bar). On iPhone, use Share, then Add to Home Screen.
- After you change `index.html`, change `VERSION` in `sw.js` so installed copies update.

Inside the claude.ai artifact the app runs as a normal page. The Install button and the offline copy only work when the files are served from their own web address.
