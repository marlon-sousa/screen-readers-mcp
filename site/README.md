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
| Home | `src/content/home.md`, with the parts below filled in by the build |
| Get started | `src/content/get-started.md` |
| The server, The NVDA add-on, Security | `server/README.md`, `bridges/nvda/README.md`, `SECURITY.md` |
| For agents: the tool reference, Resources | generated from the server |
| Downloads | `src/data/releases.json` |

Home holds markers, each alone on its line, that the build replaces
(`src/lib/home.ts`):

| Marker | Becomes |
|---|---|
| `<!-- contents -->` | the table of contents, from the level 2 and 3 headings |
| `<!-- offered -->` | the table of what is offered and which screen readers support it, from `src/data/offered.json` and `src/data/readers.json` |
| `<!-- tool: name -->` | the tool's name and which screen readers support it |
| `<!-- connection: local -->`, `<!-- connection: tls -->` | which screen readers offer that connection |

The build fails if the server offers a tool Home does not describe, if Home
describes a tool the server does not offer, or if `offered.json` leaves out a
feature of the wire protocol. A screen reader is published by adding it to
`readers.json`, with the features its bridge lists.

The pages need no spec: they are written with the maintainer over the preview,
and checked once the text is agreed. A README's "Contributing" and "More
reading" sections are left out. A link to a file the site publishes becomes a
link to its page, and any other link into the repository goes to the file on
GitHub. A page links to another page by its path from the site's root, such as
`/get-started/` or `/#tools`.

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
