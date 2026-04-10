import fs from 'node:fs/promises';

import { CliError } from './errors.mjs';

function pickBaseUrl(config, family) {
  if (family === 'model-gateway') {
    return config.modelGatewayBaseUrl ?? config.baseUrl;
  }

  return config.baseUrl;
}

function createTimeoutSignal(timeoutMs) {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);
  return { signal: controller.signal, cancel: () => clearTimeout(timeoutId) };
}

function mapErrorCode(status) {
  if (status === 401 || status === 403) {
    return 'auth_error';
  }
  if (status === 404) {
    return 'not_found';
  }
  return 'api_error';
}

async function readJsonBody(response) {
  try {
    return await response.json();
  } catch {
    throw new CliError('api_error', `Invalid JSON response for status ${response.status}`, {
      retryable: false,
      details: {
        status: response.status,
        contentType: response.headers.get('content-type') ?? '',
        phase: 'parse_json',
      },
    });
  }
}

export async function memoriesRequest({
  config,
  family = 'video-intelligence',
  method = 'GET',
  path,
  json,
  headers = {},
  outputPath = null,
  fetchImpl = fetch,
  writeFile = fs.writeFile,
}) {
  const url = `${pickBaseUrl(config, family)}${path}`;
  const requestHeaders = {
    Authorization: `Bearer ${config.apiKey}`,
    ...headers,
  };
  const { signal, cancel } = createTimeoutSignal(config.timeoutMs);

  if (json !== undefined) {
    requestHeaders['Content-Type'] = 'application/json';
  }

  let response;
  try {
    response = await fetchImpl(url, {
      method,
      headers: requestHeaders,
      body: json === undefined ? undefined : JSON.stringify(json),
      signal,
    });
  } catch (error) {
    if (signal.aborted) {
      throw new CliError('timeout', `Request timed out after ${config.timeoutMs}ms`, {
        retryable: true,
        details: { timeoutMs: config.timeoutMs },
      });
    }

    throw error;
  } finally {
    cancel();
  }

  const contentType = response.headers.get('content-type') ?? '';
  if (!response.ok) {
    const body = contentType.includes('json') ? await readJsonBody(response) : await response.text();
    throw new CliError(mapErrorCode(response.status), `Request failed with status ${response.status}`, {
      retryable: response.status >= 500,
      details: { status: response.status, body },
    });
  }

  if (!contentType.includes('json')) {
    if (!outputPath) {
      throw new CliError('validation_error', 'Binary response requires --output');
    }

    const bytes = new Uint8Array(await response.arrayBuffer());
    await writeFile(outputPath, bytes);
    return { status: response.status, headers: Object.fromEntries(response.headers), outputPath };
  }

  return {
    status: response.status,
    headers: Object.fromEntries(response.headers),
    body: await readJsonBody(response),
  };
}
