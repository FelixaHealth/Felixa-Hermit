/* The thinking state of Hermit: the key turns while a line of cipher settles into the words. HKey.think("Reading the chat") gives the element; put it where the answer will appear. */
window.HKey = (() => {
  const GL = "01ABCDEF23456789#$%&*+=<>/?!@;:~^", rnd = () => GL[Math.floor(Math.random() * GL.length)];
  const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  function think(text) {
    const root = document.createElement("div"); root.className = "hk-think"; root.setAttribute("role", "status");
    const key = document.createElement("span"); key.className = "hk-key"; key.setAttribute("aria-hidden", "true");
    const cap = document.createElement("span"); cap.className = "hk-cap"; cap.textContent = text; root.append(key, cap);
    if (still()) return root;
    let t0 = Date.now(), timer = setInterval(() => {                       // the words come out of the cipher, then it starts again
      if (!root.isConnected && Date.now() - t0 > 400) { clearInterval(timer); return; }
      const k = Math.floor((Date.now() - t0) / 90) % (text.length + 14);
      cap.replaceChildren(...[...text].map((ch, i) => { if (ch === " " || i < k) return document.createTextNode(ch); const s = document.createElement("span"); s.className = "hk-x"; s.textContent = rnd(); return s; }));
    }, 90);
    return root;
  }
  return { think };
})();
