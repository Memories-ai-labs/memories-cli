import test from 'node:test';
import assert from 'node:assert/strict';

import { memoriesRequest } from '../scripts/lib/client.mjs';

test('memoriesRequest injects bearer auth and parses json responses', async () => {
  let seen = null;
  const result = await memoriesRequest({
    config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
    family: 'video-intelligence',
    path: '/upload/status',
    fetchImpl: async (url, init) => {
      seen = { url, init };
      return new Response(JSON.stringify({ ok: true, id: 'upload-1' }), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      });
    },
  });

  assert.equal(seen.url, 'https://example.com/v2/upload/status');
  assert.equal(seen.init.headers.Authorization, 'Bearer test-key');
  assert.deepEqual(result.body, { ok: true, id: 'upload-1' });
});

test('memoriesRequest writes binary responses to disk only when outputPath is provided', async (t) => {
  const writes = [];
  const result = await memoriesRequest({
    config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
    family: 'video-intelligence',
    path: '/download/demo',
    outputPath: '/tmp/demo.bin',
    writeFile: async (filePath, bytes) => writes.push({ filePath, size: bytes.length }),
    fetchImpl: async () => new Response(Uint8Array.from([1, 2, 3]), {
      status: 200,
      headers: { 'content-type': 'application/octet-stream' },
    }),
  });

  assert.equal(result.outputPath, '/tmp/demo.bin');
  assert.deepEqual(writes, [{ filePath: '/tmp/demo.bin', size: 3 }]);
});
