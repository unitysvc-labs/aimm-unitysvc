# AI Marketplace Monitor

Each enrollment runs a private [AI Marketplace Monitor](https://github.com/unitysvc-labs/aimm-unitysvc) (aimm): you describe what you are looking for, it searches on a schedule, an AI rates each new listing, and you are notified of the good ones.

## Set up

1. Create a customer API key under **Developer > API Keys**. Enroll in **base** and give it as **UnitySVC API key**. To search eBay, also give the **App ID** and **Cert ID** of your own production keyset from developer.ebay.com; otherwise leave them as `none`. For Facebook Marketplace you may also give your **Facebook username** and **password** to help with its login; they are not your sign-in to aimm. Keep or replace the generated **web UI password** and save it. Approve access to the `aimm-unitysvc` folder of your home.
2. Wait for the instance to be ready, open its address and sign in.
3. Add a marketplace to the configuration, in the web UI or its configure chat:
   - **eBay:** `[marketplace.ebay]` is already there if you gave your keys at enrollment. If you add them later, change the enrollment's parameters, which restarts the instance, then uncomment the section.
   - **Facebook Marketplace:** uncomment `[marketplace.facebook]`, set `search_city` (the code after `/marketplace/` in a Marketplace URL). If you did not give your Facebook username and password at enrollment, add `username` and `password`. When Facebook asks for a CAPTCHA or a code, finish it on the web UI's Browser page.
4. Add an item:

```toml
[item.bike]
search_phrases = "road bike"
max_price = 300
description = "A carbon road bike, 54-56 cm frame"
```

## AI and notifications

They are set up already, with the API key you gave: aimm calls UnitySVC's AI (`/p/llm`) and `notify` with it, and usage is billed to you. A key limited to those two services is enough. To deliver through another UnitySVC service, such as Discord, the key must allow that service too.

## Signing in

The web UI checks your username and password itself; UnitySVC adds no other gate.

## What is kept, and what is lost

The configuration, history, logs and saved Facebook login are kept in the `aimm-unitysvc` folder of your home, including any keys and passwords you write in the configuration. Files are copied about every 30 seconds and when the instance stops, so a crash can lose the last 30 seconds. Plugins you install from the web UI are lost when the instance stops.

## Cost and size

$15 a month for a long-running computing instance, billed by the minute, so you pay only while it runs: stop it when you are not actively searching. The AI requests and notifications it makes are billed separately. Facebook Marketplace is searched in a Chromium browser, which is what the size is for.

## How often it searches

This app is intended for personal (non-commercial) use and allows a minimum of 30 minutes between scheduled searches. A shorter `search_interval`, or `start_at` times closer together, are refused. You can search now at any time, for example to try other search phrases.

## Facebook

The Facebook plugin logs in with your own account. Facebook's terms govern your account and what you do with it; you are responsible for complying with them. It is not endorsed by or affiliated with Meta.
