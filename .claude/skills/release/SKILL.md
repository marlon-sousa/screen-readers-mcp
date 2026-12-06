---
name: release
description: Release a component of this repository — the screenreader-mcp server or the NVDA bridge add-on — and confirm the site and its releases.json feed show it. Use when asked to release, cut, tag, publish or bump a version of the server or the bridge, or to check that a release reached the site's Downloads page.
---

# Releasing a component

The design is [spec 0062](../../../specs/0062-releases-a-site-can-list-and-a-program-can-check.md),
and the tagging scheme is [spec 0012](../../../specs/0012-packaging-and-release.md). Read
the "decisions" part of 0062 before the first release of a session.

Every component releases on its own. A component's name is its tag prefix:

| Component | Version lives in | Tag | Workflow |
|---|---|---|---|
| `server` | `server/version/version.go`, `Version` | `server-v<version>` | `.github/workflows/release-server.yml` |
| `nvda-bridge` | `bridges/nvda/buildVars.py`, `addon_version` | `nvda-bridge-v<version>` | `.github/workflows/release-nvda-bridge.yml` |

A version is SemVer, `MAJOR.MINOR.PATCH` with an optional `-alpha.N`, `-beta.N`
or `-rc.N`. A suffixed version is published as a GitHub pre-release. What must
match between a server and a bridge is the wire protocol version, never their own
versions, so releasing one never requires releasing the other.

## 1. Bump, on a branch

1. Set the new version in the file the table names. For the bridge, also write
   `addon_changelog` in `buildVars.py`: what a person using the add-on notices,
   in a sentence or two. It becomes the release notes and the add-on store's
   "what's new".
2. For the bridge, run `uv run poe build-bridge`. Scons regenerates
   `bridges/nvda/README.md` from `README.tpl.md`, and the release workflow fails
   if the committed README is stale.
3. Flip the board entry the release belongs to in `ROADMAP.md`, or say in the PR
   body that the release has no entry of its own.
4. Run `uv run poe dev`, and `uv run poe site` if anything the site embeds
   changed. Both must pass before you open the PR.

## 2. Merge

Open the PR, wait for every check, and merge only with the maintainer's approval
for this release. The tag must point at a commit on `main`: both workflows refuse
a tag that is not an ancestor of `main`.

## 3. Tag

From an up-to-date `main`:

```sh
git switch main && git pull --ff-only
git tag server-v0.1.0-alpha.2
git tag nvda-bridge-v0.1.0-alpha.2
git push origin server-v0.1.0-alpha.2 nvda-bridge-v0.1.0-alpha.2
```

Push only the tags you mean to release. Each tag starts its workflow, which
checks the tag's shape, checks that it is on `main`, runs the tests, checks the
built version against the tag, and creates a **draft** release.

Watch them with `gh run list --workflow release-server.yml` and
`gh run watch <id>`. If one fails, fix the cause on a branch, merge, delete the
tag locally and remotely (`git push origin :refs/tags/<tag>`, only for a tag
whose release was never published), and tag again.

## 4. Review the draft, then publish

`gh release view <tag>` lists the assets. Expect:

- **server**: six archives, `screenreader-mcp-<version>-<os>-<arch>.zip` for
  Windows and `.tar.gz` for Linux and macOS, on amd64 and arm64, plus
  `SHA256SUMS.txt` and `release.json`;
- **nvda-bridge**: `nvdaMcpBridge-<version>.nvda-addon` and `release.json`.

Download `release.json` and check that its `component`, `version` and `protocol`
are right and that every asset's `sha256` matches the file. Then publish:

```sh
gh release edit <tag> --draft=false
```

Publishing is what makes the download links live: a draft's assets are not
public, and the site lists only published releases.

## 5. Publish the pages, then confirm the site

Publishing starts `.github/workflows/site-on-release.yml`, which runs the site
workflow on the `site` branch as it stands, so Downloads gains the release but
the pages do not change. Pages that describe the release's behaviour are on
`main`, so publish them now:

```sh
git log --oneline origin/site..origin/main -- site bridges/nvda/README.md README.md
git push origin main:site
```

Read what the first command lists before pushing: it is everything that goes
out. Watch the runs with `gh run list --workflow site.yml`. When the last one is
green, check:

- `https://marlon-sousa.com/screen-readers-mcp/releases.json` lists the new
  version first under its component, with every asset;
- the Downloads page links the new version, and every link answers 200;
- `screenreader-mcp check-update`, run by an older server, names the new one.

If the site run did not start, run it by hand:
`gh workflow run site.yml --ref site`.

## Notes

- Pages are published independently of releases, by `git push origin main:site`
  whenever a page change is ready. Page text that describes behaviour not yet
  released lands in the release's own PR, merged just before tagging, so a
  page-only publish in between never shows people a feature they cannot have.

- Never link `/releases/latest/download/...`. GitHub's "Latest" is one release
  for the whole repository, so a server release takes it from the add-on.
- Submitting the add-on to the NV Access add-on store is separate and manual;
  the `submit-nvda-addon` skill covers it, after the GitHub release is published.
- A release that was published is never deleted or re-tagged. Fix forward with
  a new version.
