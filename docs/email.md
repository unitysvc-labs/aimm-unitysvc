# Email: aimm-unitysvc

```toml
[email.unitysvc]
digest_at = "08:00"   # optional: the daily digest by email
```

It needs nothing else: UnitySVC's `email` service sends to the verified address of your
account (and to the copy chosen in your preferences), with your API key. The messages are
those of aimm's own email. For another mail server, use an `[email.<name>]` section with its
settings, or `[email.gmail]` with [aimm-email](https://github.com/BoPeng/aimm-email).
