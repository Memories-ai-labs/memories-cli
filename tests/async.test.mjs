import test from 'node:test';
import assert from 'node:assert/strict';

import { waitForTask } from '../scripts/lib/async.mjs';

test('waitForTask returns the first completed payload', async () => {
  const seen = [];
  const result = await waitForTask({
    pollIntervalMs: 0,
    timeoutMs: 1000,
    readStatus: async () => {
      seen.push('poll');
      return seen.length === 2
        ? { taskId: 'task-1', status: 'completed', completed: true, output: { text: 'done' } }
        : { taskId: 'task-1', status: 'running', completed: false };
    },
    sleep: async () => {},
  });

  assert.equal(result.status, 'completed');
  assert.equal(result.output.text, 'done');
});
