/* The Felixa Master logo, alive: the whole globe turns all the way round as one ball, slowly: galaxies and stars under thin golden lines,
   while the FELIXA MASTER lettering stays still. On the sign-in pages stars shimmer across all the black space.
   Works on every <img> that shows master-logo.png or master-dial.png (also ones added later, such as the side menu icon).
   master-globe-map.webp is the galaxy inside the globe unwrapped all the way round (the far side is the picture turned upside down). No animation when the device asks for reduced motion. */
(function () {
  "use strict";
  if (!window.HTMLCanvasElement || (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches)) return;
  // where the globe sits inside each picture (centre and radius, as fractions of the picture's width); stars only around the big logo
  const GEO = { "master-logo.png": { cx: 0.4990, cy: 0.3893, r: 0.3315, stars: false }, "master-dial.png": { cx: 0.5, cy: 0.5, r: 0.5, stars: false } };
  const IN = { cx: 0, cy: 0, r: 1 };            // the turning ball fills the whole globe
  const TURN_MS = 90000;          // one full turn, slowly
  const FRAME_MS = 1000 / 30;     // at most 30 frames a second
  const items = [], T0 = performance.now();
  let tex = null, texW = 0, texH = 0, running = false, last = 0;

  const mapImg = new Image();
  mapImg.onload = () => {
    const c = document.createElement("canvas"); texW = c.width = mapImg.naturalWidth; texH = c.height = mapImg.naturalHeight;
    const g = c.getContext("2d"); g.drawImage(mapImg, 0, 0); tex = g.getImageData(0, 0, texW, texH).data;
    scan(document); start();
  };
  mapImg.src = "master-globe-map.webp?v=2";

  function kind(img) { const s = (img.getAttribute("src") || "").split("?")[0]; const f = s.slice(s.lastIndexOf("/") + 1); return GEO[f] ? f : null; }

  function scan(root) {
    if (!tex) return;
    const imgs = root.querySelectorAll ? root.querySelectorAll("img") : [];
    for (const img of imgs) if (!img.dataset.globe && kind(img)) attach(img);
  }

  function makeStars(W, H, M, cx, cy, r, textTop, dpr) {
    const stars = [], n = Math.round((W * H) / (dpr * dpr) / 900);
    for (let k = 0, tries = 0; k < n && tries < n * 20; tries++) {
      const x = Math.random() * W, y = Math.random() * H, dx = x - cx, dy = y - cy;
      if (dx * dx + dy * dy < (r * 1.12) * (r * 1.12)) continue;                      // not on the globe
      if (y > textTop && x > M * 0.6 && x < W - M * 0.6 && y < H - M * 0.4) continue;  // not on the lettering
      const big = Math.random() < 0.12;
      stars.push({ x, y, s: (big ? 1.3 + Math.random() * 0.9 : 0.5 + Math.random() * 0.7) * dpr, p: Math.random() * 6.283, f: 0.6 + Math.random() * 1.8, big,
        c: Math.random() < 0.35 ? [255, 214, 140] : [255, 248, 235] }); k++;
    }
    return stars;
  }

  function attach(img) {
    img.dataset.globe = "1";
    const ready = () => {
      const w = img.clientWidth, h = img.clientHeight; if (!w || !h) { setTimeout(ready, 400); return; }
      const geo = GEO[kind(img)], dpr = Math.min(window.devicePixelRatio || 1, 3);
      const m = geo.stars ? Math.round(w * 0.42) : 0;                    // room around the logo for the stars
      const W = Math.round((w + 2 * m) * dpr), H = Math.round((h + 2 * m) * dpr), M = m * dpr;
      const cx = M + geo.cx * w * dpr, cy = M + geo.cy * w * dpr, r = geo.r * w * dpr;
      // the picture itself with the globe cut out: the lettering stays still
      const base = document.createElement("canvas"); base.width = W; base.height = H;
      const bg = base.getContext("2d"); bg.drawImage(img, M, M, w * dpr, h * dpr);
      bg.globalCompositeOperation = "destination-out"; bg.beginPath(); bg.arc(cx, cy, r - 0.5, 0, Math.PI * 2); bg.fill();
      // the turning inside is drawn small and scaled up; that keeps phones cool
      const ri = r * IN.r, icx = cx + IN.cx * r, icy = cy + IN.cy * r;
      const D = Math.max(24, Math.min(360, Math.round(2 * ri)));
      const sph = document.createElement("canvas"); sph.width = sph.height = D;
      const sg = sph.getContext("2d"), out = sg.createImageData(D, D);
      const lon = new Float32Array(D * D), ty = new Int32Array(D * D), shade = new Float32Array(D * D), fres = new Float32Array(D * D), alpha = new Uint8Array(D * D);
      for (let y = 0; y < D; y++) for (let x = 0; x < D; x++) {
        const i = y * D + x, u = (x + 0.5) / D * 2 - 1, v = (y + 0.5) / D * 2 - 1, q = u * u + v * v;
        if (q >= 1) continue;
        const z = Math.sqrt(1 - q);
        lon[i] = Math.atan2(u, z) / (2 * Math.PI) + 0.5;                   // 0..1 round the sphere
        ty[i] = Math.min(texH - 1, ((Math.asin(v) / Math.PI + 0.5) * texH) | 0);
        const lam = Math.max(0, u * -0.45 + v * -0.5 + z * 0.74); shade[i] = (0.28 + 1.05 * Math.pow(lam, 0.8)) * 1.2; fres[i] = Math.pow(1 - z, 3);   // lit from the top left; the far side falls into shadow
        alpha[i] = Math.round(255 * Math.min(1, (1 - Math.sqrt(q)) / 0.015));
      }
      const cv = document.createElement("canvas"); cv.width = W; cv.height = H; cv.className = "mglobe";
      cv.setAttribute("aria-hidden", "true");
      cv.style.cssText = "position:absolute;pointer-events:none;width:" + (w + 2 * m) + "px;height:" + (h + 2 * m) + "px;left:" + (img.offsetLeft - m) + "px;top:" + (img.offsetTop - m) + "px";
      const par = img.offsetParent || img.parentElement; if (par && getComputedStyle(par).position === "static") par.style.position = "relative";
      img.insertAdjacentElement("afterend", cv); img.style.visibility = "hidden";
      const stars = geo.stars ? makeStars(W, H, M, cx, cy, r, M + (geo.cy + geo.r + 0.04) * w * dpr, dpr) : [];
      const sparks = Array.from({ length: 70 }, () => ({ lo: Math.random() * 6.2832, la: (Math.random() - 0.5) * 2.4, s: 0.6 + Math.random() * 1.1, ph: Math.random() * 6.28, sp: 0.002 + Math.random() * 0.004 }));
      const it = { img, cv, g: cv.getContext("2d"), base, sph, sg, out, D, lon, ty, shade, fres, sparks, alpha, cx, cy, r, ri, icx, icy, W, H, M, m, stars, seen: true };
      if ("IntersectionObserver" in window) new IntersectionObserver((es) => { it.seen = es[0].isIntersecting; }).observe(cv);
      new ResizeObserver(() => { if (img.clientWidth !== w || img.clientHeight !== h) { cv.remove(); img.style.visibility = ""; items.splice(items.indexOf(it), 1); delete img.dataset.globe; attach(img); } }).observe(img);
      items.push(it); draw(it, performance.now());
    };
    if (img.complete && img.naturalWidth) ready(); else img.addEventListener("load", ready, { once: true });
  }

  function drawStars(it, now) {
    const g = it.g, t = now / 1000, { W, H, M } = it;
    for (const s of it.stars) {
      const tw = 0.5 + 0.5 * Math.sin(t * s.f + s.p), tw2 = tw * tw;
      const ex = Math.min(s.x, W - s.x, s.y, H - s.y), fade = M ? Math.min(1, ex / (M * 0.55)) : 1;   // the stars thin out towards the edge
      const a = (0.25 + 0.75 * tw2) * fade; if (a < 0.02) continue;
      const [cr, cg, cb] = s.c;
      g.fillStyle = "rgba(" + cr + "," + cg + "," + cb + "," + a.toFixed(3) + ")";
      g.beginPath(); g.arc(s.x, s.y, s.s * (0.75 + 0.35 * tw), 0, 6.283); g.fill();
      if (s.big && tw > 0.55) {                                            // a bright star flashes a small cross
        const len = s.s * 5 * (tw - 0.45), k = (tw - 0.55) / 0.45 * fade;
        g.strokeStyle = "rgba(" + cr + "," + cg + "," + cb + "," + (0.7 * k).toFixed(3) + ")"; g.lineWidth = Math.max(0.6, s.s * 0.45);
        g.beginPath(); g.moveTo(s.x - len, s.y); g.lineTo(s.x + len, s.y); g.moveTo(s.x, s.y - len); g.lineTo(s.x, s.y + len); g.stroke();
      }
    }
  }

  function draw(it, now) {
    const turn = ((now - T0) % TURN_MS + TURN_MS) % TURN_MS / TURN_MS;   // starts facing you, as in the picture
    const { D, lon, ty, shade, fres, alpha, out } = it, px = out.data;
    for (let i = 0, n = D * D; i < n; i++) {
      const o = i * 4;
      if (!alpha[i]) { px[o + 3] = 0; continue; }
      let u = lon[i] + turn; if (u >= 1) u -= 1;
      const t = (ty[i] * texW + Math.min(texW - 1, (u * texW) | 0)) * 4, sh = shade[i];
      const f = fres[i]; px[o] = Math.min(255, tex[t] * sh + f * 190); px[o + 1] = Math.min(255, tex[t + 1] * sh + f * 105); px[o + 2] = Math.min(255, tex[t + 2] * sh + f * 30); px[o + 3] = alpha[i];
    }
    it.sg.putImageData(out, 0, 0);
    { const sg = it.sg, Rr = D / 2;                                         // stars twinkle inside the ball and turn with it
      for (const st of it.sparks) {
        const ang = (st.lo / 6.2832 - turn - 0.5) * 6.2832, la = st.la, ca = Math.atan2(Math.sin(ang), Math.cos(ang)), depth = Math.cos(la) * Math.cos(ca); if (depth <= 0.08) continue;
        const tw = 0.5 + 0.5 * Math.sin(now * st.sp + st.ph); if (tw < 0.25) continue;
        const x = Rr + Rr * 0.93 * Math.cos(la) * Math.sin(ca), y = Rr - Rr * 0.93 * Math.sin(la), rr = st.s * (Rr / 85) * (0.6 + tw) * depth;
        sg.fillStyle = "rgba(255,244,214," + (0.35 + 0.65 * tw).toFixed(2) + ")"; sg.beginPath(); sg.arc(x, y, Math.max(0.5, rr), 0, 6.2832); sg.fill();
        if (tw > 0.82) { const L = rr * 2.8; sg.strokeStyle = "rgba(255,236,180," + ((tw - 0.82) * 4).toFixed(2) + ")"; sg.lineWidth = Math.max(0.5, rr * 0.5); sg.beginPath(); sg.moveTo(x - L, y); sg.lineTo(x + L, y); sg.moveTo(x, y - L); sg.lineTo(x, y + L); sg.stroke(); }
      } }
    place(it);
    const g = it.g; g.clearRect(0, 0, it.W, it.H);
    if (it.stars.length) drawStars(it, now);
    g.drawImage(it.base, 0, 0);
    g.imageSmoothingEnabled = true; g.imageSmoothingQuality = "high";
    g.drawImage(it.sph, it.icx - it.ri, it.icy - it.ri, it.ri * 2, it.ri * 2);
  }

  // follow the picture if the page moves it (menus folding, window resizing)
  function place(it) {
    const img = it.img, shown = !!img.offsetParent, L = (img.offsetLeft - it.m) + "px", T = (img.offsetTop - it.m) + "px", st = it.cv.style;
    if (st.display !== (shown ? "" : "none")) st.display = shown ? "" : "none";
    if (shown && (st.left !== L || st.top !== T)) { st.left = L; st.top = T; }
  }

  // the sign-in pages: stars shimmer across all the black space, behind everything
  const sky = { cv: null, g: null, stars: [], w: 0, h: 0, dpr: 1 };
  function skyStart() {
    if (!document.body || !document.body.classList.contains("mlogin") || sky.cv) return;
    const cv = document.createElement("canvas"); cv.className = "mstars mglobe"; cv.setAttribute("aria-hidden", "true");
    document.body.prepend(cv); sky.cv = cv; sky.g = cv.getContext("2d"); skySize(); addEventListener("resize", skySize); start();
  }
  function skySize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2), w = innerWidth, h = innerHeight;
    sky.cv.width = Math.round(w * dpr); sky.cv.height = Math.round(h * dpr); sky.w = w; sky.h = h; sky.dpr = dpr;
    const n = Math.round(w * h / 1500); sky.stars = [];
    for (let k = 0; k < n; k++) {
      const big = Math.random() < 0.07;
      sky.stars.push({ x: Math.random() * w * dpr, y: Math.random() * h * dpr, s: (big ? 1.2 + Math.random() * 0.9 : 0.35 + Math.random() * 0.75) * dpr, p: Math.random() * 6.283,
        f: 0.5 + Math.random() * 1.9, big, c: Math.random() < 0.33 ? [255, 214, 140] : [255, 248, 235], b: 0.35 + Math.random() * 0.65 });
    }
  }
  function skyDraw(now) {
    const g = sky.g, t = now / 1000; g.clearRect(0, 0, sky.cv.width, sky.cv.height);
    for (const s of sky.stars) {
      const tw = 0.5 + 0.5 * Math.sin(t * s.f + s.p), a = s.b * (0.2 + 0.8 * tw * tw), [cr, cg, cb] = s.c;
      g.fillStyle = "rgba(" + cr + "," + cg + "," + cb + "," + a.toFixed(3) + ")";
      g.beginPath(); g.arc(s.x, s.y, s.s * (0.75 + 0.35 * tw), 0, 6.283); g.fill();
      if (s.big && tw > 0.6) {
        const len = s.s * 5 * (tw - 0.5), k = (tw - 0.6) / 0.4;
        g.strokeStyle = "rgba(" + cr + "," + cg + "," + cb + "," + (0.7 * k * s.b).toFixed(3) + ")"; g.lineWidth = Math.max(0.6, s.s * 0.45);
        g.beginPath(); g.moveTo(s.x - len, s.y); g.lineTo(s.x + len, s.y); g.moveTo(s.x, s.y - len); g.lineTo(s.x, s.y + len); g.stroke();
      }
    }
  }

  function frame(now) {
    if (!items.length && !sky.cv) { running = false; return; }
    requestAnimationFrame(frame);
    if (document.hidden || now - last < FRAME_MS) return; last = now;
    if (sky.cv) skyDraw(now);
    for (const it of items) if (it.seen && it.cv.isConnected) draw(it, now);
  }
  function start() { if (!running) { running = true; requestAnimationFrame(frame); } }

  if (document.body) skyStart(); else document.addEventListener("DOMContentLoaded", skyStart);
  new MutationObserver((ms) => { for (const m of ms) for (const nd of m.addedNodes) if (nd.nodeType === 1 && !nd.classList.contains("mglobe")) { if (nd.tagName === "IMG" && !nd.dataset.globe && kind(nd) && tex) attach(nd); else scan(nd); } start(); })
    .observe(document.documentElement, { childList: true, subtree: true });
})();
