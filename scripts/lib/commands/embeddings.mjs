import { CliError } from '../errors.mjs';
import { memoriesRequest } from '../client.mjs';

export async function runEmbeddings({ args, config, fetchImpl }) {
  const [kind] = args;
  if (!['text', 'image', 'video'].includes(kind)) {
    throw new CliError('validation_error', 'Usage: memories embeddings <text|image|video> ...');
  }

  const textIndex = args.indexOf('--text');
  const inputText = textIndex === -1 ? null : args[textIndex + 1];
  const response = await memoriesRequest({
    config,
    method: 'POST',
    path: `/embeddings/${kind}`,
    json: kind === 'text' ? { text: inputText } : {},
    fetchImpl,
  });

  const embeddings = (response.body.data ?? []).map((item) => item.embedding ?? item.vector ?? item);
  return {
    ok: true,
    task: 'embeddings',
    request: { kind },
    result: {
      model: response.body.model ?? null,
      embeddings,
      count: embeddings.length,
    },
    raw: response.body,
  };
}
