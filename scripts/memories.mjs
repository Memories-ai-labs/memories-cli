#!/usr/bin/env node

import { pathToFileURL } from 'node:url';

import { CliError, formatError } from './lib/errors.mjs';
import { resolveConfig } from './lib/config.mjs';
import { runApiRequest } from './lib/commands/api-request.mjs';
import { runUpload } from './lib/commands/upload.mjs';
import { runTranscribe } from './lib/commands/transcribe.mjs';
import { runEmbeddings } from './lib/commands/embeddings.mjs';
import { runChat } from './lib/commands/chat.mjs';
import { runSocial } from './lib/commands/social.mjs';
import { runScraper } from './lib/commands/scraper.mjs';

export async function runCli(argv, { env = globalThis.process.env, fetchImpl, sleep } = {}) {
  const [command, subcommand, ...rest] = argv;

  if (!command) {
    throw new CliError('unsupported', 'Unsupported command:');
  }

  const isSupportedCommand =
    command === 'upload' ||
    command === 'transcribe' ||
    command === 'embeddings' ||
    command === 'chat' ||
    command === 'social' ||
    command === 'scraper' ||
    (command === 'api' && subcommand === 'request');
  if (!isSupportedCommand) {
    throw new CliError('unsupported', `Unsupported command: ${argv.join(' ')}`.trim());
  }

  const config = resolveConfig({ env });

  if (command === 'upload') {
    return runUpload({ args: [subcommand, ...rest].filter(Boolean), config, fetchImpl });
  }
  if (command === 'transcribe') {
    return runTranscribe({ args: [subcommand, ...rest].filter(Boolean), config, fetchImpl, sleep });
  }
  if (command === 'api' && subcommand === 'request') {
    return runApiRequest({ args: rest, config, fetchImpl });
  }

  if (command === 'embeddings') {
    return runEmbeddings({ args: [subcommand, ...rest].filter(Boolean), config, fetchImpl });
  }
  if (command === 'chat') {
    return runChat({ args: [subcommand, ...rest].filter(Boolean), config, fetchImpl });
  }
  if (command === 'social') {
    return runSocial({ args: [subcommand, ...rest].filter(Boolean), config, fetchImpl });
  }
  if (command === 'scraper') {
    return runScraper({ args: [subcommand, ...rest].filter(Boolean), config, fetchImpl });
  }

  throw new CliError('unsupported', `Unsupported command: ${argv.join(' ')}`.trim());
}

function resolveEntrypointProcess(runtimeProcess = globalThis.process) {
  const entrypointUrl = runtimeProcess.argv[1] ? pathToFileURL(runtimeProcess.argv[1]).href : null;

  if (entrypointUrl === import.meta.url) {
    return runtimeProcess;
  }

  return {
    ...runtimeProcess,
    argv: [runtimeProcess.argv[0], ''],
  };
}

const process = resolveEntrypointProcess();

if (process.argv[1] && import.meta.url.endsWith('/memories.mjs')) {
  runCli(process.argv.slice(2))
    .then((result) => {
      process.stdout.write(`${JSON.stringify(result, null, 2)}\n`);
    })
    .catch((error) => {
      process.stderr.write(`${JSON.stringify(formatError(error), null, 2)}\n`);
      process.exit(1);
    });
}
