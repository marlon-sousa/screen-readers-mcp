# 0062 — Releases a site can list and a program can check

Status: **agreed in conversation 2026-12-05**, with the maintainer's standing
approval to implement without a separate review of this text. Board entry
**11.44**, outside the lanes. It takes the "targets beyond Windows amd64" part
of entry 12b; the umbrella installer and the `.mcpb` bundle stay there.

The one-line summary:

> **Every release describes itself in a small file attached to it; the site
> builds its Downloads page and one feed from those files, and rebuilds when a
> release is published; the server and the NVDA bridge read that feed to say
> when a newer version of themselves exists.**

## Part 1 — decisions, agreed in conversation on 2026-12-05

1. **Every release carries `release.json`**, an asset beside its downloads,
   naming the component, its version, the wire protocol version it speaks, and
   each download's platform, file name, size and SHA-256. Both release
   workflows write it with one script, `scripts/release_manifest.py`, so the
   two components describe themselves the same way.
2. **The server ships one archive per platform**, not a bare executable: a zip
   for Windows and a tar.gz for Linux and macOS, each holding the program —
   named `screenreader-mcp`, or `screenreader-mcp.exe` on Windows, with no
   version in the name, so an upgrade replaces the file an MCP client was
   registered with — the server's `README.md`, `LICENSE` and `COPYING.txt`.
   Platforms: Windows x64 and Arm64, Linux x64 and Arm64, macOS Intel and Apple
   silicon. A `SHA256SUMS.txt` lists every archive. All six are built by
   `scripts/release_server.py` on the Windows runner with `CGO_ENABLED=0`, and
   the Windows x64 program is run to check its version against the tag, as
   before: every target is built from the same tree in the same job.
3. **The site lists releases from GitHub, not from a file in the
   repository.** `site/scripts/releases.mjs` reads the repository's published
   releases (never drafts), downloads each one's `release.json`, and writes
   `site/src/data/releases.json`, which is generated and not committed. A
   release without `release.json` is not listed. When GitHub cannot be reached
   it keeps the file it already has, and fails only when there is none.
4. **The site publishes the feed**, `/releases.json` at the site's root —
   `https://marlon-sousa.com/screen-readers-mcp/releases.json` — listing every
   published release of every component, newest first, with each download's
   address and SHA-256. Its shape is in Part 2.
5. **Downloads is built from the same data**: a Server section with one link
   per platform, named by the platform, and a Bridges section with one
   subsection per screen reader. Each shows the newest published release.
6. **Publishing a release rebuilds the site.** A workflow on `release:
   published` runs the Site workflow on the `site` branch, so the pages stay as
   they were published and only the releases change. Publishing the site's
   pages is still a person's decision (spec 0059); a release never publishes
   text from main.
7. **Which release is an update** is one rule, the same in the server and the
   bridge: among the published releases of the same component that speak the
   same wire protocol version, the newest one whose version is greater than the
   running one, by Semantic Versioning precedence. A pre-release is offered only
   to someone already running a pre-release. A release speaking another protocol
   version is never offered: it would not work with the other half as it is.
8. **The server checks once per process**, in the background as it starts,
   with a 5 second limit, and never delays anything waiting for the answer. It
   does not check when `SCREENREADER_MCP_NO_UPDATE_CHECK` is set to anything, or
   when started with `--no-update-check`. `connect_reader` reports what it
   found for itself and for the connected bridge, which it identifies from the
   handshake as `<reader>-bridge` and its `bridgeVersion`: a sentence at the
   end of the summary, and an `updates` list in the result. Nothing is said
   when everything is current or the check did not finish.
   `screenreader-mcp check-update` asks the same question from a terminal.
9. **The NVDA bridge checks when it starts** — by hand or automatically — and
   whenever the person presses **Check for updates** in its dialog. It never
   checks while it is stopped, so a bridge nobody started still touches nothing.
   A setting, **Check for updates when the bridge starts**, on by default, turns
   the automatic check off. When the check at start finds an update, NVDA says
   so once per NVDA run. The dialog shows the result in a read-only field, and
   **Install update** downloads the add-on, refuses it unless its SHA-256 matches
   the feed, and hands it to NVDA's own add-on installer, which asks the person
   to confirm and to restart. *Amended by Part 5: the dialog also checks when
   it opens, and the setting is renamed.*
10. **A repository skill, `release`**, walks an agent through releasing a
    component: bump, gate, merge, tag, review and publish the draft, and confirm
    the site and the feed show it.

## Part 2 — the feed

```json
{
  "schema": 1,
  "generated": "2026-12-05T12:00:00Z",
  "components": {
    "server": [
      {
        "version": "0.1.0-alpha.2",
        "tag": "server-v0.1.0-alpha.2",
        "date": "2026-12-05",
        "protocol": 1,
        "prerelease": true,
        "notes": "https://github.com/marlon-sousa/screen-readers-mcp/releases/tag/server-v0.1.0-alpha.2",
        "assets": [
          {
            "platform": "windows-amd64",
            "file": "screenreader-mcp-0.1.0-alpha.2-windows-amd64.zip",
            "url": "https://github.com/marlon-sousa/screen-readers-mcp/releases/download/server-v0.1.0-alpha.2/screenreader-mcp-0.1.0-alpha.2-windows-amd64.zip",
            "size": 6400000,
            "sha256": "…"
          }
        ]
      }
    ],
    "nvda-bridge": []
  }
}
```

A component's name is its tag prefix. A reader's bridge is `<reader>-bridge`,
from the reader name its handshake gives. A program reading the feed ignores
fields it does not know and refuses a `schema` greater than 1.

`release.json`, the asset each release carries, is one entry of a component's
list without `tag`, `date`, `prerelease`, `notes` and the assets' `url`, which
the site takes from GitHub, plus `"component"`.

## Part 3 — class/file layout

**Release and site**

| File | Role | Collaborators |
|---|---|---|
| `scripts/release_manifest.py` | writes `release.json` from a component, a version, the protocol version and a list of `platform=path` files | run by both release workflows; tested by `scripts/tests/test_release_manifest.py` |
| `scripts/release_server.py` | builds the six server targets, archives each with the README and licences, writes `SHA256SUMS.txt`, and calls `release_manifest` | run by `release-server.yml`; tested by `scripts/tests/test_release_server.py` for naming and archive contents |
| `.github/workflows/release-server.yml` | builds through `release_server.py`; attaches the archives, `SHA256SUMS.txt` and `release.json` | — |
| `.github/workflows/release-nvda-bridge.yml` | attaches `release.json` beside the `.nvda-addon` | — |
| `.github/workflows/site-on-release.yml` | on `release: published`, runs `site.yml` on `site` | — |
| `.github/workflows/site.yml` | gives the build a token for GitHub's release list | — |
| `site/scripts/releases.mjs` | reads the published releases and their `release.json`, writes `src/data/releases.json` | first step of `npm run verify` after `surface` |
| `site/src/lib/releases.ts` | the Downloads page and the feed from `src/data/releases.json`; the platform names | used by `downloads/` and `releases.json.ts`; tested in `scripts/test.mjs` |
| `site/src/pages/releases.json.ts` | serves the feed | — |
| `.claude/skills/release/SKILL.md` | the release procedure | — |

**Server** (Go, under `server/`)

| File | Role | Collaborators |
|---|---|---|
| `domain/entities/release.go` | entity: `SemVer` (parse, compare), `Release`, `ReleaseFeed` and `UpdateFor`, the rule of decision 7 | used by the controller; tested |
| `domain/ports/release_feed.go` | port: `ReleaseFeed.Fetch(ctx) (entities.ReleaseFeed, error)` | implemented by `adapters/releases/feed.go` |
| `domain/controllers/update_check.go` | controller: starts the one check, holds its answer, and turns it into `Update`s for the server and a bridge | built by wiring; read by `connect_reader` through `ToolContext`; used by `check-update` |
| `domain/controllers/tools/connect_reader.go` | gains the `updates` result field and the summary sentence | — |
| `domain/controllers/tools/tool_context.go`, `dispatcher.go` | carry the update check to the tools | — |
| `adapters/releases/feed.go` | adapter: decodes the feed into the entity, refusing an unknown `schema` | over the `Fetcher` seam; tested with a fake |
| `adapters/ports/fetcher.go` | seam: `Fetch(ctx, url) ([]byte, error)` | — |
| `adapters/releases/http_fetcher.go` | leaf: one HTTPS GET | — |
| `cmd/screenreader-mcp/main.go`, `check_update.go` | `--no-update-check` and the `check-update` subcommand | — |
| `wiring/wiring.go` | builds the check unless it is turned off | — |

**NVDA bridge** (under `bridges/nvda/addon/globalPlugins/nvdaMcpBridge/`)

| File | Role | Collaborators |
|---|---|---|
| `domain/entities/release.py` | entity: `SemVer`, `Release`, `ReleaseAsset`, `ReleaseFeed`, `update_for` — decision 7 | tested |
| `domain/ports/release_feed.py` | port: `fetch() -> ReleaseFeed` | implemented by `adapters/json_release_feed.py`; `tests/fakes/release_feed.py` |
| `domain/ports/addon_installer.py` | port: `install(path)` | implemented by `adapters/nvda_addon_installer.py`; `tests/fakes/addon_installer.py` |
| `domain/ports/download_store.py` | port: `download(url) -> bytes` and `save(name, data) -> path` | implemented by `adapters/urllib_download_store.py`; `tests/fakes/download_store.py` |
| `domain/controllers/update_check.py` | controller: checks, holds the last answer, installs an update after verifying its SHA-256 | built by `plugin.py`; used by `plugin.py` and the dialog; tested |
| `adapters/json_release_feed.py` | adapter: decodes the feed | over `adapters/ports/fetcher.py`; tested |
| `adapters/ports/fetcher.py` | seam: `fetch(url) -> bytes` | — |
| `adapters/urllib_fetcher.py` | leaf: one HTTPS GET | — |
| `adapters/urllib_download_store.py` | leaf: GET and write to NVDA's temporary directory | — |
| `adapters/nvda_addon_installer.py` | leaf: `gui.addonGui.installAddon` on the main thread | — |
| `domain/ports/bridge_config.py`, `adapters/ini_bridge_config.py`, `tests/fakes/bridge_config.py` | gain `check_updates`, default `True` | — |
| `views/bridge_dialog.py` | gains the checkbox, the Updates field, Check for updates and Install update | — |
| `plugin.py` | builds the controller; checks after a start; says an update once | — |

## Part 4 — what is deliberately not built

- **Installing a server update.** The server says an update exists and where;
  replacing a running program is the person's.
- **Checking a stopped bridge**, or on a schedule.
- **Signing** the Windows programs. It is the only thing that removes Windows'
  warning about an unknown program, and it is a decision of its own.
- **Offering a release that speaks another protocol version.** When protocol 2
  exists, saying so is that release's job.

## Part 5 — amendment: the dialog checks when it opens

Proposed 2026-12-05, awaiting review. Board entry **11.46**, shipped with
[spec 0063](0063-the-person-at-the-reader-accepts-each-session.md) as
0.1.0-alpha.3. Found live on alpha.2: NVDA had started before the feed was
published, so the dialog went on saying "could not check" from the check at
start until the person pressed Check for updates now.

1. **Opening the dialog checks.** The Updates field reads "Checking for
   updates…" and then the answer, exactly as when the button is pressed.
2. **Only while the bridge is running.** Decision 9's rule that a bridge
   nobody started touches nothing still holds: opening the dialog of a stopped
   bridge sends no request, and the field keeps the last answer, or says it has
   not checked. Check for updates now still works while stopped, because the
   person asked.
3. **One setting covers both automatic checks.** "Check for updates when the
   bridge starts" becomes **"Check for updates automatically"**, keeping its
   `config.ini` key, `checkUpdates`, and its default. Off, neither the start nor
   the dialog sends a request; only the button does.
4. **Layout.** `views/bridge_dialog.py` starts the check on opening, through
   the same background path as the button. Nothing else changes: the controller
   already answers both.
