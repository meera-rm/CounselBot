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
