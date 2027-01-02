import tempfile
import unittest
from pathlib import Path

from creator_business import (
    add_asset_license, add_content_metrics, add_opportunity, add_transaction,
    empty_business_data, load_business_data, save_business_data,
    summarize_transactions,
)


class CreatorBusinessTests(unittest.TestCase):
    def test_income_estimates_are_separate_from_received_income(self):
        data = empty_business_data()
        add_transaction(data, kind="income", amount=125, currency="INR",
                        description="Estimated video revenue", status="estimated")
        add_transaction(data, kind="income", amount=50, currency="INR",
                        description="Confirmed payment", status="received")
        add_transaction(data, kind="expense", amount=20, currency="INR",
                        description="Asset purchase", status="paid")
        summary = summarize_transactions(data)["INR"]
        self.assertEqual(summary["estimated_income"], 125)
        self.assertEqual(summary["received_income"], 50)
        self.assertEqual(summary["paid_expenses"], 20)

    def test_metrics_reject_negative_or_invalid_counts(self):
        data = empty_business_data()
        with self.assertRaises(ValueError):
            add_content_metrics(data, content_id="short-1", platform="YouTube",
                                views=-1, watch_time_minutes=1)
        record = add_content_metrics(data, content_id="short-1", platform="YouTube",
                                     views=100, watch_time_minutes=25.5,
                                     subscribers_gained=3)
        self.assertEqual(record["views"], 100)

    def test_asset_attribution_is_required_when_license_says_so(self):
        data = empty_business_data()
        with self.assertRaises(ValueError):
            add_asset_license(data, asset_name="Music", asset_type="audio",
                              source="Library", license_name="CC BY",
                              permitted_use="Video", attribution_required=True)
        record = add_asset_license(data, asset_name="Music", asset_type="audio",
                                   source="Library", license_name="CC BY",
                                   permitted_use="Video", attribution_required=True,
                                   attribution_text="Artist — Track")
        self.assertTrue(record["attribution_text"])

    def test_unverified_opportunity_is_not_marked_verified(self):
        data = empty_business_data()
        record = add_opportunity(data, name="Creator programme",
                                 category="programme", source_url="https://example.org",
                                 checked_on="2027-01-02")
        self.assertEqual(record["status"], "unverified")

    def test_local_records_save_and_load_atomically(self):
        data = empty_business_data()
        add_transaction(data, kind="expense", amount=12.5, currency="INR",
                        description="Test expense", status="planned")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "creator_business.json"
            save_business_data(path, data)
            self.assertEqual(load_business_data(path), data)


    def test_older_schema_one_records_gain_new_empty_collections(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "legacy.json"
            path.write_text(
                '{"schema_version":1,"transactions":[],"content_metrics":[],"asset_licenses":[],"opportunities":[]}',
                encoding="utf-8",
            )
            data = load_business_data(path)
        self.assertEqual(data["digital_assets"], [])
        self.assertEqual(data["client_projects"], [])
        self.assertEqual(data["sponsorship_drafts"], [])

    def test_invalid_currency_and_amount_are_rejected(self):
        data = empty_business_data()
        with self.assertRaises(ValueError):
            add_transaction(data, kind="income", amount=float("nan"), currency="INR",
                            description="Bad amount", status="estimated")
        with self.assertRaises(ValueError):
            add_transaction(data, kind="income", amount=1, currency="RUPEES",
                            description="Bad currency", status="estimated")


if __name__ == "__main__":
    unittest.main()
