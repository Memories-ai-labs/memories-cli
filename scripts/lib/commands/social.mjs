import { CliError } from '../errors.mjs';
import { memoriesRequest } from '../client.mjs';

function normalizeItems(kind, body) {
  if (Array.isArray(body.data)) {
    return body.data;
  }
  if (body.data && typeof body.data === 'object') {
    return [body.data];
  }
  throw new CliError('api_error', `Unsupported social payload for ${kind}`, { details: body });
}

export async function runSocial({ args, config, fetchImpl }) {
  const [kind] = args;
  if (!kind) {
    throw new CliError('validation_error', 'Usage: memories social <kind> ...');
  }

  const response = await memoriesRequest({
    config,
    path: `/youtube/${kind}`,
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
