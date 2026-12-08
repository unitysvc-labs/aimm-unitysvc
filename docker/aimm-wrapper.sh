#!/bin/sh
# `aimm` in the image.
#
# - Commands that read the configuration use your file, aimm.toml (see seed_config.py), unless
#   you name one with --config.
# - `docker exec` runs commands as root; run them as the `aimm` user instead, so that files they
#   write to the data folder (the cache, the logs) stay readable and writable by the monitor.
command=/opt/aimm/bin/$(basename "$0")

case "${1:-}" in
run | check | configure | webui | mcp)
    named=
    for arg in "$@"; do
        case "$arg" in --config | --config=* | -r*) named=1 ;; esac
    done
    if [ -z "$named" ]; then
        subcommand=$1
        shift
        set -- "$subcommand" --config "${AIMM_HOME:-/data}/aimm.toml" "$@"
    fi
    ;;
esac

if [ "$(id -u)" = 0 ]; then
    exec setpriv --reuid=aimm --regid=aimm --init-groups env HOME=/home/aimm "$command" "$@"
fi
exec "$command" "$@"
