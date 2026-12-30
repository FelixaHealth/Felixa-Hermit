/* A sky of slowly shimmering stars behind the welcome picture of /phantom/, over the whole first screen. Still for people who ask for less motion. */
(function () {
  "use strict";
  var sec = document.getElementById("phx-intro"); if (!sec) return;
  var cv = sec.querySelector(".phx-sky"); if (!cv || !cv.getContext) return;
  var cx = cv.getContext("2d"), stars = [], W = 0, H = 0, dpr = 1, raf = 0, live = true;
  var still = false; try { still = window.matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (e) {}
  function build() {
    var r = sec.getBoundingClientRect(); dpr = Math.min(window.devicePixelRatio || 1, 2); W = Math.max(1, r.width); H = Math.max(1, r.height);
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); cv.style.width = W + "px"; cv.style.height = H + "px";
    var n = Math.min(520, Math.round(W * H / 5200)); stars = [];
    for (var i = 0; i < n; i++) { var big = Math.random() < 0.08; stars.push({ x: Math.random() * W, y: Math.random() * H, r: big ? 1.5 + Math.random() * 0.9 : 0.5 + Math.random() * 0.8, p: Math.random() * 6.283, s: 0.5 + Math.random() * 1.6, g: Math.random() < 0.45 }); }
    draw(0);
  }
  function draw(t) {
    cx.setTransform(dpr, 0, 0, dpr, 0, 0); cx.clearRect(0, 0, W, H);
    for (var i = 0; i < stars.length; i++) {
      var s = stars[i], a = still ? 0.55 : 0.18 + 0.82 * (0.5 + 0.5 * Math.sin(t * 0.001 * s.s + s.p));
      cx.globalAlpha = a * (s.r > 1.4 ? 1 : 0.8); cx.fillStyle = s.g ? "#FFE08A" : "#F4F7EE";
      cx.beginPath(); cx.arc(s.x, s.y, s.r, 0, 6.283); cx.fill();
      if (s.r > 1.4) { cx.globalAlpha = a * 0.5; cx.fillRect(s.x - s.r * 3, s.y - 0.4, s.r * 6, 0.8); cx.fillRect(s.x - 0.4, s.y - s.r * 3, 0.8, s.r * 6); }
    }
  }
  var last = 0;
  function loop(t) { raf = 0; if (!live || document.hidden) return; if (t - last > 40) { last = t; draw(t); } raf = requestAnimationFrame(loop); }
  function start() { if (still || raf || !live) return; raf = requestAnimationFrame(loop); }
  if ("IntersectionObserver" in window) new IntersectionObserver(function (es) { live = es[0].isIntersecting; if (live) start(); }, { threshold: 0 }).observe(sec);
  document.addEventListener("visibilitychange", start);
  var rt = 0; window.addEventListener("resize", function () { clearTimeout(rt); rt = setTimeout(build, 150); });
  build(); start();
})();
