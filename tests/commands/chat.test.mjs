import test from 'node:test';
import assert from 'node:assert/strict';

import { runChat } from '../../scripts/lib/commands/chat.mjs';

test('runChat uses the model gateway and returns a stable chat contract', async () => {
  const result = await runChat({
    args: ['--model', 'gemini-2.5-flash', '--prompt', 'Summarize this meeting'],
    config: {
      apiKey: 'test-key',
      baseUrl: 'https://example.com/v2',
      modelGatewayBaseUrl: 'https://gateway.example/v2',
      timeoutMs: 1000,
    },
    fetchImpl: async (url) => {
      assert.equal(url, 'https://gateway.example/v2/chat/completions');
      return new Response(JSON.stringify({
        model: 'gemini-2.5-flash',
        choices: [{ message: { content: 'summary' }, finish_reason: 'stop' }],
        usage: { total_tokens: 10 },
      }), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      });
    },
  });

  assert.equal(result.result.model, 'gemini-2.5-flash');
  assert.equal(result.result.outputText, 'summary');
  assert.equal(result.result.finishReason, 'stop');
});

test('runChat rejects missing and flag-shaped model or prompt values', async () => {
  for (const args of [
    ['--prompt', 'Summarize this meeting'],
    ['--model', 'gemini-2.5-flash'],
    ['--model', '--prompt', 'Summarize this meeting'],
    ['--model', 'gemini-2.5-flash', '--prompt', '--json'],
  ]) {
    await assert.rejects(
      () => runChat({
        args,
        config: {
          apiKey: 'test-key',
          baseUrl: 'https://example.com/v2',
          modelGatewayBaseUrl: 'https://gateway.example/v2',
          timeoutMs: 1000,
        },
        fetchImpl: async () => {
          throw new Error('fetch should not be called');
        },
      }),
      (error) => error.code === 'validation_error',
    );
  }
});
