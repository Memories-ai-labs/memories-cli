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
    handle_v1_download_by_bucket_blob,
    handle_v1_get_metadata,
    handle_v1_list_unique_ids,
    handle_v1_list_videos,
    handle_v1_search,
    handle_v1_search_audio_transcripts,
    handle_v1_search_clips_by_image,
    handle_v1_search_public,
    handle_v1_search_public_audio_transcripts,
    handle_v1_search_public_similar_images,
    handle_v1_search_similar_images,
    handle_v1_upload_creator,
    handle_v1_upload_creator_public,
    handle_v1_upload_file,
    handle_v1_upload_hashtag,
    handle_v1_upload_hashtag_public,
    handle_v1_upload_image,
    handle_v1_upload_platform_url,
    handle_v1_upload_platform_url_public,
    handle_v1_upload_url,
    handle_v1_video_caption,
    handle_v1_video_transcription,
    handle_v1_videos_by_task_id,
)
from memories_cli.families.v2 import (
    handle_v2_caption_image,
    handle_v2_caption_video,
    handle_v2_caption_video_frame_description,
    handle_v2_chat_model,
    handle_v2_delete_asset,
    handle_v2_download_asset,
    handle_v2_download_by_bucket_blob,
    handle_v2_embeddings,
    handle_v2_extract_frames,
    handle_v2_get_metadata,
    handle_v2_scraper,
    handle_v2_social_mai_transcript,
    handle_v2_social_metadata,
    handle_v2_social_transcript,
    handle_v2_speech_to_text,
    handle_v2_stream_start,
    handle_v2_stream_stop,
    handle_v2_summary_video,
    handle_v2_transcribe,
    handle_v2_upload,
    handle_v2_upload_by_signed_url,
    handle_v2_upload_signed_url,
    validate_channel,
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
        parser.add_argument("--channel", required=True, type=validate_channel)


def _add_image_upload_metadata_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--unique-id")
    parser.add_argument("--datetime-taken")
    parser.add_argument("--camera-model")
    parser.add_argument("--latitude", type=float)
    parser.add_argument("--longitude", type=float)
    parser.add_argument("--tag", dest="tags", action="append", default=[])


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

    upload_image_parser = v1_commands.add_parser("upload-image", help="upload image(s)")
    upload_image_parser.add_argument(
        "--file", dest="file_paths", action="append", required=True
    )
    _add_image_upload_metadata_arguments(upload_image_parser)
    upload_image_parser.set_defaults(
        handler=handle_v1_upload_image,
        command_name="upload-image",
    )

    get_metadata_parser = v1_commands.add_parser("get-metadata", help="get video metadata")
    get_metadata_parser.add_argument("--video-no", required=True)
    get_metadata_parser.add_argument("--unique-id")
    get_metadata_parser.set_defaults(
        handler=handle_v1_get_metadata,
        command_name="get-metadata",
    )

    video_caption_parser = v1_commands.add_parser(
        "video-caption", help="visual scene caption"
    )
    video_caption_parser.add_argument("--video-no", required=True)
    video_caption_parser.add_argument("--unique-id")
    video_caption_parser.set_defaults(
        handler=handle_v1_video_caption,
        command_name="video-caption",
    )

    list_unique_ids_parser = v1_commands.add_parser(
        "list-unique-ids", help="list namespaces"
    )
    list_unique_ids_parser.set_defaults(
        handler=handle_v1_list_unique_ids,
        command_name="list-unique-ids",
    )

    download_blob_parser = v1_commands.add_parser(
        "download-by-bucket-blob", help="download by bucket/blob"
    )
    download_blob_parser.add_argument("--bucket", required=True)
    download_blob_parser.add_argument("--blob", required=True)
    download_blob_parser.add_argument("--output", required=True)
    download_blob_parser.set_defaults(
        handler=handle_v1_download_by_bucket_blob,
        command_name="download-by-bucket-blob",
    )

    search_parser = v1_commands.add_parser("search", help="private library search")
    search_parser.add_argument("--search-param", required=True)
    search_parser.add_argument(
        "--search-type",
        choices=("BY_CLIP", "BY_VIDEO", "BY_AUDIO", "BY_CAPTION", "BY_IMAGE"),
    )
    search_parser.add_argument("--unique-id")
    search_parser.add_argument("--top-k", type=int)
    search_parser.add_argument(
        "--filtering-level", choices=("low", "medium", "high")
    )
    search_parser.add_argument(
        "--video-no", dest="video_nos", action="append", default=[]
    )
    search_parser.add_argument("--tag")
    search_parser.add_argument("--camera-tag")
    search_parser.add_argument("--datetime-taken", type=int)
    search_parser.add_argument("--latitude", type=float)
    search_parser.add_argument("--longitude", type=float)
    search_parser.set_defaults(handler=handle_v1_search, command_name="search")

    search_similar_parser = v1_commands.add_parser(
        "search-similar-images", help="private image similar search"
    )
    search_similar_parser.add_argument("--file", required=True, dest="file_path")
    search_similar_parser.add_argument("--unique-id")
    search_similar_parser.add_argument("--similarity", type=float)
    search_similar_parser.set_defaults(
        handler=handle_v1_search_similar_images,
        command_name="search-similar-images",
    )

    search_clips_parser = v1_commands.add_parser(
        "search-clips-by-image", help="search clips within a video by image"
    )
    search_clips_parser.add_argument("--file", required=True, dest="file_path")
    search_clips_parser.add_argument("--video-no", required=True)
    search_clips_parser.add_argument("--prompt", required=True)
    search_clips_parser.add_argument("--unique-id")
    search_clips_parser.set_defaults(
        handler=handle_v1_search_clips_by_image,
        command_name="search-clips-by-image",
    )

    search_audio_parser = v1_commands.add_parser(
        "search-audio-transcripts", help="exact-phrase transcript search"
    )
    search_audio_parser.add_argument("--query", required=True)
    search_audio_parser.add_argument("--page", type=int)
    search_audio_parser.add_argument("--page-size", type=int)
    search_audio_parser.add_argument("--unique-id")
    search_audio_parser.set_defaults(
        handler=handle_v1_search_audio_transcripts,
        command_name="search-audio-transcripts",
    )

    upload_platform_url_public_parser = v1_commands.add_parser(
        "upload-platform-url-public", help="upload platform url (public library)"
    )
    upload_platform_url_public_parser.add_argument(
        "--video-url", dest="video_urls", action="append", required=True
    )
    upload_platform_url_public_parser.add_argument(
        "--tiktok-post-url", dest="tiktok_post_urls", action="append", default=[]
    )
    upload_platform_url_public_parser.add_argument("--unique-id")
    upload_platform_url_public_parser.add_argument("--callback-url")
    upload_platform_url_public_parser.add_argument(
        "--quality",
        choices=("360", "480", "720", "1080", "1440", "2160"),
    )
    upload_platform_url_public_parser.set_defaults(
        handler=handle_v1_upload_platform_url_public,
        command_name="upload-platform-url-public",
    )

    upload_creator_public_parser = v1_commands.add_parser(
        "upload-creator-public", help="upload creator (public library)"
    )
    upload_creator_public_parser.add_argument("--username", required=True)
    upload_creator_public_parser.add_argument("--scraper-cnt", type=int)
    upload_creator_public_parser.add_argument("--callback-url")
    upload_creator_public_parser.set_defaults(
        handler=handle_v1_upload_creator_public,
        command_name="upload-creator-public",
    )

    upload_hashtag_public_parser = v1_commands.add_parser(
        "upload-hashtag-public", help="upload hashtag (public library)"
    )
    upload_hashtag_public_parser.add_argument(
        "--hashtag", dest="hash_tags", action="append", required=True
    )
    upload_hashtag_public_parser.add_argument("--scraper-cnt", type=int)
    upload_hashtag_public_parser.set_defaults(
        handler=handle_v1_upload_hashtag_public,
        command_name="upload-hashtag-public",
    )

    search_public_parser = v1_commands.add_parser(
        "search-public", help="search public library"
    )
    search_public_parser.add_argument("--search-param", required=True)
    search_public_parser.add_argument(
        "--search-type", choices=("BY_VIDEO", "BY_AUDIO")
    )
    search_public_parser.add_argument(
        "--type",
        dest="platform_type",
        choices=("TIKTOK", "YOUTUBE", "INSTAGRAM"),
    )
    search_public_parser.add_argument("--top-k", type=int)
    search_public_parser.add_argument(
        "--filtering-level", choices=("low", "medium", "high")
    )
    search_public_parser.set_defaults(
        handler=handle_v1_search_public,
        command_name="search-public",
    )

    search_public_similar_parser = v1_commands.add_parser(
        "search-public-similar-images", help="search public images"
    )
    search_public_similar_parser.add_argument("--file", required=True, dest="file_path")
    search_public_similar_parser.add_argument(
        "--type",
        dest="platform_type",
        choices=("TIKTOK", "YOUTUBE", "INSTAGRAM"),
    )
    search_public_similar_parser.add_argument("--similarity", type=float)
    search_public_similar_parser.add_argument("--unique-id")
    search_public_similar_parser.set_defaults(
        handler=handle_v1_search_public_similar_images,
        command_name="search-public-similar-images",
    )

    search_public_audio_parser = v1_commands.add_parser(
        "search-public-audio-transcripts", help="search public transcripts"
    )
    search_public_audio_parser.add_argument("--query", required=True)
    search_public_audio_parser.add_argument("--page", type=int)
    search_public_audio_parser.add_argument("--page-size", type=int)
    search_public_audio_parser.set_defaults(
        handler=handle_v1_search_public_audio_transcripts,
        command_name="search-public-audio-transcripts",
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

    asset_parser = v2_groups.add_parser("asset", help="v2 asset management")
    asset_commands = asset_parser.add_subparsers(dest="asset_command", required=True)

    asset_upload_parser = asset_commands.add_parser("upload", help="upload asset file")
    asset_upload_parser.add_argument("--file", required=True, dest="file_path")
    asset_upload_parser.set_defaults(
        handler=handle_v2_upload, command_name="upload"
    )

    asset_signed_url_parser = asset_commands.add_parser(
        "upload-signed-url", help="get a signed upload URL"
    )
    asset_signed_url_parser.set_defaults(
        handler=handle_v2_upload_signed_url, command_name="upload-signed-url"
    )

    asset_upload_by_signed_url_parser = asset_commands.add_parser(
        "upload-by-signed-url", help="finalize a signed upload"
    )
    asset_upload_by_signed_url_parser.add_argument("--signed-url", required=True)
    asset_upload_by_signed_url_parser.add_argument("--asset-id")
    asset_upload_by_signed_url_parser.set_defaults(
        handler=handle_v2_upload_by_signed_url, command_name="upload-by-signed-url"
    )

    asset_download_parser = asset_commands.add_parser(
        "download", help="download asset by id"
    )
    asset_download_parser.add_argument("--asset-id", required=True)
    asset_download_parser.add_argument("--output", required=True)
    asset_download_parser.set_defaults(
        handler=handle_v2_download_asset, command_name="download"
    )

    asset_download_blob_parser = asset_commands.add_parser(
        "download-by-bucket-blob", help="download asset by bucket/blob"
    )
    asset_download_blob_parser.add_argument("--bucket", required=True)
    asset_download_blob_parser.add_argument("--blob", required=True)
    asset_download_blob_parser.add_argument("--output", required=True)
    asset_download_blob_parser.set_defaults(
        handler=handle_v2_download_by_bucket_blob,
        command_name="download-by-bucket-blob",
    )

    asset_delete_parser = asset_commands.add_parser("delete", help="delete asset")
    asset_delete_parser.add_argument("--asset-id", required=True)
    asset_delete_parser.add_argument("--yes", action="store_true")
    asset_delete_parser.set_defaults(
        handler=handle_v2_delete_asset, command_name="delete"
    )

    asset_metadata_parser = asset_commands.add_parser(
        "metadata", help="get asset metadata"
    )
    asset_metadata_parser.add_argument("--asset-id", required=True)
    asset_metadata_parser.set_defaults(
        handler=handle_v2_get_metadata, command_name="get-metadata"
    )

    asset_extract_frames_parser = asset_commands.add_parser(
        "extract-frames", help="extract frames from a video asset"
    )
    asset_extract_frames_parser.add_argument("--asset-id", required=True)
    asset_extract_frames_parser.add_argument("--interval", type=int)
    asset_extract_frames_parser.set_defaults(
        handler=handle_v2_extract_frames, command_name="extract-frames"
    )

    caption_parser = v2_groups.add_parser("caption", help="v2 caption endpoints")
    caption_commands = caption_parser.add_subparsers(
        dest="caption_command", required=True
    )

    caption_image_parser = caption_commands.add_parser("image", help="caption image")
    caption_image_parser.add_argument("--asset-id", required=True)
    caption_image_parser.add_argument("--prompt")
    caption_image_parser.add_argument("--model")
    caption_image_parser.set_defaults(
        handler=handle_v2_caption_image, command_name="caption-image"
    )

    caption_video_parser = caption_commands.add_parser("video", help="caption video")
    caption_video_parser.add_argument("--asset-id", required=True)
    caption_video_parser.add_argument("--prompt")
    caption_video_parser.add_argument("--model")
    caption_video_parser.add_argument(
        "--person", dest="persons", action="append", default=[]
    )
    caption_video_parser.set_defaults(
        handler=handle_v2_caption_video, command_name="caption-video"
    )

    caption_frames_parser = caption_commands.add_parser(
        "video-frame-description", help="video frame description"
    )
    caption_frames_parser.add_argument("--asset-id", required=True)
    caption_frames_parser.add_argument("--model")
    caption_frames_parser.set_defaults(
        handler=handle_v2_caption_video_frame_description,
        command_name="caption-video-frame-description",
    )

    summary_parser = v2_groups.add_parser("summary", help="v2 summary endpoints")
    summary_commands = summary_parser.add_subparsers(
        dest="summary_command", required=True
    )
    summary_video_parser = summary_commands.add_parser("video", help="summarize video")
    summary_video_parser.add_argument("--asset-id", required=True)
    summary_video_parser.add_argument("--prompt")
    summary_video_parser.add_argument("--model")
    summary_video_parser.set_defaults(
        handler=handle_v2_summary_video, command_name="summary-video"
    )

    embeddings_parser = v2_groups.add_parser("embeddings", help="v2 embeddings")
    embeddings_commands = embeddings_parser.add_subparsers(
        dest="embeddings_command", required=True
    )
    for kind in ("image", "video", "text"):
        sub = embeddings_commands.add_parser(kind, help=f"embeddings {kind}")
        sub.add_argument("--asset-id")
        sub.add_argument("--text")
        sub.add_argument("--model")
        sub.set_defaults(
            handler=handle_v2_embeddings,
            command_name=f"embeddings-{kind}",
            embeddings_kind=kind,
        )

    stt_parser = v2_groups.add_parser(
        "speech-to-text", help="unified transcription endpoint"
    )
    stt_parser.add_argument("--provider", required=True)
    stt_parser.add_argument("--asset-id")
    stt_parser.add_argument("--url")
    stt_parser.add_argument("--source-url")
    stt_parser.add_argument("--language-code")
    stt_parser.add_argument(
        "--diarize", action=argparse.BooleanOptionalAction, default=None
    )
    stt_parser.add_argument("--timestamps-granularity")
    stt_parser.add_argument("--num-speakers", type=int)
    stt_parser.add_argument(
        "--tag-audio-events", action=argparse.BooleanOptionalAction, default=None
    )
    stt_parser.set_defaults(
        handler=handle_v2_speech_to_text, command_name="speech-to-text"
    )

    scraper_parser = v2_groups.add_parser("scraper", help="v2 social scraper endpoints")
    scraper_commands = scraper_parser.add_subparsers(
        dest="scraper_command", required=True
    )
    for platform in ("tiktok", "youtube"):
        platform_parser = scraper_commands.add_parser(
            platform, help=f"{platform} scraper endpoints"
        )
        platform_subs = platform_parser.add_subparsers(
            dest=f"{platform}_scraper_kind", required=True
        )
        for kind in ("video-detail", "comments", "comment-replies"):
            sub = platform_subs.add_parser(kind, help=f"{platform} {kind}")
            sub.add_argument("--video-url")
            sub.add_argument("--video-id")
            sub.add_argument("--comment-id")
            sub.add_argument("--cursor")
            sub.add_argument("--count", type=int)
            sub.set_defaults(
                handler=handle_v2_scraper,
                command_name=f"scraper-{platform}-{kind}",
                scraper_platform=platform,
                scraper_kind=kind,
            )

    model_parser = v2_groups.add_parser("model", help="v2 multimodal chat endpoints")
    model_commands = model_parser.add_subparsers(
        dest="model_command", required=True
    )
    model_family_kinds = [
        ("gemini", ("image", "video")),
        ("gpt", ("image",)),
        ("nova", ("image", "video")),
        ("qwen", ("image", "video")),
    ]
    for family_name, kinds in model_family_kinds:
        family_parser = model_commands.add_parser(family_name, help=family_name)
        family_subs = family_parser.add_subparsers(
            dest=f"{family_name}_kind", required=True
        )
        for kind in kinds:
            sub = family_subs.add_parser(kind, help=f"{family_name} {kind}")
            sub.add_argument("--asset-id")
            sub.add_argument("--image-url")
            sub.add_argument("--video-url")
            sub.add_argument("--prompt")
            sub.add_argument("--messages-file", metavar="<PATH>")
            sub.add_argument("--json-file", metavar="<PATH>")
            sub.set_defaults(
                handler=handle_v2_chat_model,
                command_name=f"{family_name}-{kind}",
                model_family=family_name,
                model_kind=kind,
            )

    stream_parser = v2_groups.add_parser("stream", help="v2 streaming endpoints")
    stream_commands = stream_parser.add_subparsers(
        dest="stream_command", required=True
    )
    for kind in ("audio", "video-moderation", "video-understanding"):
        kind_parser = stream_commands.add_parser(kind, help=f"stream {kind}")
        kind_subs = kind_parser.add_subparsers(
            dest=f"stream_{kind.replace('-', '_')}_command", required=True
        )
        start_parser = kind_subs.add_parser("start", help=f"start {kind} stream")
        start_parser.add_argument("--stream-url")
        start_parser.add_argument("--callback")
        start_parser.add_argument("--json-file", metavar="<PATH>")
        start_parser.set_defaults(
            handler=handle_v2_stream_start,
            command_name=f"stream-{kind}-start",
            stream_kind=kind,
        )

        stop_parser = kind_subs.add_parser("stop", help=f"stop {kind} stream")
        stop_parser.add_argument("--task-id", required=True)
        stop_parser.set_defaults(
            handler=handle_v2_stream_stop,
            command_name=f"stream-{kind}-stop",
            stream_kind=kind,
        )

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
