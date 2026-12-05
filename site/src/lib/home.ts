import { join } from 'node:path';
import GithubSlugger from 'github-slugger';
import { root } from '../../site.config.mjs';
import { type ContentPage, contentPage } from './content.ts';
import { featureOf, loadSurface, type Tool } from './surface.ts';
import { readText } from './text.ts';

export interface Reader {
	name: string;
	connections: string[];
	features: string[];
}

export interface Offer {
	feature?: string;
	connection?: string;
	offers: string;
}

export interface HomeData {
	tools: readonly Tool[];
	readers: readonly Reader[];
	offered: readonly Offer[];
	features: readonly string[];
}

export const CONNECTIONS = ['local', 'tls'] as const;

const SEQUENCE_FEATURE = 'input.keys';
const MARKER = /^<!-- (contents|offered|tool: ([\w-]+)|connection: ([\w-]+)) -->$/;
const FENCE = /^(```|~~~)/;

const names = (readers: readonly Reader[]) => new Intl.ListFormat('en', { type: 'conjunction' }).format(readers.map((reader) => reader.name));

function supportedBy(readers: readonly Reader[]): string {
	return readers.length === 0 ? 'Supported by no reader yet.' : `Supported by: ${names(readers)}.`;
}

function toolLine(tool: Tool, readers: readonly Reader[]): string {
	const feature = featureOf(tool) ?? (/^REQUIRES A CONNECTED READER/.test(tool.description) ? SEQUENCE_FEATURE : undefined);
	const support = feature
		? supportedBy(readers.filter((reader) => reader.features.includes(feature)))
		: 'Part of the server, so it works whichever reader you use.';
	return `Tool: \`${tool.name}\`. ${support}`;
}

function offeredTable(data: HomeData): string[] {
	const lines = [
		`| What the agent can do | ${data.readers.map((reader) => reader.name).join(' | ')} |`,
		`| --- | ${data.readers.map(() => '---').join(' | ')} |`,
	];
	for (const offer of data.offered) {
		const cells = data.readers.map((reader) =>
			(offer.feature ? reader.features.includes(offer.feature) : reader.connections.includes(offer.connection ?? '')) ? 'Yes' : 'No',
		);
		lines.push(`| ${offer.offers} | ${cells.join(' | ')} |`);
	}
	return lines;
}

const plain = (heading: string) =>
	heading
		.replace(/\[([^\]]*)\]\([^)]*\)/g, '$1')
		.replace(/[`*_]/g, '')
		.trim();

function contents(lines: readonly string[]): string[] {
	const slugger = new GithubSlugger();
	const entries: string[] = [];
	let fenced = false;
	for (const line of lines) {
		if (FENCE.test(line)) fenced = !fenced;
		const heading = fenced ? null : /^(#{1,6}) (.+)$/.exec(line);
		if (!heading) continue;
		const text = plain(heading[2]);
		const slug = slugger.slug(text);
		const level = heading[1].length;
		if ((level === 2 || level === 3) && text !== 'Contents') {
			entries.push(`${level === 3 ? '  ' : ''}- [${text}](#${slug})`);
		}
	}
	return entries;
}

function check(data: HomeData): void {
	const known = new Set(data.features);
	for (const reader of data.readers) {
		for (const feature of reader.features) {
			if (!known.has(feature)) throw new Error(`readers.json: ${reader.name} lists ${feature}, which the protocol does not have.`);
		}
		for (const connection of reader.connections) {
			if (!(CONNECTIONS as readonly string[]).includes(connection)) {
				throw new Error(`readers.json: ${reader.name} lists the connection ${connection}; the site knows ${CONNECTIONS.join(' and ')}.`);
			}
		}
	}
	const offered = data.offered.map((offer) => offer.feature ?? `connection ${offer.connection}`);
	for (const feature of data.features) {
		if (!offered.includes(feature)) throw new Error(`offered.json does not say what ${feature} offers.`);
	}
	for (const connection of CONNECTIONS) {
		if (!offered.includes(`connection ${connection}`)) throw new Error(`offered.json does not say what the ${connection} connection offers.`);
	}
	for (const [index, name] of offered.entries()) {
		if (offered.indexOf(name) !== index) throw new Error(`offered.json lists ${name} twice.`);
		if (!name.startsWith('connection ') && !known.has(name)) throw new Error(`offered.json lists ${name}, which the protocol does not have.`);
	}
}

export function expandHome(source: string, data: HomeData): string {
	check(data);
	const tools = new Map(data.tools.map((tool) => [tool.name, tool]));
	const described = new Set<string>();
	const lines = source.split('\n');
	const output: string[] = [];
	for (const line of lines) {
		const marker = MARKER.exec(line.trim());
		if (!marker) {
			output.push(line);
			continue;
		}
		const [, kind, toolName, connection] = marker;
		if (kind === 'contents') {
			output.push(...contents(lines));
		} else if (kind === 'offered') {
			output.push(...offeredTable(data));
		} else if (toolName) {
			const tool = tools.get(toolName);
			if (!tool) throw new Error(`The page describes the tool ${toolName}, which the server does not offer.`);
			if (described.has(toolName)) throw new Error(`The page describes the tool ${toolName} twice.`);
			described.add(toolName);
			output.push(toolLine(tool, data.readers));
		} else if (connection) {
			if (!(CONNECTIONS as readonly string[]).includes(connection)) throw new Error(`The page names the connection ${connection}, which the site does not know.`);
			output.push(supportedBy(data.readers.filter((reader) => reader.connections.includes(connection))));
		}
	}
	const missing = data.tools.filter((tool) => !described.has(tool.name)).map((tool) => tool.name);
	if (missing.length > 0) {
		throw new Error(`The server offers ${missing.join(', ')}, which the page does not describe. Add a section with <!-- tool: name --> under it.`);
	}
	return output.join('\n');
}

function protocolFeatures(): string[] {
	const found = new Set<string>();
	const walk = (node: unknown): void => {
		if (Array.isArray(node)) return node.forEach(walk);
		if (node === null || typeof node !== 'object') return;
		const record = node as Record<string, unknown>;
		if (record.title === 'Feature' && Array.isArray(record.enum)) record.enum.forEach((value) => found.add(String(value)));
		Object.values(record).forEach(walk);
	};
	walk(JSON.parse(readText(join(root, 'specs', 'wire', 'v1', 'schema.json'))));
	if (found.size === 0) throw new Error('specs/wire/v1/schema.json names no features.');
	return [...found];
}

const readData = <T>(name: string): T => JSON.parse(readText(join(root, 'site', 'src', 'data', name))) as T;

export function homePage(): { page: ContentPage; markdown: string } {
	const page = contentPage('home');
	const markdown = expandHome(page.body, {
		tools: loadSurface().tools,
		readers: readData<Reader[]>('readers.json'),
		offered: readData<Offer[]>('offered.json'),
		features: protocolFeatures(),
	});
	return { page, markdown };
}
