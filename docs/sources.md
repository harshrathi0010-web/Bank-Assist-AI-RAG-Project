# Source register and review policy

[Project guide](README.md) · [Requirements](BRD.md) · [Acceptance scenarios](acceptance-tests.md)

**Research snapshot · 20–21 December 2026.** This starter register records public sources checked for the project. Each item is a candidate for policy review. None has been approved for production. Use the links to inspect the originals. Do not republish full documents without checking reuse terms.

## Candidate evidence

| ID | Issuer and original | Relevant section | Intended use and limits |
| --- | --- | --- | --- |
| S1 | Reserve Bank of India (RBI), [failed transactions and compensation framework](https://rbi.org.in/Scripts/NotificationUser.aspx?Id=11693), 20 September 2019 | General instructions and Annex rows 1, 2 and 4 | Domestic failed payments. Keep ATM, card, UPI transfer and merchant rows separate. Confirm later changes before applying. |
| S2 | National Payments Corporation of India (NPCI), [UPI Help guidelines](https://www.npci.org.in/uploads/UPI_Help_Brand_Guidelines_86c8c28922.pdf#page=28), July 2023 | UPI Help FAQs, pages 28–29 | Payment states and complaint concepts. Confirm the actual app flow with the chosen bank. |
| S3 | RBI, [fraud in the name of KYC updates](https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=57244), 2 February 2024 | Reporting paragraph and precautions | Use verified bank contacts, immediate fraud reporting pathways and safe handling of suspicious messages. |
| S4 | RBI, [KYC update guidance](https://www.rbi.org.in/FinancialEducation/FLW2026/English/69649_RBI%20FLW%20KYC%20POSM_Leaflet%20A5.pdf), Financial Literacy Week 2026 | Page 1, branches for no change, address change and other changes | General public education. A specific channel still needs bank-level confirmation. |
| S5 | SBI, [Customer Rights, Grievance Redressal and Compensation Policy, version 6.0](https://sbi.bank.in/documents/53471/263971/12052026_Customer%2BRights%2CGrievance%2BRedressal%2Band%2BCompensation%2BPolicy.pdf/834818f3-4529-ca6b-5203-e8f1cfd6b2d5) | Sections 4.6.1 and 4.12.3 | Candidate SBI reporting procedures and technical payment failures. Check the effective revision and account scope. |
| S6 | RBI, [KYC fraud awareness leaflet](https://www.rbi.org.in/FinancialEducation/FLW2026/English/69656_RBI%20FLW%20KYC%20Fraud%20POSM_Leaflet%20A5.pdf), Financial Literacy Week 2026 | Page 1 | Cross-check the fixed financial cyber fraud reporting channels against S3. |
| S7 | RBI, [Commercial Banks KYC Amendment Directions](https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=13242&Mode=0), 29 December 2025 | Amendment to paragraph 65 | Example of a change to a parent direction. Obtain the applicable consolidated directions and later amendments before defining operational KYC rules. |

For the additional RBI references S8–S11 and the verification status of each snapshot, see the [collection report](collection.md). The [machine-readable register](../data/sources.json) points to direct PDF downloads where available.

## A policy distinction worth testing

S1 defines T as the calendar date of a covered domestic transaction. Under the cited framework, a UPI transfer where the beneficiary cannot be credited has a different reversal provision from a merchant payment missing confirmation.

| Source row | What must be established | Source provision to validate |
| --- | --- | --- |
| S1 · Annex 4(a) | Account debited on a transfer and beneficiary cannot be credited | Beneficiary bank auto-reversal by T+1 day |
| S1 · Annex 4(b) | Account debited for a merchant payment without confirmation at the merchant | Auto-reversal within T+5 days |
| S1 · Annex 1(a) | Account debited at an ATM without cash being dispensed | Reversal within a maximum of T+5 days |

These are test fixtures for interpreting the cited document. They do not establish that a given customer's transaction qualifies. Do not use these rows to settle fraud, partial cash, an ordinary purchase return or a duplicate charge. An app's complaint window and a policy's reversal window represent different events.

## Approval checklist

1. Confirm the issuer, URL, original document, access rights and relevant entity. Record publication, retrieval, effective and withdrawal dates separately.
2. Check for amendments, superseding directions and differences in customer or product scope. Verify numbers, units, exceptions and contact details against the original.
3. Store the exact section, passage, document checksum, bank, product, language, audience and reviewer. Attach a review-by date and independent approval.
4. Test positive, negative and ambiguous cases for each rule. Approve fixed scripts separately in each language.
5. Recheck on document change and before each release. Withdraw conflicting or expired guidance immediately. Retest dependent examples and invalidate stale answers.

## Evidence still needed

Obtain the chosen bank's current procedures for partial cash, duplicate card debits, charge disputes, channel-specific KYC updates, specialist contacts and complaint handoffs. Mark missing evidence as a reason for referral. The pilot must never infer a bank's internal procedure from another institution's policy.
