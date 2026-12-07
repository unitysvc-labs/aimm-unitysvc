#!/bin/sh
# Write the starter config on the first start, then run the monitor with its web UI.

# `none` means not set: a platform that cannot pass an empty value (the UnitySVC recipe) sends
# it for the eBay keys a user does not have
for name in EBAY_APP_ID EBAY_CERT_ID; do
    eval "value=\${$name:-}"
    if [ "$value" = none ]; then unset "$name"; fi
done
/opt/aimm/bin/python /usr/local/lib/aimm/seed_config.py || exit 1
exec /opt/aimm/bin/aimm webui "$@"
