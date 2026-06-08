# band-proxy-inference

**Estimate a band from a direct metric — or, when it's missing, from a proxy — and show your work. Domain-neutral.**

You often need to place an entity into a *band* (a tier, a bucket, a size class) from a number you don't always have. The clean version of that has three properties: it prefers a **direct** measurement when one exists, it **falls back to a proxy** (scaled into the same units) when it doesn't, and it emits a **reasoning chain** so a downstream reviewer can see *which* gate fired and how confident it was. `band-proxy-inference` is exactly that, with no hard-coded brackets — the bands are caller config.

1. **A band table** — `(band_id, label, low, high)` tuples you supply; the lookup returns the first band a value falls into (open-topped bands allowed).
2. **A direct→proxy fallback** — `infer_band(record, bands)` tries a direct metric first, then scales a proxy metric into a range and bands its midpoint.
3. **A reasoning chain** — every inference returns a `claim / grounds / warrant / rebuttal` step plus the gate that fired and a qualifier (`probable` / `plausible` / `tentative`).

## The moat

The valuable, hard-to-fake part is the **disciplined fallback with an auditable rationale**. Most ad-hoc bucketing collapses the two cases — "I measured it" and "I guessed it from a proxy" — into a single opaque number, so nobody downstream can tell a measured tier from an inferred one, or reproduce how it was reached. This engine keeps them separate by construction: the gate id (`G_Direct` vs `G_Proxy`) and the qualifier travel *with* the result, the proxy scaling factors are explicit caller config (not buried magic constants), and every call ships a reasoning chain that states the claim, the grounds it rests on, the warrant linking them, and the rebuttal that could undo it. That combination — confidence-tiered estimation + reproducible bands + a per-decision rationale — is what turns "we bucketed it" into something a reviewer can actually trust, and it's far cheaper to adopt as a primitive than to bolt on after the fact. See [docs/MOAT.md](docs/MOAT.md).

## Install

```bash
pip install -e .
```

Zero runtime dependencies — pure standard library, Python 3.9+.

## Quickstart

```python
from band_proxy_inference import BandInference, infer_band

# 1) Declare YOUR bands: (band_id, label, low, high|None). Highest-low-bound first.
BANDS = [
    ("tier_a", "Tier A", 50_000_000, None),          # open-topped
    ("tier_b", "Tier B", 10_000_000, 50_000_000),
    ("tier_c", "Tier C",          0, 10_000_000),
]

# 2) A known value bands directly.
bi = BandInference(BANDS)
print(bi.band(12_000_000))      # -> "Tier B"
print(bi.band_id(12_000_000))   # -> "tier_b"

# 3) No direct metric? Fall back to a proxy and read the reasoning chain.
record = {
    "attributes": {},
    "signals": [{"source_id": "headcount", "kind": "proxy_range", "value": "50-200"}],
}
result = infer_band(record, BANDS)
print(result["primary_gate"])           # -> "G_Proxy"
print(result["qualifier"])              # -> "plausible"
print(result["band_label"])             # -> the band the proxy midpoint fell into
print(result["reasoning_chain"][0]["claim"])
```

## What's here

- `BandInference(bands=...)` / `.band(v)` / `.band_id(v)` — direct value → band
- `infer_band(record, bands, *, direct_extractor=, proxy_extractor=, proxy_scale_low=, proxy_scale_high=, direct_spread=)` — the direct→proxy inference with a reasoning chain
- `band_from_value(v, bands)` — the pure lookup; `bands_from_config(cfg)` — build a band table from a structured config
- `parse_scaled_metric` / `parse_range_metric` / `parse_count_metric` / `parse_existing_metric` — the default, injectable metric extractors
- `band_proxy_inference.io` — optional pure-stdlib batch helpers over JSON record files

Full reference: [docs/API.md](docs/API.md). How to wire it into your system: [docs/FORKING.md](docs/FORKING.md).

## License

MIT — see [LICENSE](LICENSE).
