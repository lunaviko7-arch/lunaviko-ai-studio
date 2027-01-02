import csv
import html
import tempfile
import unittest
from pathlib import Path

from creator_business import empty_business_data, add_transaction
from creator_business_plus import (
    add_client_project, add_digital_asset, disclosure_check, growth_insights,
    import_analytics_csv, monetization_readiness, monthly_report,
    render_dashboard, save_sponsorship_draft, sponsorship_draft, verify_opportunity_checklist,
)


class CreatorBusinessPlusTests(unittest.TestCase):
    def test_csv_import_converts_watch_hours_to_minutes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "analytics.csv"
            path.write_text(
                "Video ID,Views,Watch time (hours),Subscribers,Date\n"
                "abc,120,2.5,4,2027-01-01\n", encoding="utf-8"
            )
            rows = import_analytics_csv(path)
        self.assertEqual(rows[0]["content_id"], "abc")
        self.assertEqual(rows[0]["watch_time_minutes"], 150)
        self.assertEqual(rows[0]["subscribers_gained"], 4)

    def test_csv_import_rejects_missing_required_columns(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.csv"
            path.write_text("Views,Title\n10,Test\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                import_analytics_csv(path)

    def test_growth_insights_are_careful_about_overlapping_snapshots(self):
        messages = growth_insights([
            {"views": 10, "watch_time_minutes": 5, "subscribers_gained": 1, "measured_on": "2027-01-01"},
            {"views": 20, "watch_time_minutes": 8, "subscribers_gained": 2, "measured_on": "2027-01-02"},
        ])
        self.assertTrue(any("not a controlled growth rate" in x for x in messages))

    def test_monetization_readiness_uses_configurable_dated_snapshot(self):
        policy = {
            "name": "test snapshot", "source_url": "https://example.org/policy",
            "checked_on": "2027-01-01",
            "thresholds": {"subscribers": 500, "public_uploads_90d": 3,
                           "watch_hours_365d": 3000, "shorts_views_90d": 3000000},
            "full_monetization_thresholds": {"subscribers": 1000,
                           "watch_hours_365d": 4000, "shorts_views_90d": 10000000},
        }
        result = monetization_readiness(policy, subscribers=500,
            public_watch_hours_365d=3000, shorts_views_90d=0,
            public_uploads_90d=3, country="IN")
        self.assertTrue(result["early_access_thresholds_met"])
        self.assertFalse(result["full_ads_thresholds_met"])

    def test_sponsorship_proposal_is_draft_only_and_requires_fields(self):
        draft = sponsorship_draft(channel_name="LUNAVIKO", content_focus="Original animation",
            audience_summary="Audience metrics to be filled from verified analytics",
            proposed_deliverable="One clearly labelled sponsored short",
            disclosure_plan="Platform paid-promotion toggle plus clear viewer disclosure")
        self.assertEqual(draft["status"], "draft_only")
        with self.assertRaises(ValueError):
            sponsorship_draft(channel_name="", content_focus="x", audience_summary="x",
                proposed_deliverable="x", disclosure_plan="x")

    def test_sponsorship_draft_can_be_saved_locally_without_sending(self):
        data = empty_business_data()
        draft = save_sponsorship_draft(data, channel_name="LUNAVIKO",
            content_focus="Original animation", audience_summary="Verified stats pending",
            proposed_deliverable="One sponsored short",
            disclosure_plan="Platform toggle and clear audience disclosure")
        self.assertEqual(len(data["sponsorship_drafts"]), 1)
        self.assertEqual(draft["status"], "draft_only")

    def test_disclosure_checker_requires_both_disclosure_methods(self):
        result = disclosure_check(sponsored=True, affiliate=False, free_product=False,
            platform_disclosure_enabled=True, clear_audience_disclosure=False)
        self.assertFalse(result["ready_for_human_review"])

    def test_opportunity_checklist_flags_password_and_guaranteed_income(self):
        result = verify_opportunity_checklist(official_source_checked=True,
            eligibility_checked=True, fees_checked=True, password_or_code_requested=True,
            guaranteed_income_claim=True, urgency_pressure=False)
        self.assertEqual(result["status"], "do_not_proceed")
        self.assertEqual(len(result["red_flags"]), 2)

    def test_digital_asset_requires_distribution_rights_confirmation(self):
        data = empty_business_data()
        with self.assertRaises(ValueError):
            add_digital_asset(data, title="Pack", asset_type="template", version="1",
                description="Original", file_reference="pack.zip", license_name="Commercial",
                original_work_confirmed=False)
        add_digital_asset(data, title="Pack", asset_type="template", version="1",
            description="Original", file_reference="pack.zip", license_name="Commercial",
            original_work_confirmed=True)
        self.assertEqual(len(data["digital_assets"]), 1)

    def test_client_project_is_planning_only_and_requires_adult_review(self):
        data = empty_business_data()
        project = add_client_project(data, project_name="Animation", scope_summary="Short",
                                     milestones=["Storyboard", "Review"])
        self.assertEqual(project["status"], "planning_only")
        self.assertTrue(project["adult_review_required"])
        self.assertTrue(project["no_contract_or_payment_handling"])
        with self.assertRaises(ValueError):
            add_client_project(data, project_name="Unsafe", scope_summary="Test",
                               milestones=["Plan"], adult_review_required=False)

    def test_monthly_report_separates_estimated_and_received(self):
        data = empty_business_data()
        add_transaction(data, kind="income", amount=100, currency="INR",
            description="Estimate", status="estimated", occurred_on="2027-01-02")
        add_transaction(data, kind="income", amount=40, currency="INR",
            description="Paid", status="received", occurred_on="2027-01-03")
        report = monthly_report(data, 2027, 1)
        self.assertIn("estimated income 100.00", report)
        self.assertIn("received income 40.00", report)

    def test_dashboard_escapes_user_content_and_is_read_only(self):
        data = empty_business_data()
        data["content_metrics"].append({"measured_on": "2027-01-01",
            "platform": "<script>alert(1)</script>", "content_id": "clip",
            "views": 5, "watch_time_minutes": 1, "subscribers_gained": 0})
        data["opportunities"].append({"name": "Contest", "category": "competition",
            "status": "unverified", "checked_on": "2027-01-01"})
        data["digital_assets"].append({"title": "Motion Pack", "asset_type": "preset",
            "version": "1.0", "distribution_status": "catalogued_not_published"})
        data["client_projects"].append({"project_name": "Sample", "status": "planning_only",
            "milestones": [{"name": "Storyboard"}], "adult_review_required": True})
        data["sponsorship_drafts"].append({"channel_name": "LUNAVIKO",
            "content_focus": "Animation", "status": "draft_only",
            "adult_review": "Required"})
        with tempfile.TemporaryDirectory() as folder:
            path = render_dashboard(data, Path(folder) / "dashboard.html")
            document = path.read_text(encoding="utf-8")
        self.assertNotIn("<script>alert(1)</script>", document)
        self.assertIn(html.escape("<script>alert(1)</script>"), document)
        self.assertIn("No account connection", document)
        for section in ("Opportunity leads", "Digital asset catalogue",
                        "Project planning", "Sponsorship drafts"):
            self.assertIn(section, document)
        self.assertIn("Motion Pack", document)

    def test_monetization_readiness_rejects_non_finite_metrics(self):
        policy = {"thresholds": {"subscribers": 1, "public_uploads_90d": 1,
                   "watch_hours_365d": 1, "shorts_views_90d": 1}}
        with self.assertRaises(ValueError):
            monetization_readiness(policy, subscribers=1, public_watch_hours_365d=float("nan"),
                shorts_views_90d=1, public_uploads_90d=1, country="IN")


if __name__ == "__main__":
    unittest.main()
