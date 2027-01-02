# LUNAVIKO Creator Business System

## Purpose

A local-first creator workspace for organising channel performance, income and expenses, asset permissions, sponsorship drafts, digital products and possible creator opportunities. It does not promise earnings or replace official platform dashboards, payment providers, professional tax advice or legal advice.

## Quick start

Run commands from the repository root:

```bash
# Create a local data file
python studio/creator_business_cli.py init

# Import a CSV export from YouTube Studio or another platform
python studio/creator_business_cli.py import-csv path/to/analytics.csv --platform YouTube

# Generate a read-only HTML dashboard
python studio/creator_business_cli.py dashboard

# Generate a monthly report
python studio/creator_business_cli.py monthly-report --year 2027 --month 1
```

The data file defaults to `studio/output/creator_business.json`. Keep it private and back it up safely. CSV import is a manual file import, not a live account integration. Supported headers include Views, Watch time (hours or minutes), optional Video ID, Subscribers and Date. Watch time in hours is converted to minutes.

## Current modules

### Local records — `creator_business.py`

- `empty_business_data()`: create an empty schema.
- `load_business_data(path)` / `save_business_data(path, data)`: load and atomically save local JSON.
- `add_transaction(...)`: record income or expenses.
- `add_content_metrics(...)`: record per-video/platform performance snapshots.
- `add_asset_license(...)`: record asset source, licence, permitted use and attribution.
- `add_opportunity(...)`: track programmes, competitions and sponsorship leads.
- `summarize_transactions(data)`: totals per currency without combining estimates and received payments.

### Analytics, growth and dashboard — `creator_business_plus.py`

- Manual CSV analytics import and basic performance insights.
- Self-contained, read-only HTML dashboard.
- Monthly Markdown report with estimated income separate from received income.
- Growth observations that warn when snapshot periods may overlap.

Snapshot totals can double-count views when exports cover overlapping date ranges. Compare like-for-like content formats and date windows.

### Monetization readiness

The readiness checker accepts a user-maintained JSON policy snapshot with source URL, checked date and thresholds. It does not fetch or guarantee current eligibility. Refresh the policy from the official platform documentation before relying on it. The checklist does not assess every country, age, account, content or programme requirement; meeting thresholds does not guarantee acceptance.

Example policy file shape:

```json
{
  "name": "Official policy snapshot — verify before use",
  "source_url": "https://support.google.com/youtube/",
  "checked_on": "2027-01-02",
  "thresholds": {
    "subscribers": 500,
    "public_uploads_90d": 3,
    "watch_hours_365d": 3000,
    "shorts_views_90d": 3000000
  },
  "full_monetization_thresholds": {
    "subscribers": 1000,
    "watch_hours_365d": 4000,
    "shorts_views_90d": 10000000
  }
}
```

Run the checker with user-supplied metrics:

```bash
python studio/creator_business_cli.py readiness --policy policy_snapshot.json \
  --subscribers 0 --watch-hours 0 --shorts-views 0 --uploads 0 --country IN
```

Threshold values above are an editable example only, not a current eligibility statement. Verify the official rules and the account's country/age requirements.

### Sponsorship, opportunities and disclosure

- `sponsorship_draft(...)` creates a proposal outline only; it does not send messages or invent audience metrics.
- `disclosure_check(...)` reminds creators to use platform disclosure controls and clear audience-facing disclosures for sponsorships, affiliate links or free products.
- `verify_opportunity_checklist(...)` flags password/one-time-code requests, guaranteed-income promises, urgency pressure and unchecked fees or eligibility. A clean checklist cannot prove legitimacy; verify independently through official sources.
- Keep leads unverified until independently checked.

### Digital assets and client projects

- `add_digital_asset(...)` records an asset only after the user confirms ownership or distribution permission. Catalogue status remains unpublished.
- `add_client_project(...)` creates a planning-only project with milestones. It does not create contracts, invoices, collect personal client data or handle payment.

## Safety and trust boundaries

- Never store passwords, API keys, bank account details, payment credentials, government IDs or private customer data.
- No automatic purchases, paid subscriptions, financial transfers, publishing or outreach.
- Treat income estimates as estimates; only mark money received when it is actually received.
- Be cautious of upfront fees, guaranteed-income claims, requests for passwords or one-time codes, and pressure to act quickly.
- A creator under 18 should involve a parent/guardian for accounts, business communications, agreements and payment arrangements where platform rules or local law require it. Do not independently enter commercial agreements.
- Keep publishing and all external communications subject to human approval.
- This tool is not a tax calculator, financial adviser, legal adviser or earnings guarantee.

## Validation

```bash
python -m unittest discover -s studio/tests -v
python -m py_compile studio/creator_business.py studio/creator_business_plus.py studio/creator_business_cli.py
```
