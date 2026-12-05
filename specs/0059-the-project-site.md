# 0059 — The project site

Status: **agreed in conversation 2026-12-04.** Board entry **11.43**, outside the
lanes: it changes no component.

**Amended 2026-12-05:** the site's pages are no longer specified here. Since
that day they are written with the maintainer over a local preview and need no
spec (see "Workflow" in `AGENTS.md`), so Part 2's page table and Part 5's guide
pages describe the site as first built, not as it is. The Guide is gone: Home
is now one page, `site/src/content/home.md`, and the tool reference is "For
agents". The machinery this spec decides — publishing from the `site` branch,
the generated reference, the checks — still stands.

The one-line summary:

> **One site, at https://marlon-sousa.com/screen-readers-mcp/, documents
> everything the server and the NVDA bridge offer, written for the person who
> installs and uses them, and it is published when a person decides to, by
> pushing to a branch.**

## Part 1 — decisions, agreed in conversation on 2026-12-04

1. **The site is built from this repository** by Astro, in `site/`, adapted
   from the site of the maintainer's snapfit-rs project, whose structure and
   accessibility checks it reuses.
2. **It has one edition and no versions.** Nothing is archived.
3. **It is published by pushing to the `site` branch.** A workflow builds the
   site from the commit pushed there and deploys it to GitHub Pages. Merging
   to main publishes nothing and neither does a release, so the site is worked
   on independently of releases, and a person decides when it goes out:
   `git push origin main:site`, or the workflow's Run button, which does the
   same for main.
4. **GitHub Pages deploys from a workflow, with HTTPS enforced.** Both settings
   were made on 2026-12-04. The account's custom domain gives the address. The
   `github-pages` environment admits deployments only from the branches its
   policy lists, which was `main` alone; `site` was added to it with this entry.
5. **The site documents what is offered, organised around the reader.**
   - **Home**, from the root README.
   - **Get started**: installing the server and the NVDA add-on, registering
     the server with an MCP client, a first session.
   - **Guide**: one page per idea a user needs.
   - **Tool reference**: every MCP tool and resource, **generated from the
     server binary**, so it cannot drift from what the server offers.
   - **NVDA**: the add-on's README, embedded as it is, because the same file
     is the Help NVDA shows in its Add-on Manager and must stay standalone.
   - **Security**, from `SECURITY.md`.
   - **Downloads**: the `0.1.0-alpha.1` release of the server and of the NVDA
     add-on, and nothing else yet.
6. **The VoiceOver bridge is not mentioned anywhere on the site** — not as a
   page, a link or a sentence — until the maintainer decides it is good enough
   for a first version. The build fails if any published page contains the
   word, and the user-facing READMEs and `SECURITY.md` stop mentioning it.
7. **The READMEs stay written for the user**, and contributor material
   (CONTRIBUTING, AGENTS, `specs/`, `docs/`, ROADMAP) is left off the site,
   linked once from the footer as "Contributing, on GitHub".

## Part 2 — the pages

| Path | Title | Source |
|---|---|---|
| `/` | screen-readers-mcp | Root `README.md`, without its "More reading" section, which the navigation replaces |
| `/get-started/` | Get started | `site/src/content/guide/get-started.md` |
| `/guide/` | Guide | the list of guide pages, each with its description |
| `/guide/<page>/` | one per guide page | `site/src/content/guide/*.md`, ordered by an `order` front-matter field |
| `/tools/` | Tool reference | generated: every tool, its description and its parameters |
| `/resources/` | Resources | generated: every resource and resource template, with its description |
| `/server/` | The server | `server/README.md` |
| `/nvda/` | The NVDA add-on | `bridges/nvda/README.md` |
| `/security/` | Security | `SECURITY.md` |
| `/downloads/` | Downloads | `site/src/data/releases.json` |
| `/404.html` | Not found | — |

Every page is also published as plain Markdown beside it (`index.md`), and
`/llms.txt` lists them, so an agent can read the site without parsing HTML.

**Links.** A README link to a file the site publishes becomes a link to that
page; any other link into the repository becomes a link to the file on GitHub,
at `main`. A link to a heading keeps its fragment. A guide page links to another
page of the site by its path from the site's root, such as `/guide/remote/`,
which is put under the base path; `npm run pages` then proves it exists.

**What a README loses.** Any section whose heading starts with "Contributing",
and "More reading". Everything else, the license section included, is kept, and
its links go to GitHub.

**Navigation.** One `<nav>` landmark lists the sections in the order of the
table; the current page is marked with `aria-current="page"`. Each page has
exactly one `<h1>` and a skip link to `<main>`.

**Diagrams.** Mermaid blocks render as SVG in the browser, with the block's
`accTitle` and `accDescr` as the SVG's accessible name and description, as
every diagram in this repository already carries them.

## Part 3 — the generated reference

`site/scripts/surface.mjs` starts the server as an MCP client would — the binary
named by `SCREENREADER_MCP_BIN`, or one it builds with `go build` into a
temporary directory — and over stdio sends `initialize`, `tools/list`,
`resources/list` and `resources/templates/list`. It writes what came back to
`site/src/data/surface.json`, which is generated and not committed. It never
connects to a reader: the tool list is a constant of the build, and no tool is
called.

The tool reference groups the tools as the root README does — finding and
connecting, acting, listening, reading the whole document, asking the reader
about itself, the log, talking to the person — and a tool the server offers that
no group names fails the build, so a new tool cannot be left out silently. A
tool's section is its name, what it needs (the feature its description names,
or none), its description as the server gives it, and a list of its parameters:
name, type, whether it is required, its limits and its description. A list
rather than a table, because the descriptions run to a paragraph and a table
cell that long is hard to read with a screen reader. A resource's section is
its URI, its name, its type and its description.

## Part 4 — checks

`npm run verify` in `site/` runs, stopping at the first failure:

1. `npm test` — unit tests of the README rewriting and the link mapping.
2. `npm run check` — Astro and TypeScript.
3. `npm run contrast` — WCAG 2.1 AA contrast of every colour pair, light and
   dark.
4. `npm run build:strict` — a production build that fails on any error output.
5. `npm run pages` — every page of Part 2 was built, each has one `<h1>` and a
   non-empty `<main>`, every internal link and fragment resolves, and **no page
   contains "VoiceOver"**, in any case.
6. `npm run a11y` — axe on every page, light and dark, after diagrams render.
7. `npm run layout` — no horizontal overflow at 360, 390, 768 and 1280 pixels.

`npm run verify` starts with `npm run surface`, Part 3. `uv run poe site` runs
`npm ci` and `npm run verify`, through `scripts/site.py`. It is **not** part of
`poe dev`, so nobody without Node pays for it. CI gains a job named **`site`**,
which builds the server binary for step 5's input and runs the same; it joins
the required checks only after it has been green on main.

## Part 5 — class/file layout

All paths under `site/` unless they begin with `.github/` or name a repository
file.

| File | Role | Collaborators |
|---|---|---|
| `package.json`, `package-lock.json`, `astro.config.mjs`, `tsconfig.json` | the Node project: pinned dependencies and the scripts of Part 4 | — |
| `site.config.mjs` | the site URL, the base path, the repository root and the GitHub URL links are rewritten against, and the functions that build a page's address | read by Astro and every library below |
| `.gitignore` | `node_modules/`, `dist/`, `.astro/` and the generated `src/data/surface.json`; and `src/lib/` and `src/pages/downloads/` back in, which the root file's Python `lib/` and `downloads/` rules would hide | — |
| `.gitignore` (root) | loses the Python template's mkdocs `/site` line, which hid this directory | — |
| `src/lib/sources.ts` | which repository file is which page (Part 2's table) | used by `links.ts`, `guide.ts` and the renderers |
| `src/lib/links.ts` | rewrites a Markdown link: a published file to its page, a site path under the base, any other repository path to GitHub | used by `render.ts` and `markdown.ts`; tested |
| `src/lib/readme-strip.mjs`, `src/lib/readme.ts` | reads a README and removes the sections Part 2 names | used by the pages; tested |
| `src/lib/text.ts` | reads a file with its line endings normalised | used by the readers above |
| `src/lib/render.ts` | Markdown to HTML: GitHub-flavoured Markdown, link rewriting, heading anchors, syntax highlighting, Mermaid blocks left for the browser | used by every page |
| `src/lib/rehype.ts` | turns a Mermaid block into a captioned figure and refuses one without `accTitle` and `accDescr`; names code blocks and tables for a screen reader | used by `render.ts` |
| `src/lib/markdown.ts` | a page's Markdown copy, with every link made absolute | used by every `index.md.ts` |
| `src/lib/surface.ts` | loads `src/data/surface.json`, groups the tools, and writes the reference pages as Markdown | used by `tools/` and `resources/` |
| `src/lib/guide.ts` | lists the guide pages from `src/content/guide/`, in their `order`, from their front matter | used by the guide pages and `llms.txt` |
| `src/lib/releases.ts` | writes Downloads from `src/data/releases.json` | used by `downloads/` |
| `src/layouts/Base.astro` | the page shell: skip link, header, navigation, `<main>`, footer, theme colours | used by every page |
| `src/pages/index.astro`, `index.md.ts` | Home | `readme.ts`, `render.ts` |
| `src/pages/get-started/`, `src/pages/guide/`, `src/pages/guide/[page]/` (`index.astro`, `index.md.ts`) | Get started, the guide list and each guide page, with previous and next links | `guide.ts`, `render.ts` |
| `src/pages/tools/`, `src/pages/resources/` (`index.astro`, `index.md.ts`) | the reference | `surface.ts` |
| `src/pages/server/`, `nvda/`, `security/` (`index.astro`, `index.md.ts`) | the embedded READMEs | `readme.ts`, `render.ts` |
| `src/pages/downloads/` (`index.astro`, `index.md.ts`) | Downloads | `releases.ts` |
| `src/pages/llms.txt.ts`, `src/pages/404.astro` | the agent index and the not-found page | — |
| `src/scripts/diagrams.ts` | renders Mermaid in the browser | loaded by `Base.astro` |
| `src/styles/tokens.css`, `global.css` | colours (light and dark) and type | checked by `contrast.mjs` |
| `src/content/guide/*.md` | the guide pages, written for users | — |
| `src/data/releases.json` | the releases Downloads lists: component, version, tag, date, protocol version, asset names | hand-maintained |
| `public/favicon.svg` | the icon | — |
| `scripts/surface.mjs` | Part 3 | writes `src/data/surface.json` |
| `scripts/test.mjs`, `build-strict.mjs`, `contrast.mjs`, `pages.mjs`, `a11y.mjs`, `layout.mjs`, `serve.mjs` | the checks of Part 4, and the local server the browser checks use | — |
| `README.md` | how to build, check and publish the site, for contributors | — |
| `scripts/site.py` (repository) | `poe site`: `npm ci`, then `npm run verify` | — |
| `.github/workflows/site.yml` | on push to `site` or a manual run: builds the site, runs every check, deploys to Pages | — |
| `.github/workflows/ci.yml` | gains the `site` job | — |
| `pyproject.toml` (root) | gains the `site` poe task | — |
| `README.md`, `server/README.md`, `SECURITY.md` | the VoiceOver mentions removed | — |
| `ROADMAP.md` | entry 11.43 | — |

**The guide pages**, first drafts for the maintainer to revise:

| File | Page |
|---|---|
| `get-started.md` | Get started, at `/get-started/` rather than under `/guide/` |
| `sessions.md` | Sessions, readers and personas |
| `capture.md` | Silent and live capture, and the silence cap |
| `reading.md` | Reading what the reader says: speech, braille, the document, the log |
| `keys.md` | Pressing keys and typing: the key notation and `run_sequence` |
| `talking.md` | When the person speaks first: announcements, questions, the message dialog, the agent layer |
| `remote.md` | A reader on another machine |
| `safety.md` | What the bridge can do to your computer |

## Part 6 — what is deliberately not built

- **Versions of the site**, and an archive of old editions.
- **Translations.** The site is in English; the add-on's own translations ship
  inside the add-on.
- **Anything about the VoiceOver bridge** (Part 1, decision 6).
- **A doctor check for Node.** `poe site` fails plainly when `npm` is missing,
  and nothing else needs Node.
- **Downloads read from the GitHub API.** The list is a file, because only the
  alpha is offered, and a build that depends on the network fails for reasons
  that have nothing to do with the site.
