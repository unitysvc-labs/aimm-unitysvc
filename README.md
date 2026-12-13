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

## How it works

UnitySVC is a marketplace of services that you call with one key. Your account has three
services that aimm uses, and aimm only **calls** them: what each does is **chosen on the
platform**, on your profile and in your notification preferences, so changing your AI or where
alerts go needs no change in aimm's settings, and aimm's configuration holds no AI key, bot
token or mail password.

- **`ai`** rates the listings. By default it uses the platform's balanced model, paid from
  your wallet by use. To use your own provider (OpenAI, Anthropic and others) instead, save its
  key under **Developer > Secrets** and choose that provider's model on your profile. The
  provider then bills you directly.
- **`notify`** delivers the alerts. Choose where on your profile: your UnitySVC inbox always
  gets them, and you can add any of dozens of channels, such as Discord, Slack, Telegram or
  SMS. Add or change a channel there, not in aimm. To reach several channels with each alert,
  name a UnitySVC broadcast (one name that fans a message out to up to 10 services) as your
  destination, or give aimm several `[notification.<name>]` sections.
- **`email`** sends the alerts with the photos, and the daily digest, to your account's verified
  address by default, and a copy to another address if you choose one in your preferences. For
  more addresses, or a mail server of your own, add an `[email.<name>]` section for each.

Give aimm a key that can call only these services:
[Make the key scoped](https://ai-marketplace-monitor.readthedocs.io/en/latest/modular/aimm-unitysvc/index.html#make-the-key-scoped).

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
