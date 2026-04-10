#!/usr/bin/env node

import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { CliError, formatError } from './lib/errors.mjs';
import { resolveConfig } from './lib/config.mjs';
import { runApiRequest } from './lib/commands/api-request.mjs';
import { runUpload } from './lib/commands/upload.mjs';
import { runTranscribe } from './lib/commands/transcribe.mjs';
import { runEmbeddings } from './lib/commands/embeddings.mjs';
import { runChat } from './lib/commands/chat.mjs';
import { runSocial } from './lib/commands/social.mjs';
import { runScraper } from './lib/commands/scraper.mjs';

export async function runCli(argv, { env = process.env, fetchImpl, sleep } = {}) {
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

const entryPath = process.argv[1] ? path.resolve(process.argv[1]) : null;
const modulePath = fileURLToPath(import.meta.url);

if (entryPath && modulePath === entryPath) {
  runCli(process.argv.slice(2)).catch((error) => {
    process.stderr.write(`${JSON.stringify(formatError(error))}\n`);
    process.exit(1);
  });
}
