# Notification channel: aimm-unitysvc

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
