import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { root } from '../../site.config.mjs';

export interface Tool {
	name: string;
	description: string;
	inputSchema: Schema;
}

export interface Resource {
	uri?: string;
	uriTemplate?: string;
	name: string;
	description: string;
	mimeType?: string;
}

export interface Surface {
	server: { name: string; version: string };
	tools: Tool[];
	resources: Resource[];
	resourceTemplates: Resource[];
}

export interface Schema {
	type?: string | string[];
	description?: string;
	enum?: unknown[];
	items?: Schema;
	properties?: Record<string, Schema>;
	required?: string[];
	minimum?: number;
	maximum?: number;
	exclusiveMinimum?: number;
	minItems?: number;
	maxItems?: number;
	minLength?: number;
	default?: unknown;
	oneOf?: Schema[];
	anyOf?: Schema[];
}

const FILE = join(root, 'site', 'src', 'data', 'surface.json');

let surface: Surface | undefined;

export function loadSurface(): Surface {
	if (surface) return surface;
	if (!existsSync(FILE)) {
		throw new Error('src/data/surface.json is missing. Run "npm run surface" to list the server\'s tools.');
	}
	surface = JSON.parse(readFileSync(FILE, 'utf8')) as Surface;
	return surface;
}

export const GROUPS: readonly { title: string; tools: readonly string[] }[] = [
	{ title: 'Finding and connecting', tools: ['list_readers', 'connect_reader', 'disconnect_reader', 'status'] },
	{ title: 'Acting', tools: ['press_gesture', 'type_text', 'run_sequence', 'set_state'] },
	{
		title: 'Listening',
		tools: [
			'get_speech',
			'get_last_speech',
			'get_next_speech_index',
			'wait_for_speech',
			'wait_for_speech_to_finish',
			'get_braille',
		],
	},
	{ title: 'Reading the whole document', tools: ['get_document_snapshot'] },
	{ title: 'Asking the reader about itself', tools: ['get_focus_info', 'get_state', 'get_config', 'set_config'] },
	{ title: "Following the reader's own log", tools: ['get_log_position', 'get_log', 'wait_for_log', 'set_log_level'] },
	{
		title: 'Talking to the person at the computer',
		tools: ['announce', 'ask_user', 'wait_for_user_reply', 'listen_to_user'],
	},
];

export function groupedTools(tools: readonly Tool[]): { title: string; tools: Tool[] }[] {
	const byName = new Map(tools.map((tool) => [tool.name, tool]));
	const placed = new Set<string>();
	const groups = GROUPS.map((group) => ({
		title: group.title,
		tools: group.tools.map((name) => {
			const tool = byName.get(name);
			if (!tool) throw new Error(`The tool reference lists ${name}, which the server does not offer.`);
			placed.add(name);
			return tool;
		}),
	}));
	const unplaced = tools.filter((tool) => !placed.has(tool.name)).map((tool) => tool.name);
	if (unplaced.length > 0) {
		throw new Error(
			`The server offers ${unplaced.join(', ')}, which no group of the tool reference lists. Add it to GROUPS in src/lib/surface.ts.`,
		);
	}
	return groups;
}

export function featureOf(tool: Tool): string | undefined {
	return /listed the `([^`]+)` feature/.exec(tool.description)?.[1];
}

export function typeOf(schema: Schema): string {
	if (schema.enum) return `one of ${schema.enum.map((value) => `\`${JSON.stringify(value)}\``).join(', ')}`;
	const alternatives = schema.oneOf ?? schema.anyOf;
	if (alternatives) return alternatives.map(typeOf).join(', or ');
	const types = Array.isArray(schema.type) ? schema.type : schema.type ? [schema.type] : [];
	if (types.length === 0) return 'any JSON value';
	return types
		.map((type) => {
			if (type === 'array') return schema.items ? `list of ${typeOf(schema.items)}` : 'list';
			if (type === 'object') return 'object';
			return type;
		})
		.join(' or ');
}

export function limitsOf(schema: Schema): string[] {
	const limits: string[] = [];
	if (schema.minimum !== undefined) limits.push(`at least ${schema.minimum}`);
	if (schema.exclusiveMinimum !== undefined) limits.push(`more than ${schema.exclusiveMinimum}`);
	if (schema.maximum !== undefined) limits.push(`at most ${schema.maximum}`);
	if (schema.minItems !== undefined) limits.push(`at least ${schema.minItems} item${schema.minItems === 1 ? '' : 's'}`);
	if (schema.maxItems !== undefined) limits.push(`at most ${schema.maxItems} items`);
	if (schema.minLength !== undefined) limits.push(`at least ${schema.minLength} character${schema.minLength === 1 ? '' : 's'}`);
	if (schema.default !== undefined) limits.push(`default \`${JSON.stringify(schema.default)}\``);
	return limits;
}

const oneLine = (text: string) => text.replace(/\s*\r?\n\s*/g, ' ').trim();

export function needsOf(tool: Tool): string {
	const feature = featureOf(tool);
	if (feature) return `Needs a connected reader that listed the feature \`${feature}\`.`;
	if (/^REQUIRES A CONNECTED READER/.test(tool.description)) {
		return 'Needs a connected reader, and the features its steps use.';
	}
	return 'Works with or without a session.';
}

export function toolsMarkdown(current: Surface): string {
	const lines = [
		'# Tool reference for agents',
		'',
		`Every tool \`${current.server.name}\` ${current.server.version} offers, as the server itself describes it to an agent. This page is generated from the server, so it lists exactly what that build offers.`,
		'',
		'Four tools work with no session. Every other tool needs a connected reader that has listed the **feature** named under it, and answers with an error naming what is missing until it has. The descriptions are written for an agent, which is why some words are in capitals. What each tool means for you is on the [front page](/#tools), and the documents the server publishes beside its tools are under [Resources](/resources/).',
		'',
	];
	for (const group of groupedTools(current.tools)) {
		lines.push(`## ${group.title}`, '');
		for (const tool of group.tools) {
			lines.push(`### \`${tool.name}\``, '');
			lines.push(needsOf(tool), '');
			lines.push(tool.description.trim(), '');
			const properties = Object.entries(tool.inputSchema.properties ?? {});
			if (properties.length === 0) {
				lines.push('It takes no parameters.', '');
				continue;
			}
			const required = new Set(tool.inputSchema.required ?? []);
			lines.push('Parameters:', '');
			for (const [name, schema] of properties) {
				const facts = [typeOf(schema), required.has(name) ? 'required' : 'optional', ...limitsOf(schema)];
				const description = oneLine(schema.description ?? '');
				lines.push(`- \`${name}\` (${facts.join('; ')})${description ? `: ${description}` : ''}`);
			}
			lines.push('');
		}
	}
	return lines.join('\n');
}

export function resourcesMarkdown(current: Surface): string {
	const lines = [
		'# Resources',
		'',
		`The documents \`${current.server.name}\` ${current.server.version} publishes beside its tools, which an MCP client can read. This page is generated from the server, so it lists exactly what that build offers.`,
		'',
	];
	const entries = [...current.resources, ...current.resourceTemplates];
	for (const resource of entries) {
		lines.push(`## \`${resource.uri ?? resource.uriTemplate}\``, '');
		lines.push(`**${resource.name}**${resource.mimeType ? `, \`${resource.mimeType}\`` : ''}.`, '');
		lines.push(resource.description.trim(), '');
	}
	return lines.join('\n');
}
