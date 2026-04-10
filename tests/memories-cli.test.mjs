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

test('runCli reports unsupported commands before config validation', async () => {
  await assert.rejects(
    () => runCli(['nope'], { env: {} }),
    (error) => error.code === 'unsupported',
  );
});

test('runCli still resolves config for supported top-level commands', async () => {
  await assert.rejects(
    () => runCli(['upload', '--video-url', 'https://example.com/demo.mp4'], { env: {} }),
    (error) => error.code === 'config_error',
  );
});

test('runCli resolves config for embeddings and chat commands', async () => {
  await assert.rejects(
    () => runCli(['embeddings', 'text', '--text', 'hello world'], { env: {} }),
    (error) => error.code === 'config_error',
  );

  await assert.rejects(
    () => runCli(['chat', '--model', 'gemini-2.5-flash', '--prompt', 'hello'], { env: {} }),
    (error) => error.code === 'config_error',
  );

  await assert.rejects(
    () => runCli(['social', 'metadata', '--video-id', 'abc'], { env: {} }),
    (error) => error.code === 'config_error',
  );

  await assert.rejects(
    () => runCli(['scraper', 'comments', '--video-id', 'abc'], { env: {} }),
    (error) => error.code === 'config_error',
  );
});

test('importing the cli module does not auto-execute', () => {
  const result = spawnSync(
    process.execPath,
    [
      '--input-type=module',
      '-e',
      `import ${JSON.stringify(cliPath)};`,
    ],
    {
      encoding: 'utf8',
      env: {},
    },
  );

  assert.equal(result.status, 0);
  assert.equal(result.stdout, '');
  assert.equal(result.stderr, '');
});
