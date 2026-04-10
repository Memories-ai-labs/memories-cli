import { CliError } from '../errors.mjs';
import { memoriesRequest } from '../client.mjs';

function buildQuery(args) {
  const params = new URLSearchParams();

  for (let index = 0; index < args.length; index += 2) {
    const flag = args[index];
    const value = args[index + 1];

    if (!flag?.startsWith('--') || !value || value.startsWith('--')) {
      throw new CliError('validation_error', 'Usage: memories social <kind> [--flag <value> ...]');
    }

    params.set(flag.slice(2).replaceAll('-', '_'), value);
  }

  const query = params.toString();
  return query ? `?${query}` : '';
}

function normalizeItems(kind, body) {
  if (!body || typeof body !== 'object' || Array.isArray(body)) {
    throw new CliError('api_error', `Unsupported social payload for ${kind}`, { details: body });
  }

  if (Array.isArray(body.data)) {
    return body.data;
  }
  if (body.data && typeof body.data === 'object') {
    return [body.data];
  }
  throw new CliError('api_error', `Unsupported social payload for ${kind}`, { details: body });
}

export async function runSocial({ args, config, fetchImpl }) {
  const [kind, ...queryArgs] = args;
  if (!kind) {
    throw new CliError('validation_error', 'Usage: memories social <kind> ...');
  }

  const response = await memoriesRequest({
    config,
    path: `/youtube/${kind}${buildQuery(queryArgs)}`,
    fetchImpl,
  });

  return {
    ok: true,
    task: 'social',
    request: { kind },
    result: {
      kind,
      items: normalizeItems(kind, response.body),
      page: null,
    },
    raw: response.body,
  };
}
