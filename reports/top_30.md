# Top 30 opportunities, ranked table

> Decision aid, not a probability of success. Scores are the agent's judgments against rubric anchors; differences under ~5 points are not meaningful (see bands). Persona statistics are correlated synthetic judgments from one model. No buyer interviews or payment tests have been run.

**No idea is marked build.** That needs a paid pilot. 'Test' ideas have no failed gates; 'watch' ideas failed at least one, usually because an existing product already does the job. The top 30 are drawn from 130 ideas (30 original, 100 agentic).

| Rank | Band | Idea | Score | Coverage | Decision | Failed gates | Unknown gates | Price hypothesis | MVP h / recurring h/wk | Cost ₹/mo | Main competitors | Biggest risk | Persona mean (range) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | B | IDEA-049 Chargeback evidence agent | 60.5 | 1.0 | watch | advantage over alternatives | none | $199/month (hypothesis) | 120 / 3 | 6000 | Chargeflow, Justt, Stripe Smart Disputes | Stripe may automate more of this itself | 5.7 (4 to 7) |
| 2 | B | IDEA-052 Vendor bank-detail change verification agent | 60.0 | 1.0 | test | none | advantage over alternatives | $199/month (hypothesis) | 120 / 3 | 6000 | Trustpair, Eftsure, Paymentology | Buyers may see it as a feature of their AP suite | 5.7 (4 to 8) |
| 3 | B | IDEA-031 Flaky-test triage agent | 59.0 | 1.0 | watch | advantage over alternatives | none | $149/month (hypothesis) | 120 / 3 | 6000 | Trunk.io, BuildPulse, Datadog CI Visibility | Flaky-test detection is already sold by CI analytics vendors | 5.7 (4 to 7) |
| 4 | B | IDEA-123 Backup restore-test agent | 58.5 | 1.0 | test | none | advantage over alternatives | $99/month (hypothesis) | 110 / 2 | 4000 | cloud-native backup tools | Seen as a nice-to-have until an outage | 5.5 (3 to 8) |
| 5 | B | IDEA-129 Async job queue failure triage agent (Celery/RQ/Sidekiq) | 58.0 | 1.0 | test | none | none | $149/month (hypothesis) | 120 / 3 | 6000 | Sentry, Datadog, Flower (OSS) | Teams may accept Sentry alerts as enough | 5.2 (3 to 7) |
| 6 | B | IDEA-033 Dependency upgrade agent for Python services | 58.0 | 1.0 | watch | advantage over alternatives | none | $99/month (hypothesis) | 130 / 3 | 4000 | Renovate, Dependabot, Mend | Coding agents plus Renovate cover most of it | 5.5 (4 to 7) |
| 7 | B | IDEA-038 Postgres slow-query fix agent | 58.0 | 1.0 | watch | advantage over alternatives | none | $149/month (hypothesis) | 140 / 3 | 6000 | pganalyze Query Advisor, Xata, DBtune | pganalyze already advises; willingness to pay for the fix step is unproven | 5.5 (4 to 8) |
| 8 | B | IDEA-065 Quarterly access review agent for SOC 2 | 58.0 | 1.0 | watch | advantage over alternatives | none | $149/month (hypothesis) | 120 / 3 | 6000 | Vanta, Drata, ConductorOne | Compliance suites include basic access reviews | 5.5 (4 to 8) |
| 9 | B | IDEA-003 PII-in-telemetry scanner & redactor for Indian identifiers (DPDP) | 57.5 | 1.0 | test | none | advantage over alternatives | ₹8,000 to 25,000/month per environment; US$99 to 299 abroad | 120 / 3 | 3000 | Datadog Sensitive Data Scanner, OTel Collector redaction/transform processors (OSS), Microsoft Presidio (OSS) | Indian buyers' low willingness to pay; DPDP enforcement may be slow; Datadog/Grafana add Indian recognizers | 5.2 (3 to 7) |
| 10 | B | IDEA-001 Kafka DLQ triage & tracked replay workbench | 57.5 | 1.0 | watch | advantage over alternatives | none | $99 to 299/month per cluster (self-hosted licence) | 140 / 3 | 3000 | Kpow (Factor House), Conduktor, AKHQ / Kafbat UI (OSS) | Kpow/Conduktor add replay tracking cheaply; teams accept scripts | 5.5 (3 to 8) |
| 11 | B | IDEA-002 Agent regression gate for support-bot teams | 57.5 | 1.0 | watch | advantage over alternatives | none | $49 to 199/month per agent | 150 / 4 | 6000 | Langfuse, LangSmith, Braintrust | Eval features are bundled by Langfuse/LangSmith/OpenAI; differentiation is only curation UX | 5.4 (3 to 7) |
| 12 | B | IDEA-044 Production-trace regression replay agent | 57.5 | 1.0 | watch | advantage over alternatives | none | $149/month (hypothesis) | 130 / 4 | 6000 | Langfuse (ClickHouse), LangSmith, Braintrust | Langfuse ships a CI gate | 5.3 (3 to 7) |
| 13 | B | IDEA-050 Failed-payment recovery agent for B2B SaaS | 57.5 | 1.0 | watch | advantage over alternatives | none | $149/month (hypothesis) | 100 / 3 | 6000 | Chargebee, Stripe, Upflow | Billing platforms include dunning | 5.3 (3 to 7) |
| 14 | B | IDEA-068 Container vulnerability triage and patch agent | 57.0 | 1.0 | watch | advantage over alternatives | none | $149/month (hypothesis) | 140 / 3 | 6000 | Chainguard, Snyk, Endor Labs | Well-funded security vendors | 5.5 (4 to 7) |
| 15 | B | IDEA-113 Marketplace seller settlement and claims agent (India) | 57.0 | 1.0 | watch | advantage over alternatives | none | $99/month (hypothesis) | 140 / 4 | 4000 | Indian seller tools | Marketplace terms can change claim rules | 5.4 (4 to 7) |
| 16 | B | IDEA-122 Masked staging database agent | 57.0 | 1.0 | watch | advantage over alternatives | none | $149/month (hypothesis) | 130 / 3 | 6000 | Tonic, Neosync, Greenmask (OSS) | OSS tools exist | 5.2 (3 to 7) |
| 17 | B | IDEA-017 Security questionnaire answering for Indian SaaS exporters | 56.5 | 1.0 | watch | advantage over alternatives | none | $49 to 149/month | 100 / 3 | 3000 | Conveyor, Vanta, Wolfia / Inventive AI | Saturated, free tiers | 5.3 (3 to 7) |
| 18 | B | IDEA-040 Data pipeline break fixer for dbt and Airflow | 56.5 | 1.0 | watch | advantage over alternatives | none | $199/month (hypothesis) | 160 / 4 | 6000 | Monte Carlo, Datafold, dbt Copilot | dbt Labs and data observability vendors move into fixes | 5.5 (4 to 7) |
| 19 | B | IDEA-064 Security questionnaire agent with cited evidence | 56.5 | 1.0 | watch | advantage over alternatives | none | $99/month (hypothesis) | 100 / 3 | 4000 | Conveyor, Vanta, Wolfia | Saturated with free tiers | 5.3 (3 to 7) |
| 20 | B | IDEA-077 Call-to-CRM update agent for B2B sales | 56.5 | 1.0 | watch | advantage over alternatives | none | $49/month (hypothesis) | 100 / 3 | 4000 | Gong, Momentum (Salesforce), Attio | Saturated | 5.3 (3 to 7) |
| 21 | B | IDEA-125 Kubernetes upgrade readiness agent | 56.5 | 1.0 | watch | advantage over alternatives | none | $299/month (hypothesis) | 150 / 3 | 6000 | Fairwinds, Chkk | Episodic demand | 5.2 (3 to 7) |
| 22 | B | IDEA-039 Kafka consumer-lag diagnosis agent | 56.0 | 1.0 | test | none | advantage over alternatives | $199/month (hypothesis) | 140 / 3 | 6000 | Kpow, Conduktor, Confluent (IBM) | Conduktor and Kpow already ship remediation features | 5.2 (3 to 7) |
| 23 | B | IDEA-042 Customer data migration agent for SaaS onboarding | 56.0 | 1.0 | test | none | works part-time, advantage over alternatives | $499/month (hypothesis) | 180 / 6 | 9000 | Flatfile, implementation agencies | Each source system is bespoke work | 5.2 (3 to 7) |
| 24 | B | IDEA-067 Cloud misconfiguration fix-PR agent | 56.0 | 1.0 | test | none | advantage over alternatives | $199/month (hypothesis) | 140 / 3 | 6000 | Wiz, Prowler, Orca | Security platforms add auto-fix | 5.3 (4 to 7) |
| 25 | B | IDEA-069 Leaked-secret rotation agent | 56.0 | 1.0 | test | none | data and API access | $149/month (hypothesis) | 130 / 3 | 6000 | GitGuardian, GitHub secret scanning | Detection is free; rotation is the narrow gap | 5 (3 to 7) |
| 26 | B | IDEA-128 Kafka-to-warehouse sync failure agent | 56.0 | 1.0 | test | none | advantage over alternatives | $199/month (hypothesis) | 140 / 3 | 6000 | Confluent (IBM), Estuary, Redpanda Connect | Managed connector vendors improve monitoring | 5.2 (3 to 7) |
| 27 | B | IDEA-036 Kubernetes cost cleanup agent with owner approval | 56.0 | 1.0 | watch | advantage over alternatives | none | $299/month (hypothesis) | 150 / 3 | 6000 | Cast AI, Kubecost (IBM), ScaleOps | Funded autoscaling vendors act automatically and well | 5.3 (3 to 7) |
| 28 | B | IDEA-035 Incident timeline and postmortem agent | 55.5 | 1.0 | test | none | advantage over alternatives | $199/month (hypothesis) | 150 / 4 | 6000 | incident.io, Rootly, FireHydrant | Incident platforms bundle AI timelines | 5.2 (3 to 7) |
| 29 | B | IDEA-041 Partner file feed schema-drift agent | 55.5 | 1.0 | test | none | advantage over alternatives | $299/month (hypothesis) | 150 / 4 | 6000 | Flatfile, OneSchema, Dromo | Pain is plausible but unmeasured | 5.2 (3 to 7) |
| 30 | B | IDEA-066 Employee offboarding agent across SaaS apps | 55.5 | 1.0 | test | none | advantage over alternatives | $199/month (hypothesis) | 150 / 4 | 6000 | Rippling, Lumos, Zluri | SaaS-management platforms bundle it | 5.2 (3 to 7) |

## Sensitivity
Ideas in the top 10 under every scenario: IDEA-031, IDEA-033, IDEA-049, IDEA-052.
- baseline: top 10 = IDEA-049, IDEA-052, IDEA-031, IDEA-123, IDEA-033, IDEA-038, IDEA-065, IDEA-129, IDEA-001, IDEA-002
- equal_weights: top 10 = IDEA-003, IDEA-031, IDEA-049, IDEA-052, IDEA-123, IDEA-129, IDEA-001, IDEA-033, IDEA-038, IDEA-065
- low_time_5h: top 10 = IDEA-049, IDEA-052, IDEA-031, IDEA-123, IDEA-033, IDEA-065, IDEA-129, IDEA-003, IDEA-044, IDEA-050
- high_inference_cost: top 10 = IDEA-001, IDEA-003, IDEA-049, IDEA-052, IDEA-031, IDEA-123, IDEA-033, IDEA-038, IDEA-065, IDEA-129
- long_sales_cycle: top 10 = IDEA-049, IDEA-052, IDEA-031, IDEA-123, IDEA-033, IDEA-038, IDEA-065, IDEA-129, IDEA-001, IDEA-002
- main_api_lost: top 10 = IDEA-001, IDEA-003, IDEA-049, IDEA-052, IDEA-031, IDEA-004, IDEA-006, IDEA-123, IDEA-033, IDEA-038
- incumbent_bundles: top 10 = IDEA-049, IDEA-031, IDEA-052, IDEA-002, IDEA-050, IDEA-077, IDEA-033, IDEA-038, IDEA-065, IDEA-001

Dossiers: each idea's full 16-section dossier is in data/ideas/IDEA-xxx.json (field `dossier`) and in the dashboard Idea view.

Rejected hypotheses (34) with reasons: data/rejected_ideas.jsonl. Total hypotheses: 164.