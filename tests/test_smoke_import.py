"""Smoke test: the package and every public symbol import cleanly."""


def test_package_imports():
    import band_proxy_inference  # noqa: F401

    assert band_proxy_inference.__version__


def test_public_symbols_present():
    import band_proxy_inference as bpi

    for name in (
        "BandInference",
        "infer_band",
        "GateResult",
        "band_from_value",
        "bands_from_config",
        "GATE_DIRECT",
        "GATE_PROXY",
        "GATE_EMPTY",
        "parse_scaled_metric",
        "parse_range_metric",
        "parse_count_metric",
        "parse_existing_metric",
    ):
        assert hasattr(bpi, name), f"missing public symbol: {name}"
        assert name in bpi.__all__, f"{name} not exported in __all__"


def test_io_submodule_imports():
    # The optional batch helpers are pure stdlib and importable separately.
    from band_proxy_inference import io

    assert hasattr(io, "apply_band_to_file")
    assert hasattr(io, "apply_band_to_dir")
