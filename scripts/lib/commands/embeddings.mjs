import { CliError } from '../errors.mjs';
import { memoriesRequest } from '../client.mjs';

function readRequiredValue(args, flag, usage) {
  const index = args.indexOf(flag);
  const value = index === -1 ? null : args[index + 1];

  if (!value || value.startsWith('--')) {
    throw new CliError('validation_error', usage);
  }

  return value;
}

export async function runEmbeddings({ args, config, fetchImpl }) {
  const [kind] = args;
  const usage = 'Usage: memories embeddings <text|image|video> ...';
  if (!['text', 'image', 'video'].includes(kind)) {
    throw new CliError('validation_error', usage);
  }

  const json =
    kind === 'text'
      ? { text: readRequiredValue(args, '--text', usage) }
      : kind === 'image'
        ? { image_url: readRequiredValue(args, '--image-url', usage) }
        : { video_url: readRequiredValue(args, '--video-url', usage) };

  const response = await memoriesRequest({
    config,
    method: 'POST',
    path: `/embeddings/${kind}`,
    json,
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
