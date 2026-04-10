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

test('memoriesRequest aborts hung requests using config timeoutMs', async () => {
  await assert.rejects(
    () =>
      memoriesRequest({
        config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 5 },
        path: '/health',
        fetchImpl: async (url, init) =>
          new Promise((resolve, reject) => {
            assert.ok(init.signal);
            init.signal.addEventListener('abort', () => {
              reject(new DOMException('The operation was aborted.', 'AbortError'));
            });
          }),
      }),
    (error) => {
      assert.equal(error.code, 'timeout');
      assert.equal(error.details.timeoutMs, 5);
      return true;
    },
  );
});

test('memoriesRequest maps 401 and 403 responses to auth_error', async () => {
  for (const status of [401, 403]) {
    await assert.rejects(
      () =>
        memoriesRequest({
          config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
          path: '/protected',
          fetchImpl: async () =>
            new Response(JSON.stringify({ error: 'forbidden' }), {
              status,
              headers: { 'content-type': 'application/json' },
            }),
        }),
      (error) => {
        assert.equal(error.code, 'auth_error');
        assert.equal(error.details.status, status);
        return true;
      },
    );
  }
});

test('memoriesRequest maps 404 responses to not_found', async () => {
  await assert.rejects(
    () =>
      memoriesRequest({
        config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
        path: '/missing',
        fetchImpl: async () =>
          new Response(JSON.stringify({ error: 'missing' }), {
            status: 404,
            headers: { 'content-type': 'application/json' },
          }),
      }),
    (error) => {
      assert.equal(error.code, 'not_found');
      assert.equal(error.details.status, 404);
      return true;
    },
  );
});

test('memoriesRequest preserves api_error for non-auth non-404 failures', async () => {
  await assert.rejects(
    () =>
      memoriesRequest({
        config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
        path: '/boom',
        fetchImpl: async () =>
          new Response(JSON.stringify({ error: 'boom' }), {
            status: 500,
            headers: { 'content-type': 'application/json' },
          }),
      }),
    (error) => {
      assert.equal(error.code, 'api_error');
      assert.equal(error.details.status, 500);
      return true;
    },
  );
});

test('memoriesRequest converts malformed json bodies into a stable cli error', async () => {
  await assert.rejects(
    () =>
      memoriesRequest({
        config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
        path: '/health',
        fetchImpl: async () =>
          new Response('{', {
            status: 200,
            headers: { 'content-type': 'application/json' },
          }),
      }),
    (error) => {
      assert.equal(error.code, 'api_error');
      assert.equal(error.details.status, 200);
      assert.equal(error.details.phase, 'parse_json');
      return true;
    },
  );
});

test('memoriesRequest converts empty json bodies into a stable cli error', async () => {
  await assert.rejects(
    () =>
      memoriesRequest({
        config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
        path: '/health',
        fetchImpl: async () =>
          new Response('', {
            status: 200,
            headers: { 'content-type': 'application/json' },
          }),
      }),
    (error) => {
      assert.equal(error.code, 'api_error');
      assert.equal(error.details.status, 200);
      assert.equal(error.details.phase, 'parse_json');
      return true;
    },
  );
});
