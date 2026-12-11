# AI Marketplace Monitor set up for UnitySVC: aimm, its web UI, configure chat and MCP server,
# the UnitySVC AI and notifications (this repository), eBay, Facebook Marketplace, and the
# browser (Chromium on a virtual display, shown in the web UI's Browser page).
#
# The aimm packages are those released on PyPI (docker/requirements.txt). Build with
# docker/build.sh, which fetches the ones not released yet (docker/sources.txt) and passes them
# as the build context `sources`. This repository is the main context.
#
# Everything runs as the unprivileged `aimm` user, who owns aimm's installation (so the web UI
# can install more plugins) and the data folder, /data. See entrypoint.sh.
#
# Set when the container starts, never in the image:
#   FACEBOOK_USERNAME, FACEBOOK_PASSWORD   the Facebook login, which is also the web UI's sign-in
#                                          (without one: admin, and a password generated into
#                                          /data/webui-password)
#   UNITYSVC_API_KEY                       the user's UnitySVC customer key
#
#   docker run -d -p 8467:8467 -v aimm-data:/data --shm-size 1g \
#     -e FACEBOOK_USERNAME -e FACEBOOK_PASSWORD -e UNITYSVC_API_KEY \
#     ghcr.io/unitysvc-labs/aimm-unitysvc

FROM scratch AS sources

FROM python:3.12-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DISPLAY=:99 \
    SCREEN_GEOMETRY=1280x800x24 \
    VNC_PORT=5900 \
    AIMM_DOCKER=1 \
    AIMM_WEBUI_HOST=0.0.0.0 \
    AIMM_WEBUI_PORT=8467 \
    AIMM_ENABLE_VNC=1 \
    AIMM_NOVNC_DIR=/usr/share/novnc \
    AIMM_VNC_HOST=127.0.0.1 \
    AIMM_VNC_PORT=5900 \
    AIMM_HOME=/data \
    PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright \
    PATH=/opt/aimm/bin:$PATH

LABEL org.opencontainers.image.title="AI Marketplace Monitor for UnitySVC" \
      org.opencontainers.image.description="AI Marketplace Monitor with UnitySVC AI and notifications, eBay, Facebook Marketplace and a web UI" \
      org.opencontainers.image.source="https://github.com/unitysvc-labs/aimm-unitysvc" \
      org.opencontainers.image.licenses="AGPL-3.0-or-later"

# Xvfb + x11vnc + xauth: the virtual display and VNC; websockify + novnc: VNC in the web UI;
# supervisor: runs them and aimm (and starts aimm again after a plugin install);
# libatomic1: Playwright's driver (its bundled Node.js) needs it
RUN apt-get update && apt-get install -y --no-install-recommends \
        xvfb x11vnc xauth websockify novnc supervisor \
        ca-certificates curl git tini libatomic1 \
    && rm -rf /var/lib/apt/lists/* \
    && if [ ! -e /usr/share/novnc/vnc.html ] && [ -e /usr/share/novnc/vnc_lite.html ]; then \
        ln -s /usr/share/novnc/vnc_lite.html /usr/share/novnc/vnc.html; \
    fi

RUN groupadd -g 1000 aimm \
    && useradd -u 1000 -g aimm -m -d /home/aimm -s /bin/sh aimm \
    && mkdir -p /opt/aimm /opt/ms-playwright /data \
    && chown aimm:aimm /opt/aimm /opt/ms-playwright /data \
    && mkdir -p /tmp/.X11-unix && chmod 1777 /tmp/.X11-unix

# the packages in one pip run, so that each other's requirements are met by these sources.
# The sources are mounted, never copied: a copy would stay in its layer (tests, documents and
# all) even if a later step deleted it.
# The `aimm` user installs them, and so owns the installation the web UI adds plugins to.
USER aimm
# Install each source fetched from GitHub, and from PyPI every requirement that has none.
# pyjwt: the web UI behind Authentik or Cloudflare Access
ARG WITH_FACEBOOK=1
RUN --mount=type=bind,from=sources,target=/tmp/src,rw \
    --mount=type=bind,target=/tmp/unitysvc,rw \
    set -- /tmp/unitysvc "pyjwt[crypto]>=2.8" \
    && for source in /tmp/src/*/; do if [ -d "$source" ]; then set -- "$@" "$source"; fi; done \
    && for requirement in $(grep -v '^#' /tmp/unitysvc/docker/requirements.txt); do \
        name=${requirement%%==*}; \
        [ "$name:$WITH_FACEBOOK" = aimm-facebook:0 ] || [ -d "/tmp/src/$name" ] || set -- "$@" "$requirement"; \
    done \
    && python -m venv /opt/aimm \
    && /opt/aimm/bin/pip install "$@" \
    && /opt/aimm/bin/aimm --version \
    && /opt/aimm/bin/playwright install chromium

USER root
RUN /opt/aimm/bin/playwright install-deps chromium \
    && rm -rf /var/lib/apt/lists/*

COPY docker/supervisord.conf /etc/aimm/supervisord.conf
COPY docker/seed_config.py /usr/local/lib/aimm/seed_config.py
COPY --chmod=755 docker/entrypoint.sh /usr/local/bin/aimm-entrypoint
COPY --chmod=755 docker/aimm-start.sh /usr/local/bin/aimm-start
# `aimm` on the command line: found before the installation's own (see aimm-wrapper.sh)
COPY --chmod=755 docker/aimm-wrapper.sh /opt/aimm-wrapper/aimm
ENV PATH=/opt/aimm-wrapper:$PATH

EXPOSE 8467

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD curl -fsS "http://127.0.0.1:${AIMM_WEBUI_PORT}/api/health" || exit 1

# the entrypoint starts tini (as PID 1) once it no longer needs root
ENTRYPOINT ["/usr/local/bin/aimm-entrypoint"]
CMD ["/usr/bin/supervisord", "-c", "/etc/aimm/supervisord.conf", "-n"]
