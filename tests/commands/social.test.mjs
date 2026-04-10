import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { runSocial } from '../../scripts/lib/commands/social.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

test('runSocial normalizes metadata and transcript payloads into result.items', async () => {
  const metadata = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'fixtures', 'social', 'metadata.json'), 'utf8'));
  const transcript = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'fixtures', 'social', 'transcript.json'), 'utf8'));

  const metadataResult = await runSocial({
    args: ['metadata', '--video-id', 'abc'],
    config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
    fetchImpl: async () => new Response(JSON.stringify(metadata), {
      status: 200,
      headers: { 'content-type': 'application/json' },
    }),
  });
  const transcriptResult = await runSocial({
    args: ['transcript', '--video-id', 'abc'],
    config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
    fetchImpl: async () => new Response(JSON.stringify(transcript), {
      status: 200,
      headers: { 'content-type': 'application/json' },
    }),
  });

  assert.equal(metadataResult.result.kind, 'metadata');
  assert.equal(metadataResult.result.items.length, 1);
  assert.equal(transcriptResult.result.kind, 'transcript');
  assert.equal(transcriptResult.result.items.length, 2);
});

test('runSocial includes supported flags in the request query string', async () => {
  const metadata = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'fixtures', 'social', 'metadata.json'), 'utf8'));

  await runSocial({
    args: ['metadata', '--video-id', 'abc', '--page-token', 'page-2'],
    config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
    fetchImpl: async (url) => {
      assert.equal(url, 'https://example.com/v2/youtube/metadata?video_id=abc&page_token=page-2');
      return new Response(JSON.stringify(metadata), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      });
    },
  });
});

test('runSocial rejects unsupported payload roots with a stable CliError', async () => {
  await assert.rejects(
    () => runSocial({
      args: ['metadata', '--video-id', 'abc'],
      config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
      fetchImpl: async () => new Response('null', {
        status: 200,
        headers: { 'content-type': 'application/json' },
      }),
    }),
    (error) => error.code === 'api_error' && error.message === 'Unsupported social payload for metadata',
  );
});
