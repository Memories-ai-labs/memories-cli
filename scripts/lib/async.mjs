import { CliError } from './errors.mjs';

export async function waitForTask({ readStatus, timeoutMs, pollIntervalMs, sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms)) }) {
  const startedAt = Date.now();

  while (Date.now() - startedAt <= timeoutMs) {
    const result = await readStatus();
    if (result.status === 'completed') {
      return result;
    }
    if (result.status === 'failed') {
      throw new CliError('api_error', 'Task failed', { details: result });
    }
    await sleep(pollIntervalMs);
  }

  throw new CliError('timeout', 'Polling timed out before the task completed', { retryable: true });
}
