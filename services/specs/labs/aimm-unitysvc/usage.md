# AI Marketplace Monitor

Your own hosted [AI Marketplace Monitor](https://github.com/BoPeng/aimm-core) (aimm): describe what you want, and it searches eBay and Facebook Marketplace, has an AI rate new listings, and notifies you of the good ones.

This app is intended for personal (non-commercial) use and allows a minimum of 30 minutes between scheduled searches. You can search now at any time.

## Get started

1. **Fund your wallet.** Register a UnitySVC account and add funds. This is a premium service.
2. **Have your Facebook account ready.** Its username (email or phone number) and password are the only parameters of the enrollment. aimm uses them to log in to Facebook, and the same username and password sign you in to your instance's web UI. The password cannot be retrieved; if you change it on Facebook, update it in the enrollment's parameters. Facebook may still ask for a CAPTCHA or a code: you finish it yourself in the web UI's **Browser** page.
3. **Choose your AI (`/ai`)** on your **Profile** page. It rates the listings.
   - Do nothing to use the platform's **balanced** model, billed to your wallet.
   - Or use your own OpenAI, Anthropic or other provider key: save it under **Developer > Secrets** (for example `OPENAI_API_KEY`), then choose one of that provider's models that reads images. The provider bills you for the usage.
4. **Choose where aimm reaches you (`/notify`)**, also on your **Profile** page. Without a destination, alerts appear in your UnitySVC inbox only. Alerts with photos are also emailed to your account's address (`/email`); if you do not want them, add `[email.unitysvc]` with `enabled = false` to your settings.
5. **Optional: tell aimm what you are looking for.** On your **Profile** page, set your **location** (a city is enough, for example "Houston, TX") and add what you want to buy under **intents**, in the `buy` category. aimm's configure chat uses them as hints for where to search and which items to create; you can still search anywhere for anything. Your address is never shared.
6. **Enroll** and approve the access to `ai`, which is required, and to `notify`, `email` and your profile, which are optional (`notify` and `email` start approved): the instance gets its own API key for them, so you do not create one. Untick `notify` or `email` to turn that kind of alert off; aimm's attempts to send it are refused and logged. Approving the **support room** opens your private room with the seller, if you do not have it yet.
7. **Open your instance** and say what you are looking for in the configure chat or the config editor. eBay is set up already. For Facebook Marketplace, your settings also need `[marketplace.facebook]` with your `search_city`.

## Cost

- **The instance:** $15 a month on the base channel (one core, 2 GiB), or $30 a month on the **pro** channel (two cores, 4 GiB) for a heavy browser session or many searches, billed by the minute while it runs. Stop it when you are not searching. You can run one instance at a time, so choose the channel when you enroll; both keep the same data folder.
- **AI and notifications:** billed to your account at each service's price. With your own provider key, the gateway is free and the provider bills you. A single `msg-to-*` notification channel, such as `msg-to-discord`, is free.

## Support

You have a private **Support** room with the seller. Open it with **Contact Seller** on this service's page, or from the **Messages** page once it exists, and write what you need help with. Its members are your account and the seller.

- You do not need to be enrolled to contact the seller.
- There is one room for your account and this service. It stays open when an enrollment is paused, cancelled or expired, and a new enrollment uses the same room.
- Do not post passwords, API keys or verification codes.

## Good to know

- Your settings are in `aimm.toml`. `config.toml` under it has the UnitySVC sections and cannot be edited; to change one, repeat its header in `aimm.toml` with the new option.
- Your settings, history and logins are kept in the `aimm-unitysvc` folder of your home.
- The web UI's **Browser** page shows aimm's browser, which is always running. For Facebook, aimm enters the username and password you gave when you enrolled; you still finish a CAPTCHA or code yourself on that page. Add Facebook to your searches in `aimm.toml` (the web UI and the configure chat do it), with a `search_city` in the section or in each item.
- Facebook's terms govern your account and what you do with it. This service is not endorsed by or affiliated with Meta.

## Documentation

- [aimm](https://github.com/BoPeng/aimm-core): items and general settings
- [eBay](https://github.com/unitysvc-labs/aimm-ebay) and [Facebook Marketplace](https://github.com/BoPeng/aimm-facebook): marketplace settings
- [UnitySVC AI and notifications](https://github.com/unitysvc-labs/aimm-unitysvc): the AI, notification and email settings
