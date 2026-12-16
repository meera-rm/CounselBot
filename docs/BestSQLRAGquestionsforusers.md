SQL RAG questions to show different results:

Questions for Different Users (Different Answers):
1. Contracts Under Review (Matter-scoped COUNT)

gc.sharma: "How many contracts are under review?" → 0 (or X based on DB)
adv.nair: Same question → Different count (only MTR-031 contracts)
2. Total Contract Value (Matter-scoped SUM)

gc.sharma: "What is the total value of all contracts?" → ₹X lakh
adv.nair: Same question → ₹Y lakh (smaller, only their matters)
3. High-Risk Contracts (Matter-scoped filtered)

gc.sharma: "How many high-risk contracts do we have?" → X
adv.nair: Same question → Y (only their matters)
Questions for Role-Based Blocking (SQL RAG Access):
4. Litigation Exposure (Table access blocked for corporate_counsel)

gc.sharma: "What is our total exposure in open litigation cases?" → Returns answer
adv.nair: Same question → "role_restricted" (can't access litigation_cases table)
5. Contract Status by Matter (Matter scoping)

gc.sharma: "List all contract statuses" → Full list
adv.nair: Same question → Only MTR-031 contracts
Recommend taking screenshots for:

Q1 (gc.sharma vs adv.nair) — Clearest matter-scoped difference
Q4 (gc.sharma vs adv.nair) — Clearest role-based difference
Which questions should I note in the README?