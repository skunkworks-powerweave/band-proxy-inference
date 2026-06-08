# Forking this into your product

No domain code to strip — you supply your band boundaries, your proxy scaling,
and (optionally) your own metric extractors.

## 1. Declare your bands

```python
# your_app/banding.py
BANDS = [
    ("enterprise", "Enterprise", 50_000_000, None),        # open-topped
    ("mid_market", "Mid-Market", 10_000_000, 50_000_000),
    ("smb",        "SMB",                 0, 10_000_000),
]
```

Keep this in one place — it is the auditable definition of "what the tiers are."
Bands are ordered highest-low-bound first and ranges are half-open (`low <= v < high`).

## 2. Band a known value

```python
from band_proxy_inference import BandInference

bi = BandInference(BANDS)
label = bi.band(value)        # "" when value is None or no band matches
bid   = bi.band_id(value)
```

## 3. Infer when the direct metric is missing

```python
from band_proxy_inference import infer_band

result = infer_band(
    record,                       # {"attributes": {...}, "signals": [...]}
    BANDS,
    proxy_scale_low=100_000,      # one proxy unit -> this much metric (low end)
    proxy_scale_high=300_000,     # ...and this much at the high end
    direct_spread=0.2,            # ±20% confidence range around a direct value
)
# result["primary_gate"]  -> "G_Direct" | "G_Proxy" | "G_Empty"
# result["qualifier"]     -> "probable" | "plausible" | "tentative"
# result["reasoning_chain"] -> [{claim, grounds, warrant, rebuttal, ...}]
```

## 4. Teach it your record shape (optional)

The default extractors understand a few common free-text shapes keyed off the
record `kind` (`"direct_metric"`, `"proxy_range"`, `"proxy_count"`). For anything
else, inject your own `list[record] -> float | None` callables — your logic, the
same gate/qualifier/reasoning-chain plumbing:

```python
def my_direct(records):
    for r in records:
        if r.get("kind") == "annual_total":
            return float(r["value"])
    return None

def my_proxy(records):
    for r in records:
        if r.get("kind") == "node_count":
            return int(r["value"])
    return None

result = infer_band(record, BANDS, direct_extractor=my_direct, proxy_extractor=my_proxy)
```

## 5. Choose your storage (optional)

The bundled `band_proxy_inference.io` helpers (`apply_band_to_file` /
`apply_band_to_dir`) read/write JSON record files — handy for a CLI or a batch
job. For a database, skip `io.py` entirely and call `infer_band` on plain dicts,
persisting the result yourself.

## What NOT to change

- The direct-beats-proxy precedence — a measured value should always win over a guessed one.
- The presence of the qualifier and gate id on the result — that is how consumers tell a measured tier from an inferred one.
- The reasoning chain on every call, including the empty case — an unexplained band is the thing this library exists to prevent.
