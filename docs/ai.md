# AI service: aimm-unitysvc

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
