from __future__ import annotations

import argparse
import sys
from typing import Any, Sequence

from memories_cli.config import load_file_config, resolve_config
from memories_cli.errors import CliError
from memories_cli.families import handle_raw_request
from memories_cli.families.v1 import (
    handle_v1_audio_transcription,
    handle_v1_delete_videos,
    handle_v1_download,
    handle_v1_list_videos,
    handle_v1_video_transcription,
    handle_v1_upload_creator,
    handle_v1_upload_file,
    handle_v1_upload_hashtag,
    handle_v1_upload_platform_url,
    handle_v1_upload_url,
    handle_v1_videos_by_task_id,
)
from memories_cli.families.v2 import (
    handle_v2_social_mai_transcript,
    handle_v2_social_metadata,
    handle_v2_social_transcript,
    handle_v2_transcribe,
    validate_platform,
)
from memories_cli.output import emit_error, emit_success


class MemoriesArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise CliError("validation_error", message)


def _unsupported_handler(
    args: argparse.Namespace,
    _: Any,
    transport: Any | None = None,
) -> dict[str, Any]:
    del transport
    raise CliError(
        "unsupported",
        f"Command is not implemented: {getattr(args, 'command_name', None)}",
        details={"command": getattr(args, "command_name", None)},
    )


def _add_upload_metadata_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--callback")
    parser.add_argument("--unique-id")
    parser.add_argument("--datetime-taken")
    parser.add_argument("--camera-model")
    parser.add_argument("--latitude", type=float)
    parser.add_argument("--longitude", type=float)
    parser.add_argument("--tag", dest="tags", action="append", default=[])
    parser.add_argument(
        "--retain-original-video",
        action=argparse.BooleanOptionalAction,
        default=None,
    )
    parser.add_argument("--video-transcription-prompt")


def _add_task_submission_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--callback")
    parser.add_argument("--unique-id")


def _add_asset_id_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--asset-id", required=True)


def _add_social_arguments(
    parser: argparse.ArgumentParser, *, require_channel: bool
) -> None:
    parser.add_argument("--platform", required=True, type=validate_platform)
    parser.add_argument("--video-url", required=True)
    if require_channel:
        parser.add_argument("--channel", required=True)


def build_parser() -> argparse.ArgumentParser:
    parser = MemoriesArgumentParser(prog="memories")
    parser.add_argument("--api-key")
    parser.add_argument("--v1-base-url")
    parser.add_argument("--v2-base-url")
    parser.add_argument("--timeout-ms")

    families = parser.add_subparsers(dest="command_group", required=True)

    v1_parser = families.add_parser("v1", help="v1 endpoints")
    v1_commands = v1_parser.add_subparsers(dest="v1_command", required=True)
    upload_file_parser = v1_commands.add_parser("upload-file", help="upload file")
    upload_file_parser.add_argument("--file", required=True, dest="file_path")
    _add_upload_metadata_arguments(upload_file_parser)
    upload_file_parser.set_defaults(
        handler=handle_v1_upload_file,
        command_name="upload-file",
    )

    upload_url_parser = v1_commands.add_parser("upload-url", help="upload url")
    upload_url_parser.add_argument("--url", required=True)
    _add_upload_metadata_arguments(upload_url_parser)
    upload_url_parser.set_defaults(
        handler=handle_v1_upload_url,
        command_name="upload-url",
    )

    upload_platform_url_parser = v1_commands.add_parser(
        "upload-platform-url", help="upload platform url"
    )
    upload_platform_url_parser.add_argument("--url", required=True)
    _add_task_submission_arguments(upload_platform_url_parser)
    upload_platform_url_parser.set_defaults(
        handler=handle_v1_upload_platform_url,
        command_name="upload-platform-url",
    )

    upload_creator_parser = v1_commands.add_parser(
        "upload-creator", help="upload creator"
    )
    upload_creator_parser.add_argument("--platform")
    upload_creator_parser.add_argument("--creator", required=True)
    _add_task_submission_arguments(upload_creator_parser)
    upload_creator_parser.set_defaults(
        handler=handle_v1_upload_creator,
        command_name="upload-creator",
    )

    upload_hashtag_parser = v1_commands.add_parser(
        "upload-hashtag", help="upload hashtag"
    )
    upload_hashtag_parser.add_argument("--platform")
    upload_hashtag_parser.add_argument("--hashtag", required=True)
    _add_task_submission_arguments(upload_hashtag_parser)
    upload_hashtag_parser.set_defaults(
        handler=handle_v1_upload_hashtag,
        command_name="upload-hashtag",
    )

    videos_by_task_id_parser = v1_commands.add_parser(
        "videos-by-task-id", help="videos by task id"
    )
    videos_by_task_id_parser.add_argument("--task-id", required=True)
    videos_by_task_id_parser.add_argument("--unique-id")
    videos_by_task_id_parser.set_defaults(
        handler=handle_v1_videos_by_task_id,
        command_name="videos-by-task-id",
    )

    list_videos_parser = v1_commands.add_parser("list-videos", help="list videos")
    list_videos_parser.add_argument("--page-no", type=int, default=1)
    list_videos_parser.add_argument("--page-size", type=int, default=20)
    list_videos_parser.set_defaults(
        handler=handle_v1_list_videos,
        command_name="list-videos",
    )

    download_parser = v1_commands.add_parser("download", help="download video")
    download_parser.add_argument("--video-no", required=True)
    download_parser.add_argument("--output", required=True)
    download_parser.add_argument("--unique-id")
    download_parser.set_defaults(
        handler=handle_v1_download,
        command_name="download",
    )

    video_transcription_parser = v1_commands.add_parser(
        "video-transcription", help="video transcription"
    )
    video_transcription_parser.add_argument("--video-no", required=True)
    video_transcription_parser.add_argument("--unique-id")
    video_transcription_parser.set_defaults(
        handler=handle_v1_video_transcription,
        command_name="video-transcription",
    )

    audio_transcription_parser = v1_commands.add_parser(
        "audio-transcription", help="audio transcription"
    )
    audio_transcription_parser.add_argument("--video-no", required=True)
    audio_transcription_parser.add_argument("--unique-id")
    audio_transcription_parser.set_defaults(
        handler=handle_v1_audio_transcription,
        command_name="audio-transcription",
    )

    delete_videos_parser = v1_commands.add_parser("delete-videos", help="delete videos")
    delete_videos_parser.add_argument(
        "--video-no", dest="video_nos", action="append", required=True
    )
    delete_videos_parser.add_argument("--unique-id")
    delete_videos_parser.add_argument("--yes", action="store_true")
    delete_videos_parser.set_defaults(
        handler=handle_v1_delete_videos,
        command_name="delete-videos",
    )

    v2_parser = families.add_parser("v2", help="v2 endpoints")
    v2_groups = v2_parser.add_subparsers(dest="v2_group", required=True)

    transcribe_parser = v2_groups.add_parser(
        "transcribe", help="v2 transcribe endpoints"
    )
    transcribe_commands = transcribe_parser.add_subparsers(
        dest="transcribe_command", required=True
    )
    for name, path, is_async in [
        ("sync-audio", "/transcriptions/sync-generate-audio", False),
        ("sync-speaker", "/transcriptions/sync-generate-speaker", False),
        ("async-audio", "/transcriptions/async-generate-audio", True),
        ("async-summary", "/transcriptions/async-summary", True),
        ("async-video", "/transcriptions/async-generate-video", True),
        ("async-speaker", "/transcriptions/async-generate-speaker", True),
        (
            "async-multi-speaker",
            "/transcriptions/async-generate-multi-speaker",
            True,
        ),
    ]:
        command_parser = transcribe_commands.add_parser(
            name, help=name.replace("-", " ")
        )
        _add_asset_id_argument(command_parser)
        command_parser.set_defaults(
            handler=handle_v2_transcribe,
            command_name=name,
            v2_path=path,
            v2_async=is_async,
        )

    social_parser = v2_groups.add_parser("social", help="v2 social endpoints")
    social_commands = social_parser.add_subparsers(dest="social_command", required=True)
    for name, handler, require_channel in [
        ("metadata", handle_v2_social_metadata, True),
        ("transcript", handle_v2_social_transcript, True),
        ("mai-transcript", handle_v2_social_mai_transcript, False),
    ]:
        command_parser = social_commands.add_parser(name, help=name.replace("-", " "))
        _add_social_arguments(command_parser, require_channel=require_channel)
        command_parser.set_defaults(handler=handler, command_name=name)

    raw_parser = families.add_parser("raw", help="raw HTTP requests")
    raw_commands = raw_parser.add_subparsers(dest="raw_command", required=True)
    request_parser = raw_commands.add_parser(
        "request",
        help="issue a raw request",
        formatter_class=argparse.RawTextHelpFormatter,
        epilog=(
            "Example paths:\n"
            "  /serve/api/v1/get_video_transcription\n"
            "  /youtube/video/metadata"
        ),
    )
    request_parser.add_argument(
        "--family", choices=("v1", "v2"), required=True, dest="target_family"
    )
    request_parser.add_argument("--method", required=True)
    request_parser.add_argument("--path", required=True)
    request_parser.add_argument(
        "--query", action="append", default=[], metavar="key=value"
    )
    request_parser.add_argument("--json-file", metavar="<PATH>")
    request_parser.add_argument("--output", metavar="<FILE>")
    request_parser.set_defaults(handler=handle_raw_request, command_name="raw-request")

    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    config_override: Any | None = None,
    transport: Any | None = None,
) -> int:
    parser = build_parser()

    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
        if args.handler is _unsupported_handler:
            config = None
        else:
            config = (
                config_override
                if config_override is not None
                else resolve_config(flags=args, file_config=load_file_config())
            )
        payload = args.handler(args, config, transport=transport)
        emit_success(payload)
        return 0
    except CliError as error:
        emit_error(error.to_payload())
        return 1
    except Exception as error:
        emit_error(
            CliError(
                "request_error",
                "Unexpected error",
                details={"type": type(error).__name__},
            ).to_payload()
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
