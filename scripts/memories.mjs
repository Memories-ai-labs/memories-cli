#!/usr/bin/env node

import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { CliError, formatError } from './lib/errors.mjs';

export async function runCli(argv, { env = process.env } = {}) {
  const [command] = argv;

  if (!command) {
    throw new CliError('unsupported', 'Missing command');
  }

  throw new CliError('unsupported', `Unsupported command: ${command}`);
}

const entryPath = process.argv[1] ? path.resolve(process.argv[1]) : null;
const modulePath = fileURLToPath(import.meta.url);

if (entryPath && modulePath === entryPath) {
  runCli(process.argv.slice(2)).catch((error) => {
    process.stderr.write(`${JSON.stringify(formatError(error))}\n`);
    process.exit(1);
  });
}
