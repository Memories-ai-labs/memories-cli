import { CliError } from '../errors.mjs';
import { memoriesRequest } from '../client.mjs';

export async function runScraper({ args, config, fetchImpl }) {
  const [kind] = args;
  if (!kind) {
    throw new CliError('validation_error', 'Usage: memories scraper <kind> ...');
  }

  const response = await memoriesRequest({
    config,
    path: `/scraper/${kind}`,
    fetchImpl,
  });

  const body = response.body;
  const items = Array.isArray(body) ? body : (body.items ?? []);
  const page = Array.isArray(body) ? null : { nextPageToken: body.next_page_token ?? null };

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
