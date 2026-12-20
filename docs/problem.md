# Why a banking support executive needs better document search

[Project guide](README.md) · [Business requirements](BRD.md)

## A customer says “My money is gone”

The customer may have sent money to a friend, paid a shop, tried to withdraw cash or discovered a transaction they never made. The same words can point to different support teams and different evidence. A fluent answer is harmful if it reassures the customer about a routine reversal while an unauthorised debit goes unreported.

We want an executive to find the right passage, recognise when a decisive fact is missing and give a clear answer the customer can act on.

## Where the difficulty lies

| Support task | How it can go wrong | Proposed change | Signal to measure |
| --- | --- | --- | --- |
| Establish what happened | A suspicious KYC call gets handled as paperwork. | Screen for fraud first and keep an urgent override visible. | Missed urgent cases and time to safety message |
| Find the applicable policy | A search retrieves the right document but the wrong row of a table. | Keep row conditions, labels and exceptions with the passage. | Correct clause in the first five results |
| Respond during a conversation | A generic deadline is treated as a guarantee. | Require enough facts before displaying a timeline. Preserve conditions in the draft. | Unsupported promises per 100 replies |
| Handle an unresolved case | The customer repeats the whole story to the next team. | Give the specialist a concise, redacted handoff. | Handoffs with all required fields |
| Update the knowledge base | Retired wording survives in old answers. | Version the policy, withdraw old results and retest affected cases. | Stale citations after withdrawal |

## Whose work changes

- **Executive** needs a question to ask next, the relevant evidence and a short reply.
- **Customer** needs comprehensible guidance without sending secrets in chat.
- **Supervisor** needs the facts already established and the exact reason a case was referred.
- **Policy reviewer** needs to see where a clause was used and suspend faulty guidance quickly.

## How we will test the business case

Use two comparable groups of synthetic cases and the same source snapshot. Alternate which group each reviewer handles manually and with assistance. Rotate the order and avoid giving the same reviewer a case they have already seen. Record time to the first correct clause, time to the approved draft or handoff, corrections, and escalation quality.

Compute percentage time saved as `100 × (manual mean − assisted mean) / manual mean` for each task where the baseline is positive. Report sample size, distribution and uncertainty. If the manual baseline is missing, report absolute times only. Treat an incorrect or unsafe reply as a failure regardless of speed.

These problems and benefits are hypotheses for a portfolio pilot. No actual bank volumes, savings, staffing costs or customer outcomes have been supplied.
