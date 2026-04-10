#!/usr/bin/env node

import { resolveConfig } from './lib/config.mjs';
import { CliError, formatError } from './lib/errors.mjs';

export async function runCli(argv, { env = process.env } = {}) {
  resolveConfig({ env });
  const [command] = argv;

  if (!command) {
    throw new CliError('unsupported', 'Missing command');
  }

  throw new CliError('unsupported', `Unsupported command: ${command}`);
}

if (process.argv[1] && import.meta.url.endsWith('/memories.mjs')) {
  runCli(process.argv.slice(2)).catch((error) => {
    process.stderr.write(`${JSON.stringify(formatError(error))}\n`);
    process.exit(1);
  });
}
