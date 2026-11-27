# Felixa Hermit app

A single-file version of the Hermit app: open `index.html` in a browser.

It holds the Stage charts (FEM, TEM, DEM), Traction pages, Pattern Map with Pre-toxic and Toxic patterns, Profiles, Radar, and the manuals. All data in it is sample data.

## Gold and black look (switch)

The **Gold** button in the sidebar footer switches the app to the Hermit Master look: black page, gold line and gold highlights in the charts. It is on by default; pressing it switches to the plain look, and the choice is remembered in the browser (`localStorage` key `hermit.look`, value `plain` or `gold`). With the switch off the app is pixel-identical to the plain look before this change.

How it works: the chart colours (cyan and navy) are CSS variables `--fx*` set in `:root`; the switch adds the class `hm` to `<html>`, and one `<style id="hm-theme">` block (all rules start with `html.hm`) sets the gold values and the dark page colours. The Profiles page is its own document, so the switch gives it the same palette through its dark theme. A small helper adds dark text to pastel pills so they stay readable. The radar keeps its teal colours. The Behaviour Patterns table (Appendix) and the printed manuals are not themed.
