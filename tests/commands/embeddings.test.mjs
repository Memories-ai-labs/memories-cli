import test from 'node:test';
import assert from 'node:assert/strict';

import { runEmbeddings } from '../../scripts/lib/commands/embeddings.mjs';

test('runEmbeddings normalizes text embedding output', async () => {
  const result = await runEmbeddings({
    args: ['text', '--text', 'hello world'],
    config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
    fetchImpl: async () => new Response(JSON.stringify({ model: 'text-embed', data: [{ embedding: [0.1, 0.2] }] }), {
      status: 200,
      headers: { 'content-type': 'application/json' },
    }),
  });

  assert.equal(result.task, 'embeddings');
  assert.equal(result.result.model, 'text-embed');
  assert.equal(result.result.count, 1);
  assert.deepEqual(result.result.embeddings, [[0.1, 0.2]]);
});
