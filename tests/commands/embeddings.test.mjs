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

test('runEmbeddings rejects missing or valueless text input', async () => {
  await assert.rejects(
    () => runEmbeddings({
      args: ['text'],
      config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
      fetchImpl: async () => {
        throw new Error('fetch should not be called');
      },
    }),
    (error) => error.code === 'validation_error',
  );

  await assert.rejects(
    () => runEmbeddings({
      args: ['text', '--text', '--other-flag'],
      config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
      fetchImpl: async () => {
        throw new Error('fetch should not be called');
      },
    }),
    (error) => error.code === 'validation_error',
  );
});

test('runEmbeddings sends image and video source urls', async () => {
  const requests = [];
  const fetchImpl = async (_url, init) => {
    requests.push(JSON.parse(init.body));
    return new Response(JSON.stringify({ model: 'embed-model', data: [{ vector: [1, 2, 3] }] }), {
      status: 200,
      headers: { 'content-type': 'application/json' },
    });
  };

  await runEmbeddings({
    args: ['image', '--image-url', 'https://example.com/image.png'],
    config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
    fetchImpl,
  });

  await runEmbeddings({
    args: ['video', '--video-url', 'https://example.com/video.mp4'],
    config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
    fetchImpl,
  });

  assert.deepEqual(requests, [
    { image_url: 'https://example.com/image.png' },
    { video_url: 'https://example.com/video.mp4' },
  ]);
});

test('runEmbeddings rejects missing or valueless image and video input', async () => {
  for (const args of [
    ['image'],
    ['image', '--image-url', '--other-flag'],
    ['video'],
    ['video', '--video-url', '--other-flag'],
  ]) {
    await assert.rejects(
      () => runEmbeddings({
        args,
        config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
        fetchImpl: async () => {
          throw new Error('fetch should not be called');
        },
      }),
      (error) => error.code === 'validation_error',
    );
  }
});
