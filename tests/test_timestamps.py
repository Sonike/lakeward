"""Event timestamp conversion and failed pipeline run selection."""

import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS
from unittest import mock

from mcp_adf.tools import pipelines

from mcp_adf.tools.pipelines import _to_utc

UTC_0430 = datetime(2026, 12, 1, 4, 30, tzinfo=timezone.utc)


class TimestampTest(unittest.TestCase):
    def test_offset_is_converted(self):
        self.assertEqual(_to_utc("2026-12-01T10:00:00+05:30"), UTC_0430)

    def test_z_and_no_offset_are_utc(self):
        self.assertEqual(_to_utc("2026-12-01T04:30:00Z"), UTC_0430)
        self.assertEqual(_to_utc("2026-12-01T04:30:00"), UTC_0430)


class FailedRunSelectionTest(unittest.TestCase):
    def diagnose(self, *runs):
        client = mock.Mock()
        client.pipeline_runs.query_by_factory.return_value = NS(value=runs, continuation_token=None)
        client.activity_runs.query_by_pipeline_run.return_value = NS(value=[], continuation_token=None)
        with mock.patch.object(pipelines, "_client", return_value=client):
            return pipelines.get_activity_run_error(
                pipeline_name="nightly", factory_name="f", event_timestamp="2026-12-01T10:00:00+05:30",
                subscription_id="s", resource_group="rg", tenant_id=None, client_id=None, client_secret=None,
            )

    def test_exact_match_beats_newer_failure(self):
        result = self.diagnose(
            NS(run_id="retry", status="Failed", run_start=UTC_0430 + timedelta(minutes=12)),
            NS(run_id="original", status="Failed", run_start=UTC_0430),
        )
        self.assertEqual(result["run_id"], "original")

    def test_equal_distance_prefers_earlier_failure(self):
        result = self.diagnose(
            NS(run_id="after", status="Failed", run_start=UTC_0430 + timedelta(minutes=2)),
            NS(run_id="success", status="Succeeded", run_start=UTC_0430),
            NS(run_id="before", status="Failed", run_start=UTC_0430 - timedelta(minutes=2)),
        )
        self.assertEqual(result["run_id"], "before")

    def test_closer_later_run_beats_more_distant_earlier_run(self):
        result = self.diagnose(
            NS(run_id="near", status="Failed", run_start=UTC_0430 + timedelta(minutes=1)),
            NS(run_id="far", status="Failed", run_start=UTC_0430 - timedelta(minutes=4)),
        )
        self.assertEqual(result["run_id"], "near")

    def test_missing_start_is_a_fallback(self):
        unknown = NS(run_id="unknown", status="Failed", run_start=None)
        known = NS(run_id="known", status="Failed", run_start=UTC_0430.replace(tzinfo=None))
        self.assertEqual(self.diagnose(unknown, known)["run_id"], "known")
        self.assertEqual(self.diagnose(unknown)["run_id"], "unknown")


if __name__ == "__main__":
    unittest.main()
