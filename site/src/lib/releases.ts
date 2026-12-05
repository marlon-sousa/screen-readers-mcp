import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { root } from '../../site.config.mjs';
import type { Reader } from './home.ts';
import { readText } from './text.ts';

export interface ReleaseAsset {
	platform: string;
	file: string;
	url: string;
	size: number;
	sha256: string;
}

export interface Release {
	version: string;
	tag: string;
	date: string;
	protocol: number;
	prerelease: boolean;
	notes: string;
	assets: ReleaseAsset[];
}

export interface Feed {
	schema: 1;
	generated: string;
	components: Record<string, Release[]>;
}

const PLATFORMS: Readonly<Record<string, string>> = {
	'windows-amd64': 'Windows, x64',
	'windows-arm64': 'Windows on Arm',
	'linux-amd64': 'Linux, x64',
	'linux-arm64': 'Linux, Arm64',
	'darwin-arm64': 'macOS, Apple silicon',
	'darwin-amd64': 'macOS, Intel',
};

export function platformName(platform: string, readerName?: string): string {
	if (readerName) return `${readerName} add-on`;
	return PLATFORMS[platform] ?? platform;
}

export const bridgeComponent = (reader: Reader) => `${reader.name.toLowerCase()}-bridge`;

function publishedReaders(): Reader[] {
	return JSON.parse(readText(join(root, 'site', 'src', 'data', 'readers.json'))) as Reader[];
}

export function loadFeed(): Feed {
	const file = join(root, 'site', 'src', 'data', 'releases.json');
	if (!existsSync(file)) {
		throw new Error('src/data/releases.json is missing. Run "npm run releases" to read the published releases.');
	}
	return JSON.parse(readFileSync(file, 'utf8')) as Feed;
}

/** Only the server and the bridges of published screen readers, so the feed never names a reader the site does not. */
export function publicFeed(feed: Feed, readers: readonly Reader[] = publishedReaders()): Feed {
	const names = ['server', ...readers.map(bridgeComponent)];
	const components: Record<string, Release[]> = {};
	for (const name of names) components[name] = feed.components[name] ?? [];
	return { schema: 1, generated: feed.generated, components };
}

function sizeOf(bytes: number): string {
	return `${(bytes / 1_000_000).toFixed(1)} MB`;
}

function releaseLines(name: string, release: Release | undefined, readerName?: string): string[] {
	if (!release) return ['No version has been published yet.', ''];
	const kind = release.prerelease ? 'a pre-release' : 'a release';
	const lines = [
		`${name} ${release.version}, ${kind} of ${release.date}. It speaks wire protocol version ${release.protocol}.`,
		'',
	];
	for (const asset of release.assets) {
		lines.push(`- [${platformName(asset.platform, readerName)}](${asset.url}) (${sizeOf(asset.size)})`);
	}
	lines.push(`- [Release notes and checksums on GitHub](${release.notes})`, '');
	return lines;
}

export function downloadsMarkdown(feed: Feed = loadFeed(), readers: readonly Reader[] = publishedReaders()): string {
	const visible = publicFeed(feed, readers);
	const lines = [
		'# Downloads',
		'',
		'You need two things: the server, for your MCP client, and the bridge for your screen reader. These are early versions: they work, and they will change.',
		'',
		'The server and each bridge have their own version numbers, which do not need to match. What has to match is the **wire protocol version**: a server and a bridge that speak the same one work together. The server and the NVDA bridge tell you when a newer version that works with yours is out.',
		'',
		'## Server',
		'',
		'One archive for each system. It holds the program, `screenreader-mcp`, with its README and licence. Extract it into a folder of your choice; to upgrade, extract the newer one over it.',
		'',
		...releaseLines('screenreader-mcp', visible.components.server[0]),
		'## Bridges',
		'',
		'One bridge for each supported screen reader.',
		'',
	];
	for (const reader of readers) {
		lines.push(`### ${reader.name}`, '');
		lines.push(...releaseLines(`${reader.name} MCP Bridge`, visible.components[bridgeComponent(reader)][0], reader.name));
	}
	lines.push(
		'To install them, follow [Get started](/get-started/). Programs reading the list of releases will find it, with every download and its SHA-256, at [releases.json](/releases.json).',
		'',
	);
	return lines.join('\n');
}
