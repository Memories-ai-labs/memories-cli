import test from 'node:test';
import assert from 'node:assert/strict';

import { resolveConfig } from '../scripts/lib/config.mjs';

test('resolveConfig prefers flags over env over config file', () => {
  const result = resolveConfig({
    flags: { apiKey: 'flag-key', timeoutMs: 1000 },
    env: {
      MEMORIES_API_KEY: 'env-key',
      MEMORIES_TIMEOUT_MS: '2000',
      MEMORIES_BASE_URL: 'https://env.example/v2',
    },
    fileConfig: {
      apiKey: 'file-key',
      timeoutMs: 3000,
      baseUrl: 'https://file.example/v2',
    },
  });

  assert.equal(result.apiKey, 'flag-key');
  assert.equal(result.timeoutMs, 1000);
  assert.equal(result.baseUrl, 'https://env.example/v2');
});

test('resolveConfig defaults model gateway base url to base url', () => {
  const result = resolveConfig({
    env: {
      MEMORIES_API_KEY: 'env-key',
      MEMORIES_BASE_URL: 'https://mavi-backend.memories.ai/serve/api/v2',
    },
  });

  assert.equal(result.modelGatewayBaseUrl, 'https://mavi-backend.memories.ai/serve/api/v2');
});

test('resolveConfig throws a config_error when the api key is missing', () => {
  assert.throws(
    () => resolveConfig({ env: {}, fileConfig: {} }),
    /MEMORIES_API_KEY|api key/i,
  );
});

test('resolveConfig throws a config_error for invalid numeric env values', () => {
  assert.throws(
    () => resolveConfig({
      env: {
        MEMORIES_API_KEY: 'env-key',
        MEMORIES_TIMEOUT_MS: 'abc',
      },
    }),
    /timeout|config_error/i,
  );

  assert.throws(
    () => resolveConfig({
      env: {
        MEMORIES_API_KEY: 'env-key',
        MEMORIES_POLL_INTERVAL_MS: '0',
      },
    }),
    /poll|config_error/i,
  );
});

test('resolveConfig throws a config_error for invalid numeric flag values', () => {
  assert.throws(
    () => resolveConfig({
      flags: {
        apiKey: 'flag-key',
        timeoutMs: -1,
      },
    }),
    /timeout|config_error/i,
  );
});
