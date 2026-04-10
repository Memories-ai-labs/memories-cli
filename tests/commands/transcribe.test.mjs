import test from 'node:test';
import assert from 'node:assert/strict';

import { runTranscribe } from '../../scripts/lib/commands/transcribe.mjs';

test('runTranscribe submit returns a stable task contract', async () => {
  const result = await runTranscribe({
    args: ['submit', '--video-id', 'video-1'],
    config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000, pollIntervalMs: 1 },
    fetchImpl: async () => new Response(JSON.stringify({ task_id: 'task-1', status: 'queued' }), {
      status: 200,
      headers: { 'content-type': 'application/json' },
    }),
  });

  assert.equal(result.result.taskId, 'task-1');
  assert.equal(result.result.status, 'queued');
});

test('runTranscribe submit requires --video-id', async () => {
  await assert.rejects(
    () => runTranscribe({
      args: ['submit'],
      config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000, pollIntervalMs: 1 },
    }),
    (error) => error.code === 'validation_error',
  );
});

test('runTranscribe rejects unsupported modes', async () => {
  await assert.rejects(
    () => runTranscribe({
      args: ['nope', '--task-id', 'task-1'],
      config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000, pollIntervalMs: 1 },
    }),
    (error) => error.code === 'validation_error',
  );
});

test('runTranscribe wait polls until completion', async () => {
  let calls = 0;
  const result = await runTranscribe({
    args: ['wait', '--task-id', 'task-1'],
    config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000, pollIntervalMs: 0 },
    fetchImpl: async () => {
      calls += 1;
      const body = calls === 1
        ? { task_id: 'task-1', status: 'running' }
        : { task_id: 'task-1', status: 'completed', text: 'hello' };

      return new Response(JSON.stringify(body), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      });
    },
    sleep: async () => {},
  });

  assert.equal(result.result.taskId, 'task-1');
  assert.equal(result.result.status, 'completed');
  assert.equal(result.result.output.text, 'hello');
});

test('runTranscribe normalizes processing variants to running', async () => {
  for (const upstreamStatus of ['processing', 'in_progress']) {
    const result = await runTranscribe({
      args: ['status', '--task-id', 'task-1'],
      config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000, pollIntervalMs: 1 },
      fetchImpl: async () => new Response(JSON.stringify({ task_id: 'task-1', status: upstreamStatus }), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      }),
    });

    assert.equal(result.result.taskId, 'task-1');
    assert.equal(result.result.status, 'running');
    assert.equal(result.result.completed, false);
  }
});
