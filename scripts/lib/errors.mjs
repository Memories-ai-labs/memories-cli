export class CliError extends Error {
  constructor(code, message, { retryable = false, details = {} } = {}) {
    super(message);
    this.name = 'CliError';
    this.code = code;
    this.retryable = retryable;
    this.details = details;
  }
}

export function formatError(error) {
  if (error instanceof CliError) {
    return {
      ok: false,
      error: {
        code: error.code,
        message: error.message,
        retryable: error.retryable,
        details: error.details,
      },
    };
  }

  return {
    ok: false,
    error: {
      code: 'request_error',
      message: error.message,
      retryable: false,
      details: {},
    },
  };
}
