import { CliError } from '../errors.mjs';
import { memoriesRequest } from '../client.mjs';

function readRequiredValue(args, flag) {
  const index = args.indexOf(flag);
  const value = index === -1 ? null : args[index + 1];

  if (!value || value.startsWith('--')) {
    return null;
  }

  return value;
}

export async function runChat({ args, config, fetchImpl }) {
  const model = readRequiredValue(args, '--model');
  const prompt = readRequiredValue(args, '--prompt');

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
