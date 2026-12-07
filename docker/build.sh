#!/bin/sh
# Build the image: fetch each package at the commit sources.txt pins, then docker build.
#
#   docker/build.sh [docker buildx build options]      e.g. docker/build.sh --load -t aimm
#   docker/build.sh --fetch DIR                       only put the sources in DIR (CI)
#
# While the repositories are private, the token for each is AIMM_SOURCES_TOKEN (unitysvc-labs) or
# FACEBOOK_SOURCE_TOKEN (BoPeng); without them, the one `gh` has for the owner, else its
# active account's. WITH_FACEBOOK=0 leaves aimm-facebook out.
set -eu

here=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
sources=$tmp/sources
if [ "${1:-}" = --fetch ]; then sources=${2:?--fetch needs a folder}; fi
mkdir -p "$sources"

token_for() {  # token_for <owner>
    case "$1" in
        BoPeng) given=${FACEBOOK_SOURCE_TOKEN:-} ;;
        *) given=${AIMM_SOURCES_TOKEN:-} ;;
    esac
    if [ -n "$given" ]; then
        echo "$given"
    else
        gh auth token -u "$1" 2>/dev/null || gh auth token 2>/dev/null || true
    fi
}

fetch() {  # fetch <name> <repository> <commit>
    token=$(token_for "${2%%/*}")
    git init -q "$tmp/git/$1"
    # the token goes in through the environment, not the command line or a file
    (
        export GIT_TERMINAL_PROMPT=0
        if [ -n "$token" ]; then  # none is needed for a public repository
            export GIT_CONFIG_COUNT=2 GIT_CONFIG_KEY_0=credential.helper GIT_CONFIG_VALUE_0=
            export GIT_CONFIG_KEY_1=http.https://github.com/.extraheader
            GIT_CONFIG_VALUE_1="Authorization: Basic $(printf 'x-access-token:%s' "$token" | base64 | tr -d '\n')"
            export GIT_CONFIG_VALUE_1
        fi
        git -C "$tmp/git/$1" fetch -q --depth 1 "https://github.com/$2" "$3"
    )
    mkdir "$sources/$1"
    git -C "$tmp/git/$1" archive FETCH_HEAD | tar xf - -C "$sources/$1"
    echo "$1: $2@$3"
}

while read -r name repo commit _; do
    case "$name" in '' | '#'*) continue ;; esac
    if [ "$name" = aimm-facebook ] && [ "${WITH_FACEBOOK:-1}" = 0 ]; then continue; fi
    fetch "$name" "$repo" "$commit" </dev/null
done <"$here/sources.txt"

if [ "${1:-}" = --fetch ]; then exit 0; fi
docker buildx build -f "$here/Dockerfile" --build-context sources="$sources" "$@" "$here/.."
