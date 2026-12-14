/* The first screen of /phantom/: a welcome video (12 s) that goes on into a quiet loop. The "Start" button is part of the picture, so a real link is laid over it.
   Two sizes: a wide one for landscape screens and a tall, cropped one for phones held upright. The loop is fetched only after the intro has begun.
   Nothing plays for people who ask for less motion or for saved data: they see the still picture and the same Start link. */
(function () {
  "use strict";
  var sec = document.getElementById("phx-intro"); if (!sec) return;
  var stage = sec.querySelector(".phx-stage"), vin = sec.querySelector(".phx-in"), vloop = sec.querySelector(".phx-loop"), go = sec.querySelector(".phx-start");
  /* where the Start button sits in each picture (fractions of the picture), and the picture's own size */
  var V = {
    d: { w: 1280, h: 800, fit: "contain", box: [0.417, 0.85, 0.582, 0.921] },
    m: { w: 704, h: 1024, fit: "cover", box: [0.308, 0.851, 0.692, 0.922] }
  };
  var kind = "", still = false, started = false;
  try { still = window.matchMedia("(prefers-reduced-motion: reduce)").matches || !!(navigator.connection && navigator.connection.saveData); } catch (e) {}
  function pick() { return (window.matchMedia("(max-aspect-ratio: 1/1)").matches || window.innerWidth <= 760) ? "m" : "d"; }
  function fit() { sec.style.setProperty("--nav-h", Math.round(stage.getBoundingClientRect().top + window.pageYOffset) + "px"); }
  function place() {
    fit();
    if (kind === "m" && pt) { var W0 = stage.clientWidth, H0 = stage.clientHeight, cw = Math.min(1.35 * W0, H0 * 540 / 906), ch = cw * 906 / 540;
      pt.cv.style.cssText = "position:absolute;z-index:1;width:" + cw + "px;height:" + ch + "px;left:" + (W0 - cw) / 2 + "px;top:" + (H0 - ch) / 2 + "px";
      go.style.left = ((W0 - cw) / 2 + cw * 0.302) + "px"; go.style.top = ((H0 - ch) / 2 + ch * 0.784) + "px"; go.style.width = cw * 0.396 + "px"; go.style.height = ch * 0.064 + "px"; return; }
    var v = V[kind]; if (!v) return; var W = stage.clientWidth, H = stage.clientHeight;
    if (kind === "m") { v.fit = "contain"; sec.setAttribute("data-fit", v.fit); }   /* wide stage (tablet upright): show the whole picture, no cropping */
    var s = v.fit === "cover" ? Math.max(W / v.w, H / v.h) : Math.min(W / v.w, H / v.h), w = v.w * s, h = v.h * s, ox = (W - w) / 2, oy = (H - h) / 2;
    var x0 = ox + v.box[0] * w, y0 = oy + v.box[1] * h, x1 = ox + v.box[2] * w, y1 = oy + v.box[3] * h, cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, bw = Math.max(x1 - x0, 48), bh = Math.max(y1 - y0, 44);
    go.style.left = (cx - bw / 2) + "px"; go.style.top = (cy - bh / 2) + "px"; go.style.width = bw + "px"; go.style.height = bh + "px";
  }
  function src(name) { return "/assets/phantom-" + name + "-" + kind + ".mp4"; }
  /* upright screens: the app's own portrait layout, drawn live (assets/phantom-welcome-portrait.js); nothing is cropped */
  var pt = null;
  function portraitOn() {
    if (!window.PhantomPortrait) return false;
    if (!pt) {
      var cv = document.createElement("canvas"), fr = document.createElement("video"), im = function (n) { var i = new Image(); i.src = "/assets/phantom-welcome-" + n + ".png"; return i; };
      fr.muted = true; fr.loop = true; fr.playsInline = true; fr.setAttribute("playsinline", ""); fr.setAttribute("muted", ""); fr.preload = "auto"; fr.src = "/assets/phantom-welcome-frog.mp4";
      cv.setAttribute("aria-hidden", "true"); stage.appendChild(cv);
      pt = { cv: cv, frog: fr, matte: im("matte"), copy: im("copy"), ui: im("ui") };
    }
    pt.cv.hidden = false; return true;
  }
  function portraitOff() { if (pt) { window.PhantomPortrait.stop(); pt.cv.hidden = true; } }
  function setup() {
    var k = pick(); if (k === kind) { place(); return; }
    if (k === "m" && portraitOn()) {
      kind = k; sec.setAttribute("data-kind", "m"); sec.setAttribute("data-fit", "contain");
      vin.pause(); vin.hidden = true; vloop.pause(); vloop.hidden = true; stage.style.backgroundImage = "none";
      go.classList.toggle("on", still);
      var run = function () { place(); window.PhantomPortrait.start({ canvas: pt.cv, frog: pt.frog, matte: pt.matte, copy: pt.copy, ui: pt.ui, start: { set hidden(h) { go.classList.toggle("on", !h); } } }, { still: still }); };
      run(); return;
    }
    portraitOff();
    kind = k; sec.setAttribute("data-kind", k); sec.setAttribute("data-fit", V[k].fit);
    var poster = "/assets/phantom-intro-poster-" + k + ".webp"; vin.poster = poster; vloop.removeAttribute("poster");
    stage.style.backgroundImage = "url(" + poster + ")";                      /* the still picture shows at once and behind the video */
    go.classList.toggle("on", still); place(); if (still) return;                    /* the Start link works once the button is in the picture */
    started = false; vloop.removeAttribute("src"); vloop.hidden = false; vin.hidden = false;
    vin.src = src("intro"); vin.load(); var p = vin.play(); if (p && p.catch) p.catch(function () {});
  }
  vin.addEventListener("timeupdate", function () { if (!still && vin.currentTime >= 4) go.classList.add("on"); });
  vin.addEventListener("playing", function () { started = true; stage.style.backgroundImage = "none"; if (!vloop.getAttribute("src")) setTimeout(function () { if (!vloop.getAttribute("src")) { vloop.src = src("loop"); vloop.load(); } }, 2500); });
  vin.addEventListener("ended", function () { if (!vloop.getAttribute("src")) { vloop.src = src("loop"); vloop.load(); } var p = vloop.play(); if (p && p.catch) p.catch(function () {}); });
  vloop.addEventListener("playing", function () { vin.hidden = true; go.classList.add("on"); });
  document.addEventListener("visibilitychange", function () { if (document.hidden || still) return; var a = vin.hidden ? vloop : vin; if (a.getAttribute("src") && a.paused) { var p = a.play(); if (p && p.catch) p.catch(function () {}); } });
  window.addEventListener("resize", setup);
  window.addEventListener("orientationchange", setup);
  setup();
})();
