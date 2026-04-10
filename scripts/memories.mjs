#!/usr/bin/env node

import fs from 'node:fs';
import path from 'node:path';

import { CliError, formatError } from './lib/errors.mjs';
import { loadLocalConfig, resolveConfig } from './lib/config.mjs';
import { runApiRequest } from './lib/commands/api-request.mjs';
import { runUpload } from './lib/commands/upload.mjs';
import { runTranscribe } from './lib/commands/transcribe.mjs';
import { runEmbeddings } from './lib/commands/embeddings.mjs';
import { runChat } from './lib/commands/chat.mjs';
import { runSocial } from './lib/commands/social.mjs';
import { runScraper } from './lib/commands/scraper.mjs';

function parseOutputFlag(args) {
  const outputIndex = args.indexOf('--output');
  if (outputIndex === -1) {
    return { args, outputPath: undefined };
  }

  const outputPath = args[outputIndex + 1];
  if (!outputPath || outputPath.startsWith('--')) {
    throw new CliError('validation_error', 'Usage: memories api request <METHOD> <PATH> [--output <FILE>]');
  }

  return {
    outputPath,
    args: args.filter((_, index) => index !== outputIndex && index !== outputIndex + 1),
  };
}

function isDirectExecution(runtimeProcess = globalThis.process) {
  const entryPath = runtimeProcess.argv[1];
  if (!entryPath) {
    return false;
  }

  try {
    const modulePath = fs.realpathSync.native(new URL(import.meta.url));
    const resolvedEntryPath = fs.realpathSync.native(path.resolve(entryPath));
    return resolvedEntryPath === modulePath;
  } catch {
    return false;
  }
}

export async function runCli(argv, { env = globalThis.process.env, fetchImpl, sleep, fileConfig, homedir, readFile } = {}) {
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

  const resolvedFileConfig = fileConfig ?? await loadLocalConfig({ homedir, readFile });
  const config = resolveConfig({ env, fileConfig: resolvedFileConfig });

  if (command === 'upload') {
    return runUpload({ args: [subcommand, ...rest].filter(Boolean), config, fetchImpl });
  }
  if (command === 'transcribe') {
    return runTranscribe({ args: [subcommand, ...rest].filter(Boolean), config, fetchImpl, sleep });
  }
  if (command === 'api' && subcommand === 'request') {
    const { args, outputPath } = parseOutputFlag(rest);
    return runApiRequest({ args, config, fetchImpl, outputPath });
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

const process = isDirectExecution() ? globalThis.process : { ...globalThis.process, argv: [globalThis.process.argv[0], ''] };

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
