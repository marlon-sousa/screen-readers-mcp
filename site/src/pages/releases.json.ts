import type { APIRoute } from 'astro';
import { loadFeed, publicFeed } from '../lib/releases.ts';

export const GET: APIRoute = () =>
	new Response(`${JSON.stringify(publicFeed(loadFeed()), null, '\t')}\n`, {
		headers: { 'Content-Type': 'application/json; charset=utf-8' },
	});
