import { CliError } from './errors.mjs';

function parsePositiveNumber(value, name) {
  const parsed = Number(value);

  if (!Number.isFinite(parsed) || parsed <= 0) {
    throw new CliError('config_error', `${name} must be a positive number`, {
      details: { field: name, value },
    });
  }

  return parsed;
}

export function resolveConfig({ flags = {}, env = process.env, fileConfig = {} } = {}) {
  const apiKey = flags.apiKey ?? env.MEMORIES_API_KEY ?? fileConfig.apiKey ?? null;
  const baseUrl = flags.baseUrl ?? env.MEMORIES_BASE_URL ?? fileConfig.baseUrl ?? 'https://mavi-backend.memories.ai/serve/api/v2';
  const modelGatewayBaseUrl =
    flags.modelGatewayBaseUrl ??
    env.MEMORIES_MODEL_GATEWAY_BASE_URL ??
    fileConfig.modelGatewayBaseUrl ??
    baseUrl;
  const timeoutMs = parsePositiveNumber(
    flags.timeoutMs ?? env.MEMORIES_TIMEOUT_MS ?? fileConfig.timeoutMs ?? 30000,
    'timeoutMs',
  );
  const pollIntervalMs = parsePositiveNumber(
    flags.pollIntervalMs ?? env.MEMORIES_POLL_INTERVAL_MS ?? fileConfig.pollIntervalMs ?? 2000,
    'pollIntervalMs',
  );

  if (!apiKey) {
    throw new CliError('config_error', 'Missing required MEMORIES_API_KEY');
  }

  return {
    apiKey,
    baseUrl,
    modelGatewayBaseUrl,
    timeoutMs,
    pollIntervalMs,
  };
}
