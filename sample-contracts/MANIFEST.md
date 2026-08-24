# Sample Contract Pack — Manifest

15 realistic vendor contracts spanning common enterprise categories, each written to exercise a
different mix of the 15 clause categories and a different risk profile. Useful both for demoing
the pipeline and as a starting point for the "manually annotated contracts" test set the capstone
rubric calls for (clause spans + expert-flagged risks) — the expected recommendation/risk-level
column below is a reasonable first pass at that annotation, not a substitute for real legal review.

Drop these into the app's upload screen, or copy them alongside `sample-contracts/sample_vendor_agreement.txt`
in the main project zip.

| # | File | Contract Type | Expected Risk Level | Notable Playbook Triggers | Notes |
|---|---|---|---|---|---|
| 1 | `01_saas_subscription_agreement.txt` | SaaS Subscription | Low / clean | None expected | Mutual liability cap, mutual indemnity, 60-day renewal notice — a well-drafted baseline. Good "no false positives" control case. |
| 2 | `02_managed_it_services_agreement.txt` | Managed IT Services | **High** | Uncapped liability, one-sided indemnity (customer indemnifies provider for everything), 10-day auto-renewal notice, no data-breach notification window, "as-is" warranty, unrestricted assignment | Deliberately stacks multiple high-severity red flags — should trigger `HIGH_RISK_IMMEDIATE_REVIEW`. |
| 3 | `03_software_license_agreement.txt` | On-Prem Software License | Low-Medium | None severe; standard IP/liability terms | Good test of Confidentiality + IP + Warranty extraction on a license (not subscription) structure. |
| 4 | `04_data_processing_agreement.txt` | Data Processing Addendum | Low / clean | None expected | Strong data-protection language (24hr breach notice, audit rights) — control case for compliance dimension. |
| 5 | `05_consulting_services_agreement.txt` | Consulting Services | Medium — **missing info** | Missing `contract_value` and only a vague `effective_date` reference | No dollar figure or fixed term anywhere in the document — should trigger `REQUEST_MISSING_INFORMATION`. Good test of the metadata-extraction node. |
| 6 | `06_equipment_lease_agreement.txt` | Equipment Lease | **High** | 5-day auto-renewal notice, uncapped/one-sided damage liability, one-sided indemnity, no-notice repossession | Operational + legal risk combo. |
| 7 | `07_marketing_services_agreement.txt` | Marketing/Advertising Services | Low-Medium | Net-10 payment terms | Otherwise clean; tests commercial-dimension sensitivity without tipping into high risk. |
| 8 | `08_freight_logistics_agreement.txt` | Freight & Logistics | Low / clean | None expected | Carmack Amendment liability cap, strong insurance + SLA remedy language — realistic clean carrier contract. |
| 9 | `09_staffing_services_agreement.txt` | Staffing & Recruitment | Low-Medium | None severe | Tests indemnity language specific to employment/wage-hour risk allocation — a clause pattern the other 14 don't cover. |
| 10 | `10_facilities_maintenance_agreement.txt` | Facilities Maintenance | Low / clean | None expected | Fully clean control case — should land on `READY_FOR_REVIEW`. |
| 11 | `11_reseller_distribution_agreement.txt` | Reseller / Distribution | Low-Medium | None severe | Tests IP/trademark-license language and an asymmetric assignment clause that's still within playbook tolerance. |
| 12 | `12_cloud_hosting_agreement.txt` | Cloud Hosting / Infrastructure | **High** | Unlimited liability, one-sided indemnity, no-notice termination by provider, 30-day breach notification (too slow), mandatory arbitration + jury/class-action waiver, unrestricted subcontracting | The other "stacked red flags" high-risk case — deliberately different trigger combination than #2 to test precision/recall breadth. |
| 13 | `13_mutual_nda.txt` | Mutual NDA | Low / clean | N/A — most of the 15 categories are legitimately absent | Only Confidentiality (and lightly, Governing Law) apply. Good test that the extractor correctly reports the other ~13 categories as absent rather than forcing a match. |
| 14 | `14_statement_of_work.txt` | Statement of Work (under an MSA) | Low-Medium | None severe | Tests Change Management extraction specifically — the one category most other samples only mention in passing. References its parent MSA rather than restating every clause, a common real-world pattern worth handling. |
| 15 | `15_telecom_connectivity_agreement.txt` | Telecom / Connectivity Services | Low-Medium | 50%-of-remaining-term early termination fee | Strong SLA + insurance language; tests uptime/service-credit extraction at a different tier (99.99%) than the other samples. |

## Suggested first evaluation pass

- **Extraction accuracy (35%)**: run all 15 through `/api/v1/contracts/analyze-file`, manually check
  the returned `text_span` for 3–5 clause types per contract against the source text.
- **Risk precision/recall (40%)**: compare flagged `risks[]` against the "Notable Playbook Triggers"
  column above — contracts #2 and #12 should each produce 4+ high-severity flags; #1, #4, #8, #10,
  and #13 should ideally produce zero or near-zero flags (false-positive control cases).
- **Summary faithfulness (25%)**: spot-check that `summary.narrative` never introduces a party name,
  date, or figure not present in `metadata`/`clauses`/`risks` for that execution.
