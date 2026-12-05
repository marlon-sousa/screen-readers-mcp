import type { APIRoute } from 'astro';
import { markdownHref, site } from '../../site.config.mjs';

const link = (title: string, path: string, about: string) => `- [${title}](${site}${markdownHref(path)}): ${about}`;

export const GET: APIRoute = () => {
	const lines = [
		'# screen-readers-mcp',
		'',
		'> An MCP server that gives an AI agent a real screen reader. The agent presses keys, hears what the reader speaks, reads what it sends to a braille display, and asks the person at the computer when it is stuck. The supported reader is NVDA, through the NVDA MCP Bridge add-on.',
		'',
		'Every page below is the Markdown copy of a page of the site.',
		'',
		'## Start here',
		'',
		link('Overview', '', 'what an MCP is, what this offers and which screen readers support it, how it works, connection modes, personas, every tool in plain words, and safety.'),
		link('Get started', 'get-started', 'installing the server and the add-on, registering the server, a first session.'),
		'',
		'## For agents',
		'',
		link('Tool reference', 'tools', 'every MCP tool, the feature it needs, and its parameters, generated from the server.'),
		link('Resources', 'resources', 'every document the server publishes beside its tools.'),
		'',
		'## Reference',
		'',
		link('The NVDA add-on', 'nvda', 'the NVDA MCP Bridge: its dialogs, connection modes, the silence cap, the agent layer, and where settings are kept.'),
		link('The server', 'server', 'running and configuring screenreader-mcp, pairing with a reader on another computer, troubleshooting.'),
		link('Security', 'security', 'reporting a vulnerability, and what is in scope.'),
		link('Downloads', 'downloads', 'the current releases of both halves.'),
		'',
	];
	return new Response(lines.join('\n'), { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
};
