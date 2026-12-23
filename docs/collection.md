# Banking document collection

[Project guide](README.md) · [Setup](development.md) · [Policy review register](sources.md) · [Machine-readable catalog](../data/sources.json)

## What was collected

The first research run on 21 December 2026 (India time) checked 11 references. Nine RBI PDF files matched their registered SHA-256 digests and page counts. They cover 41 pages. Of those, 39 contained extractable text. Two scanned pages produced draft OCR text using Poppler and Tesseract. Both require visual review.

The NPCI request returned HTTP 403 and the SBI request returned HTTP 404 from the development environment. Their indexed publications were available for research, so the register retains the original links and section references. The collector skips both until a reviewer verifies accessible PDFs. A link alone never counts as a downloaded document.

| ID | Candidate evidence | PDF pages | What to inspect |
| --- | --- | ---: | --- |
| S1 | [RBI failed payments framework](https://rbi.org.in/commonman/Upload/English/Notification/PDFs/NT6720092019.pdf) | 5 | Page 4, separate rows for ATM, cards and the two UPI cases |
| S2 | [NPCI UPI Help](https://www.npci.org.in/uploads/UPI_Help_Brand_Guidelines_86c8c28922.pdf) | Link only | Help FAQs and payment states |
| S3 | [RBI fraud advisory](https://rbidocs.rbi.org.in/rdocs/PressRelease/PDFs/PR1794CAUTIONSAGAINSTKYC4F52D6F832184E66AB2F7C9358FFA0A5.PDF) | 1 | KYC impersonation and urgent reporting |
| S4 | [RBI KYC update leaflet](https://www.rbi.org.in/FinancialEducation/FLW2026/English/69649_RBI%20FLW%20KYC%20POSM_Leaflet%20A5.pdf) | 1 | Image-only columns and channel restrictions |
| S5 | [SBI grievance policy](https://sbi.bank.in/documents/53471/263971/12052026_Customer%2BRights%2CGrievance%2BRedressal%2Band%2BCompensation%2BPolicy.pdf/834818f3-4529-ca6b-5203-e8f1cfd6b2d5?download=true&t=1778572640602&version=1.0) | Link only | Version 6.0, sections 4.6.1 and 4.12.3 |
| S6 | [RBI KYC fraud leaflet](https://www.rbi.org.in/FinancialEducation/FLW2026/English/69656_RBI%20FLW%20KYC%20Fraud%20POSM_Leaflet%20A5.pdf) | 1 | Image-only warnings and reporting details |
| S7 | [RBI commercial bank KYC amendment](https://rbidocs.rbi.org.in/rdocs/notification/PDFs/NT1668608B65943A84A6AB149066C619DBF6E.PDF) | 2 | Amendment scope and parent directions |
| S8 | [RBI individual KYC FAQs](https://www.rbi.org.in/commonman/Upload/English/FAQs/PDFs/KYC09062025.pdf) | 10 | Q24 and Q26 on updates and acknowledgment |
| S9 | [RBI ATM FAQs](https://www.rbi.org.in/commonman/Upload/English/FAQs/PDFs/FAQATM04072025.pdf) | 4 | Page 3 on failed withdrawals and complaints |
| S10 | [RBI credit and debit card FAQs](https://www.rbi.org.in/commonman/Upload/English/FAQs/PDFs/FAQMDCreditCardandDebitCard.pdf) | 7 | Billing examples and issuer complaints |
| S11 | [RBI Integrated Ombudsman FAQ](https://rbi.org.in/commonman/Upload/English/FAQs/PDFs/RBIOS01072026.pdf) | 10 | Scope and prerequisites for external escalation |

All entries are **candidates**. A hash match checks file identity. It does not establish current legal applicability, bank approval or customer eligibility. The public repository contains the register and collection logic. It excludes downloaded originals, extracted text and local logs.

## How to reproduce the collection

Run [setup](development.md) first. The examples below use the virtual environment's Python. On Windows replace `python` with `.venv\Scripts\python.exe` when the environment is inactive.

```sh
python -m bankassist catalog
python -m bankassist collect
python -m bankassist collect --offline
python -m bankassist find "cash not dispensed"
```

A normal run rechecks existing files and fetches missing pinned ones. Use `collect --source S1` to process a single ID. Use `collect --refresh` to check the publisher's copy again. Unavailable, changed or invalid pinned documents produce a nonzero exit and a per-source error. Successful sources remain usable. Review the latest report before relying on an earlier cached copy.

- `data/local/last-run.json` records the UTC check time, selected mode and outcome for each requested source. A single-source run replaces the run summary.
- `data/local/<ID>/<SHA-256>/original.pdf` holds the local snapshot.
- `pages-native.jsonl` in the same folder stores one record per PDF page. Every record includes the source ID, digest, one-based page number, method, review state and extracted text.
- `needs_ocr` records a page with no embedded text. The original remains available for manual reading. Reviewers can optionally install Poppler's pdftoppm and Tesseract with English language data, then run `python -m bankassist collect --offline --ocr`. This creates separate `pages-ocr.jsonl` files. Inspect them using `python -m bankassist find "KYC" --ocr`. Scanned text carries the `ocr_unreviewed` label.

## What happens if a download fails

Keep TLS verification enabled. Check the issuer's official page for a changed link. A reviewer may place a legitimately obtained copy at the registered snapshot path and rerun offline checks. A checksum mismatch is a reason to review the revision. Never change the digest solely to make a failing run pass.

For new revisions, record the official URL, issuer, edition, topics, relevant sections, access terms, digest and page count in a reviewed change. Keep previous metadata in Git history. No customer data, model outputs or evaluation prompts belong in this collection.

The [Phase 4 local experiment](phase-4.md) embeds candidate passages from four pinned layouts for retrieval research only. The original phrase finder remains a literal search. Before a passage can enter a policy-backed drafting system, check the table layout and applicability dates, resolve conflicting versions and obtain policy review.
