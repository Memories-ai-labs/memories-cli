# memories-cli

JSON-first Python CLI for the memories.ai v1, v2, and raw HTTP workflows.

## Install

From the repo root, create and activate a virtualenv first. This avoids macOS/Homebrew `python3` environments where global `pip install` is externally managed:

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e "tools/memories-cli[dev]"
```

## Test

With the virtualenv still active, run:

```sh
python3 -m pytest tools/memories-cli/tests -q
```

## Configuration

- `MEMORIES_API_KEY`: required
- `MEMORIES_V1_BASE_URL`: optional override, defaults to `https://api.memories.ai`
- `MEMORIES_V2_BASE_URL`: optional override, defaults to `https://mavi-backend.memories.ai/serve/api/v2`
- `MEMORIES_TIMEOUT_MS`: optional override, defaults to `30000`

The CLI also reads `~/.openclaw/memories/config.json` when present.

## Help

```sh
memories --help
memories v1 --help
memories v2 --help
memories raw request --help
```

## Examples

V1 upload:

```sh
memories v1 upload-url \
  --url https://example.com/demo.mp4 \
  --callback https://example.com/callback \
  --unique-id upload-123
```

V1 download:

```sh
memories v1 download \
  --video-no VI568102998803353600 \
  --output ./demo.mp4
```

V2 transcription:

```sh
memories v2 transcribe sync-audio \
  --asset-id asset-123
```

V2 social:

```sh
memories v2 social metadata \
  --platform youtube \
  --video-url https://youtube.com/watch?v=1 \
  --channel memories.ai
```

Raw request:

```sh
memories raw request \
  --family v1 \
  --method GET \
  --path /serve/api/v1/get_video_transcription \
  --query video_no=VI568102998803353600
```

`delete-videos` is destructive and requires explicit confirmation:

```sh
memories v1 delete-videos \
  --video-no VI568102998803353600 \
  --yes
```

## JSON Contract

Successful commands print one JSON object to `stdout` and exit `0`:

```json
{
  "ok": true,
  "family": "v1",
  "command": "upload-url",
  "request": {
    "url": "https://example.com/demo.mp4",
    "callback": "https://example.com/callback",
    "uniqueId": "upload-123"
  },
  "result": {
    "videoNo": "VI568102998803353600"
  },
  "raw": {
    "message": "Success"
  }
}
```

Failed commands print one JSON object to `stderr` and exit non-zero:

```json
{
  "ok": false,
  "error": {
    "code": "validation_error",
    "message": "the following arguments are required: --video-no",
    "retryable": false,
    "details": {}
  }
}
```

`raw` contains the original API response body when the server returns JSON. Binary download commands report structured metadata in `result` and set `raw` to `null`.
