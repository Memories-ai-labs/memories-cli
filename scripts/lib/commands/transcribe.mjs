import { CliError } from '../errors.mjs';
import { memoriesRequest } from '../client.mjs';
import { waitForTask } from '../async.mjs';

function normalizeStatus(body) {
  const status = body.status ?? 'queued';
  if (status === 'success') return 'completed';
  if (status === 'processing' || status === 'in_progress') return 'running';
  return status;
}

function normalizeResult(body) {
  const status = normalizeStatus(body);
  return {
    taskId: body.task_id,
    status,
    completed: status === 'completed',
    output: status === 'completed' ? { text: body.text ?? body.transcript ?? '' } : undefined,
  };
}

export async function runTranscribe({ args, config, fetchImpl, sleep }) {
  const [mode] = args;
  if (!mode) {
    throw new CliError('validation_error', 'Usage: memories transcribe <submit|status|wait> ...');
  }

  if (mode === 'submit') {
    const videoIdIndex = args.indexOf('--video-id');
    const videoId = videoIdIndex === -1 ? null : args[videoIdIndex + 1];
    if (!videoId) {
      throw new CliError('validation_error', 'Missing required --video-id');
    }
    const response = await memoriesRequest({
      config,
      method: 'POST',
      path: '/transcriptions/async',
      json: { video_id: videoId },
      fetchImpl,
    });

    return {
      ok: true,
      task: 'transcribe',
      request: { mode: 'submit', videoId },
      result: normalizeResult(response.body),
      raw: response.body,
    };
  }

  if (mode !== 'status' && mode !== 'wait') {
    throw new CliError('validation_error', 'Usage: memories transcribe <submit|status|wait> ...');
  }

  const taskIdIndex = args.indexOf('--task-id');
  const taskId = taskIdIndex === -1 ? null : args[taskIdIndex + 1];
  if (!taskId) {
    throw new CliError('validation_error', 'Missing required --task-id');
  }

  const readStatus = async () => {
    const response = await memoriesRequest({
      config,
      path: `/transcriptions/${taskId}`,
      fetchImpl,
    });
    return normalizeResult(response.body);
  };

  const result = mode === 'wait'
    ? await waitForTask({ readStatus, timeoutMs: config.timeoutMs, pollIntervalMs: config.pollIntervalMs, sleep })
    : await readStatus();

  return {
    ok: true,
    task: 'transcribe',
    request: { mode, taskId },
    result,
    raw: result,
  };
}
