#!/bin/sh
set -eu

REPO_SLUG="${MEMORIES_INSTALL_REPO:-Memories-ai-labs/luci-oc-skills}"
GITHUB_BASE_URL="${MEMORIES_INSTALL_GITHUB_BASE_URL:-https://github.com}"
BIN_DIR=''
TMP_DIR=''
INSTALL_STAGING_PATH=''
REQUESTED_TAG=''
FORCE=0

usage() {
  printf '%s\n' 'usage: sh install.sh [--version VERSION] [--bin-dir PATH] [--force] [--help]'
}

fail() {
  printf '%s\n' "memories installer: $*" >&2
  exit 1
}

cleanup() {
  if [ -n "$INSTALL_STAGING_PATH" ] && [ -e "$INSTALL_STAGING_PATH" ]; then
    rm -f "$INSTALL_STAGING_PATH"
  fi

  if [ -n "$TMP_DIR" ] && [ -d "$TMP_DIR" ]; then
    rm -rf "$TMP_DIR"
  fi
}

trap cleanup EXIT HUP INT TERM

require_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    fail "Missing required command: $1"
  fi
}

detect_uname_s() {
  if [ -n "${MEMORIES_INSTALL_UNAME_S:-}" ]; then
    printf '%s\n' "$MEMORIES_INSTALL_UNAME_S"
    return
  fi

  uname -s
}

detect_uname_m() {
  if [ -n "${MEMORIES_INSTALL_UNAME_M:-}" ]; then
    printf '%s\n' "$MEMORIES_INSTALL_UNAME_M"
    return
  fi

  uname -m
}

detect_platform() {
  uname_s=$(detect_uname_s)
  uname_m=$(detect_uname_m)

  case "${uname_s}:${uname_m}" in
    Darwin:arm64)
      printf '%s\n' 'darwin-arm64'
      ;;
    Darwin:x86_64)
      fail 'Public Intel macOS release archives are temporarily unavailable; use the source install lane for now'
      ;;
    Linux:x86_64)
      printf '%s\n' 'linux-x64'
      ;;
    *)
      fail 'Supported targets: darwin-arm64, linux-x64'
      ;;
  esac
}

normalize_tag() {
  value=$1

  if [ -z "$value" ]; then
    fail 'Release version cannot be blank'
  fi

  case "$value" in
    memories-cli-v*)
      printf '%s\n' "$value"
      ;;
    *)
      printf '%s\n' "memories-cli-v${value}"
      ;;
  esac
}

resolve_release_api_base_url() {
  case "${GITHUB_BASE_URL%/}" in
    https://github.com)
      printf '%s\n' 'https://api.github.com'
      ;;
    *)
      printf '%s\n' "${GITHUB_BASE_URL%/}/api/v3"
      ;;
  esac
}

scan_release_page() {
  awk '
    function classify_object(object, tag) {
      if (!match(object, /"tag_name"[[:space:]]*:[[:space:]]*"memories-cli-v[^"]+"/)) {
        return ""
      }

      seen_memories = 1
      if (object ~ /"prerelease"[[:space:]]*:[[:space:]]*true/ || object ~ /"draft"[[:space:]]*:[[:space:]]*true/) {
        return ""
      }

      tag = substr(object, RSTART, RLENGTH)
      sub(/.*"tag_name"[[:space:]]*:[[:space:]]*"/, "", tag)
      sub(/".*/, "", tag)
      return tag
    }

    {
      for (i = 1; i <= length($0); i++) {
        ch = substr($0, i, 1)

        if (!escaped && !in_string && ch == "{") {
          if (depth == 0) {
            object = ""
          }
          depth++
        }

        if (depth > 0) {
          object = object ch
        }

        if (escaped) {
          escaped = 0
          continue
        }

        if (in_string) {
          if (ch == "\\") {
            escaped = 1
          } else if (ch == "\"") {
            in_string = 0
          }
          continue
        }

        if (ch == "\"") {
          in_string = 1
          continue
        }

        if (ch == "}") {
          depth--
          if (depth == 0) {
            tag = classify_object(object)
            if (tag != "") {
              print "stable:" tag
              found_stable = 1
              exit
            }
            object = ""
          }
        }
      }
    }

    END {
      if (!found_stable && seen_memories) {
        print "memories"
      }
    }
  '
}

resolve_latest_tag() {
  api_base_url=$(resolve_release_api_base_url)
  page=1
  saw_memories_release=0

  while :; do
    releases_api_url="${api_base_url}/repos/${REPO_SLUG}/releases?per_page=100&page=${page}"

    if ! releases_response=$(curl -fsSL "$releases_api_url"); then
      fail 'Failed to resolve latest release'
    fi

    page_result=$(printf '%s\n' "$releases_response" | scan_release_page)

    case "$page_result" in
      stable:*)
        printf '%s\n' "${page_result#stable:}"
        return
        ;;
      memories)
        saw_memories_release=1
        ;;
    esac

    case "$releases_response" in
      *'"tag_name"'*)
        page=$((page + 1))
        ;;
      *)
        if [ "$saw_memories_release" = '1' ]; then
          fail 'memories-cli releases exist, but no published stable releases exist yet'
        fi

        fail 'No published memories-cli releases exist yet'
        ;;
    esac
  done
}

ensure_release_tag_exists() {
  tag=$1
  tag_url="${GITHUB_BASE_URL%/}/${REPO_SLUG}/releases/tag/${tag}"

  if ! http_status=$(curl -sSL -o /dev/null -w '%{http_code}' "$tag_url"); then
    fail "Failed to verify release ${tag}"
  fi

  case "$http_status" in
    200)
      ;;
    404)
      fail "Release ${tag} does not exist"
      ;;
    *)
      fail "Failed to verify release ${tag} (HTTP ${http_status})"
      ;;
  esac
}

stage_binary() {
  source_path=$1
  target_path=$2

  INSTALL_STAGING_PATH="${BIN_DIR}/.memories.tmp.$$"
  if [ -e "$INSTALL_STAGING_PATH" ]; then
    fail "Failed to install memories to ${target_path}"
  fi

  if ! cp "$source_path" "$INSTALL_STAGING_PATH"; then
    fail "Failed to install memories to ${target_path}"
  fi

  if ! chmod 755 "$INSTALL_STAGING_PATH"; then
    fail "Failed to make ${target_path} executable"
  fi

  if ! mv -f "$INSTALL_STAGING_PATH" "$target_path"; then
    fail "Failed to install memories to ${target_path}"
  fi

  INSTALL_STAGING_PATH=''
}

select_checksum_cmd() {
  if command -v shasum >/dev/null 2>&1; then
    printf '%s\n' 'shasum'
    return
  fi

  if command -v sha256sum >/dev/null 2>&1; then
    printf '%s\n' 'sha256sum'
    return
  fi

  fail 'Missing required command: shasum or sha256sum'
}

verify_archive_checksum() {
  archive_path=$1
  checksum_path=$2
  archive_name=${archive_path##*/}
  checksum_cmd=$(select_checksum_cmd)
  expected_checksum=$(awk -v archive_name="$archive_name" '$2 == archive_name { print $1; exit }' "$checksum_path")

  if [ -z "$expected_checksum" ]; then
    fail "Checksum entry for ${archive_name} is missing"
  fi

  case "$checksum_cmd" in
    shasum)
      actual_checksum=$(shasum -a 256 "$archive_path" | awk '{print $1}')
      ;;
    sha256sum)
      actual_checksum=$(sha256sum "$archive_path" | awk '{print $1}')
      ;;
    *)
      fail 'Missing required command: shasum or sha256sum'
      ;;
  esac

  if [ "$actual_checksum" != "$expected_checksum" ]; then
    fail "Checksum verification failed for ${archive_name}"
  fi
}

while [ $# -gt 0 ]; do
  case "$1" in
    --version)
      if [ $# -lt 2 ]; then
        fail 'Missing value for --version'
      fi
      REQUESTED_TAG=$(normalize_tag "$2")
      shift 2
      ;;
    --bin-dir)
      if [ $# -lt 2 ]; then
        fail 'Missing value for --bin-dir'
      fi
      BIN_DIR=$2
      shift 2
      ;;
    --force)
      FORCE=1
      shift
      ;;
    --help)
      usage
      exit 0
      ;;
    *)
      fail "Unknown argument: $1"
      ;;
  esac
done

if [ -z "$BIN_DIR" ]; then
  BIN_DIR="${HOME}/.local/bin"
fi

require_cmd curl
require_cmd tar
require_cmd mktemp
require_cmd awk

platform=$(detect_platform)
if [ -n "$REQUESTED_TAG" ]; then
  release_tag=$REQUESTED_TAG
  ensure_release_tag_exists "$release_tag"
else
  release_tag=$(resolve_latest_tag)
fi
version=${release_tag#memories-cli-v}
archive_root="memories-v${version}-${platform}"
archive_name="${archive_root}.tar.gz"

TMP_DIR=$(mktemp -d)
archive_path="${TMP_DIR}/${archive_name}"
checksum_path="${TMP_DIR}/sha256sums.txt"
archive_url="${GITHUB_BASE_URL%/}/${REPO_SLUG}/releases/download/${release_tag}/${archive_name}"
checksum_url="${GITHUB_BASE_URL%/}/${REPO_SLUG}/releases/download/${release_tag}/sha256sums.txt"

if ! curl -fsSL "$archive_url" -o "$archive_path"; then
  fail "Failed to download ${archive_name}"
fi

if ! curl -fsSL "$checksum_url" -o "$checksum_path"; then
  fail 'Failed to download sha256sums.txt'
fi

verify_archive_checksum "$archive_path" "$checksum_path"

if ! tar -xzf "$archive_path" -C "$TMP_DIR"; then
  fail "Failed to extract ${archive_name}"
fi

source_path="${TMP_DIR}/${archive_root}/memories"
if [ ! -f "$source_path" ]; then
  fail "Expected ${source_path} to exist"
fi

if ! mkdir -p "$BIN_DIR"; then
  fail "Failed to create ${BIN_DIR}"
fi

target_path="${BIN_DIR}/memories"
if [ -e "$target_path" ]; then
  if [ ! -f "$target_path" ]; then
    fail "Destination ${target_path} exists but is not a regular file"
  fi

  if [ "$FORCE" != '1' ]; then
    fail "Destination ${target_path} already exists; rerun with --force to replace it"
  fi
fi

stage_binary "$source_path" "$target_path"

printf '%s\n' "Installed memories ${version} (${platform}) to ${target_path}"

case ":${PATH:-}:" in
  *:"$BIN_DIR":*)
    ;;
  *)
    printf '%s\n' "export PATH=\"${BIN_DIR}:\$PATH\""
    ;;
esac
