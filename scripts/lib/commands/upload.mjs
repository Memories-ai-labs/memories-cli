import { CliError } from '../errors.mjs';
import { memoriesRequest } from '../client.mjs';

export async function runUpload({ args, config, fetchImpl }) {
  const videoUrlIndex = args.indexOf('--video-url');
  if (videoUrlIndex === -1 || !args[videoUrlIndex + 1]) {
    throw new CliError('validation_error', 'Usage: memories upload --video-url <URL>');
  }

  const videoUrl = args[videoUrlIndex + 1];
  const response = await memoriesRequest({
    config,
    method: 'POST',
    path: '/upload',
    json: { video_url: videoUrl },
    fetchImpl,
  });

  return {
    ok: true,
    task: 'upload',
    request: { source: 'video_url', videoUrl },
    result: {
      uploadId: response.body.upload_id ?? null,
      videoId: response.body.video_id ?? null,
      status: response.body.status ?? 'queued',
    },
    raw: response.body,
  };
}
