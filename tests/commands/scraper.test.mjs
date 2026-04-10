import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { runScraper } from '../../scripts/lib/commands/scraper.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

test('runScraper normalizes root-array and root-object payloads into result.items', async () => {
  const rootArray = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'fixtures', 'scraper', 'root-array.json'), 'utf8'));
  const rootObject = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'fixtures', 'scraper', 'root-object.json'), 'utf8'));

  const arrayResult = await runScraper({
    args: ['comments', '--video-id', 'abc'],
    config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
    fetchImpl: async () => new Response(JSON.stringify(rootArray), {
      status: 200,
      headers: { 'content-type': 'application/json' },
    }),
  });
  const objectResult = await runScraper({
    args: ['comments', '--video-id', 'abc'],
    config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
    fetchImpl: async () => new Response(JSON.stringify(rootObject), {
      status: 200,
      headers: { 'content-type': 'application/json' },
    }),
  });

  assert.equal(arrayResult.result.items.length, 2);
  assert.equal(objectResult.result.items.length, 1);
  assert.equal(objectResult.result.page.nextPageToken, 'page-2');
});

test('runScraper includes supported flags in the request query string', async () => {
  const rootArray = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'fixtures', 'scraper', 'root-array.json'), 'utf8'));

  await runScraper({
    args: ['comments', '--video-id', 'abc', '--page-token', 'page-2'],
    config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
    fetchImpl: async (url) => {
      assert.equal(url, 'https://example.com/v2/scraper/comments?video_id=abc&page_token=page-2');
      return new Response(JSON.stringify(rootArray), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      });
    },
  });
});

test('runScraper rejects unsupported payload roots with a stable CliError', async () => {
  await assert.rejects(
    () => runScraper({
      args: ['comments', '--video-id', 'abc'],
      config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
      fetchImpl: async () => new Response('null', {
        status: 200,
        headers: { 'content-type': 'application/json' },
      }),
    }),
    (error) => error.code === 'api_error' && error.message === 'Unsupported scraper payload for comments',
  );
});

test('runScraper rejects object payloads whose items field is not an array', async () => {
  await assert.rejects(
    () => runScraper({
      args: ['comments', '--video-id', 'abc'],
      config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
      fetchImpl: async () => new Response(JSON.stringify({ items: {} }), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      }),
    }),
    (error) => error.code === 'api_error' && error.message === 'Unsupported scraper payload for comments',
  );
});
