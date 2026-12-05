// Reads the repository's published releases from GitHub, and each one's release.json, and writes them, newest
// first by component, to src/data/releases.json. Drafts and releases without a release.json are left out.
// When GitHub cannot be reached it keeps the file it already has, and fails only when there is none.
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { repository } from '../site.config.mjs';
import { compareVersions } from '../src/lib/semver.mjs';

const OUTPUT = join(dirname(fileURLToPath(import.meta.url)), '..', 'src', 'data', 'releases.json');
const API = repository.replace('https://github.com/', 'https://api.github.com/repos/');

function headers() {
	const token = process.env.GITHUB_TOKEN;
	return {
		Accept: 'application/vnd.github+json',
		'User-Agent': 'screen-readers-mcp-site',
		...(token ? { Authorization: `Bearer ${token}` } : {}),
	};
}

async function json(url, extra = {}) {
	const response = await fetch(url, { headers: { ...headers(), ...extra } });
	if (!response.ok) throw new Error(`${url} answered ${response.status} ${response.statusText}`);
	return { body: await response.json(), link: response.headers.get('link') ?? '' };
}

async function publishedReleases() {
	const releases = [];
	let url = `${API}/releases?per_page=100`;
	while (url) {
		const { body, link } = await json(url);
		releases.push(...body);
		url = /<([^>]+)>;\s*rel="next"/.exec(link)?.[1];
	}
	return releases.filter((release) => !release.draft);
}

async function describe(release) {
	const asset = release.assets.find((candidate) => candidate.name === 'release.json');
	if (!asset) return undefined;
	const { body: manifest } = await json(asset.url, { Accept: 'application/octet-stream' });
	const prefix = `${manifest.component}-v`;
	if (!release.tag_name.startsWith(prefix) || release.tag_name.slice(prefix.length) !== manifest.version) {
		throw new Error(`${release.tag_name}: its release.json describes ${manifest.component} ${manifest.version}.`);
	}
	return {
		component: manifest.component,
		entry: {
			version: manifest.version,
			tag: release.tag_name,
			date: (release.published_at ?? release.created_at).slice(0, 10),
			protocol: manifest.protocol,
			prerelease: release.prerelease,
			notes: release.html_url,
			assets: manifest.assets.map((download) => ({
				platform: download.platform,
				file: download.file,
				url: `${repository}/releases/download/${release.tag_name}/${download.file}`,
				size: download.size,
				sha256: download.sha256,
			})),
		},
	};
}

async function collect() {
	const components = {};
	for (const release of await publishedReleases()) {
		const described = await describe(release);
		if (!described) {
			console.log(`${release.tag_name}: no release.json, so it is not listed.`);
			continue;
		}
		(components[described.component] ??= []).push(described.entry);
	}
	for (const list of Object.values(components)) list.sort((a, b) => compareVersions(b.version, a.version));
	return { schema: 1, generated: new Date().toISOString(), components };
}

try {
	const feed = await collect();
	writeFileSync(OUTPUT, `${JSON.stringify(feed, null, '\t')}\n`);
	const counts = Object.entries(feed.components).map(([name, list]) => `${name} ${list.length}`);
	console.log(`Wrote src/data/releases.json: ${counts.join(', ') || 'no releases'}.`);
} catch (error) {
	if (!existsSync(OUTPUT)) {
		console.error(`Could not read the releases, and there is no src/data/releases.json to fall back on: ${error.message}`);
		process.exit(1);
	}
	JSON.parse(readFileSync(OUTPUT, 'utf8'));
	console.warn(`Could not read the releases (${error.message}); keeping the src/data/releases.json already here.`);
}
