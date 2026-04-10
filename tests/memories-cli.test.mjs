import test from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { spawn, spawnSync } from 'node:child_process';
import { mkdir, mkdtemp, readFile, rm, symlink, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

import { runCli } from '../scripts/memories.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const cliPath = path.join(__dirname, '..', 'scripts', 'memories.mjs');

async function withBinSymlink(t) {
  const tempDir = await mkdtemp(path.join(os.tmpdir(), 'memories-cli-test-'));
  t.after(async () => {
    await rm(tempDir, { recursive: true, force: true });
  });

  const binPath = path.join(tempDir, 'memories');
  await symlink(cliPath, binPath);
  return { tempDir, binPath };
}

function createJsonServer(t, handler) {
  const server = http.createServer(handler);
  t.after(() => new Promise((resolve, reject) => {
    server.close((error) => {
      if (error) {
        reject(error);
        return;
      }

      resolve();
    });
  }));

  return new Promise((resolve, reject) => {
    server.listen(0, '127.0.0.1', () => {
      const address = server.address();
      resolve(`http://127.0.0.1:${address.port}`);
    });
    server.on('error', reject);
  });
}

function runProcess(command, args, options) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, options);
    let stdout = '';
    let stderr = '';

    child.stdout.on('data', (chunk) => {
      stdout += chunk;
    });
    child.stderr.on('data', (chunk) => {
      stderr += chunk;
    });
    child.on('error', reject);
    child.on('close', (status, signal) => {
      resolve({ status, signal, stdout, stderr });
    });
  });
}

test('cli prints structured json errors to stderr for invalid commands via bin-style path', async (t) => {
  const { binPath } = await withBinSymlink(t);
  const result = spawnSync(process.execPath, [binPath, 'nope'], {
    encoding: 'utf8',
    env: { ...process.env, MEMORIES_API_KEY: 'test-key' },
  });

  assert.notEqual(result.status, 0);
  assert.equal(result.stdout, '');

  const error = JSON.parse(result.stderr.trim());
  assert.equal(error.ok, false);
  assert.equal(error.error.code, 'unsupported');
});

test('cli prints successful command json to stdout via bin-style path', async (t) => {
  const { binPath } = await withBinSymlink(t);
  const baseUrl = await createJsonServer(t, async (request, response) => {
    if (request.method !== 'POST' || request.url !== '/upload') {
      response.writeHead(404, { 'content-type': 'application/json' });
      response.end(JSON.stringify({ error: 'not_found' }));
      return;
    }

    let body = '';
    for await (const chunk of request) {
      body += chunk;
    }

    assert.deepEqual(JSON.parse(body), { video_url: 'https://example.com/demo.mp4' });

    response.writeHead(200, { 'content-type': 'application/json' });
    response.end(JSON.stringify({ upload_id: 'upload-1', video_id: 'video-1', status: 'queued' }));
  });

  const result = await runProcess(process.execPath, [binPath, 'upload', '--video-url', 'https://example.com/demo.mp4'], {
    env: {
      ...process.env,
      MEMORIES_API_KEY: 'test-key',
      MEMORIES_BASE_URL: baseUrl,
    },
  });

  assert.equal(result.status, 0);
  assert.equal(result.stderr, '');

  const payload = JSON.parse(result.stdout.trim());
  assert.equal(payload.ok, true);
  assert.equal(payload.task, 'upload');
  assert.equal(payload.result.uploadId, 'upload-1');
});

test('importing the cli module does not auto-execute', () => {
  const result = spawnSync(
    process.execPath,
    [
      '--input-type=module',
      '-e',
      `import ${JSON.stringify(cliPath)};`,
    ],
    {
      encoding: 'utf8',
      env: { ...process.env, MEMORIES_API_KEY: 'test-key' },
    },
  );

  assert.equal(result.status, 0);
  assert.equal(result.stdout, '');
  assert.equal(result.stderr, '');
});

test('cli forwards api request --output for binary responses via bin-style path', async (t) => {
  const { tempDir, binPath } = await withBinSymlink(t);
  const outputPath = path.join(tempDir, 'artifact.bin');
  const baseUrl = await createJsonServer(t, (_request, response) => {
    response.writeHead(200, { 'content-type': 'application/octet-stream' });
    response.end(Buffer.from([1, 2, 3]));
  });

  const result = await runProcess(process.execPath, [binPath, 'api', 'request', 'GET', '/artifact', '--output', outputPath], {
    env: {
      ...process.env,
      MEMORIES_API_KEY: 'test-key',
      MEMORIES_BASE_URL: baseUrl,
    },
  });

  assert.equal(result.status, 0);
  assert.equal(result.stderr, '');

  const payload = JSON.parse(result.stdout.trim());
  const bytes = await readFile(outputPath);

  assert.equal(payload.ok, true);
  assert.equal(payload.task, 'api_request');
  assert.equal(payload.result.outputPath, outputPath);
  assert.deepEqual([...bytes], [1, 2, 3]);
});

test('runCli loads local config file fallback when env is unset', async () => {
  const result = await runCli(['upload', '--video-url', 'https://example.com/demo.mp4'], {
    env: {},
    homedir: () => '/tmp/memories-home',
    readFile: async (filePath) => {
      assert.equal(filePath, '/tmp/memories-home/.openclaw/memories/config.json');
      return JSON.stringify({
        apiKey: 'file-key',
        baseUrl: 'https://file.example/v2',
      });
    },
    fetchImpl: async (url, init) => {
      assert.equal(url, 'https://file.example/v2/upload');
      assert.equal(init.headers.Authorization, 'Bearer file-key');
      return new Response(JSON.stringify({ upload_id: 'upload-1', video_id: 'video-1', status: 'queued' }), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      });
    },
  });

  assert.equal(result.ok, true);
  assert.equal(result.result.uploadId, 'upload-1');
});

test('cli executable loads local config file fallback from ~/.openclaw/memories/config.json', async (t) => {
  const { binPath } = await withBinSymlink(t);
  const homeDir = await mkdtemp(path.join(os.tmpdir(), 'memories-cli-home-'));
  const configDir = path.join(homeDir, '.openclaw', 'memories');
  await mkdir(configDir, { recursive: true });
  const baseUrl = await createJsonServer(t, async (request, response) => {
    if (request.method !== 'POST' || request.url !== '/upload') {
      response.writeHead(404, { 'content-type': 'application/json' });
      response.end(JSON.stringify({ error: 'not_found' }));
      return;
    }

    let body = '';
    for await (const chunk of request) {
      body += chunk;
    }

    assert.deepEqual(JSON.parse(body), { video_url: 'https://example.com/from-config.mp4' });

    response.writeHead(200, { 'content-type': 'application/json' });
    response.end(JSON.stringify({ upload_id: 'upload-2', video_id: 'video-2', status: 'queued' }));
  });
  await writeFile(path.join(configDir, 'config.json'), JSON.stringify({ apiKey: 'file-key', baseUrl }));
  t.after(async () => {
    await rm(homeDir, { recursive: true, force: true });
  });

  const result = await runProcess(process.execPath, [binPath, 'upload', '--video-url', 'https://example.com/from-config.mp4'], {
    env: {
      ...process.env,
      HOME: homeDir,
    },
  });

  assert.equal(result.status, 0);
  assert.equal(result.stderr, '');

  const payload = JSON.parse(result.stdout.trim());
  assert.equal(payload.ok, true);
  assert.equal(payload.result.uploadId, 'upload-2');
});
