"""Optional batch file I/O over JSON records — pure standard library.

These helpers are a convenience for callers who keep records as JSON files on
disk. They are *not* needed by the engine: :func:`~band_proxy_inference.engine.infer_band`
works on plain dicts. Everything here uses only ``json`` and ``pathlib`` so the
package still imports on bare Python 3.9 with no third-party dependencies.

``apply_band_to_file`` reads one record file, infers a band, writes the band
fields back under the record's ``attributes`` key, and returns a small summary.
``apply_band_to_dir`` runs that over every ``*.json`` in a directory and rolls
up a distribution.
"""
from __future__ import annotations

import json
import logging
from collections import Counter
from pathlib import Path
from typing import List, Optional

from .bands import Band
from .engine import infer_band

logger = logging.getLogger("band_proxy_inference.io")


def apply_band_to_file(
    filepath: Path,
    bands: Optional[List[Band]] = None,
    *,
    glob_suffix: str = "_record.json",
) -> dict:
    """Load one record JSON, infer a band, write band fields back, return a summary."""
    filepath = Path(filepath)
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)

    result = infer_band(data, bands)

    attrs = data.setdefault("attributes", {})
    attrs["band"] = result["band"]
    attrs["band_label"] = result["band_label"]
    attrs["metric_estimate_low"] = result["metric_estimate_low"]
    attrs["metric_estimate_high"] = result["metric_estimate_high"]
    attrs["metric_midpoint"] = result["metric_midpoint"]
    attrs["band_gate"] = result["primary_gate"]
    attrs["band_qualifier"] = result["qualifier"]
    attrs["band_reasoning_chain"] = result["reasoning_chain"]

    old = attrs.get("estimated_metric")
    if old is None or (isinstance(old, dict) and not old.get("outcome")):
        attrs["estimated_metric"] = result["metric_midpoint"]

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=str)

    name = data.get("identity", {}).get("name", filepath.stem)
    return {
        "name": name,
        "band": result["band"],
        "label": result["band_label"],
        "midpoint": result["metric_midpoint"],
        "gate": result["primary_gate"],
        "qualifier": result["qualifier"],
    }


def apply_band_to_dir(
    directory: Path,
    bands: Optional[List[Band]] = None,
    *,
    glob_pattern: str = "*_record.json",
) -> dict:
    """Apply band inference to every matching JSON file in a directory."""
    directory = Path(directory)
    files = sorted(directory.glob(glob_pattern))
    logger.info("Found %d record files for band inference", len(files))

    band_counts: Counter = Counter()
    gate_counts: Counter = Counter()
    results = []

    for i, fp in enumerate(files, 1):
        try:
            result = apply_band_to_file(fp, bands)
            results.append(result)
            band_counts[result["band"]] += 1
            gate_counts[result["gate"]] += 1
            logger.info(
                "%3d/%d  %-35s -> %s (%s) via %s [%s]",
                i, len(files), result["name"],
                result["band"], result["label"],
                result["gate"], result["qualifier"],
            )
        except Exception as e:  # noqa: BLE001 — one bad file must not abort the batch
            logger.error("Failed to apply band to %s: %s", fp.name, e)

    return {
        "total": len(files),
        "processed": len(results),
        "band_distribution": dict(sorted(band_counts.items())),
        "gate_distribution": dict(sorted(gate_counts.items())),
        "results": results,
    }
