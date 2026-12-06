/* The Felixa Master logo, alive: the galaxy globe turns slowly in 3D, swinging gently one way and back, so its golden lines flow across the sphere while the FELIXA MASTER lettering stays still.
   Works on every <img> that shows master-logo.png or master-dial.png (also ones added later, such as the side menu icons). The globe is master-globe.png,
   wrapped on a sphere and seen as through glass: the back half shows through, slightly darker. No animation when the device asks for reduced motion. */
(function () {
  "use strict";
  if (!window.HTMLCanvasElement || (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches)) return;
  // where the globe sits inside each picture (centre and radius, as fractions of the picture's width)
  const GEO = { "master-logo.png": { cx: 0.4990, cy: 0.3893, r: 0.3315 }, "master-dial.png": { cx: 0.5, cy: 0.5, r: 0.5 } };
  const SWING_MS = 18000;         // one slow swing there and back
  const SWING = 0.62;             // how far it turns each way (about 35 degrees)
  const FRAME_MS = 1000 / 30;     // at most 30 frames a second
  const items = [];
  let tex = null, texW = 0, texH = 0, running = false, last = 0;

  const texImg = new Image();
  texImg.onload = () => {
    const c = document.createElement("canvas"); texW = c.width = texImg.naturalWidth; texH = c.height = texImg.naturalHeight;
    const g = c.getContext("2d"); g.drawImage(texImg, 0, 0); tex = g.getImageData(0, 0, texW, texH).data;
    scan(document); start();
  };
  texImg.src = "/master-globe.png";

  function kind(img) { const s = (img.getAttribute("src") || "").split("?")[0]; const f = s.slice(s.lastIndexOf("/") + 1); return GEO[f] ? f : null; }

  function scan(root) {
    if (!tex) return;
    const imgs = root.querySelectorAll ? root.querySelectorAll("img") : [];
    for (const img of imgs) if (!img.dataset.globe && kind(img)) attach(img);
  }

  function attach(img) {
    img.dataset.globe = "1";
    const ready = () => {
      const w = img.clientWidth, h = img.clientHeight; if (!w || !h) { setTimeout(ready, 400); return; }
      const geo = GEO[kind(img)], dpr = Math.min(window.devicePixelRatio || 1, 3);
      // the picture itself with the globe cut out: the lettering and anything outside the sphere stay still
      const W = Math.round(w * dpr), H = Math.round(h * dpr);
      const base = document.createElement("canvas"); base.width = W; base.height = H;
      const bg = base.getContext("2d"); bg.drawImage(img, 0, 0, W, H);
      const cx = geo.cx * W, cy = geo.cy * W, r = geo.r * W;
      bg.globalCompositeOperation = "destination-out"; bg.beginPath(); bg.arc(cx, cy, r - 0.5, 0, Math.PI * 2); bg.fill();
      // the turning sphere is drawn small and scaled up; that keeps phones cool
      const D = Math.max(24, Math.min(320, Math.round(2 * r)));
      const sph = document.createElement("canvas"); sph.width = sph.height = D;
      const sg = sph.getContext("2d"), out = sg.createImageData(D, D);
      const nx = new Float32Array(D * D), ny = new Float32Array(D * D), nz = new Float32Array(D * D), inside = new Uint8Array(D * D), edge = new Float32Array(D * D);
      for (let y = 0; y < D; y++) for (let x = 0; x < D; x++) {
        const i = y * D + x, u = (x + 0.5) / D * 2 - 1, v = (y + 0.5) / D * 2 - 1, q = u * u + v * v;
        if (q < 1) { inside[i] = 1; nx[i] = u; ny[i] = v; nz[i] = Math.sqrt(1 - q); edge[i] = Math.min(1, (1 - Math.sqrt(q)) / 0.07); }
      }
      const cv = document.createElement("canvas"); cv.width = W; cv.height = H; cv.className = "mglobe";
      cv.setAttribute("aria-hidden", "true");
      cv.style.cssText = "position:absolute;pointer-events:none;width:" + w + "px;height:" + h + "px;left:" + img.offsetLeft + "px;top:" + img.offsetTop + "px";
      const par = img.offsetParent || img.parentElement; if (par && getComputedStyle(par).position === "static") par.style.position = "relative";
      img.insertAdjacentElement("afterend", cv); img.style.visibility = "hidden";
      const it = { img, cv, g: cv.getContext("2d"), base, sph, sg, out, D, nx, ny, nz, inside, edge, cx, cy, r, W, H, seen: true };
      if ("IntersectionObserver" in window) new IntersectionObserver((es) => { it.seen = es[0].isIntersecting; }).observe(cv);
      new ResizeObserver(() => { if (img.clientWidth !== w || img.clientHeight !== h) { cv.remove(); img.style.visibility = ""; items.splice(items.indexOf(it), 1); delete img.dataset.globe; attach(img); } }).observe(img);
      items.push(it); draw(it, performance.now());
    };
    if (img.complete && img.naturalWidth) ready(); else img.addEventListener("load", ready, { once: true });
  }

  function draw(it, now) {
    const a = SWING * Math.sin((now % SWING_MS) / SWING_MS * Math.PI * 2), ca = Math.cos(a), sa = Math.sin(a);
    const { D, nx, ny, nz, inside, edge, out } = it, px = out.data;
    for (let i = 0, n = D * D; i < n; i++) {
      const o = i * 4;
      if (!inside[i]) { px[o + 3] = 0; continue; }
      const x2 = nx[i] * ca + nz[i] * sa, z2 = nz[i] * ca - nx[i] * sa;   // turn around the upright axis
      const tx = Math.min(texW - 1, ((x2 + 1) / 2 * texW) | 0), ty = Math.min(texH - 1, ((ny[i] + 1) / 2 * texH) | 0);
      const t = (ty * texW + tx) * 4, shade = 0.72 + 0.28 * (z2 + 1) / 2;    // the far side is a little darker
      px[o] = tex[t] * shade; px[o + 1] = tex[t + 1] * shade; px[o + 2] = tex[t + 2] * shade; px[o + 3] = tex[t + 3] * edge[i];
    }
    it.sg.putImageData(out, 0, 0);
    place(it);
    const g = it.g; g.clearRect(0, 0, it.W, it.H); g.drawImage(it.base, 0, 0);
    g.imageSmoothingEnabled = true; g.imageSmoothingQuality = "high";
    g.drawImage(it.sph, it.cx - it.r, it.cy - it.r, it.r * 2, it.r * 2);
  }

  // follow the picture if the page moves it (menus folding, window resizing)
  function place(it) {
    const img = it.img, shown = !!img.offsetParent, L = img.offsetLeft + "px", T = img.offsetTop + "px", st = it.cv.style;
    if (st.display !== (shown ? "" : "none")) st.display = shown ? "" : "none";
    if (shown && (st.left !== L || st.top !== T)) { st.left = L; st.top = T; }
  }

  function frame(now) {
    if (!items.length) { running = false; return; }
    requestAnimationFrame(frame);
    if (document.hidden || now - last < FRAME_MS) return; last = now;
    for (const it of items) if (it.seen && it.cv.isConnected) draw(it, now);
  }
  function start() { if (!running) { running = true; requestAnimationFrame(frame); } }

  new MutationObserver((ms) => { for (const m of ms) for (const nd of m.addedNodes) if (nd.nodeType === 1) { if (nd.tagName === "IMG" && !nd.dataset.globe && kind(nd) && tex) attach(nd); else scan(nd); } start(); })
    .observe(document.documentElement, { childList: true, subtree: true });
})();
