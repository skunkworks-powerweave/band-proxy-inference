"""Minimal, runnable example — no domain dependencies.

    python examples/minimal/quickstart.py

Demonstrates: declare bands, band a known value directly, fall back to a proxy
metric when the direct one is missing, and read the reasoning chain.
"""
from band_proxy_inference import BandInference, infer_band

# 1) Declare YOUR bands: (band_id, label, low, high|None). Highest-low-bound first.
BANDS = [
    ("tier_a", "Tier A", 50_000_000, None),          # open-topped
    ("tier_b", "Tier B", 10_000_000, 50_000_000),
    ("tier_c", "Tier C",          0, 10_000_000),
]

# 2) A known direct value bands straight away.
bi = BandInference(BANDS)
print("direct 12,000,000 ->", bi.band(12_000_000), "/", bi.band_id(12_000_000))
print("direct 80,000,000 ->", bi.band(80_000_000))

# 3) Direct metric present in the record -> G_Direct, qualifier "probable".
direct_record = {
    "attributes": {},
    "signals": [{"source_id": "annual", "kind": "direct_metric", "value": "$12 million"}],
}
res_direct = infer_band(direct_record, BANDS)
print("\n-- direct gate --")
print("gate:", res_direct["primary_gate"], "qualifier:", res_direct["qualifier"])
print("band:", res_direct["band_label"], "midpoint:", res_direct["metric_midpoint"])
print("claim:", res_direct["reasoning_chain"][0]["claim"])

# 4) No direct metric -> fall back to a proxy and scale it into the metric's units.
proxy_record = {
    "attributes": {},
    "signals": [{"source_id": "headcount", "kind": "proxy_range", "value": "50-200"}],
}
res_proxy = infer_band(proxy_record, BANDS, proxy_scale_low=100_000, proxy_scale_high=300_000)
print("\n-- proxy gate --")
print("gate:", res_proxy["primary_gate"], "qualifier:", res_proxy["qualifier"])
print("band:", res_proxy["band_label"], "midpoint:", res_proxy["metric_midpoint"])
print("range:", res_proxy["reasoning_chain"][0]["metric_range"])

# 5) Neither -> the empty gate, but you still get a reasoning chain.
empty_record = {"attributes": {}, "signals": []}
res_empty = infer_band(empty_record, BANDS)
print("\n-- empty gate --")
print("gate:", res_empty["primary_gate"], "qualifier:", res_empty["qualifier"])
print("claim:", res_empty["reasoning_chain"][0]["claim"])
