import { CliError } from '../errors.mjs';
import { memoriesRequest } from '../client.mjs';

export async function runApiRequest({ args, config, fetchImpl, outputPath }) {
  const [method, requestPath] = args;
  if (!method || !requestPath) {
    throw new CliError('validation_error', 'Usage: memories api request <METHOD> <PATH>');
  }

  const response = await memoriesRequest({
    config,
    method,
    path: requestPath,
    fetchImpl,
    outputPath,
  });

  return {
    ok: true,
    task: 'api_request',
    request: { method, path: requestPath },
    result: response,
    raw: response.body ?? null,
  };
}
