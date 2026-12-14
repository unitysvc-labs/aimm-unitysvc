# Docker Compose

`ghcr.io/unitysvc-labs/aimm-unitysvc` is AI Marketplace Monitor set up for UnitySVC: aimm with
its web UI, configure chat and MCP server, the UnitySVC AI and notifications of this
repository, eBay, Facebook Marketplace, and the browser Facebook needs (Chromium on a virtual
display, shown on the web UI's Browser page for a login or a CAPTCHA).

The Facebook plugin searches without logging in; if you log in yourself, Facebook's terms govern what you do with your account.

- `docker-compose.yml`: aimm, its web UI on port 8467, and its data in `./data`. Use it as is.
- `.env.example`: copy it to `.env` and fill in your keys and settings.
- `docker-compose.traefik.yml`: save it as `docker-compose.override.yml` to serve aimm through
  Traefik.

## Run

While the package is private, sign in to the registry once, with a token that has `read:packages`:

```bash
docker login ghcr.io -u YOUR_GITHUB_USER
```

```bash
cp .env.example .env && chmod 600 .env   # then edit .env
docker compose up -d
```

Open <http://localhost:8467> and sign in with `AIMM_WEBUI_USERNAME` and `AIMM_WEBUI_PASSWORD`.
Without them, sign in as `admin` with the password generated in `data/webui-password`.
Add what to look for in the web UI, or with the configure chat:

```bash
docker compose exec aimm aimm configure
```

The configuration is two files in `data/`:

- `config.toml`: UnitySVC as the AI, the notification channel and the email. The container writes
  it at every start, and it is read-only.
- `aimm.toml`: your settings, laid over it. It starts with empty eBay and Facebook Marketplace
  sections: aimm reads the eBay keys from the environment, so delete the section of a marketplace you
  do not use. aimm searches Facebook without logging in; to log in for better results, pause
  aimm, log in on the web UI's Browser page, and resume. The web UI and the configure chat edit this one, and
  `aimm` commands in the container use it. To change a section of `config.toml`, repeat its header
  here with the new option, such as `enabled = false`.

An instance of an earlier image has its `config.toml` moved to `aimm.toml` at the first start;
what it did not have, such as email, stays off there.

MCP clients (Claude Code, Codex) connect at `http://localhost:8467/mcp` with the token in
`data/mcp-token`.

## On a cluster

One container per user, each with that user's own settings:

| Setting | Value |
| --- | --- |
| Port | `8467` (HTTP; put TLS in front, and keep the `Host` header) |
| Storage | a persistent volume at `/data`, or the config and history are lost at a restart |
| `AIMM_WEBUI_USERNAME`, `AIMM_WEBUI_PASSWORD` | the web UI's sign-in; without both, `admin` and the password generated into `/data/webui-password` (a user cannot read it) |
| `UNITYSVC_API_KEY` | the user's customer API key: AI and notifications are made for and billed to that account. [Make it scoped](https://github.com/unitysvc-labs/aimm-unitysvc/blob/main/docs/index.md#make-the-key-scoped) to what aimm uses |
| `UNITYSVC_API_BASE_URL`, `UNITYSVC_API_URL` | only for another gateway and control-plane API (e.g. staging) |

Chromium needs memory and a `/dev/shm` larger than Docker's 64 MB.

## Build

From the repository's root:

```bash
docker/build.sh --load -t aimm-unitysvc
```

and set `AIMM_IMAGE=aimm-unitysvc` in `.env`.

The image installs the aimm packages released on PyPI, at the versions in
`docker/requirements.txt`; change a version there to update the image. A package that is not
released yet is built from the commit `docker/sources.txt` pins, which wins: delete its line once
it is on PyPI. `WITH_FACEBOOK=0` builds without Facebook.

## Publish

The `publish-images` workflow builds and pushes the image (amd64 and arm64) for a `vX.Y.Z` tag, which
also moves `latest`.

## The UnitySVC marketplace

`services/specs/labs/aimm-unitysvc/` is the recipe that runs this image as a UnitySVC
container service, in the format of
[open-source-catalog](https://github.com/unitysvc-labs/open-source-catalog). To publish it:

1. Publish the image the recipe names (`compose.yaml`) and make the package **public**: the
   cluster cannot pull a private one.
2. Set the repository secrets `UNITYSVC_SELLER_PRODUCTION_API_KEY` (a unitysvc-labs seller key)
   and `UNITYSVC_SELLER_PRODUCTION_API_URL`, and for staging the `..._STAGING_...` pair.
   Set `EBAY_APP_ID` and `EBAY_CERT_ID` too: the upload saves them as seller secrets
   (`services/seller.secrets.txt`), which the recipe gives every instance, and stops without
   them.
3. Run **Actions > Upload Data to Production** (or Staging). The upload also makes the service
   public in the marketplace.
