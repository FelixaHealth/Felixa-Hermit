# Hermit website

Built by `bash site/build_site.sh --master https://www.felixahealth.com/master OUT` (Railway runs it at start with `HERMIT_ROLE=website`).

- `pages/*.html` the pages. The first lines are comments for slug, title, description and which menu item is lit.
- `content/library.json` white papers, articles and guides. Add an entry and push. `status: "ready"` plus `file` (a path, for example `/assets/library/paper.pdf`) turns the button into **Read**. Put the PDF in `site/assets/library/`.
- `content/blog/<name>.html` one article per file, with `title`, `date` (YYYY-MM-DD), `tag`, `read` and `desc` comments on top. The file name is the address.
- `assets/hermit.css`, `assets/hermit.js` the shared look and behaviour. The floating globe and the access request form sit on every page.
- `hermit/app/` is the licensed app loader, built from `hermit-app/make_site.sh --strict`.
