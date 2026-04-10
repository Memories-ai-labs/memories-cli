# memories-cli

JSON-first CLI for the memories.ai Video Intelligence API and model gateway.

## Install And Test

```sh
npm install --prefix tools/memories-cli
npm test --prefix tools/memories-cli
```

## Environment

- `MEMORIES_API_KEY`: required
- `MEMORIES_BASE_URL`: optional override for Video Intelligence API requests
- `MEMORIES_MODEL_GATEWAY_BASE_URL`: optional override for chat/model-gateway requests
- `MEMORIES_TIMEOUT_MS`: optional request timeout in milliseconds
- `MEMORIES_POLL_INTERVAL_MS`: optional async polling interval in milliseconds

## Commands

- `memories upload --video-url <URL>`
- `memories transcribe submit --video-id <VIDEO_ID>`
- `memories transcribe status --task-id <TASK_ID>`
- `memories transcribe wait --task-id <TASK_ID>`
- `memories embeddings text --text <TEXT>`
- `memories embeddings image ...`
- `memories embeddings video ...`
- `memories chat --model <MODEL> --prompt <TEXT>`
- `memories social <kind> ...`
- `memories scraper <kind> ...`
- `memories api request <METHOD> <PATH> [--output <FILE>]`

## Error Contract

Failures print JSON to `stderr` with this shape:

```json
{
  "ok": false,
  "error": {
    "code": "timeout",
    "message": "Polling timed out before the task completed",
    "retryable": true,
    "details": {}
  }
}
```
