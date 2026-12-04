# The project site

The source of https://marlon-sousa.com/screen-readers-mcp/, built with Astro.
What it holds and why is [spec 0059](../specs/0059-the-project-site.md).

## Working on it

You need Node.js 22.12 or later, and Go, because the tool reference is generated
by starting the server.

```sh
cd site
npm ci
npm run surface        # starts the server and lists its tools into src/data/surface.json
npm run dev            # a local server that reloads as you edit
```

`npm run surface` builds the server with `go build` unless `SCREENREADER_MCP_BIN`
names a binary to use. It never connects to a reader.

## What the site is made from

| Page | Source |
|---|---|
| Home | the root `README.md` |
| The server, The NVDA add-on, Security | `server/README.md`, `bridges/nvda/README.md`, `SECURITY.md` |
| Get started and the guide | `src/content/guide/*.md`, ordered by their `order` front matter |
| Tool reference, Resources | generated from the server |
| Downloads | `src/data/releases.json` |

A README's "Contributing" and "More reading" sections are left out. A link to a
file the site publishes becomes a link to its page, and any other link into the
repository goes to the file on GitHub. A guide page links to another page by its
path from the site's root, such as `/guide/remote/`.

The site must not mention the VoiceOver bridge: `npm run pages` fails if any page
does.

## Checking it

```sh
uv run poe site        # from the repository root: npm ci, then npm run verify
```

`npm run verify` runs, stopping at the first failure: the surface, the unit
tests, `astro check`, the colour contrast of every token pair, a strict build,
the page check (every page built, one `h1` each, every internal link resolves,
no forbidden reader), axe in light and dark, and a layout check at 360, 390, 768
and 1280 pixels. The last two need Playwright's Chromium:
`npx playwright install chromium`.

## Publishing it

Merging to main publishes nothing. To publish what is on main:

```sh
git push origin main:site
```

or press **Run workflow** on the Site workflow, which publishes the branch it is
run on. The workflow runs every check before it deploys.
