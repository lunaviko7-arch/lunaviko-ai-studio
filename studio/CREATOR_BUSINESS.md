# LUNAVIKO Creator Business System

## Purpose

A local-first record-keeping foundation for creators. It helps organise channel performance, income and expenses, asset permissions, and possible creator opportunities. It does not promise earnings or replace official platform dashboards, payment providers, professional tax advice, or legal advice.

## Current implementation

Import functions from `creator_business.py`:

- `empty_business_data()`: create an empty schema.
- `load_business_data(path)` / `save_business_data(path, data)`: load and atomically save local JSON.
- `add_transaction(...)`: record income or expenses.
- `add_content_metrics(...)`: record per-video/platform performance snapshots.
- `add_asset_license(...)`: record asset source, licence, permitted use and attribution.
- `add_opportunity(...)`: track a programme, competition, sponsorship lead or other opportunity.
- `summarize_transactions(data)`: totals per currency without combining estimates and received payments.

Example:

```python
from creator_business import (
    empty_business_data, add_transaction, save_business_data,
    summarize_transactions,
)

data = empty_business_data()
add_transaction(
    data, kind="income", amount=250, currency="INR",
    description="Illustrative estimated revenue", status="estimated",
)
save_business_data("creator_business.json", data)
print(summarize_transactions(data))
```

## Planned modules

1. Channel analytics connector: read-only imports from official platform exports or authorised APIs, with clear date ranges and metric definitions.
2. Growth planner: compare retention, views and subscriber changes; suggest experiments without guaranteeing results.
3. Monetization readiness: configurable eligibility checklist linked to current official platform policy. Do not hard-code thresholds as permanent rules.
4. Sponsorship CRM: contact/brand, source, status, deliverables, disclosure checklist and adult-review status. Avoid storing sensitive contact details unnecessarily.
5. Opportunity verifier: require an official source, last-checked date, eligibility notes and scam-warning checklist; unverified leads must never be presented as vetted.
6. Digital asset catalogue: product files, preview, licence, version and changelog.
7. Client project tracker: scope, milestones, review, delivery and approval. Do not facilitate contracts or payments for a minor without an appropriate adult.
8. Reporting: monthly creator summary, expense breakdown, actual vs estimated income, and exportable records.
9. Copyright and disclosure assistant: asset attribution, music permissions, sponsorship and affiliate disclosure reminders.
10. Privacy and backup: local-first storage, explicit export/import, data minimisation and no credentials in project files.

## Safety and trust boundaries

- Never store passwords, API keys, bank account details, payment credentials, government IDs or private customer data.
- No automatic purchases, paid subscriptions, financial transfers, publishing or outreach.
- Treat income estimates as estimates; only mark money received when it is actually received.
- Keep opportunity status as `unverified` until checked against the official organisation/platform source. Be cautious of upfront fees, guaranteed-income claims, requests for passwords or one-time codes, and pressure to act quickly.
- Use current official platform rules for eligibility. Requirements can change by country, age and programme.
- A creator under 18 needs an appropriate parent/guardian to handle accounts, agreements and payment arrangements where platform rules or local law require it.
- Keep publishing and all external communications subject to human approval.
- This tool is not a tax calculator, financial adviser, legal adviser or earnings guarantee.

## Validation

Run the unit tests with:

```bash
python -m unittest discover -s studio/tests -v
```
