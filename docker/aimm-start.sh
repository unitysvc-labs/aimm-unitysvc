#!/bin/sh
# Write the configuration (seed_config.py), then run the monitor with its web UI.

# `none` means not set: a platform that cannot pass an empty value (the UnitySVC recipe) sends
# it for the eBay keys and the Facebook login a user does not give
for name in EBAY_APP_ID EBAY_CERT_ID FACEBOOK_USERNAME FACEBOOK_PASSWORD; do
    eval "value=\${$name:-}"
    if [ "$value" = none ]; then unset "$name"; fi
done
# The web UI's sign-in is the Facebook login, so the image takes no web UI variables of its own
# (a value set for one is dropped). Without a login the web UI has aimm's defaults: admin, and
# a password generated into /data/webui-password.
unset AIMM_WEBUI_USERNAME AIMM_WEBUI_PASSWORD
if [ -n "${FACEBOOK_USERNAME:-}" ] && [ -n "${FACEBOOK_PASSWORD:-}" ]; then
    export AIMM_WEBUI_USERNAME="$FACEBOOK_USERNAME" AIMM_WEBUI_PASSWORD="$FACEBOOK_PASSWORD"
fi
/opt/aimm/bin/python /usr/local/lib/aimm/seed_config.py || exit 1
exec /opt/aimm/bin/aimm webui --config "${AIMM_HOME:-/data}/aimm.toml" "$@"
