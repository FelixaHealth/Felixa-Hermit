# Working in this repository

## Save GitHub Actions minutes
CI minutes are limited. Every session, whether it works on its own or beside others, follows these rules:

1. Run the tests that touch your change on your own machine first. Push when they pass.
2. Collect small edits into one commit and push once, instead of pushing after every edit.
3. Keep one open pull request per piece of work. A second push to the same branch cancels the older CI run (see `.github/workflows/ci.yml`).
4. Re-run a failed job once at most. When a job never starts (a billing or spending-limit message), nothing in the code is wrong: tell the owner and stop pushing.
5. Edits to Markdown files and `docs/` skip CI on purpose. Keep documentation changes in their own commits.
