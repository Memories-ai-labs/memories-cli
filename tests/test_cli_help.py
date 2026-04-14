import argparse

from memories_cli.cli import build_parser


def child_help(parser, *tokens):
    current = parser
    for token in tokens:
        subparsers = next(
            (
                action
                for action in current._actions
                if isinstance(action, argparse._SubParsersAction)
            ),
            None,
        )
        assert subparsers is not None, f"No subparsers found for {token!r}"
        current = subparsers.choices[token]
    return current.format_help()


def test_top_level_help_lists_families_and_config_flags():
    help_text = build_parser().format_help()

    assert "v1" in help_text
    assert "v2" in help_text
    assert "raw" in help_text
    assert "--api-key" in help_text
    assert "--v1-base-url" in help_text
    assert "--v2-base-url" in help_text
    assert "--timeout-ms" in help_text


def test_v1_help_lists_upload_and_video_commands():
    parser = build_parser()
    help_text = child_help(parser, "v1")

    assert "upload-file" in help_text
    assert "videos-by-task-id" in help_text
    assert "delete-videos" in help_text


def test_v2_help_lists_transcribe_and_social_subcommands():
    parser = build_parser()

    transcribe_help = child_help(parser, "v2", "transcribe")
    social_help = child_help(parser, "v2", "social")

    assert "sync-audio" in transcribe_help
    assert "mai-transcript" in social_help


def test_raw_request_help_lists_paths_and_payload_flags():
    parser = build_parser()
    help_text = child_help(parser, "raw", "request")

    assert "/serve/api/v1/get_video_transcription" in help_text
    assert "/youtube/video/metadata" in help_text
    assert "--family" in help_text
    assert "--method" in help_text
    assert "--path" in help_text
    assert "--query key=value" in help_text
    assert "--json-file <PATH>" in help_text
    assert "--output <FILE>" in help_text


def test_raw_request_parse_keeps_root_group_and_target_family_distinct():
    args = build_parser().parse_args(
        ["raw", "request", "--family", "v1", "--method", "GET", "--path", "/ping"]
    )

    assert args.command_group == "raw"
    assert args.target_family == "v1"
    assert args.command_name == "raw-request"
