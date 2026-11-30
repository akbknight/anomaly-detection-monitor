"""
tests/test_browser_parity.py
============================
Automated parity and contract tests between the pipeline artifacts
(anomaly_data.json, data/artifacts/anomaly_data.json) and the
browser dashboard (index.html).

Verifies that:
1. The inline JSON in index.html matches the authoritative anomaly_data.json.
2. The archival artifact data/artifacts/anomaly_data.json matches anomaly_data.json.
3. Every series has valid and complete history, anomalies, and summary counts.
4. Summary KPI card metrics computed in the browser match the serialized counts.
5. All dates, severities, and detector types conform to expected schemas.
"""

import json
import re
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PATH = ROOT / "anomaly_data.json"
ARTIFACTS_PATH = ROOT / "data" / "artifacts" / "anomaly_data.json"
HTML_PATH = ROOT / "index.html"


def extract_inline_data_from_html(html_text: str) -> dict:
    """Extract and parse the inline JSON DATA payload from index.html."""
    match = re.search(r"const DATA = (\{.*?\});", html_text, re.DOTALL)
    assert match is not None, "Could not find 'const DATA = {...};' in index.html"
    return json.loads(match.group(1))


class TestBrowserParity:
    @pytest.fixture(scope="class")
    def authoritative_data(self):
        assert OUTPUT_PATH.exists(), f"Missing {OUTPUT_PATH}"
        with open(OUTPUT_PATH, "r", encoding="utf-8") as f:
            return json.load(f)

    @pytest.fixture(scope="class")
    def html_data(self):
        assert HTML_PATH.exists(), f"Missing {HTML_PATH}"
        with open(HTML_PATH, "r", encoding="utf-8") as f:
            return extract_inline_data_from_html(f.read())

    def test_artifacts_parity(self, authoritative_data):
        """data/artifacts/anomaly_data.json must match root anomaly_data.json exactly."""
        assert ARTIFACTS_PATH.exists(), f"Missing {ARTIFACTS_PATH}"
        with open(ARTIFACTS_PATH, "r", encoding="utf-8") as f:
            archive_data = json.load(f)
        assert authoritative_data == archive_data, (
            "Archival artifact data/artifacts/anomaly_data.json does not match root anomaly_data.json"
        )

    def test_html_inline_data_parity(self, authoritative_data, html_data):
        """index.html inline DATA must match root anomaly_data.json exactly."""
        assert authoritative_data == html_data, (
            "index.html inline DATA differs from authoritative anomaly_data.json"
        )

    def test_series_contract(self, authoritative_data):
        """All series must satisfy structural contracts (UNRATE, CPIAUCSL)."""
        series_list = authoritative_data.get("series", [])
        assert len(series_list) == 2, f"Expected 2 series, got {len(series_list)}"

        series_ids = [s["meta"]["id"] for s in series_list]
        assert series_ids == ["UNRATE", "CPIAUCSL"], f"Unexpected series IDs: {series_ids}"

        for s in series_list:
            meta = s["meta"]
            history = s["history"]
            anomalies = s["anomalies"]
            counts = s["counts"]

            # History length equals n_months
            assert len(history["dates"]) == meta["n_months"]
            assert len(history["values"]) == meta["n_months"]
            assert meta["n_months"] >= 300, "Historical sample should exceed 300 months"

            # Latest value corresponds to history end
            assert history["values"][-1] == meta["latest_value"]

            # Counts consistency
            assert counts["total_unique"] == len(anomalies)
            assert counts["high"] + counts["medium"] + counts["low"] == len(anomalies)

            # Anomaly attributes validation
            for a in anomalies:
                assert a["date"] in history["dates"], f"Anomaly date {a['date']} not in history"
                assert a["type"] in {"zscore", "iqr", "cusum"}, f"Invalid detector type: {a['type']}"
                assert a["severity"] in {"high", "medium", "low"}, f"Invalid severity: {a['severity']}"
                assert isinstance(a["score"], (int, float))
                assert len(a["description"]) > 0

    def test_kpi_card_metrics(self, html_data):
        """Validate dashboard KPI aggregate calculations match serialized data."""
        series = html_data["series"]
        s0, s1 = series[0], series[1]

        total_anomalies = sum(s["counts"]["total_unique"] for s in series)
        high_count = sum(s["counts"]["high"] for s in series)

        assert total_anomalies == 12, f"Expected 12 total unique anomalies, got {total_anomalies}"
        assert high_count == 3, f"Expected 3 high severity anomalies with violated fence scoring, got {high_count}"
        assert s0["counts"]["high"] == 2, f"Expected 2 high severity UNRATE anomalies, got {s0['counts']['high']}"
        assert s0["counts"]["low"] == 2, f"Expected 2 low severity UNRATE anomalies, got {s0['counts']['low']}"
        assert s1["counts"]["high"] == 1
        assert s0["meta"]["n_months"] == 321
        assert s1["meta"]["n_months"] == 321
        assert s0["meta"]["latest_date"] == "October 2026"
        assert s1["meta"]["latest_date"] == "October 2026"

    def test_html_ui_bindings(self):
        """Check that index.html contains necessary hooks for window.DATA and dynamic periods."""
        with open(HTML_PATH, "r", encoding="utf-8") as f:
            content = f.read()

        assert "window.DATA = DATA;" in content, "Missing window.DATA exposure in index.html"
        assert "sub: s0.meta.period" in content, "Missing dynamic data period binding in index.html"
