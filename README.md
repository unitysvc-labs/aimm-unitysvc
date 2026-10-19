# aimm-unitysvc

UnitySVC for [AI Marketplace Monitor](https://github.com/BoPeng/ai-marketplace-monitor) (aimm).

aimm searches marketplaces for the items you describe, has an AI rate the listings it finds,
and tells you about the good ones. This plugin lets aimm do all of that through UnitySVC, with
one UnitySVC account and one key:

- **AI**: UnitySVC's AI gateway rates listings and writes the daily digest. You choose a
  capability tier; UnitySVC picks the model behind it and fails over when one is down.
- **Notifications**: alerts in your UnitySVC inbox and wherever your UnitySVC notification
  preferences send them, or through a UnitySVC service such as Discord.
- **Email**: email through UnitySVC's SMTP relay, to the address registered with UnitySVC or
  through a relay service, without an SMTP account of your own.

## Install

```bash
pip install aimm-unitysvc
```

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

Every UnitySVC `[ai.*]`, `[notification.*]` and `[email.*]` section that does not set its own
key uses `api_key` (an email section as its SMTP password). The AI and notification sections
use the gateway `base_url`; email always goes through UnitySVC's SMTP relay.

## Configure

aimm finds the plugin of a section by its type key (`provider` for `[ai.*]` and `[email.*]`,
`type` for `[notification.*]`), else by the section's name. So `[ai.unitysvc]` and
`[ai.mymodel]` with `provider = "unitysvc"` are both UnitySVC, and you can have as many
sections as you like.

### AI

```toml
[ai.unitysvc]
model = "balanced"        # the capability tier, e.g. fast, balanced (default) or premium
# api_key = "${UNITYSVC_API_KEY}"

# another tier, for the items that name it in their `ai` option
[ai.cheap]
provider = "unitysvc"
model = "fast"
```

Every option of aimm's AI sections works here too: `rate_limit`, `max_retries`, `timeout`,
`use_images`, `image_detail`.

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

aimm 0.x named these options `unitysvc_api_key`, `unitysvc_service` and `unitysvc_base_url`;
those names still work.

### Email

```toml
[email.unitysvc]
smtp_username = "smtp-to-mailbox"   # the UnitySVC service that delivers the email
digest_at = "08:00"                 # and the daily digest by email
```

`smtp-to-mailbox` delivers to the address registered with UnitySVC, so the section needs no
recipient; a relay service delivers to the `email` of the aimm user. The SMTP password is your
key: `UNITYSVC_API_KEY`, or the section's `api_key` (or `smtp_password`). A section with
`smtp_server = "smtp.svcpass.com"`, or with a UnitySVC key as `smtp_password` and no server, is
a UnitySVC section too, delivering to the mailbox unless it sets `smtp_username`.

## Hosted

In a hosted aimm (one engine for many users), the deployment's base config has the shared
sections, without a key:

```toml
[unitysvc]
base_url = "https://api.svcpass.com"
[ai.unitysvc]
[notification.unitysvc]
```

and the host gives each user's key as a host value (`tenants/<id>.host.toml`, which users
never edit), so that AI requests and notifications are billed to, and delivered for, that
user:

```toml
[unitysvc]
api_key = "svcpass_..."
[user.u3k9x2]
notify_with = ["notification.unitysvc"]
```

A user's own file cannot set a key: aimm rejects any secret in it.

## Testing

`aimm_unitysvc.testing.FakeGateway` is a fake UnitySVC gateway on 127.0.0.1 (AI and
notification services) that records each request and the key it carried; set it as
`[unitysvc] base_url`.

## Upgrading from aimm 0.10

aimm 0.10 had UnitySVC built in. With this plugin installed, aimm 1.0 updates an old config
the first time it reads it (keeping the old file as `config.toml.bak`): a user's
`unitysvc_api_key` and `unitysvc_service` become a `[notification.unitysvc]` section (as
`api_key` and `service`), and an email section with UnitySVC's SMTP server becomes
`[email.unitysvc]`. Without the plugin, aimm names it as what these sections need.

## License

Apache-2.0. AI Marketplace Monitor itself is AGPL-3.0-or-later.
