import test from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

import { runCli } from '../scripts/memories.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const cliPath = path.join(__dirname, '..', 'scripts', 'memories.mjs');

test('cli prints structured json errors to stderr for invalid commands', () => {
  const result = spawnSync(process.execPath, [cliPath, 'nope'], {
    encoding: 'utf8',
    env: { ...process.env, MEMORIES_API_KEY: 'test-key' },
  });

  assert.notEqual(result.status, 0);
  assert.equal(result.stdout, '');

  const error = JSON.parse(result.stderr.trim());
  assert.equal(error.ok, false);
  assert.equal(error.error.code, 'unsupported');
});

test('runCli returns command json on stdout for successful commands', async () => {
  const result = await runCli(['upload', '--video-url', 'https://example.com/demo.mp4'], {
    env: { ...process.env, MEMORIES_API_KEY: 'test-key' },
    fetchImpl: async () => new Response(JSON.stringify({ upload_id: 'upload-1', video_id: 'video-1', status: 'queued' }), {
      status: 200,
      headers: { 'content-type': 'application/json' },
    }),
  });

  assert.equal(result.ok, true);
  assert.equal(result.task, 'upload');
  assert.equal(result.result.uploadId, 'upload-1');
});
