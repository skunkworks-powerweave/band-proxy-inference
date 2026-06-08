"""Unit tests for the band proxy-inference engine, lookup, and extractors."""

import json

import pytest

from band_proxy_inference import (
    GATE_DIRECT,
    GATE_EMPTY,
    GATE_PROXY,
    BandInference,
    band_from_value,
    bands_from_config,
    infer_band,
    parse_count_metric,
    parse_existing_metric,
    parse_range_metric,
    parse_scaled_metric,
)

# A neutral band table: (band_id, label, low, high|None), highest-low first.
BANDS = [
    ("tier_a", "Tier A", 50_000_000, None),
    ("tier_b", "Tier B", 10_000_000, 50_000_000),
    ("tier_c", "Tier C", 0, 10_000_000),
]


# ── band_from_value (pure lookup) ───────────────────────────────────────────

def test_band_from_value_open_topped():
    assert band_from_value(80_000_000, BANDS) == ("tier_a", "Tier A")


def test_band_from_value_half_open_range():
    assert band_from_value(12_000_000, BANDS) == ("tier_b", "Tier B")
    # boundary is half-open: low inclusive, high exclusive
    assert band_from_value(10_000_000, BANDS) == ("tier_b", "Tier B")
    assert band_from_value(50_000_000, BANDS) == ("tier_a", "Tier A")


def test_band_from_value_no_bands_returns_empty():
    assert band_from_value(123.0) == ("", "")
    assert band_from_value(123.0, []) == ("", "")


# ── BandInference (direct value -> correct band) ─────────────────────────────

def test_bandinference_direct_value_to_band():
    bi = BandInference(BANDS)
    assert bi.band(12_000_000) == "Tier B"
    assert bi.band_id(12_000_000) == "tier_b"
    assert bi.band(80_000_000) == "Tier A"
    assert bi.band(5_000_000) == "Tier C"


def test_bandinference_none_and_unparseable():
    bi = BandInference(BANDS)
    assert bi.band(None) == ""
    assert bi.band_id(None) == ""
    assert bi.band("not a number") == ""


def test_bandinference_empty_table():
    assert BandInference().band(12_000_000) == ""
    assert BandInference([]).band_id(12_000_000) == ""


def test_bandinference_configurable_boundaries_respected():
    # A different caller config must produce different bands for the same value.
    other = [
        ("big", "Big", 1_000, None),
        ("small", "Small", 0, 1_000),
    ]
    bi = BandInference(other)
    assert bi.band(5_000) == "Big"
    assert bi.band(500) == "Small"
    # Same value, the original table -> a different band entirely.
    assert BandInference(BANDS).band(5_000) == "Tier C"


# ── infer_band: direct gate ──────────────────────────────────────────────────

def test_infer_band_direct_metric_in_attributes():
    record = {"attributes": {"estimated_metric": 12_000_000}, "signals": []}
    res = infer_band(record, BANDS)
    assert res["primary_gate"] == GATE_DIRECT
    assert res["qualifier"] == "probable"
    assert res["band"] == "tier_b"
    assert res["band_label"] == "Tier B"
    # ±20% confidence range by default
    assert res["metric_estimate_low"] == pytest.approx(12_000_000 * 0.8)
    assert res["metric_estimate_high"] == pytest.approx(12_000_000 * 1.2)


def test_infer_band_direct_metric_parsed_from_signal():
    record = {
        "attributes": {},
        "signals": [{"source_id": "annual", "kind": "direct_metric", "value": "$12 million"}],
    }
    res = infer_band(record, BANDS)
    assert res["primary_gate"] == GATE_DIRECT
    assert res["metric_midpoint"] == 12_000_000
    assert res["band_label"] == "Tier B"


# ── infer_band: missing direct -> proxy fallback ─────────────────────────────

def test_infer_band_proxy_fallback_when_no_direct():
    record = {
        "attributes": {},
        "signals": [{"source_id": "headcount", "kind": "proxy_range", "value": "50-200"}],
    }
    res = infer_band(record, BANDS, proxy_scale_low=100_000, proxy_scale_high=300_000)
    # midpoint of 50-200 is 125; scaled to [12.5M, 37.5M], midpoint 25M -> tier_b
    assert res["primary_gate"] == GATE_PROXY
    assert res["qualifier"] == "plausible"
    assert res["band"] == "tier_b"
    assert res["metric_estimate_low"] == 125 * 100_000
    assert res["metric_estimate_high"] == 125 * 300_000


def test_infer_band_direct_beats_proxy():
    record = {
        "attributes": {"estimated_metric": 80_000_000},
        "signals": [{"source_id": "headcount", "kind": "proxy_range", "value": "10-20"}],
    }
    res = infer_band(record, BANDS)
    assert res["primary_gate"] == GATE_DIRECT
    assert res["band"] == "tier_a"


def test_infer_band_custom_proxy_extractor():
    record = {"attributes": {}, "signals": [{"kind": "node_count", "value": "150"}]}

    def my_proxy(records):
        for r in records:
            if r.get("kind") == "node_count":
                return int(r["value"])
        return None

    res = infer_band(record, BANDS, proxy_extractor=my_proxy,
                     proxy_scale_low=100_000, proxy_scale_high=300_000)
    assert res["primary_gate"] == GATE_PROXY
    assert res["metric_midpoint"] == (150 * 100_000 + 150 * 300_000) // 2


# ── infer_band: neither -> default/empty ─────────────────────────────────────

def test_infer_band_empty_when_no_signals():
    res = infer_band({"attributes": {}, "signals": []}, BANDS)
    assert res["primary_gate"] == GATE_EMPTY
    assert res["qualifier"] == "tentative"
    assert res["band"] == ""
    assert res["band_label"] == ""
    assert res["metric_midpoint"] == 0


def test_infer_band_empty_when_no_bands_configured():
    # A proxy is found but there are no bands to place it in.
    record = {"attributes": {}, "signals": [{"kind": "proxy_range", "value": "50-200"}]}
    res = infer_band(record)  # no bands
    assert res["band"] == ""
    assert res["band_label"] == ""


# ── reasoning chain is emitted ───────────────────────────────────────────────

def test_reasoning_chain_emitted_on_proxy():
    record = {"attributes": {}, "signals": [{"kind": "proxy_range", "value": "50-200"}]}
    res = infer_band(record, BANDS, proxy_scale_low=100_000, proxy_scale_high=300_000)
    chain = res["reasoning_chain"]
    assert isinstance(chain, list) and len(chain) == 1
    step = chain[0]
    for key in ("gate_id", "fired", "claim", "grounds", "warrant", "rebuttal"):
        assert key in step
    assert step["gate_id"] == GATE_PROXY
    assert step["fired"] is True
    assert step["metric_range"] is not None
    assert "->" in step["claim"]


def test_reasoning_chain_emitted_even_when_empty():
    res = infer_band({"attributes": {}, "signals": []}, BANDS)
    chain = res["reasoning_chain"]
    assert len(chain) == 1
    assert chain[0]["gate_id"] == GATE_EMPTY
    assert chain[0]["claim"] == "No band resolved"


# ── extractors ───────────────────────────────────────────────────────────────

def test_parse_scaled_metric_suffixes():
    assert parse_scaled_metric([{"kind": "direct_metric", "value": "$5 million"}]) == 5_000_000
    assert parse_scaled_metric([{"kind": "direct_metric", "value": "$2 billion"}]) == 2_000_000_000
    assert parse_scaled_metric([{"kind": "direct_metric", "value": "$300k"}]) == 300_000
    assert parse_scaled_metric([{"kind": "nope", "value": "$5 million"}]) is None


def test_parse_range_metric_midpoint_and_bare_int():
    assert parse_range_metric([{"kind": "proxy_range", "value": "50-200"}]) == 125
    assert parse_range_metric([{"kind": "proxy_range", "value": "42"}]) == 42
    assert parse_range_metric([{"kind": "proxy_range", "value": ""}]) is None


def test_parse_count_metric():
    assert parse_count_metric([{"kind": "proxy_count", "value": "7"}]) == 7
    assert parse_count_metric([{"kind": "proxy_count", "value": "at least 6"}]) == 6
    assert parse_count_metric([{"kind": "proxy_count", "value": "5 sites"}]) == 5
    assert parse_count_metric([{"kind": "proxy_count", "value": "none"}]) is None


def test_parse_existing_metric_shapes():
    assert parse_existing_metric({"estimated_metric": 1_000_000}) == 1_000_000
    assert parse_existing_metric({"estimated_metric": {"outcome": "2,500,000"}}) == 2_500_000
    assert parse_existing_metric({"estimated_metric": "unknown"}) is None
    assert parse_existing_metric({}) is None


# ── bands_from_config ────────────────────────────────────────────────────────

class _Cfg:
    def __init__(self, slabs=None, groups=None):
        self._slabs = slabs or []
        self._groups = groups or []

    def get_slabs(self):
        return self._slabs

    def get_groups(self):
        return self._groups


def test_bands_from_config_slabs():
    cfg = _Cfg(slabs=[
        {"id": "hi", "label": "High", "low": 1_000_000, "high": None},
        {"id": "lo", "label": "Low", "low": 0, "high": 1_000_000},
    ])
    bands = bands_from_config(cfg)
    assert band_from_value(2_000_000, bands) == ("hi", "High")
    assert band_from_value(500_000, bands) == ("lo", "Low")


def test_bands_from_config_groups():
    cfg = _Cfg(groups=[
        {"id": "g", "label": "Group", "band_thresholds": {"top": {"low": 1_000, "high": None}}},
    ])
    bands = bands_from_config(cfg)
    assert band_from_value(5_000, bands) == ("g_top", "Group top")


def test_bands_from_config_empty():
    assert bands_from_config(_Cfg()) == []


# ── optional io helpers (pure stdlib) ────────────────────────────────────────

def test_apply_band_to_file_roundtrip(tmp_path):
    from band_proxy_inference.io import apply_band_to_file

    fp = tmp_path / "acme_record.json"
    fp.write_text(json.dumps({
        "identity": {"name": "Acme"},
        "attributes": {},
        "signals": [{"kind": "direct_metric", "value": "$12 million"}],
    }))
    summary = apply_band_to_file(fp, BANDS)
    assert summary["name"] == "Acme"
    assert summary["band"] == "tier_b"
    assert summary["gate"] == GATE_DIRECT

    written = json.loads(fp.read_text())
    assert written["attributes"]["band"] == "tier_b"
    assert written["attributes"]["band_reasoning_chain"][0]["gate_id"] == GATE_DIRECT


def test_apply_band_to_dir(tmp_path):
    from band_proxy_inference.io import apply_band_to_dir

    (tmp_path / "a_record.json").write_text(json.dumps(
        {"attributes": {}, "signals": [{"kind": "direct_metric", "value": "$80 million"}]}))
    (tmp_path / "b_record.json").write_text(json.dumps(
        {"attributes": {}, "signals": [{"kind": "direct_metric", "value": "$5 million"}]}))
    out = apply_band_to_dir(tmp_path, BANDS)
    assert out["total"] == 2
    assert out["processed"] == 2
    assert out["band_distribution"].get("tier_a") == 1
    assert out["band_distribution"].get("tier_c") == 1
