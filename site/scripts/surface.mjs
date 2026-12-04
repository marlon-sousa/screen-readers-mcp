// Starts the server as an MCP client would, lists its tools, resources and resource templates over stdio,
// and writes them to src/data/surface.json. It never calls a tool, so it never reaches a reader.
import { execFileSync, spawn } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { createInterface } from 'node:readline';
import { fileURLToPath } from 'node:url';
import { root } from '../site.config.mjs';

const OUTPUT = join(dirname(fileURLToPath(import.meta.url)), '..', 'src', 'data', 'surface.json');
const TIMEOUT_MS = 30_000;

function binary() {
	if (process.env.SCREENREADER_MCP_BIN) return { path: process.env.SCREENREADER_MCP_BIN, cleanup: () => {} };
	const folder = mkdtempSync(join(tmpdir(), 'screenreader-mcp-site-'));
	const path = join(folder, process.platform === 'win32' ? 'screenreader-mcp.exe' : 'screenreader-mcp');
	console.log('Building the server with go build, because SCREENREADER_MCP_BIN is not set.');
	execFileSync('go', ['-C', join(root, 'server'), 'build', '-o', path, './cmd/screenreader-mcp'], {
		stdio: 'inherit',
		env: { ...process.env, CGO_ENABLED: '0' },
	});
	return { path, cleanup: () => rmSync(folder, { recursive: true, force: true }) };
}

function client(path) {
	const child = spawn(path, [], { stdio: ['pipe', 'pipe', 'inherit'] });
	const waiting = new Map();
	let next = 1;
	createInterface({ input: child.stdout }).on('line', (line) => {
		if (line.trim() === '') return;
		const message = JSON.parse(line);
		const pending = waiting.get(message.id);
		if (!pending) return;
		waiting.delete(message.id);
		if (message.error) pending.reject(new Error(`${pending.method}: ${message.error.message}`));
		else pending.resolve(message.result);
	});
	child.on('exit', (code) => {
		for (const pending of waiting.values()) pending.reject(new Error(`the server exited with ${code}`));
	});
	const send = (message) => child.stdin.write(`${JSON.stringify(message)}\n`);
	return {
		request(method, params = {}) {
			const id = next++;
			send({ jsonrpc: '2.0', id, method, params });
			return new Promise((resolve, reject) => waiting.set(id, { method, resolve, reject }));
		},
		notify(method, params = {}) {
			send({ jsonrpc: '2.0', method, params });
		},
		close() {
			const exited = new Promise((resolve) => {
				if (child.exitCode !== null) resolve();
				else child.once('exit', resolve);
			});
			child.stdin.end();
			child.kill();
			return exited;
		},
	};
}

async function all(mcp, method, key) {
	const items = [];
	let cursor;
	do {
		const result = await mcp.request(method, cursor ? { cursor } : {});
		items.push(...(result[key] ?? []));
		cursor = result.nextCursor;
	} while (cursor);
	return items;
}

const { path, cleanup } = binary();
const mcp = client(path);
const timer = setTimeout(() => {
	console.error(`The server did not answer within ${TIMEOUT_MS / 1000} seconds.`);
	process.exit(1);
}, TIMEOUT_MS);

try {
	const hello = await mcp.request('initialize', {
		protocolVersion: '2025-06-18',
		capabilities: {},
		clientInfo: { name: 'screen-readers-mcp-site', version: '1' },
	});
	mcp.notify('notifications/initialized');
	const surface = {
		server: hello.serverInfo,
		tools: await all(mcp, 'tools/list', 'tools'),
		resources: await all(mcp, 'resources/list', 'resources'),
		resourceTemplates: await all(mcp, 'resources/templates/list', 'resourceTemplates'),
	};
	mkdirSync(dirname(OUTPUT), { recursive: true });
	writeFileSync(OUTPUT, `${JSON.stringify(surface, null, '\t')}\n`);
	console.log(
		`Wrote ${surface.tools.length} tools, ${surface.resources.length} resources and ${surface.resourceTemplates.length} resource templates from ${surface.server?.name} ${surface.server?.version}.`,
	);
} finally {
	clearTimeout(timer);
	await mcp.close();
	cleanup();
}
