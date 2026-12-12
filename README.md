# aimm-unitysvc

UnitySVC for [AI Marketplace Monitor](https://github.com/BoPeng/aimm-core) (aimm).

aimm searches marketplaces for the items you describe, has an AI rate the listings it finds,
and tells you about the good ones. This plugin lets aimm do all of that through UnitySVC, with
one UnitySVC account and one key:

- **AI**: the AI you chose on your UnitySVC profile rates listings and writes the daily
  digest: the platform's balanced model by default, or your own OpenAI or Anthropic key. An
  AI section may name a capability tier instead.
- **Notifications**: alerts in your UnitySVC inbox and wherever your UnitySVC notification
  preferences send them, or through a UnitySVC service such as Discord.
- **Email**: alerts with the listings' photos, and the full daily digest, to your account's
  address.

## Install

```bash
pip install aimm-unitysvc
```

## Docker

[docker-compose/](https://github.com/unitysvc-labs/aimm-unitysvc/blob/main/docker-compose/README.md) runs aimm with this plugin, eBay, the web UI and
the rest, from the image `ghcr.io/unitysvc-labs/aimm-unitysvc`.

## Documentation

Setup and options: **[aimm-unitysvc on the AI Marketplace Monitor documentation](https://ai-marketplace-monitor.readthedocs.io/en/latest/modular/aimm-unitysvc/index.html)**.

## License

Apache-2.0. AI Marketplace Monitor itself is AGPL-3.0-or-later.
