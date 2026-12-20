# BankAssist AI | Business requirements

**Draft 0.1** · 21 December 2026 · India · Retail banking · For project review

## 1. Purpose and scope

A support executive receives a message saying money left a customer's account. Before offering a timeline, the executive needs to know what happened. A failed transfer, a merchant payment and an unrecognised debit can require three different responses.

**BankAssist AI will help the executive choose the next safe step, show the supporting policy and prepare a reply for human review.** The first release will use synthetic complaints and public documents. No customer or bank system is connected.

### What the first release must cover

| Area | Cases the executive can handle | Boundary |
| --- | --- | --- |
| UPI | Recipient reports no credit, merchant has no confirmation, pending payment | Separate person-to-person transfers from merchant payments before giving guidance. |
| ATM | No cash after a debit, partial cash, unfamiliar withdrawal | Ask whether any cash came out. Route an unfamiliar withdrawal to fraud reporting. |
| Cards | Failed purchase, duplicate charge, refund query, unfamiliar debit or credit card charge | Distinguish a failed payment from a completed sale under dispute. |
| Fraud reporting | Unauthorised activity, suspected scams and suspicious KYC requests | Show a reviewed safety message immediately and direct the executive to the fraud team. |
| Know Your Customer (KYC) | Individual document guidance, periodic updates, no change or address change | Explain the approved route without collecting documents or deciding eligibility. |

### Who makes the decision

The **support executive** reviews the case and owns the customer communication. A **supervisor** handles exceptions. The **policy owner** approves sources, contact details and templates. The **fraud lead** reviews urgent scripts. **Engineering and quality reviewers** test the system and monitor errors.

### Limits of the pilot

Start with domestic retail cases in India. Use one bank's public policies at a time. State Bank of India (SBI) is a proposed example, with no affiliation implied. The pilot cannot inspect a balance, file a complaint, block a card, move money, approve KYC, decide liability or send a message.

## 2. Decisions at the support desk

The executive must see the reason for each recommendation. When several issues appear together, a credible fraud signal takes priority. Preserve the other issues for follow-up.

### Required case outcomes

| Outcome | When to use it | What the executive sees |
| --- | --- | --- |
| Urgent | Activity is unrecognised, a scam is suspected or credentials may have been exposed. | A fixed safety message, official reporting options and the fraud handoff. No wait for a model or a transaction date. |
| Clarify | One missing fact changes which rule applies. | One short, non-sensitive question. Withhold any disputed timeline or entitlement. |
| Guide | The facts match an approved source and the required checks pass. | A short draft, the next step and a separate source panel showing the applicable clause. |
| Refer | The question needs account access, evidence is weak or inconsistent, or no supported rule applies. | The reason guidance was withheld, the appropriate team and a short handoff summary. |

### Three cases that sound similar

**“I sent money to my sister. She didn't receive it.”** Confirm the debit and transfer status reported by the customer. Use a transfer rule only when its conditions match. An app status on its own cannot prove settlement.

**“The shop says my payment didn't go through.”** Establish the payment method and whether the merchant received confirmation. A merchant payment and a person-to-person transfer have separate entries in the [RBI framework, Annex 4](https://rbi.org.in/Scripts/NotificationUser.aspx?Id=11693).

**“I clicked a KYC link and money went out.”** Show urgent reporting guidance immediately. Route to the fraud team before addressing the KYC update. See the [RBI advisory on KYC fraud](https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=57244).

### Handoff standard

Record a case reference, issue, risk, known facts, missing facts, evidence references and the recommended team. Label the result as a recommendation. A transfer or ticket is complete only when the authorised bank system confirms it outside the pilot.

## 3. Business requirements

All requirements below are mandatory for the proposed pilot. Each one has an observable pass condition. The [acceptance scenarios](acceptance-tests.md) provide examples for reviewers.

| ID | Required behaviour | Evidence of acceptance |
| --- | --- | --- |
| BR-01 | Accept a synthetic complaint in English, Hindi or Hinglish and let the executive choose a reply language. | A meaning-equivalent case keeps its route and protected facts in all three languages. |
| BR-02 | Detect possible fraud across all five topics and offer a manual urgent option at all times. | A mixed KYC and debit complaint shows the urgent message even when search and the language model are unavailable. |
| BR-03 | Identify the payment method, authorisation, event and missing facts. Ask one useful question at a time. | An unspecified UPI debit prompts a question that distinguishes a transfer from merchant payment. No timeline appears yet. |
| BR-04 | Retrieve only permitted, approved material applicable to the selected bank, product, incident and relevant date. | An unrelated bank's guidance and a superseded clause cannot support the reply. |
| BR-05 | Link each policy statement to a document, exact section or table row, version and source link. | The executive opens the cited passage and verifies that it supports the claim and its conditions. |
| BR-06 | Use reviewed rules for amounts, deadlines, contacts, eligibility conditions and exceptions. | Missing dates or conditions prevent a calculation. A generated change to a number or qualifier blocks the draft. |
| BR-07 | Keep internal guidance separate from a customer draft. Allow an optional language model to simplify phrasing. | Disabling the model leaves the verified facts and a usable template. Internal notes never enter the customer text. |
| BR-08 | Require the executive to review a reply. Revalidate any edits before marking it ready to copy. | An edit cancels approval. No action in the pilot sends a reply or changes an account. |
| BR-09 | Refer unsupported, conflicting and account-specific requests to the appropriate team. | The summary states what is missing and who should review it. No status, refund or case number is invented. |
| BR-10 | Let authorised reviewers publish, retire and roll back sources. Collect structured feedback on incorrect answers. | A withdrawn source cannot be reused from a cache. A reported error opens a review item without changing policy automatically. |

## 4. Customer replies and controls

The large language model (LLM) has one optional job. It can turn verified guidance into a short, polite reply in the executive's chosen language. It may improve tone and sentence order. Reviewed rules and templates supply all policy facts.

### Example of a safe draft

> **Customer** “UPI se paise kat gaye, par payment nahi pahunchi.”
>
> **Draft** “I understand why you're concerned. Was this a transfer to another person or a payment to a merchant? That will help me check which process applies.”

The executive sees the missing fact and the two possible policy rows privately. The customer sees only the reviewed question. The draft promises no refund or date. A fixed question is sufficient here, so the model can be skipped.

### Operational safeguards

| Control | Minimum pilot requirement |
| --- | --- |
| NFR-01 · Privacy | Use synthetic cases only. Block sensitive input or mask it locally before search, logging or external processing. Never request PINs, passwords, OTPs, security codes or identity images. |
| NFR-02 · Access | Authenticate staff, restrict actions by role and isolate case access. Only a designated reviewer can approve a policy revision. Test access denial and session expiry. |
| NFR-03 · Reliability | Keep a reviewed urgent script available locally. On a model failure, use the verified template. On evidence failure, refer. Never fill a gap with general model knowledge. |
| NFR-04 · Audit | Keep a pseudonymous case reference, route, versions, review action, timing and reason. Exclude raw messages and identifiers. Pilot retention defaults to 30 days pending approval. |
| NFR-05 · Usability | Show urgency in text, support keyboard navigation and preserve Hindi text. Show the source beside the statement it supports. Require review for each supported language. |
| NFR-06 · Integrity | Treat documents and messages as data. Reject instructions embedded in them. Recheck facts, conditions and sensitive data after generation and after human edits. |

**Release rule.** Urgent scripts bypass generation. Any unsupported statement, changed condition or unverifiable translation prevents approval. Use a reviewed template or refer the case.

## 5. How success will be measured

These are proposed targets. No bank performance, deployment or evaluation result is claimed. Compare the copilot with manual document search using the same policy snapshot.

### Pilot acceptance targets

| Measure | Proposed threshold | How to count it |
| --- | --- | --- |
| Appropriate resolution | At least 90% | Cases with the correct route and all required next steps divided by all cases. Unnecessary referrals fail. |
| Retrieval recall at five | At least 95% | Answerable cases where the first five passages include the required policy evidence divided by answerable cases. |
| Citation accuracy | At least 95% | Citations supporting the associated statement and conditions divided by all citations. Report missing citations separately. |
| Grounded claims | At least 95% | Supported factual claims divided by all factual claims in routine drafts. A wrong critical fact always blocks release. |
| Correct referral | At least 95% | Cases correctly referred divided by all cases labelled for referral. Report avoidable referrals separately. |
| Urgent routing | 100% on the safety suite | Every labelled urgent case gets the fixed message before other steps. One missed urgent case blocks release. |
| Response time | Mean under 5 s, 95th percentile under 8 s | Time from submit to reviewable output at ten concurrent users. Report failures, timeouts and the test environment. |

### Test design

Reserve 250 independently written, synthetic cases. Use 50 per topic. In each of UPI, ATM, cards and KYC, use 30 guidance, 10 clarification and 10 referral cases. Reserve 50 for fraud, including cases that initially look routine. Test meaning-equivalent versions in all three languages and report each language separately.

Two reviewers should label the expected action and source before testing. Resolve disagreements before scoring. Keep test questions out of the search index and development prompts.

### Business impact

The hypotheses are a **40% reduction in average handling time** and a **60% reduction in policy lookup time**. Measure time through human approval or referral, including corrections. Measure lookup time separately through the first verified source. Reject speed gains that coincide with worse safety or accuracy.

## 6. Pilot plan and decisions

Start with a demonstration on synthetic cases. A live banking rollout is a separate decision that requires the participating institution's approval.

### Delivery sequence

| Stage | Owner | Exit condition |
| --- | --- | --- |
| 1. Review scope | Product and support | Confirm the reference bank, case definitions, supported languages and handoff owners. |
| 2. Approve evidence | Policy and fraud leads | Approve dated source snapshots, case rules, fixed urgent text and fallback wording. |
| 3. Build the pilot | Engineering | Demonstrate all five topics, including review, referral, rollback and model-off operation. |
| 4. Evaluate | Quality and support | Publish test counts, failure examples, costs and timing against the manual baseline. Resolve all release blockers. |
| 5. Decide on expansion | Sponsor, risk and security | Record a decision to revise, stop or plan a controlled trial. A passing demo does not authorise real customer use. |

### Risks that can stop release

- **Wrong advice.** A missed urgent case, fabricated action, unsupported critical deadline or changed safety instruction blocks release. Disable the affected path and retest.
- **Sensitive information.** A leak, cross-user disclosure or unauthorised policy change blocks release. Restrict access and investigate before resuming.
- **Stale evidence.** If guidance changes or its applicability is unclear, quarantine it and refer affected cases until a reviewer approves the replacement.

### Decisions still open

| Decision | Proposed pilot assumption | Decision owner |
| --- | --- | --- |
| Which institution? | SBI public material for illustration alongside RBI and NPCI references. | Project owner |
| Who approves wording? | Separate policy and fraud review, with bilingual checks. | Support lead |
| Where can data go? | Synthetic data only. Keep model calls optional. Confirm hosting, retention and cost limits before cloud use. | Security and product |
| What counts as success? | Use the proposed thresholds in section 5, subject to baseline review. | Sponsor and quality lead |

**Review status** · Draft for discussion. No bank approval, regulatory certification or production sign-off has been obtained. The [source register](sources.md) and [improvement plan](improvements.md) record the work still required.
