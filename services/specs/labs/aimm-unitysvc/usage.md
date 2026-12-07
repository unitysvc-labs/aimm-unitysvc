# AI Marketplace Monitor

Your own hosted [AI Marketplace Monitor](https://github.com/BoPeng/aimm-core) (aimm): describe what you want, and it searches eBay and Facebook Marketplace, has an AI rate new listings, and notifies you of the good ones.

This app is intended for personal (non-commercial) use and allows a minimum of 30 minutes between scheduled searches. You can search now at any time.

## Get started

1. **Fund your wallet.** Register a UnitySVC account and add funds. This is a premium service.
2. **Choose how you sign in to your instance:** the **Web UI username** and **password** (at least 12 characters) of the enrollment. The password cannot be retrieved; if you forget it, set a new one in the enrollment's parameters. To have less to remember, you can use the same values as your Facebook login.
3. **Set where aimm reaches you:** choose your notification destination on your **Profile** page. Without one, alerts appear in your UnitySVC inbox only.
4. **Enroll** with a UnitySVC API key (**Developer > API Keys**) allowed to use the `llm` and `notify` services. Optional: your eBay App ID and Cert ID (needed for eBay searches), and your Facebook username and password (helps the Facebook login).
5. **Open your instance** and say what you are looking for in the configure chat or the config editor.

## Cost

- **The instance:** $15 a month, billed by the minute while it runs. Stop it when you are not searching.
- **AI and notifications:** billed to your account at each service's price. A single `msg-to-*` notification channel, such as `msg-to-discord`, is free.

## Good to know

- Your settings, history and logins are kept in the `aimm-unitysvc` folder of your home.
- Finish a Facebook CAPTCHA or code on the web UI's **Browser** page.
- Facebook's terms govern your account and what you do with it. This service is not endorsed by or affiliated with Meta.

## Documentation

- [aimm](https://github.com/BoPeng/aimm-core): items and general settings
- [eBay](https://github.com/unitysvc-labs/aimm-ebay) and [Facebook Marketplace](https://github.com/BoPeng/aimm-facebook): marketplace settings
- [UnitySVC AI and notifications](https://github.com/unitysvc-labs/aimm-unitysvc): another AI tier, or delivery to a particular service (your API key must allow it)
