## 1. Problem and Requirements

The bank's fraud detection still runs in batches, so fraud is found too late and the system will not meet new real-time requirements. This report proposes a cloud-native, **event-driven** replacement that accepts transactions, classifies them with a machine learning (ML) model, reports results and alerts fraud analysts.

| Requirement | Technical objective | Solved by |
|---|---|---|
| Real-time analysis | 99% of transactions scored within 500 ms of acceptance | Streaming pipeline with in-memory features |
| Capture and replay | Keep every transaction and decision unchanged; replay on request | Audit and Replay Service, immutable storage |
| Peak of 1,000 transactions per second (TPS) | Sustain the peak with 2x test headroom | Partitioned Kafka topics, stateless services |
| Elastic scaling | Add capacity under load and remove it afterwards | Kubernetes autoscaling |
| Real-time alerts to analysts | 99% of alerts visible within 2 s of acceptance | Alert Service, Backend for Frontend (BFF), live push |
| Observability | Measurable objectives with alerting | Correlated logs, metrics and traces |

**Scope.** The platform detects and alerts. It does **not** approve or decline payments, so its failure cannot stop payment processing. Blocking payments would need a synchronous design with much tighter latency and availability targets.

**Assumptions to confirm.** AWS is the reference cloud. Average load is about 300 TPS. Records are kept for 7 years. Card numbers are replaced with tokens before reaching the platform. Capacity and timing figures are design targets that still need load testing.

**Priorities, in order:** no lost transactions, explainable decisions, timeliness, analyst availability, cost.

<div class="landscape">

## 2. Solution Architecture

Solid arrows are synchronous calls or data access. Dashed arrows show the direction events travel; two heads mean a service consumes and publishes. An ingress gateway in front of Ingestion and the BFF handles TLS, authentication and rate limits.

```mermaid
%% wide
%% caption: Figure 1. Solution architecture
flowchart LR
    UP["Bank systems"] -->|"HTTPS"| ING["Ingestion"]
    ING -.-> K[["Apache Kafka"]]
    K <-.-> SCO["Fraud Scoring<br/>with ML model"] --> FS[("Redis<br/>features")]
    K -.-> ALT["Alert"] --> PG[("PostgreSQL")]
    PG -.->|"Debezium outbox relay"| K
    K -.-> RPT["Reporting"] --> CH[("ClickHouse")]
    K <-.-> AUD["Audit and Replay"] --> S3[("S3 Object Lock<br/>archive")]
    K -.-> BFF["Analyst BFF"]
    BFF -->|"REST"| ALT
    BFF -->|"REST"| RPT
    UI["Analyst web app"] <-->|"HTTPS, SSE"| BFF
```

</div>

### 2.1 Microservices

Services are separated where their **scaling needs, failure tolerance or data ownership** differ. Event names are defined in Section 3.

| Service and function | Trigger | Inputs | Outputs |
|---|---|---|---|
| **Ingestion:** validate and accept transactions | `POST /v1/transactions` request | Transaction, idempotency key | `transactions.received`; 202 or error response |
| **Fraud Scoring:** build features, run the model, classify | Event `transactions.received` | Transaction, recent account behaviour, model, thresholds | `transactions.scored` |
| **Alert:** raise alerts and manage the analyst workflow | Event `transactions.scored`; analyst commands | Decisions, analyst actions | `alerts.raised`, `alerts.updated` |
| **Reporting:** build views for dashboards | Events `transactions.scored`, `alerts.*` | Domain events | Reports through a query API |
| **Analyst BFF:** serve the web app | UI request; events `alerts.*` | Analyst identity, service responses, alert events | Tailored responses, live alert stream |
| **Audit and Replay:** capture, verify and replay | Audited events; `replay.requested`; 5-minute completeness check | Events, source system totals | Immutable archive, gap alerts, replay results, `replay.completed` |

**Ingestion** publishes with `acks=all` and replies `202 Accepted` only after Kafka confirms. If Kafka is unavailable it returns `503`, and the caller must retry. It rejects invalid requests and raw card numbers. Redis detects most repeated submissions; the key is saved only after publishing, which risks a duplicate but not a loss.

**Fraud Scoring** keeps rolling features per account in Redis, such as the number and value of payments in the last hour and day. Updates are atomic and use the transaction ID, so repeats are not counted twice. The model (gradient-boosted trees) runs inside the service. A score of 0.90 or higher is `FRAUDULENT` and raises an alert, 0.60 to 0.90 is `SUSPICIOUS`, and lower is `LEGITIMATE`. These thresholds are examples. Each decision stores its features, model version, threshold version and reasons. If Redis is unavailable, scoring continues and marks the decision as degraded. If it cannot score at all, events wait in Kafka.

New models are trained offline from recorded features and analyst outcomes, approved, trialled alongside the live model, then released gradually with rollback.

**Alert** saves an alert and an *outbox* record in one database transaction. Debezium publishes the outbox, so a committed alert is not lost between the database and Kafka. A unique transaction ID prevents duplicate alerts, and version checks stop two analysts overwriting each other.

### 2.2 Communication and coupling

- **Events between pipeline stages** mean a stopped consumer builds a backlog without stopping its producer. Services are coupled through event schemas.
- **Synchronous calls** are used only where a caller needs an immediate answer.
- **Each service owns its data.** No service reads another service's database.
- **No central orchestrator** controls detection. This reduces coupling but makes tracing essential.

## 3. Event-Driven Communication

### 3.1 Event flow

Audit and Replay also archives `transactions.received`, `transactions.scored`, both alert events and both replay events. Only the replay connections are drawn, to keep the diagram clear.

```mermaid
%% height: 600
%% caption: Figure 2. Event flow for every event type
flowchart TB
    ING["Ingestion"] --> E1[["transactions.received"]]
    E1 --> SCO["Fraud Scoring"]
    SCO --> E2[["transactions.scored"]]
    E2 --> ALT["Alert"]
    ALT --> E3[["alerts.raised"]]
    ALT --> E4[["alerts.updated"]]
    E3 --> BFF["BFF"]
    E4 --> BFF
    E2 --> RPT["Reporting"]
    E3 --> RPT
    E4 --> RPT
    API["Replay API"] --> E5[["replay.requested"]]
    E5 --> WRK["Replay worker"]
    WRK --> E6[["replay.completed"]]
    E6 --> RPT
```

### 3.2 Event catalogue

| Event | What and when | Why | Publisher | Consumers | Principal fields |
|---|---|---|---|---|---|
| `transactions.received` | A transaction is accepted | Starts detection | Ingestion | Scoring, Audit | transaction ID, account token, amount, currency, merchant, time, accepted time |
| `transactions.scored` | A decision is made | Record of the result | Scoring | Alert, Reporting, Audit | transaction, features, score, classification, model and threshold versions, reasons, scored time |
| `alerts.raised` | A high-confidence alert is saved | Tell analysts | Alert | BFF, Reporting, Audit | alert ID, transaction ID, severity, reasons, version |
| `alerts.updated` | An alert is assigned or closed | Keep views current; record outcomes | Alert | BFF, Reporting, Audit | alert ID, status, outcome, analyst ID, version |
| `replay.requested` | A replay is approved | Start an auditable job | Audit and Replay API | Replay worker, Audit | job ID, time range, requester, approver, reason |
| `replay.completed` | A replay finishes or fails | Record the result | Replay worker | Reporting, Audit | job ID, status, mismatch count, report location |

### 3.3 Event schema

Events use **Avro** with a schema registry. Every event has an ID, type, time, producer and correlation ID. Compatibility is `BACKWARD_TRANSITIVE`, so current consumers can read all earlier versions during replay. New fields need defaults, consumers are upgraded first, and breaking changes use a new topic version. This shortened example shows the pattern:

```json
{
  "type": "record", "name": "TransactionReceived",
  "fields": [
    {"name": "event_id", "type": "string"},
    {"name": "event_type", "type": "string"},
    {"name": "occurred_at", "type": {"type": "long", "logicalType": "timestamp-millis"}},
    {"name": "producer", "type": "string"},
    {"name": "correlation_id", "type": "string"},
    {"name": "transaction_id", "type": "string"},
    {"name": "account_token", "type": "string"},
    {"name": "amount_minor", "type": "long"},
    {"name": "currency", "type": "string"},
    {"name": "merchant_id", "type": ["null", "string"], "default": null},
    {"name": "transaction_time", "type": {"type": "long", "logicalType": "timestamp-millis"}},
    {"name": "accepted_at", "type": {"type": "long", "logicalType": "timestamp-millis"}}
  ]
}
```

Money is an integer in the smallest currency unit. Trace context travels in message headers. Events contain no raw card numbers.

### 3.4 Reliable delivery

- Topics use three copies across three availability zones (AZs), require two in-sync copies and use `acks=all`.
- Transaction events are keyed by account token, preserving each account's order within a topic.
- Delivery is **at least once**. Consumers commit progress only after their output is safely stored, and handle duplicates using stable transaction or alert IDs and versions. If a transaction is scored twice, operational views keep the first decision and the archive keeps both.
- Temporary errors are retried. Records that cannot be processed go to a **dead-letter topic**, page an engineer and are resubmitted after a fix.
- Kafka retains events for 7 days for recovery. It is not the long-term record.

### 3.5 Where the design is not event-driven

| Exception | Reason |
|---|---|
| Ingestion API | The source system needs an immediate durable receipt |
| Redis access | Feature lookup must complete within milliseconds |
| BFF REST calls | Analysts need immediate query results and conflict errors |
| Server-Sent Events (SSE) to the browser | Browsers should not connect to Kafka |
| Scheduled completeness check | A timer is needed to notice an event that never arrived |
| Replay approval API | A person must authenticate and a second person approve before the event is published |

Debezium's change capture is the bridge from the Alert database back into the event-driven flow.

## 4. Transaction Flow and Replay

### 4.1 End-to-end flow

```mermaid
%% caption: Figure 3. End-to-end flow of a fraudulent transaction
sequenceDiagram
    autonumber
    participant U as Source
    participant I as Ingestion
    participant K as Kafka
    participant S as Scoring
    participant A as Alert
    participant B as BFF
    participant W as Analyst
    U->>I: transaction
    I->>K: received event
    K-->>I: confirmed
    I-->>U: 202 Accepted
    K->>S: received event
    S->>S: features and model
    S->>K: scored: FRAUDULENT
    K->>A: scored event
    A->>A: save alert and outbox
    A->>K: alerts.raised (outbox)
    K->>B: alerts.raised
    B-->>W: live alert (SSE)
```

Reporting and audit capture consume the events in parallel, so they do not delay detection.

### 4.2 Compliance capture and replay

Kafka Connect writes audited events to **S3 Object Lock**, which prevents change or deletion during retention. Every 5 minutes the service compares source system totals with received records, and received IDs with scored IDs. An unexplained gap raises an alert.

By default, replay runs the **stored features through the stored model and threshold versions** and compares the result with the original. Model files and runtime images are kept as long as the decisions. Testing a new model on historical data is labelled separately.

```mermaid
%% caption: Figure 4. Isolated compliance replay
flowchart LR
    REQ["Approved request"] --> EV[["replay.requested"]]
    EV --> W["Replay worker"]
    AR[("Immutable archive")] -->|"stored inputs and decisions"| W
    W <-->|"re-score"| RS["Isolated model<br/>runtime"]
    W --> REP["Comparison report"]
    W -.-> DONE[["replay.completed"]]
```

Replay uses separate compute and credentials, cannot write to live decisions or alerts, and is rate limited.

## 5. Frontend Architecture

The frontend is a **React and TypeScript** application. It connects only to the **BFF**, which combines service data, hides sensitive fields and enforces permissions.

```mermaid
%% height: 400
%% caption: Figure 5. Frontend data access through the BFF
flowchart TB
    CDN["CDN: static files only"] --> UI["React application"]
    UI -->|"REST: queries and commands"| BFF["Analyst BFF"]
    BFF -.->|"SSE: live alerts"| UI
    IDP["Bank identity provider"] -->|"sign-in"| BFF
    K[["alert events"]] -.-> BFF
    BFF --> ALT["Alert Service"]
    BFF --> RPT["Reporting Service"]
    BFF --> CACHE[("Short-lived<br/>dashboard cache")]
```

**Data fetching.** The app opens the SSE stream, loads a snapshot of open alerts, then merges live updates, keeping the highest version of each alert. Each BFF replica reads all alert events, so it can serve any analyst. After a disconnection the app shows a *stale data* warning and reloads the snapshot. It also refreshes every 60 seconds, because the database, not the stream, is the source of truth.

**Performance.** Paginate and virtualise long lists, batch screen updates, load dashboard code only when needed, aggregate data on the server and cache dashboard results for 10 seconds. If Reporting fails, the alert queue still works.

**Security.** Analysts sign in through the bank's identity provider with multi-factor authentication. The BFF keeps tokens on the server and gives the browser a secure, HTTP-only cookie, with protection against cross-site request forgery. Access is role-based and audited.

SSE fits better than WebSockets because live data flows mainly one way; commands use ordinary REST.

## 6. Technology Stack

| Need | Choice | Justification and trade-off |
|---|---|---|
| Compute | Kubernetes on Amazon EKS | Portable and scalable, but needs platform skills |
| Messaging | Apache Kafka on Amazon MSK; Apicurio schema registry | Durable, partitioned and replayable. A simple queue is easier but less suited to many consumers and replay |
| Backend services | Java 21 and Spring Boot | Mature Kafka and telemetry support |
| ML model | XGBoost inside Fraud Scoring | Fast and explainable on tabular data. No network call, but model and service deploy together |
| Online features | Redis on Amazon ElastiCache | Millisecond reads; replicated data can still lose recent writes |
| Alerts | Amazon Aurora PostgreSQL and Debezium | Transactions and a reliable outbox; the relay must be monitored |
| Reporting | ClickHouse | Fast aggregation without loading the alert database; another store to run |
| Archive | Kafka Connect and S3 Object Lock | Durable, immutable and low cost; mistakes cannot be deleted early |
| Frontend and BFF | React, TypeScript, Node.js | One language and good support for many live connections |
| Scaling | KEDA, Kubernetes autoscaler, Karpenter | Scales pods on backlog or load and adds nodes when needed |
| Service security | Istio ambient mesh | Mutual TLS without a proxy beside each service; adds operational complexity |
| Observability | OpenTelemetry, Prometheus, Loki, Tempo, Grafana | Open standards; the team must operate them or use managed versions |

## 7. Mesh, BFF, Caching and Event Patterns

```mermaid
%% caption: Figure 6. Service mesh boundary
flowchart LR
    subgraph M["Service mesh: mutual TLS and access policy"]
        GW["Ingress"] --> I["Ingestion"]
        GW --> B["BFF"]
        B --> A["Alert"]
        B --> R["Reporting"]
    end
    I -.->|"TLS and topic permissions"| K[["Managed Kafka, outside mesh"]]
```

| Pattern | Scalability | Resilience | Security | Observability |
|---|---|---|---|---|
| **Service mesh** | Balances service traffic | Timeouts for service calls | Encrypts and authorises service traffic | Consistent traffic metrics |
| **BFF** | UI traffic scales separately | Partial results if one service fails | Tokens stay server-side; fields masked | Measures the analyst experience |
| **Caching** | Fewer database reads | Dashboard data expires quickly; features can be rebuilt | Separate caches; no personal data in the CDN | Track hit rate, age and latency |
| **Event-driven** | Consumers scale independently | Backlog absorbs bursts; events can be reprocessed | Topic-level permissions | Backlog shows where work is waiting |

The mesh does not secure or trace Kafka. Kafka uses its own TLS and permissions, and services pass trace context in message headers.

## 8. Scalability and Resilience

### 8.1 Scaling

```mermaid
%% caption: Figure 7. Elastic scaling
flowchart LR
    SIG["Backlog, requests,<br/>CPU, schedules"] --> AS["KEDA and Kubernetes<br/>autoscaler"]
    AS --> POD["Service replicas"]
    POD -->|"no room"| KAR["Karpenter adds nodes"]
    KAR --> POD
```

| Component | How it scales | Planned replicas |
|---|---|---|
| Ingestion | Request rate and CPU | 3 to 12 |
| Fraud Scoring | Kafka backlog and CPU, up to the partition count | 6 to 48 |
| Alert and Reporting | Backlog and request rate | 3 to 6 each |
| BFF | Open connections and CPU | 3 to 8 |
| Audit capture | More connector tasks and workers | 3 workers or more |

- **Analytic workloads:** scoring scales with its replicas. Dashboards use pre-aggregated ClickHouse tables, then read replicas and shards. Training, replay and large audit queries run on separate compute; archive queries use Amazon Athena.
- **Event messaging:** transaction topics have 48 partitions. At 10 ms per event in sequence, they allow about 4,800 events per second. Monitor busy partitions; add or enlarge brokers and storage for growth. Adding partitions changes account routing, so plan for it early.
- **Cost:** scale out quickly and in slowly, while keeping a warm minimum. Pods and nodes shrink after peaks. Brokers, databases and Redis are less elastic and remain a fixed cost.

### 8.2 Deployment

```mermaid
%% caption: Figure 8. Multi-zone deployment with a standby region
flowchart LR
    SRC["Bank systems<br/>and analysts"] --> LB
    subgraph P["Primary region: three availability zones"]
        LB["Load balancer"] --> EKS["Services<br/>on EKS"]
        EKS --> DATA["MSK, Aurora, Redis,<br/>ClickHouse, S3"]
    end
    subgraph D["Standby region"]
        COPY["Replicated data,<br/>services at low scale"]
    end
    DATA -.->|"async copy"| COPY
```

Standby consumers stay off until an approved failover, after the primary is isolated. This avoids both regions raising alerts.

### 8.3 Single points of failure, data loss and recovery

Replicas and multiple zones remove most single-machine failures. These risks remain:

| Failure or single point | Mitigation | Data loss risk and recovery |
|---|---|---|
| Kafka cluster | Three zones, quotas, controlled changes, standby | Pipeline pauses. Source systems retry or resend gaps |
| Primary region | Warm standby with replicated data | Recent data may be missing. Reconcile and resend |
| Redis features | Replicas and failover | Recent updates may be lost. Rebuild the last 24 hours from Kafka or the archive |
| Alert database | Multi-zone failover and backups | Reprocess uncommitted events. For corruption, restore, then reapply archived events |
| Debezium task (one active) | Automatic restart and lag alert | Alerts are delayed. Outbox records are kept and can be republished |
| ClickHouse | Replicas | Rebuild reports from Kafka or the archive |
| Schema registry | Replicas, client caching, backups | Restore the same schemas and IDs |
| Archive connector | Multiple workers and early lag alert | Resume from the last stored position before Kafka retention ends |
| Identity provider | Provider redundancy | Analyst sign-in fails; detection continues |
| Bad model or code in all replicas | Trial release, gradual rollout, rollback | Re-score affected transactions as new, labelled decisions and review them |

**No-loss rule:** source systems keep accepted transactions for at least 7 days and can resend them. Reconciliation identifies gaps, and repeated submissions are safe. This is an essential onboarding requirement, because cross-region replication can lag.

**Targets to test:** recover from an AZ failure within 5 minutes with no loss of confirmed Kafka transactions; recover from a regional failure within 30 minutes, with up to 5 minutes of replicated data initially missing and then recovered from source systems. A failed pod or zone must leave enough capacity for peak load.

## 9. Observability

### 9.1 Collection

```mermaid
%% height: 400
%% caption: Figure 9. Telemetry collection and alerting
flowchart LR
    APP["Services and<br/>infrastructure"] --> OT["OpenTelemetry<br/>Collectors"]
    OT -->|"metrics"| P["Prometheus"]
    OT -->|"logs"| L["Loki"]
    OT -->|"traces"| T["Tempo"]
    P --> G["Grafana"]
    L --> G
    T --> G
    P --> AM["Alertmanager"] --> ON["On-call engineer"]
```

- **Logs:** structured JSON with sensitive data removed. Compliance records go to the archive, not the logging system.
- **Metrics:** request rate, errors, duration, backlog and resource use. Transaction and account IDs are never metric labels.
- **Traces:** keep all errors, slow requests and fraudulent decisions, plus a sample of the rest.

New services use the same OpenTelemetry libraries, field names and dashboard templates. An external check watches the monitoring system itself.

### 9.2 Correlation

```mermaid
%% caption: Figure 10. Trace context across the transaction path
flowchart LR
    I["Ingestion"] -->|"header"| S["Scoring"]
    S -->|"header"| A["Alert"]
    A -->|"outbox"| D["Debezium"]
    D -->|"header"| B["BFF"]
```

Arrows show how trace context travels: in Kafka message headers, and through an outbox field. Logs and spans share a `trace_id`. Logs, spans and events also carry `transaction_id`, which still works if a trace was not sampled. Metric examples (*exemplars*) link a slow latency measurement to its trace. Service and model versions link problems to releases.

### 9.3 Three key metrics

| Metric | What to instrument | Why it matters | Alert when |
|---|---|---|---|
| **Detection latency** | Time from `accepted_at` to `scored_at` (histogram) | Measures real-time performance | Latency objective is being missed too fast |
| **Unscored transactions** | Accepted IDs older than 60 s without a decision (gauge) | Finds silent failures that latency cannot show | Count stays above zero and rises for 5 minutes |
| **Consumer lag** | Age of the oldest waiting event, per consumer | Early sign of overload or a stopped service | Above 30 s for 2 minutes |

Reporting calculates unscored transactions each minute; the audit reconciliation independently verifies them.

### 9.4 Service level objectives (SLOs)

Measured over 30 days, excluding test traffic.

| SLO | Instrumentation |
|---|---|
| 99.95% of valid, authorised transaction submissions within rate limits receive `202` within 2 s | Request count by result, with timeouts measured at the load balancer |
| 99% of accepted submissions receive `202` in under 100 ms | Ingestion duration histogram |
| 99% of accepted transactions are scored within 500 ms | Detection latency; unscored ones count as misses |
| 99% of high-confidence alerts for connected analysts appear within 2 s of transaction acceptance | Browser acknowledgement timed by the BFF |
| 99% of `GET /api/alerts` calls succeed in under 200 ms | BFF request duration and result |

**Compliance rule:** every accepted transaction must be scored and archived. An unexplained gap after 15 minutes is an incident; no error budget permits permanent loss.

SLO alerts use **burn rate**, meaning how fast the allowed failures are being used up, checked over both short and long periods to reduce false alarms. Also page for dead-letter records, archive lag over 15 minutes and unusual changes in fraud alert volume.

## 10. Critical Evaluation

| Decision | Benefit | Cost and financial-services risk | Why accepted |
|---|---|---|---|
| Microservices | Independent scaling and failure isolation | More operational complexity | Detection, case work and audit have different needs |
| Event choreography | Handles bursts and supports replay | Delayed consistency; harder to follow | Durability and loose coupling matter most; tracing and reconciliation reduce risk |
| At-least-once delivery | Safe retry across databases and Kafka | Duplicates | Duplicates can be controlled; lost transactions are unacceptable |
| Detect after acceptance | Cannot stop payments | Cannot prevent the first fraudulent payment | Matches the required scope |
| Model inside Scoring | Simple, with no extra network failure | Model and service release together | Add a model server if release or scaling needs diverge |
| Redis features | Simple and fast | Limited handling of late events; may lose updates | Enough for simple rolling features. Consider stream processing for complex patterns |
| Separate reporting store | Reports do not slow alert work | Reports can lag | Show data age on dashboards |
| Service mesh | Consistent service security | Platform overhead | Worthwhile only with platform team support |
| Warm standby | Lower cost; one active decision-maker | Minutes of downtime and replication lag | Simpler and safer than two active regions |

**Security and governance.** Encrypt data in transit and at rest, give each service only the access it needs, and require two-person approval for replay and model releases. Immutable retention can conflict with privacy rights, and token replacement reduces but does not remove card security duties. Compliance must confirm the applicable rules and retention periods.

**Other risks.** Model accuracy can drift, and confirmed outcomes arrive late; monitor alert rates and reviewed outcomes. Alert surges can overwhelm analysts; prioritise and group alerts without hiding them.

**Before production:** load test at 1,000 and 2,000 TPS, inject failures, rehearse recovery, verify replay, and run alongside the batch system before moving one payment channel at a time.

## 11. Real-World Deployment and Peak Events

**Compute.** Run on EKS using EC2 nodes across three zones. Use regular capacity for live detection and cheaper, interruptible Spot capacity only for training and replay.

**AWS adaptations:**

- Send SSE heartbeats so load balancers do not close idle connections.
- Confirm that every Kafka client, including Kafka Connect, Debezium and KEDA, supports the chosen sign-in method.
- Keep each account's Redis keys in the same cluster slot so atomic updates work.
- Check subnet addresses and service quotas allow scale-out, and watch cross-zone data costs.

**Proactive preparation for audits and end of financial year:**

1. **Weeks before:** forecast load, test above it, check storage and quotas, and prepare common audit queries.
2. **Days before:** raise minimum replicas on a schedule, add nodes in advance, restrict risky changes and confirm analyst staffing.
3. **During:** watch SLOs and backlog. Slow replay, large queries and dashboard refresh first. Protect ingestion, scoring, alerting and capture. If intake is full, return `429` or `503` so source systems retry.
4. **After:** reconcile the period, scale down gradually and update the forecast.

**Conclusion.** Kafka decouples the stages and absorbs bursts, stateless services scale with demand, immutable storage and reconciliation support compliance, and correlated telemetry makes the system operable. The main costs are distributed-system complexity, delayed consistency and always-on data services.
