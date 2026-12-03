#!/usr/bin/env bash
# macOS/Linux bootstrap. Run with bash; do not pipe an unread remote script into a shell.
set -euo pipefail

allow_python=0
check=0
python_override=''
source_name=github
ref=main
forward=()
while [ "$#" -gt 0 ]; do
    case "$1" in
        --allow-python-install) allow_python=1; shift ;;
        --check) check=1; shift ;;
        --python) python_override="$2"; shift 2 ;;
        --source) source_name="$2"; forward+=("$1" "$2"); shift 2 ;;
        --ref) ref="$2"; forward+=("$1" "$2"); shift 2 ;;
        *) forward+=("$1"); shift ;;
    esac
done
case "$source_name" in github|gitee) ;; *) echo 'Unsupported source' >&2; exit 2 ;; esac

runtime="${XDG_DATA_HOME:-$HOME/.local/share}/kskills/runtime"
python_path=''
compatible() { "$1" -c 'import sys,venv,ensurepip; assert sys.version_info >= (3,10); print(sys.executable)' 2>/dev/null; }
if [ -n "$python_override" ]; then
    python_path=$(compatible "$python_override") || python_path=''
else
    for candidate in python3 python; do
        if command -v "$candidate" >/dev/null 2>&1; then
            python_path=$(compatible "$candidate") || python_path=''
            [ -z "$python_path" ] || break
        fi
    done
    if [ -z "$python_path" ] && [ -d "$runtime/python" ]; then
        for candidate in "$runtime"/python/*/bin/python3; do
            [ -x "$candidate" ] || continue
            python_path=$(compatible "$candidate") || python_path=''
            [ -z "$python_path" ] || break
        done
    fi
fi
if [ "$check" -eq 1 ] || { [ -z "$python_path" ] && [ "$allow_python" -ne 1 ]; }; then
    if [ -n "$python_path" ]; then
        printf 'PYTHON_READY: %s\n' "$python_path"
        exit 0
    fi
    printf '%s\n' 'PYTHON_INSTALL_REQUIRED: request user consent to install verified uv 0.9.21 and managed Python 3.11 in the user runtime directory; no sudo or global PATH changes.'
    printf 'Destination: %s\n' "$runtime"
    printf '%s\n' 'After user authorization, rerun with --allow-python-install.'
    exit 3
fi

fetch() {
    if command -v curl >/dev/null 2>&1; then
        curl --fail --location --proto '=https' --proto-redir '=https' --retry 2 --connect-timeout 30 --max-time 300 --output "$2" "$1"
    elif command -v wget >/dev/null 2>&1; then
        wget --https-only --tries=3 --timeout=30 -O "$2" "$1"
    else
        echo 'HTTPS downloader missing: curl or wget is required.' >&2
        return 1
    fi
}
temporary=''
cleanup() { if [ -n "$temporary" ]; then rm -rf -- "$temporary"; fi; }
trap cleanup EXIT

if [ -z "$python_path" ]; then
    machine=$(uname -m)
    case "$machine" in x86_64|amd64) arch=x86_64 ;; arm64|aarch64) arch=aarch64 ;; *) echo 'Unsupported CPU architecture' >&2; exit 1 ;; esac
    case "$(uname -s)" in
        Darwin) triplet="$arch-apple-darwin" ;;
        Linux)
            libc=gnu
            if (ldd --version 2>&1 || true) | grep -qi musl; then libc=musl; fi
            triplet="$arch-unknown-linux-$libc"
            ;;
        *) echo 'Use install.ps1 on Windows; this script supports macOS/Linux.' >&2; exit 1 ;;
    esac
    temporary=$(mktemp -d "${TMPDIR:-/tmp}/kskills-bootstrap.XXXXXXXX")
    asset="uv-$triplet.tar.gz"
    base='https://github.com/astral-sh/uv/releases/download/0.9.21'
    fetch "$base/$asset" "$temporary/uv.tar.gz"
    fetch "$base/$asset.sha256" "$temporary/checksum"
    expected=$(awk '{print $1; exit}' "$temporary/checksum")
    if command -v sha256sum >/dev/null 2>&1; then actual=$(sha256sum "$temporary/uv.tar.gz" | awk '{print $1}')
    else actual=$(shasum -a 256 "$temporary/uv.tar.gz" | awk '{print $1}'); fi
    if [ "${#expected}" -ne 64 ] || [ "$expected" != "$actual" ]; then echo 'uv SHA-256 verification failed' >&2; exit 1; fi
    tar -xzf "$temporary/uv.tar.gz" -C "$temporary" "uv-$triplet/uv"
    mkdir -p "$runtime/uv-0.9.21"
    cp "$temporary/uv-$triplet/uv" "$runtime/uv-0.9.21/uv"
    chmod 700 "$runtime/uv-0.9.21/uv"
    export UV_PYTHON_INSTALL_DIR="$runtime/python"
    export UV_HTTP_TIMEOUT="${UV_HTTP_TIMEOUT:-300}"
    "$runtime/uv-0.9.21/uv" python install 3.11 --no-bin
    python_path=$("$runtime/uv-0.9.21/uv" python find --managed-python 3.11)
fi
compatible "$python_path" >/dev/null
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
installer="$script_dir/install.py"
if [ ! -f "$installer" ]; then
    if [ -z "$temporary" ]; then temporary=$(mktemp -d "${TMPDIR:-/tmp}/kskills-bootstrap.XXXXXXXX"); fi
    encoded_ref=$("$python_path" -c 'import sys,urllib.parse; print(urllib.parse.quote(sys.argv[1],safe=""))' "$ref")
    if [ "$source_name" = github ]; then url="https://raw.githubusercontent.com/kevin-chaos/KSkills/$encoded_ref/install.py"
    else url="https://gitee.com/kevinchaos/KSkills/raw/$encoded_ref/install.py"; fi
    installer="$temporary/install.py"
    fetch "$url" "$installer"
fi
if [ "${#forward[@]}" -gt 0 ]; then
    "$python_path" "$installer" "${forward[@]}"
else
    "$python_path" "$installer"
fi
