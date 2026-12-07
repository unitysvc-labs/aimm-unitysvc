#!/bin/sh
# Write the starter config on the first start, then run the monitor with its web UI.
/opt/aimm/bin/python /usr/local/lib/aimm/seed_config.py || exit 1
exec /opt/aimm/bin/aimm webui "$@"
