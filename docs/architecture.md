# BankAssist AI architecture

**Implementation update · 22 December 2026.** The [Phase 3C desk](phase-3c.md) uses FastAPI with local HTML, CSS and JavaScript to reuse the Python environment. It stores training decisions in memory. The architecture below describes the planned pilot, including services that are still pending.

[Project guide](README.md) · [Business requirements](BRD.md) · [Case flow](project-flow.md)

**Proposal for a synthetic-data pilot.** The design uses retrieval-augmented generation (RAG). Document search establishes what the policy says. An optional language model helps phrase an answer.

## 1. Preparing and approving documents

```mermaid
flowchart TD
    A["Official publications"] --> B["Record source and version"]
    B --> C["Extract sections and tables"]
    C --> D{"Reviewer approves?"}
    D -->|No| E["Quarantine and correct"]
    E --> C
    D -->|Yes| F["Publish versioned evidence"]
    F --> G["Qdrant vector index"]
    F --> H["BM25 keyword index"]
    F --> I["PostgreSQL rules and citations"]
```

Preserve the original snapshot, checksum, publisher, bank, document title, URL, publication date, effective interval, access role, product, page, table, row, exceptions, language, review status and responsible reviewer. Keep a retrieval date separate from an effective date.

Use a stable passage ID and a version ID for each section. For a table, repeat the column headings and the parent category with each row. Keep both halves of a condition together. A reviewer must check numerical values against the original. Quarantine unreadable tables and unverified changes.

Publish all three stores with one active version reference. Reject a partial release or an index mismatch. Invalidate cached evidence and unapproved drafts on withdrawal. Keep an audit trail and a tested rollback to a still-valid snapshot. Do not index evaluation cases, customer messages or reviewer feedback as policy.

## 2. Responding to an executive

```mermaid
flowchart TD
    A["Executive in React"] --> B["FastAPI access and local safety checks"]
    B -->|Urgent| C["Local reviewed script"]
    B -->|Routine| D{"Facts sufficient?"}
    D -->|No| E["Clarifying question"]
    D -->|Yes| F["Filter by bank, date, product and role"]
    F --> G["Semantic search"]
    F --> H["BM25 keyword search"]
    G --> I["Fuse and rerank passages"]
    H --> I
    I --> J{"Evidence and policy agree?"}
    J -->|No| K["Refer with reason"]
    J -->|Yes| L["Verified facts and template"]
    L -->|Optional| M["LLM wording pass"]
    L --> N["Validate reply"]
    M --> N
    N -->|Failed| O["Checked fallback or referral"]
    N -->|Passed| P["Executive review"]
    O --> P
    C --> P
    E --> P
    K --> P
```

### Why hybrid search

BM25 finds exact phrases such as a document code, form name or “cash not dispensed”. Vector search can connect “ATM se paise nahi nikle” with the English wording. Use a multilingual model and validate both language directions. Combine rankings using reciprocal rank fusion, then use a cross-encoder to reorder candidates. Start by reviewing five passages. Tune on a separate development set.

Apply access and applicability filters to both retrieval paths. A high similarity score never grants authority. For historical incidents, select the rule valid for the event and the current reporting channel separately. Ask for the incident date when it matters. Refer unresolved conflicts to the policy owner.

## 3. Where the LLM fits

| Stage | Input | Permitted output |
| --- | --- | --- |
| Policy selection | Redacted facts and applicable evidence | Reviewed rule ID, required conditions and evidence references |
| Template | Verified content with protected fields | Usable draft even with no language model |
| Optional wording | Approved sentences, selected language and immutable placeholders | Shorter, more empathetic phrasing |
| Validation | Candidate wording and original facts | Pass, use the verified template, or withhold and refer |
| Human decision | Draft, evidence and warnings shown separately | Approve for manual use, edit and recheck, reject or refer |

Use at most one optional wording call per routine draft. Do not give the model access to customer files, external tools or bank operations. Preserve numbers, conditions, negations, dates, approved contacts and action status. Substitute protected fields from verified records, never from model output. A missing condition or an uncheckable translation requires a fallback. Urgent messages and fixed questions skip the call.

## 4. Components and data boundaries

| Layer | Pilot choice | Responsibility |
| --- | --- | --- |
| Experience | React and FastAPI | Staff sessions, role checks, review, source panel and feedback |
| Knowledge | Python ingestion, Qdrant, BM25, PostgreSQL | Passage versions, filtered retrieval, approved facts and citations |
| Privacy | Local screening and redaction | Block secrets and identity material before downstream services. Fail closed on redaction errors. |
| Audit | PostgreSQL with expiry jobs | Pseudonymous case reference, decision reason, versions, duration and review outcome |
| Monitoring | Structured metrics and optional Power BI | Aggregate quality, latency, cost and handoff rates by topic and language |
| Delivery | Docker, automated tests and optional AWS environment | Repeatable builds, approved releases, health checks and rollback |

Avoid raw prompts in application logs, tracing, analytics, caches and error reports. Do not cache personal responses. Keep analytics read-only with small-group suppression. Limit a model provider to approved text and placeholders. Require a separate privacy and vendor review before any real customer data use.

## 5. Operating safely

- **Local pilot.** Run the interface and stores behind authentication. Keep a versioned, reviewed emergency message available even during search or model outages. Use an approved manual escalation route if the script has expired.
- **Change control.** Test source retirement, cross-role denial, model outages, translations and critical facts on each release. Log version IDs for every component that affected a draft.
- **Cloud option.** After cost and access decisions, consider AWS container hosting, private databases, encrypted object storage for approved source snapshots, managed secrets, monitoring and backups. Test restoration before any live trial. No cloud resources are provisioned.
- **Incident response.** Disable a faulty topic or model independently. Retain the minimum audit evidence, alert the responsible reviewer and retest affected cases before enabling it again.
