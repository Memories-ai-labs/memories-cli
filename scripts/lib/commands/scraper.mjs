import { CliError } from '../errors.mjs';
import { memoriesRequest } from '../client.mjs';

function buildQuery(args) {
  const params = new URLSearchParams();

  for (let index = 0; index < args.length; index += 2) {
    const flag = args[index];
    const value = args[index + 1];

    if (!flag?.startsWith('--') || !value || value.startsWith('--')) {
      throw new CliError('validation_error', 'Usage: memories scraper <kind> [--flag <value> ...]');
    }

    params.set(flag.slice(2).replaceAll('-', '_'), value);
  }

  const query = params.toString();
  return query ? `?${query}` : '';
}

function normalizePayload(kind, body) {
  if (Array.isArray(body)) {
    return {
      items: body,
      page: null,
    };
  }

  if (!body || typeof body !== 'object') {
    throw new CliError('api_error', `Unsupported scraper payload for ${kind}`, { details: body });
  }

  if (body.items !== undefined && !Array.isArray(body.items)) {
    throw new CliError('api_error', `Unsupported scraper payload for ${kind}`, { details: body });
  }

  return {
    items: body.items ?? [],
    page: { nextPageToken: body.next_page_token ?? null },
  };
}

export async function runScraper({ args, config, fetchImpl }) {
  const [kind, ...queryArgs] = args;
  if (!kind) {
    throw new CliError('validation_error', 'Usage: memories scraper <kind> ...');
  }

  const response = await memoriesRequest({
    config,
    path: `/scraper/${kind}${buildQuery(queryArgs)}`,
    fetchImpl,
  });

  const body = response.body;
  const { items, page } = normalizePayload(kind, body);

  return {
    ok: true,
    task: 'scraper',
    request: { kind },
    result: {
      kind,
      items,
      page,
    },
    raw: body,
  };
}
