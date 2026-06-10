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

<!-- POWERWEAVE-SEO:START -->

---

## About Powerweave Skunkworks

**Powerweave Skunkworks** is the **AI R&D division** of [Powerweave Software Services](https://powerweave.com) — a rapid-innovation lab that turns real-world product feedback into working, reusable, open-source building blocks. Working in parallel to the main engineering backlog, a lean, cross-functional team of product and technology specialists (UX, data, software engineering, and AI) fast-tracks high-priority ideas into validated modules ready for full-scale build-out.

**`band-proxy-inference`** is one such building block — a **de-domained, MIT-licensed, dependency-light** component extracted from Powerweave's internal R&D and engineered to be forked into any SaaS or enterprise product.

- 🧪 **Powerweave Skunkworks on GitHub** — https://github.com/skunkworks-powerweave
- 🌐 **Powerweave** — https://powerweave.com
- 💼 **Powerweave on LinkedIn** — https://www.linkedin.com/company/powerweave

## About Powerweave

[Powerweave Software Services Pvt. Ltd.](https://powerweave.com) is a digital-transformation company founded in 2001 and headquartered in Mumbai, India. With **25+ years of experience**, **1,700+ professionals**, and **350+ global customers**, Powerweave builds platforms, processes, and teams across **enterprise eCommerce, AI-powered procurement, Microsoft Dynamics ERP, business services, and sustainability** — with a strong focus on **cutting-edge AI automation** that streamlines workflows, reduces manual errors, and accelerates decision-making. Powerweave is **ISO 27001:2013** certified.

**Explore Powerweave**
- 🌐 Website — https://powerweave.com
- 💼 LinkedIn — https://www.linkedin.com/company/powerweave
- 𝕏 Twitter / X — https://twitter.com/powerweave
- ▶️ YouTube — https://www.youtube.com/channel/UCE1t_rg38z4n5BAg29PDZFA
- 📘 Facebook — https://www.facebook.com/PowerweaveSoftwareSolutions/
- 🛒 Enterprise eCommerce — https://www.powerweave.com/solutions/enterprise-ecommerce/
- 📦 AI-Powered Procurement — https://www.powerweave.com/solutions/procurement/
- 🧮 Microsoft Dynamics ERP — https://www.powerweave.com/solutions/microsoft-dynamics-erp/
- 🌱 Snowkap — Sustainability — https://www.snowkap.com/
- 🎨 Powerweave Studio — https://www.powerweavestudio.com/
- 🧑‍💼 About Us & Leadership — https://www.powerweave.com/about-us/
- 🚀 Careers — https://www.powerweave.com/careers/

## Maintainers — Powerweave Skunkworks

- [Rajesh Patel](https://www.linkedin.com/in/rajesh-patel-7ba1164/)
- [Tarun Bhasin](https://www.linkedin.com/in/tarun-bhasin/)
- [Ayadi Mishra](https://www.linkedin.com/in/ayadimishra-climate-adaptation-and-ecosystem-restoration/)
- [Rahil Naik](https://www.linkedin.com/in/rahil-naik-b32244349/)

---
<sub><b>Keywords:</b> banding · bucketing · inference · proxy · estimation · reasoning-chain · fallback · Powerweave · Powerweave Skunkworks · AI R&D · open source · MIT · Python · forkable.</sub>

<!-- POWERWEAVE-SEO:END -->
