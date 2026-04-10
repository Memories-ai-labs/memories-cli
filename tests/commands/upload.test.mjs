import test from 'node:test';
import assert from 'node:assert/strict';

import { runUpload } from '../../scripts/lib/commands/upload.mjs';

test('runUpload returns the stable upload envelope', async () => {
  const result = await runUpload({
    args: ['--video-url', 'https://example.com/demo.mp4'],
    config: { apiKey: 'test-key', baseUrl: 'https://example.com/v2', timeoutMs: 1000 },
    fetchImpl: async () => new Response(JSON.stringify({ upload_id: 'upload-1', video_id: 'video-1', status: 'queued' }), {
      status: 200,
      headers: { 'content-type': 'application/json' },
    }),
  });

  assert.equal(result.ok, true);
  assert.equal(result.task, 'upload');
  assert.equal(result.result.uploadId, 'upload-1');
  assert.equal(result.result.videoId, 'video-1');
});
