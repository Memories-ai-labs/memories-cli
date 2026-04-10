import test from 'node:test';
import assert from 'node:assert/strict';

import { runApiRequest } from '../../scripts/lib/commands/api-request.mjs';

test('runApiRequest returns the stable raw request result envelope', async () => {
  const result = await runApiRequest({
    args: ['GET', '/health'],
    config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
    fetchImpl: async () => new Response(JSON.stringify({ status: 'ok' }), {
      status: 200,
      headers: { 'content-type': 'application/json', 'x-request-id': 'req-1' },
    }),
  });

  assert.equal(result.ok, true);
  assert.equal(result.task, 'api_request');
  assert.equal(result.result.status, 200);
  assert.equal(result.result.body.status, 'ok');
});

test('runApiRequest normalizes request paths that omit the leading slash', async () => {
  let seenUrl = null;
  const result = await runApiRequest({
    args: ['GET', 'health'],
    config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
    fetchImpl: async (url) => {
      seenUrl = url;
      return new Response(JSON.stringify({ status: 'ok' }), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      });
    },
  });

  assert.equal(seenUrl, 'https://example.com/v2/health');
  assert.equal(result.request.path, '/health');
});
