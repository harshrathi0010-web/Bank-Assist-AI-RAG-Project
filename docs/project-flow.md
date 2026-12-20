# From complaint to reviewed reply

[Project guide](README.md) · [Requirements](BRD.md) · [Proposed architecture](architecture.md)

## The decision path

```mermaid
flowchart TD
    A["Synthetic complaint"] --> B["Local safety and privacy checks"]
    B --> C{"Possible fraud?"}
    C -->|Yes| D["Fixed safety message and urgent handoff"]
    C -->|No| E{"Enough facts?"}
    E -->|No| F["Ask one safe question"]
    F -->|New details| B
    E -->|Yes| G{"Applicable evidence?"}
    G -->|No| H["Explain gap and refer"]
    G -->|Yes| I["Build a verified reply"]
    I --> J{"Wording passes checks?"}
    J -->|No| K["Use reviewed template or refer"]
    J -->|Yes| L["Executive review"]
    K --> L
    H --> L
    D --> L
    L --> M["Record disposition"]
```

The safety message appears immediately to the executive. Review of the case record must never delay the warning. If the customer cannot clarify a material fact, stop asking and refer. Sensitive details must be blocked or removed locally even when the urgent path fires.

## What the executive does

1. Select the configured bank and reply language. Provide only a synthetic complaint.
2. Check the proposed topic and urgency. Use the urgent override whenever the customer indicates possible compromise. A later statement can increase urgency.
3. Confirm only material facts. Record what the customer reports separately from what the policy says. Leave unknowns blank.
4. Inspect the source row, applicable date, next action and exclusions. For urgent cases, use the approved script immediately.
5. Review the separate customer draft. Editing a routine draft resets approval and repeats validation. A fixed safety script cannot be edited.
6. Choose **approve for manual use**, **ask**, **refer** or **reject**. Record structured feedback. There is no send button or automatic bank-side action.

## Five walkthroughs

| Synthetic input | What to check first | Next step | Avoid |
| --- | --- | --- | --- |
| “UPI se paise kat gaye.” | Was this authorised? If so, who was being paid? | Ask the first missing question. Then distinguish merchant confirmation from a transfer without credit. | A generic reversal deadline |
| “My account was debited. The ATM gave me only half.” | Partial cash differs from no cash. | Check for an applicable short-dispense procedure. Refer to ATM disputes if unavailable. | Treating the whole withdrawal as failed |
| “I paid for one order and see two card debits.” | Did the customer authorise the purchase? Is an extra entry pending or posted, if known? | If both are recognised and posted, check the duplicate charge procedure. Refer if verification is needed. | Claiming the bank has reversed a charge |
| “KYC update ke baad ek debit hua jo maine nahi kiya.” | Possible account compromise overrides the KYC topic. | Show the urgent script and recommend immediate fraud reporting. | Waiting for a transaction date or normal reversal period |
| “मेरे पते में बदलाव हुआ है। केवाईसी कैसे अपडेट करूँ?” | Individual address change, with no suspicious contact reported. | Show only approved address-update options for the selected bank. | Asking for an identity scan or promising completion |

## Example of the two views

**Internal note for the executive**

- Case DEMO-017. The customer reports a UPI transfer they authorised, but has not said whether it was to a merchant or person.
- Outcome is **clarify**. The relevant distinction is in [RBI Annex 4(a) and 4(b)](https://rbi.org.in/Scripts/NotificationUser.aspx?Id=11693). No date calculation is permitted yet.
- Ask for the recipient type, then check the customer's reported status. No account lookup has occurred.

**Customer draft for review**

> I understand you’re worried about the debit. Was this a payment to a shop or a transfer to another person? That will help me check which steps apply.

## Example of the urgent path

**Internal note.** An unrecognised debit after a KYC message triggers the fraud route. Use a pre-reviewed translation. Keep the official reporting details separate from model-generated text.

**Proposed English safety script for review**

> Please contact your bank immediately through its official app or website to report the unrecognised debit. Report financial cyber fraud by calling **1930** or using [cybercrime.gov.in](https://cybercrime.gov.in/). Do not follow the link in the message or share an OTP, PIN or password.

The [RBI fraud advisory](https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=57244) supports these reporting options. Confirm contacts and translations before a pilot. Displaying this text does not file a report.
