import fs from 'node:fs/promises';

import { CliError } from './errors.mjs';

function pickBaseUrl(config, family) {
  if (family === 'model-gateway') {
    return config.modelGatewayBaseUrl ?? config.baseUrl;
  }

  return config.baseUrl;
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

  if (json !== undefined) {
    requestHeaders['Content-Type'] = 'application/json';
  }

  const response = await fetchImpl(url, {
    method,
    headers: requestHeaders,
    body: json === undefined ? undefined : JSON.stringify(json),
  });

  const contentType = response.headers.get('content-type') ?? '';
  if (!response.ok) {
    const body = contentType.includes('json') ? await response.json() : await response.text();
    throw new CliError('api_error', `Request failed with status ${response.status}`, {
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
    body: await response.json(),
  };
}
