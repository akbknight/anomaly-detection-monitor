"""
tests/test_pipeline.py
======================
Unit tests for the pipeline orchestration layer, focusing on the
deduplicate_anomalies() function.
"""

import pytest

from src.pipeline.runner import deduplicate_anomalies


class TestDeduplicateAnomalies:
    def _make_anomaly(self, date: str, severity: str, atype: str = "zscore") -> dict:
        return {
            "date": date,
            "value": 5.0,
            "type": atype,
            "score": 3.0,
            "severity": severity,
            "description": f"Test anomaly — {severity}",
        }

    def test_same_date_keeps_higher_severity(self):
        """Two entries on the same date: only the higher severity should survive."""
        anomalies = [
            self._make_anomaly("2020-04-01", "low", "iqr"),
            self._make_anomaly("2020-04-01", "high", "zscore"),
        ]
        result = deduplicate_anomalies(anomalies)

        assert len(result) == 1
        assert result[0]["severity"] == "high"
        assert result[0]["type"] == "zscore"

    def test_same_date_medium_vs_low(self):
        """Medium beats low on the same date."""
        anomalies = [
            self._make_anomaly("2009-10-01", "low", "cusum"),
            self._make_anomaly("2009-10-01", "medium", "iqr"),
        ]
        result = deduplicate_anomalies(anomalies)

        assert len(result) == 1
        assert result[0]["severity"] == "medium"

    def test_different_dates_all_kept(self):
        """Entries on different dates must all be preserved."""
        anomalies = [
            self._make_anomaly("2008-11-01", "high"),
            self._make_anomaly("2020-04-01", "high"),
            self._make_anomaly("2021-06-01", "medium"),
        ]
        result = deduplicate_anomalies(anomalies)

        assert len(result) == 3

    def test_result_sorted_by_date(self):
        """Output must be sorted chronologically ascending."""
        anomalies = [
            self._make_anomaly("2021-06-01", "medium"),
            self._make_anomaly("2008-11-01", "high"),
            self._make_anomaly("2020-04-01", "high"),
        ]
        result = deduplicate_anomalies(anomalies)

        dates = [a["date"] for a in result]
        assert dates == sorted(dates), "deduplicate_anomalies output is not sorted"

    def test_empty_input_returns_empty(self):
        """Empty input must return an empty list."""
        assert deduplicate_anomalies([]) == []

    def test_single_entry_passthrough(self):
        """A single anomaly should pass through unchanged."""
        anomalies = [self._make_anomaly("2020-04-01", "high")]
        result = deduplicate_anomalies(anomalies)

        assert len(result) == 1
        assert result[0]["date"] == "2020-04-01"

    def test_three_algorithms_same_date(self):
        """When all three detectors flag the same date, only the highest survives."""
        anomalies = [
            self._make_anomaly("2020-04-01", "low", "iqr"),
            self._make_anomaly("2020-04-01", "medium", "cusum"),
            self._make_anomaly("2020-04-01", "high", "zscore"),
        ]
        result = deduplicate_anomalies(anomalies)

        assert len(result) == 1
        assert result[0]["severity"] == "high"
        assert result[0]["type"] == "zscore"

    def test_first_entry_wins_on_tie(self):
        """When two entries on the same date have identical severity, first one is kept."""
        anomalies = [
            self._make_anomaly("2020-04-01", "medium", "zscore"),
            self._make_anomaly("2020-04-01", "medium", "iqr"),
        ]
        result = deduplicate_anomalies(anomalies)

        assert len(result) == 1
        # First entry wins (no overwrite when equal priority)
        assert result[0]["type"] == "zscore"


class TestWriteOutput:
    def test_write_output_sync_html_updates_file(self):
        """write_output with sync_html=True updates the inline DATA object in index.html."""
        import os
        import tempfile
        from pathlib import Path
        from src.pipeline import runner

        orig_cwd = os.getcwd()
        try:
            with tempfile.TemporaryDirectory() as temp_root:
                test_dir = Path(temp_root) / "proj"
                test_dir.mkdir()
                os.chdir(test_dir)

                html_file = test_dir / "index.html"
                html_file.write_text(
                    '<html><script>const DATA = {"old": true};</script></html>',
                    encoding="utf-8",
                )

                sample_output = {
                    "generated": "2026-11-18",
                    "series": [{"meta": {"id": "TEST", "period": "2000 \u2013 2026"}}],
                }

                runner.write_output(sample_output, sync_html=True)

                # Check outputs created
                assert (test_dir / "anomaly_data.json").exists()
                assert (test_dir / "data" / "artifacts" / "anomaly_data.json").exists()

                # Check HTML updated without \u escape issues
                updated_html = html_file.read_text(encoding="utf-8")
                assert '{"old": true}' not in updated_html
                assert "const DATA = {" in updated_html
                assert '"id": "TEST"' in updated_html

                # Restore working directory before TemporaryDirectory cleanup on Windows
                os.chdir(orig_cwd)
        finally:
            os.chdir(orig_cwd)

    def test_write_output_no_sync_preserves_html(self):
        """write_output with sync_html=False leaves index.html untouched."""
        import os
        import tempfile
        from pathlib import Path
        from src.pipeline import runner

        orig_cwd = os.getcwd()
        try:
            with tempfile.TemporaryDirectory() as temp_root:
                test_dir = Path(temp_root) / "proj_nosync"
                test_dir.mkdir()
                os.chdir(test_dir)

                html_file = test_dir / "index.html"
                original_content = '<html><script>const DATA = {"untouched": true};</script></html>'
                html_file.write_text(original_content, encoding="utf-8")

                sample_output = {"generated": "2026-11-18", "series": []}
                runner.write_output(sample_output, sync_html=False)

                assert html_file.read_text(encoding="utf-8") == original_content

                os.chdir(orig_cwd)
        finally:
            os.chdir(orig_cwd)
