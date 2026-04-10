import { CliError } from '../errors.mjs';
import { memoriesRequest } from '../client.mjs';

function normalizeRequestPath(path) {
  return path.startsWith('/') ? path : `/${path}`;
}

export async function runApiRequest({ args, config, fetchImpl, outputPath }) {
  const [method, requestPath] = args;
  if (!method || !requestPath) {
    throw new CliError('validation_error', 'Usage: memories api request <METHOD> <PATH>');
  }

  const normalizedPath = normalizeRequestPath(requestPath);

  const response = await memoriesRequest({
    config,
    method,
    path: normalizedPath,
    fetchImpl,
    outputPath,
  });

  return {
    ok: true,
    task: 'api_request',
    request: { method, path: normalizedPath },
    result: response,
    raw: response.body ?? null,
  };
}
