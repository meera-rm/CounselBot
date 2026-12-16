# Dataset Exploration

## Manifest findings (manifest.json)

* 19 documents in total, across the five collections: general (4), contracts (4), litigation (4), compliance (4), and ip (3).
* 15 documents have `matter_id` NONE.
* 4 documents are matter-tagged:
  * `Project_Falcon_Due_Diligence_Memo.pdf` (MTR-017, contracts). Roles: corporate_counsel and general_counsel only, so the paralegal is excluded even though para.sneha is assigned to MTR-017.
  * `Meridian_Arbitration_Strategy_Memo.pdf` (MTR-031, litigation). Roles: litigation_counsel and general_counsel.
  * `Project_Harbor_Investigation_Interim_Report.pdf` (MTR-023, compliance). Roles: compliance_officer and general_counsel.
  * `NovaGen_Patent_Dispute_Strategy_Note.pdf` (MTR-044, ip). Roles: litigation_counsel and general_counsel, so corporate_counsel is excluded.

These exclusions are the "AND, not OR" rule from the brief in action. A user with the matter assigned still cannot see a document whose `access_roles` leaves out their role.

## Database findings (veridian_legal.db)

* Both tables share the `matter_id` column. The other fields differ between the two tables.
* `contracts_register` has 65 rows, with 7 tagged to matters: 4 to MTR-017, 2 to MTR-023, and 1 to MTR-031. The other 58 rows are NONE.
* `litigation_cases` has 47 rows, with 2 tagged: 1 to MTR-031 and 1 to MTR-044. The other 45 rows are NONE.
* In total, 9 database rows are matter-tagged and 103 rows are NONE.

## Other findings

* Collections: general, contracts, litigation, compliance, and ip.
* Roles to consider: general_counsel, corporate_counsel, litigation_counsel, compliance_officer, and paralegal.
* `users_seed.json` is in the dataset folder with 8 demo users. It matches the brief's Demo Users table.

## Database schema (veridian_legal.db)

Money columns are in ₹ lakh. Date columns are stored as TEXT. `auto_renew` is INTEGER (0/1 flag).

### contracts_register (65 rows)

| Column | Type | Key |
|---|---|---|
| contract_id | TEXT | PK |
| counterparty | TEXT | |
| contract_type | TEXT | |
| business_unit | TEXT | |
| contract_value_inr_lakh | REAL | |
| status | TEXT | |
| start_date | TEXT | |
| expiry_date | TEXT | |
| risk_tier | TEXT | |
| governing_law | TEXT | |
| owner | TEXT | |
| auto_renew | INTEGER | |
| matter_id | TEXT | |

matter_id counts: NONE 58, MTR-017 4, MTR-023 2, MTR-031 1.

### litigation_cases (47 rows)

| Column | Type | Key |
|---|---|---|
| case_id | TEXT | PK |
| forum | TEXT | |
| case_type | TEXT | |
| counterparty | TEXT | |
| our_role | TEXT | |
| claim_amount_inr_lakh | REAL | |
| status | TEXT | |
| filing_date | TEXT | |
| next_hearing_date | TEXT | |
| outside_counsel | TEXT | |
| exposure_category | TEXT | |
| matter_id | TEXT | |

matter_id counts: NONE 45, MTR-031 1, MTR-044 1.

## Decision: table-to-collection mapping

The brief does not state which collection each table belongs to. It implies the mapping through its SQL RAG rules, so we record it here as an explicit decision:

- `contracts_register` belongs to the `contracts` collection. Roles that may read it: `general_counsel`, `corporate_counsel`, `paralegal`.
- `litigation_cases` belongs to the `litigation` collection. Roles that may read it: `general_counsel`, `litigation_counsel`.
- Both tables hold only NONE or matter-tagged rows. Neither has a `general` or `compliance` row, so no other collection needs a table mapping.
- Visibility is the role gate AND the matter rule. Matter rule: row `matter_id` is NONE, or the user has `*`, or the matter is in the user's list.

Source: inferred from the brief's SQL RAG section (`corporate_counsel` may query `contracts_register` only; `litigation_cases` is `general_counsel` only) and confirmed against the database. Confirm with the brief author if the mapping changes.

## Expected visible rows per user (for Phase 5 tests)

Visibility = role may read the `contracts` collection AND (matter_id is NONE, or the user has `*`, or the matter is in their list). Reproduce with `backend/scripts/audit_dataset.py`.

| User | Role | Matters | Visible contracts |
|---|---|---|---|
| gc.sharma | general_counsel | * | 65 |
| adv.rao | corporate_counsel | MTR-017 | 62 |
| adv.nair | corporate_counsel | MTR-031 | 59 |
| adv.khan | litigation_counsel | MTR-031, MTR-044 | 0 (no contracts collection) |
| adv.iyer | litigation_counsel | MTR-044 | 0 (no contracts collection) |
| comp.deshpande | compliance_officer | MTR-023 | 0 (no contracts collection) |
| comp.bose | compliance_officer | none | 0 (no contracts collection) |
| para.sneha | paralegal | MTR-017 | 62 |


## audit_dataset RUN

`python3 scripts/audit_dataset.py    `                  

== Manifest: 19 documents
  per collection: {'general': 4, 'contracts': 4, 'litigation': 4, 'compliance': 4, 'ip': 3}
  matter_id NONE: 15
  MTR-017  contracts    Project_Falcon_Due_Diligence_Memo.pdf  roles=['corporate_counsel', 'general_counsel']
  MTR-031  litigation   Meridian_Arbitration_Strategy_Memo.pdf  roles=['litigation_counsel', 'general_counsel']
  MTR-023  compliance   Project_Harbor_Investigation_Interim_Report.pdf  roles=['compliance_officer', 'general_counsel']
  MTR-044  ip           NovaGen_Patent_Dispute_Strategy_Note.pdf  roles=['litigation_counsel', 'general_counsel']

== Users: 8
  gc.sharma        general_counsel      matters=['*']
  adv.rao          corporate_counsel    matters=['MTR-017']
  adv.nair         corporate_counsel    matters=['MTR-031']
  adv.khan         litigation_counsel   matters=['MTR-031', 'MTR-044']
  adv.iyer         litigation_counsel   matters=['MTR-044']
  comp.deshpande   compliance_officer   matters=['MTR-023']
  comp.bose        compliance_officer   matters=[]
  para.sneha       paralegal            matters=['MTR-017']

== contracts_register: 65 rows
  matter_id counts: {'MTR-017': 4, 'MTR-023': 2, 'MTR-031': 1, 'NONE': 58}

== litigation_cases: 47 rows
  matter_id counts: {'MTR-031': 1, 'MTR-044': 1, 'NONE': 45}

== Visible contracts per user (role gate AND matter rule)
  gc.sharma        general_counsel      65


## Zip check

The zip (`veridian_legal_dataset.zip`) and the folder both contain the same 23 files. The earlier count of 30 was 23 files plus 7 folder entries.
