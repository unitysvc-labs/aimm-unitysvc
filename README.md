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

[docker-compose/](docker-compose/README.md) runs aimm with this plugin, eBay, the web UI and
the rest, from the image `ghcr.io/unitysvc-labs/aimm-unitysvc`.

## Your key

Create an API key in your UnitySVC account and set it as `UNITYSVC_API_KEY`. Every UnitySVC
section uses it unless the section sets its own `api_key`.

To use another UnitySVC gateway (e.g. a staging one), set `UNITYSVC_API_BASE_URL`, or
`base_url` in a section.

### One key for every section: `[unitysvc]`

Instead of the environment, the config may say it once, in a `[unitysvc]` table:

```toml
[unitysvc]
api_key = "${MY_UNITYSVC_KEY}"         # default: the environment variable UNITYSVC_API_KEY
base_url = "https://api.svcpass.com"   # default: UNITYSVC_API_BASE_URL, else UnitySVC's own
```

Every UnitySVC `[ai.*]` and `[notification.*]` section that does not set its own key uses
`api_key`, and the gateway `base_url`.

## Configure

aimm finds the plugin of a section by its type key (`provider` for `[ai.*]`, `type` for
`[notification.*]`), else by the section's name. So `[ai.unitysvc]` and
`[ai.mymodel]` with `provider = "unitysvc"` are both UnitySVC, and you can have as many
sections as you like.

### AI

```toml
[ai.unitysvc]
# model = "balanced"      # unset: your profile's AI (/ai); else a tier; balanced reads photos
# api_key = "${UNITYSVC_API_KEY}"

# another tier, for the items that name it in their `ai` option
[ai.cheap]
provider = "unitysvc"
model = "fast"            # text only: it does not look at photos
```

Every option of aimm's AI sections works here too: `rate_limit`, `max_retries`, `timeout`,
`use_images`; and `image_detail` (`low`, the default, `high`, `original` or `auto`): how
closely the model looks at the listing's photo.

### Notifications

```toml
# your UnitySVC inbox, and your UnitySVC notification preferences
[notification.unitysvc]

# a UnitySVC service: this one posts to Discord
[notification.discord]
type = "unitysvc"
service = "labs/msg-to-discord"
```

| Option | Meaning |
| --- | --- |
| `service` | The UnitySVC service that delivers the message: `notify` (default), or a path such as `labs/msg-to-discord`. |
| `api_key` | The UnitySVC API key (`UNITYSVC_API_KEY`). |
| `base_url` | Another gateway (`UNITYSVC_API_BASE_URL`). |
| `message_format`, `with_description`, `digest_at`, ... | As for every aimm notification. |

To have the alerts and the daily digest by email, set an email destination in your UnitySVC
notification preferences: `notify` delivers there too.

### Email

```toml
[email.unitysvc]
digest_at = "08:00"   # optional: the daily digest by email
```

It needs nothing else: UnitySVC's `email` service sends to the verified address of your
account (and to the copy chosen in your preferences), with your API key. The messages are
those of aimm's own email. For another mail server, use an `[email.<name>]` section with its
settings, or `[email.gmail]` with [aimm-email](https://github.com/BoPeng/aimm-email).

### In the configure chat

With [aimm-configure](https://github.com/BoPeng/aimm-configure) installed, the chat's AI can
look up what these sections need, without changing anything at UnitySVC:
`unitysvc.list_models` (the tiers and models of the AI service, and which take images),
`unitysvc.find_service` (the services that deliver messages, and your enrollments in them,
for `service`), and `unitysvc.check_key` / `unitysvc.check_channel_key` (whether UnitySVC
accepts the key).

If `UNITYSVC_API_KEY` is set, the chat also starts with two hints from your UnitySVC profile,
when you have allowed it to read them (the optional `service:me` access of the hosted
service): the **location** you gave, and what you want to **buy** (your `buy` intents). The AI
offers them (a place to search, items to create) and you can ask for anything else. Without the
key, without your permission, with an empty profile, or when UnitySVC does not answer in a few
seconds, the chat starts as usual. Your address is never read.

## Hosted

In a hosted aimm (one engine for many users, one configuration file each), the deployment's
base config has the shared sections:

```toml
[unitysvc]
base_url = "https://api.svcpass.com"
[ai.unitysvc]
[notification.unitysvc]
```

A user's own file cannot set a key: aimm rejects any secret in it.

## Testing

`aimm_unitysvc.testing.FakeGateway` is a fake UnitySVC gateway on 127.0.0.1 (AI and
notification services) that records each request and the key it carried; set it as
`[unitysvc] base_url`.

## License

Apache-2.0. AI Marketplace Monitor itself is AGPL-3.0-or-later.
