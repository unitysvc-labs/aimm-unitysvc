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

```mermaid
flowchart LR
  aimm["aimm<br/>(your UNITYSVC_API_KEY)"] --> ai["ai"] --> models["the platform's models,<br/>or your own provider key"]
  aimm --> notify["notify"] --> channels["your inbox and dozens of<br/>channels: Discord, Slack,<br/>Telegram, SMS, ..."]
  aimm --> email["email"] --> addresses["your account's address,<br/>and a copy elsewhere"]
```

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

The sections below show how aimm refers to them, and [Make the key scoped](#make-the-key-scoped)
shows how to give aimm a key that can call only these services.

## Install

```bash
pip install aimm-unitysvc
```

## Docker

[docker-compose/](https://github.com/unitysvc-labs/aimm-unitysvc/blob/main/docker-compose/README.md) runs aimm with this plugin, eBay, the web UI and
the rest, from the image `ghcr.io/unitysvc-labs/aimm-unitysvc`.

## Your key

Create an API key in your UnitySVC account and set it as `UNITYSVC_API_KEY`. Every UnitySVC
section uses it unless the section sets its own `api_key`.

### Make the key scoped

A key made with the default scope can invoke every service of your account, and aimm keeps it in
its configuration or environment, and on whatever machine runs aimm. Give aimm a key that can do
only what aimm does, so that a leaked key cannot spend your wallet on anything else. (A
[hosted aimm](https://unitysvc.com/services/labs/aimm-unitysvc) needs no key from you: the
platform makes one with exactly the access you approve when you enroll.)

1. In your UnitySVC account, open **Developer > API Keys** and choose to add a key. Name it,
   for example `aimm`, and set an expiry if you want one.
2. Open the **JSON** tab of **What this key may do**, and paste this scope instead of the default:

   ```json
   [
     {"object": "service:ai", "permissions": ["invoke"]},
     {"object": "service:notify", "permissions": ["invoke"]},
     {"object": "service:email", "permissions": ["invoke"]},
     {"object": "service:me", "permissions": ["read"], "options": "profile=location&intents=buy"}
   ]
   ```

3. Create the key and copy it: it is shown once. Set it as `UNITYSVC_API_KEY`.
4. To revoke it, deactivate the key under **Developer > API Keys**; nothing else changes.

What each entry is for:

| Entry | Used for | If you leave it out |
| --- | --- | --- |
| `service:ai` | the AI that rates listings (`[ai.*]`) | the AI sections fail |
| `service:notify` | alerts to your notification destinations (`[notification.*]`) | notification sections fail |
| `service:email` | alerts by email, with photos (`[email.*]`) | email sections fail |
| `service:me` | the configure chat's hints from your profile: your **location** and your `buy` intents, never your address | the chat starts without hints |

Keep only the entries of the sections you use. This is the same access that the hosted service
asks for when you enroll, and the key can call nothing else: not other services, not your
account's settings, and not your wallet.

The configure chat's lookups (`unitysvc.check_key` and `unitysvc.find_service`) read your
enrollments through UnitySVC's API, which this scope does not allow, so they cannot check the key or list your
enrollments. If you want them, add `{"object": "api:*", "permissions": ["invoke"]}` to a key
you use only while you configure aimm, and replace it with the scoped key afterwards: `api:*`
reaches your account's settings and so should not stay on a key that runs unattended.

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

## In the configure chat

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

## What it provides

- [AI service](ai.md): the AI of your UnitySVC profile, or a capability tier
- [Notification channel](notification.md): your UnitySVC inbox and preferences, or a UnitySVC service such as Discord
- [Email](email.md): alerts and the daily digest to your account's address
