import { CliError } from '../errors.mjs';
import { memoriesRequest } from '../client.mjs';

export async function runChat({ args, config, fetchImpl }) {
  const modelIndex = args.indexOf('--model');
  const promptIndex = args.indexOf('--prompt');
  const model = modelIndex === -1 ? null : args[modelIndex + 1];
  const prompt = promptIndex === -1 ? null : args[promptIndex + 1];

  if (!model || !prompt) {
    throw new CliError('validation_error', 'Usage: memories chat --model <MODEL> --prompt <TEXT>');
  }

  const response = await memoriesRequest({
    config,
    family: 'model-gateway',
    method: 'POST',
    path: '/chat/completions',
    json: {
      model,
      messages: [{ role: 'user', content: prompt }],
    },
    fetchImpl,
  });

  const choice = response.body.choices?.[0] ?? {};
  return {
    ok: true,
    task: 'chat',
    request: { model },
    result: {
      model: response.body.model ?? model,
      outputText: choice.message?.content ?? '',
      finishReason: choice.finish_reason ?? null,
      usage: response.body.usage ?? null,
    },
    raw: response.body,
  };
}
