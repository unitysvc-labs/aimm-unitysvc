#!/bin/sh
# Write the configuration (seed_config.py), then run the monitor with its web UI.

# `none` means not set: a platform that cannot pass an empty value (the UnitySVC recipe) sends
# it for the eBay keys and the Facebook login and city a user does not give
for name in EBAY_APP_ID EBAY_CERT_ID FACEBOOK_SEARCH_CITY FACEBOOK_USERNAME FACEBOOK_PASSWORD; do
    eval "value=\${$name:-}"
    if [ "$value" = none ]; then unset "$name"; fi
done
/opt/aimm/bin/python /usr/local/lib/aimm/seed_config.py || exit 1
exec /opt/aimm/bin/aimm webui --config "${AIMM_HOME:-/data}/aimm.toml" "$@"
