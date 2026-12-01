# Real-Time Fraud Detection: Solution Architecture

A solution architecture project for Udacity's **AI Powered Software Engineer** course. A bank needs to replace its batch-driven fraud detection system with a cloud-native one that detects fraud in real time, handles a peak of 1,000 transactions per second, keeps transactions replayable for compliance, alerts fraud analysts and can be operated in production.

**Deliverable:** [fraud-detection-solution-architecture.pdf](fraud-detection-solution-architecture.pdf)

This is a design exercise. No services are implemented, and the capacity, latency and recovery figures in the report are design targets that have not been load-tested.

## What the PDF Covers

The report is 17 pages and focuses on the foundations the brief asks for.

| Section | Topic | Highlights |
|---|---|---|
| 1 | Problem and requirements | Requirements mapped to technical objectives, scope and assumptions |
| 2 | Solution architecture | Component diagram; six microservices with triggers, inputs, outputs, scaling signals and coupling |
| 3 | Event-driven communication | Event flow, event catalogue, schema, reliable delivery and where the design is not event-driven |
| 4 | Transaction flow and replay | End-to-end flow, compliance capture and isolated replay |
| 5 | Frontend | React and Backend for Frontend, live updates, performance and security |
| 6 | Technology stack | Choices with justifications, trade-offs and a scaling approach for each |
| 7 | Patterns | Service mesh, BFF, caching and event-driven patterns |
| 8 | Scalability and resilience | Scaling of microservices, analytic workloads and event messaging; deployment, single points of failure, data loss and recovery; consumer groups, rebalancing, offset commits, and at-least-once with idempotency compared with exactly-once |
| 9 | Observability | Logs, metrics and traces, correlation; three key metrics (latency, transaction throughput against the 1,000 TPS peak, system availability); detection error rates, diagnostic signals, SLOs and alerting |
| 10 | Critical evaluation | Trade-offs and financial-services risks |
| 11 | Real-world deployment | AWS adaptations and preparing for audit and end-of-financial-year peaks |

It has 11 Mermaid diagrams, including the three required ones: the **solution architecture** (Figure 1), the **event flow** for every event type (Figure 2) and the **end-to-end transaction flow** (Figure 3).

### The design in brief

Six services: Ingestion, Fraud Scoring, Alert, Reporting, Analyst BFF, and Audit and Replay. Transactions enter through one API and are written durably to Kafka. Fraud Scoring builds behavioural features and runs the model, and the results go to alerting and reporting. Events are also archived in write-once storage, and each decision records its features, model version and threshold version so it can be reproduced.

The main scope decision is that the platform **detects and alerts but does not block payments**. A failure in fraud detection therefore does not stop payment processing.

## How We Produced the PDF

The report was developed from the project brief and rubric.

1. **Analysed the brief.** Turned the key criteria into technical objectives, and the rubric into a list of content the report had to contain.
2. **Made the architecture decisions.** Split the system into services, defined events and topics, and chose the technology stack, recording trade-offs and failure modes.
3. **Wrote the report in Markdown,** with every diagram kept as Mermaid code next to the text it explains.
4. **Built the PDF with a script.** [build.mjs](pdf-builder/build.mjs) converts the Markdown to HTML with `marked`, renders the Mermaid diagrams in headless Chromium through `playwright-core`, adds a cover page, contents and page numbers, and exports an A4 PDF. The solution architecture page is landscape. The build fails if any diagram does not render.
5. **Reviewed the rendered pages and revised** diagram layouts that were hard to read.

## Project Structure

```text
3rd-project/
├── README.md
├── fraud-detection-solution-architecture.pdf   # Submission
├── report/
│   └── solution-architecture.md                # Report source, including all diagrams
└── pdf-builder/
    ├── build.mjs                               # Markdown + Mermaid to PDF
    ├── package.json
    └── package-lock.json
```

## Rebuild the PDF

Requires Node.js and npm.

```bash
cd 3rd-project/pdf-builder
npm install
npx playwright-core install chromium   # first time only
npm run build
```

To use a Chrome or Chromium that is already installed, set `CHROMIUM_PATH` to its executable.

In the Markdown, these lines inside a Mermaid block control a figure: `%% caption:` sets its caption, `%% height:` limits its height, and `%% wide` fits it to a landscape page.
