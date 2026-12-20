# Improvement plan

[Project guide](README.md) · [Business requirements](BRD.md) · [Test plan](acceptance-tests.md)

The immediate goal is a support executive who can safely handle five types of questions using reviewed evidence. The list below orders the work by what we need to learn. No feature is marked complete without evidence.

## Before the first demonstration

| Priority | Work | Who owns it | Evidence needed to close |
| --- | --- | --- | --- |
| 1 | Choose one reference bank and define escalation teams for all five topics. | Product and support | A bank-specific routing table with a fallback for missing procedures |
| 2 | Review source versions, contacts, rules and translations. | Policy and fraud reviewers | Approved sources and emergency scripts, with activation and review dates |
| 3 | Build the fixed-question, urgent and referral paths first. | Engineering | T01, T05, T07, T08 and T10 work with the model switched off |
| 4 | Build document search, source citations and controlled drafting. | Engineering | T02–T04, T06, T09 and T11–T13 pass with the relevant snapshot |
| 5 | Verify privacy, access, availability, feedback and accessibility. | Engineering and quality | T14–T20 pass, including loss of search and stale evidence |
| 6 | Run independent evaluation and compare with manual search. | Quality and operations | Reproducible scorecard with errors, costs, time distributions and a release decision |

## Experiments after the baseline

| Question | Comparison | Decision rule |
| --- | --- | --- |
| Does hybrid search justify its cost? | Keyword search, semantic search and combined retrieval on identical cases | Prefer the simplest configuration meeting evidence, language and latency targets. |
| Does reranking help? | Same candidate set with and without reranking | Keep it when correct-clause retrieval improves without breaking the latency target. |
| Does the wording model help? | Blind review of fixed templates and optional rewrites | Keep it only if clarity improves without critical fact changes or increased review effort. |
| Where does multilingual support fail? | Matched English, Hindi and Hinglish cases | Fix terminology or translations before expanding that language's coverage. |
| Do staff benefit? | Timed manual and assisted case reviews | Report time saved alongside accuracy, escalation quality and the number of edits. |

## Future options

1. Add a Power BI view of aggregated handling times, missing evidence and referral reasons after metric definitions stabilise.
2. Add document change alerts and human comparisons of revised clauses. A detected change must never publish automatically.
3. Consider a private cloud pilot after budget, backup restoration, provider controls and incident responsibilities are agreed.
4. Treat live ticketing, authenticated status lookup, additional banks and customer-facing automation as separate proposals requiring their own risk and access reviews.

## How changes are tracked

For each change record the problem, affected requirement, owner, evidence, expected benefit, test IDs, approval and rollback method. Update the BRD first when scope or a release threshold changes. Retire obsolete tests explicitly and preserve the reason.
