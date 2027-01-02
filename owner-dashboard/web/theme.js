/* Bright or dark: read the saved choice before the page first draws, so a dark page never flashes bright. The switch itself is in the menu. */
(function () { var d = false; try { d = localStorage.getItem("mx.dark") === "1"; } catch (e) { /* bright */ } var c = document.documentElement.classList; c.add(d ? "mx-dark" : "mx-bright"); })();
