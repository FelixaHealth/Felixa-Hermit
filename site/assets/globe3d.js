/* The Felixa galaxy globe: a ball that turns slowly around its own axis, with stars that twinkle inside it. Transparent outside the ball. */
(function () {
  "use strict";
  var cvs = [].slice.call(document.querySelectorAll("canvas.g3d")); if (!cvs.length) return;
  var reduce = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  var TURN_MS = 90000, FRAME = 1000 / 30, tex = null, TW = 0, TH = 0, items = [], running = false, last = 0;
  var img = new Image(); img.onload = function () {
    var c = document.createElement("canvas"); TW = c.width = img.naturalWidth; TH = c.height = img.naturalHeight;
    var g = c.getContext("2d"); g.drawImage(img, 0, 0); tex = g.getImageData(0, 0, TW, TH).data;
    cvs.forEach(setup); if (reduce) items.forEach(function (it) { draw(it, 0); }); else go();
  }; img.src = "/assets/galaxy-tex.webp";

  function setup(cv) {
    var D = cv.width = cv.height = Math.min(240, Math.round((cv.clientWidth || 80) * Math.min(window.devicePixelRatio || 1, 2)));
    var g = cv.getContext("2d"), R = D / 2, n = D * D, lon = new Float32Array(n), vi = new Uint16Array(n), sh = new Float32Array(n), al = new Uint8Array(n);
    for (var y = 0; y < D; y++) for (var x = 0; x < D; x++) {
      var nx = (x + .5 - R) / R, ny = (y + .5 - R) / R, r2 = nx * nx + ny * ny, i = y * D + x; if (r2 >= 1) { al[i] = 0; continue; }
      var nz = Math.sqrt(1 - r2); lon[i] = Math.atan2(nx, nz) / (2 * Math.PI); vi[i] = Math.min(TH - 1, Math.max(0, ((.5 - Math.asin(-ny) / Math.PI) * TH) | 0));
      sh[i] = .5 + .5 * Math.pow(nz, .55); var r = Math.sqrt(r2); al[i] = r > .93 ? Math.max(0, Math.round(255 * (1 - r) / .07)) : 255;
    }
    var stars = []; for (var k = 0; k < 70; k++) stars.push({ lo: Math.random() * 6.2832, la: (Math.random() - .5) * 2.4, s: .6 + Math.random() * 1.1, ph: Math.random() * 6.28, sp: .002 + Math.random() * .004 });
    items.push({ cv: cv, g: g, D: D, R: R, lon: lon, vi: vi, sh: sh, al: al, out: g.createImageData(D, D), stars: stars, seen: true });
  }
  function draw(it, now) {
    var D = it.D, R = it.R, px = it.out.data, turn = (now % TURN_MS) / TURN_MS, g = it.g;
    for (var i = 0, n = D * D; i < n; i++) {
      var o = i * 4, a = it.al[i]; if (!a) { px[o + 3] = 0; continue; }
      var u = it.lon[i] + .25 - turn; u -= Math.floor(u); var t = (it.vi[i] * TW + Math.min(TW - 1, (u * TW) | 0)) * 4, s = it.sh[i] * 1.25;
      px[o] = Math.min(255, tex[t] * s); px[o + 1] = Math.min(255, tex[t + 1] * s); px[o + 2] = Math.min(255, tex[t + 2] * s); px[o + 3] = a;
    }
    g.putImageData(it.out, 0, 0);
    for (var j = 0; j < it.stars.length; j++) {
      var st = it.stars[j], ls = st.lo - Math.PI / 2 + turn * 6.2832; ls = Math.atan2(Math.sin(ls), Math.cos(ls));
      var depth = Math.cos(st.la) * Math.cos(ls); if (depth <= .08) continue;
      var tw = .5 + .5 * Math.sin(now * st.sp + st.ph); if (tw < .25) continue;
      var x = R + R * .93 * Math.cos(st.la) * Math.sin(ls), y = R - R * .93 * Math.sin(st.la), rr = st.s * (R / 85) * (.6 + tw) * depth;
      g.fillStyle = "rgba(255,244,214," + (.35 + .65 * tw).toFixed(2) + ")"; g.beginPath(); g.arc(x, y, Math.max(.5, rr), 0, 6.2832); g.fill();
      if (tw > .82) { var L = rr * 2.8; g.strokeStyle = "rgba(255,236,180," + ((tw - .82) * 4).toFixed(2) + ")"; g.lineWidth = Math.max(.5, rr * .5); g.beginPath(); g.moveTo(x - L, y); g.lineTo(x + L, y); g.moveTo(x, y - L); g.lineTo(x, y + L); g.stroke(); }
    }
    var gl = g.createRadialGradient(R * .62, R * .55, 0, R * .62, R * .55, R * .62); gl.addColorStop(0, "rgba(255,240,210,.22)"); gl.addColorStop(1, "rgba(255,240,210,0)");
    g.save(); g.beginPath(); g.arc(R, R, R * .95, 0, 6.2832); g.clip(); g.fillStyle = gl; g.fillRect(0, 0, D, D); g.restore();
    g.lineWidth = Math.max(1, R * .03); g.strokeStyle = "rgba(255,190,90,.55)"; g.beginPath(); g.arc(R, R, R * .95, 0, 6.2832); g.stroke();
  }
  function go() { if (running) return; running = true; requestAnimationFrame(frame); }
  function frame(now) { requestAnimationFrame(frame); if (document.hidden || now - last < FRAME) return; last = now; items.forEach(function (it) { if (it.seen) draw(it, now); }); }
  if ("IntersectionObserver" in window) { var io = new IntersectionObserver(function (es) { es.forEach(function (e) { items.forEach(function (it) { if (it.cv === e.target) it.seen = e.isIntersecting; }); }); }); cvs.forEach(function (c) { io.observe(c); }); }
})();
