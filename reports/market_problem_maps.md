# Market problem maps (15 clusters)

Agent synthesis of cited claims. Frequency/cost per problem were not measured (no primary studies found); buyer interviews are required.

## PRB-01 AI agent quality & evaluation
- Who: AI engineering lead at 10 to 500 person company shipping agents
- Budget owner: Eng manager/CTO
- Trigger: Release of a prompt/model change; customer complaint about wrong agent answer
- Today: Traces in Langfuse/LangSmith; ad-hoc spreadsheets of test prompts; manual spot checks
- Why unsolved / obstacles: Observability is common, offline evals lag; tools exist and are cheap; platform vendors (OpenAI via Promptfoo) bundle eval/security.
- If models improve or incumbents bundle: Persists if models improve? Partially: model changes keep creating regressions; but labs and platforms bundle evals.
- Evidence: CLM-0022 (third_party_reported, medium): AI agent teams, quality cited by ~1/3 (32%); latency 20%; CLM-0023 (third_party_reported, medium): AI agent teams, 89% observability; 52.4% offline evals; 37.3% online evals; CLM-0029 (company_reported, medium): Langfuse, Core 29; Pro 199; Enterprise 2,499; self-host free

## PRB-02 Kafka/stream operations incidents
- Who: Platform/data-infra engineers on-call
- Budget owner: Head of platform
- Trigger: Consumer lag alert, poison message, DLQ growth
- Today: Grafana/Datadog lag dashboards, kcat/CLI, custom replay consumers, Conduktor/Kpow UIs
- Why unsolved / obstacles: Tools show lag well; remediation (safe skip/replay with tracking) remains scripted/custom.
- If models improve or incumbents bundle: Persists: operational, not model-limited; incumbents could add features.
- Evidence: CLM-0035 (third_party_reported, low): Conduktor, $1,200 per seat per year (Team Edition); CLM-0036 (third_party_reported, medium): Kafka DLQ tooling, Kpow does not track which DLQ records were already replayed; custom replay consumers common; CLM-0037 (third_party_reported, low): Kafka, poison-pill head-of-line blocking is a common production incident

## PRB-03 India DPDP compliance operations
- Who: CTO/DPO at Indian startups and mid-market
- Budget owner: Founder/CFO/DPO
- Trigger: 13 May 2027 obligations; customer/vendor DPAs; investor diligence
- Today: Lawyers, generic templates, spreadsheets of data maps, new DPDP platforms
- Why unsolved / obstacles: Many new vendors; buyers price-sensitive; enforcement intensity unknown until Board acts.
- If models improve or incumbents bundle: Regulatory driver independent of model progress.
- Evidence: CLM-0025 (third_party_reported, medium): India DPDP Rules 2025, 2027-05-13 (rules notified 2025-11-13); CLM-0026 (third_party_reported, medium): DPDP tooling market, many India-native vendors; price points from ₹699 one-time generators to ₹25,000/month platforms; CLM-0027 (analyst_estimate, low): Indian startups, claimed <₹50,000/yr sufficient for small startups vs ₹15L to ₹2cr vendor quotes

## PRB-04 Sensitive data in telemetry
- Who: Platform/security engineers
- Budget owner: CISO/CTO
- Trigger: Audit finding of PII in logs; DPDP/GDPR review; breach
- Today: Regex rules in Fluent Bit/OTel, Datadog SDS (Datadog users), manual grep
- Why unsolved / obstacles: Incumbent observability vendors own this for their customers; self-hosted stacks (Loki/ELK/OTel) rely on DIY regex.
- If models improve or incumbents bundle: Persists; deterministic validators do most work.
- Evidence: CLM-0025 (third_party_reported, medium): India DPDP Rules 2025, 2027-05-13 (rules notified 2025-11-13); CLM-0028 (company_reported, medium): Datadog, Sensitive Data Scanner redaction in logs/APM/RUM, incl. pre-egress via Observability Pipelines

## PRB-05 Incident response & on-call tooling
- Who: SRE/on-call engineers
- Budget owner: VP Eng
- Trigger: Opsgenie end of support 2027-04-05; noisy alerts; incidents
- Today: PagerDuty/Opsgenie/incident.io; AI SRE trials
- Why unsolved / obstacles: Extremely crowded with funded vendors and hyperscalers; migration is one-time.
- If models improve or incumbents bundle: AI SRE value grows with models but so do incumbents.
- Evidence: CLM-0032 (third_party_reported, medium): AI SRE category, >10 funded vendors plus observability incumbents, hyperscaler agents and OSS; CLM-0033 (company_reported, medium): Opsgenie, 2027-04-05; unmigrated data deleted; new sales ended 2025-06-04

## PRB-06 Support QA for human + AI agents
- Who: Support QA leads
- Budget owner: Head of Support/CX
- Trigger: Deploying AI agent in support; CSAT drop; compliance
- Today: Manual sampling 2 to 5%, spreadsheets, Zendesk QA, Rippit
- Why unsolved / obstacles: Helpdesk platforms bundle QA (Zendesk QA); acquisitions (Level AI→Five9) show consolidation.
- If models improve or incumbents bundle: Bundling risk rises.
- Evidence: CLM-0042 (third_party_reported, medium): Support QA tools, Zendesk QA via $50/agent WEM bundle; Rippit $185/$495 per month; Zendesk QA monitors AI agents; CLM-0043 (company_reported, low): Support QA, ~2 to 5% of interactions

## PRB-07 Security/compliance reviews in B2B sales
- Who: Founders/security leads at small SaaS
- Budget owner: CEO/CRO
- Trigger: Enterprise prospect sends questionnaire
- Today: Copy-paste from old answers, Vanta/Conveyor
- Why unsolved / obstacles: Saturated category with free tiers.
- If models improve or incumbents bundle: Models make answering easier → commoditized.
- Evidence: CLM-0030 (third_party_reported, medium): Conveyor, free tier; Business from $9,600/yr (Jul 2026); CLM-0031 (analyst_estimate, low): Vanta, ~$20,000/yr (Vendr data)

## PRB-08 Indian SMB finance compliance (GST/43B(h))
- Who: Accountants, CA firms, SMB finance
- Budget owner: Owner/CA partner
- Trigger: Monthly GST filing; year-end audit
- Today: Tally, Excel, Vyapar TaxOne/Suvit, ClearTax
- Why unsolved / obstacles: Price anchors very low (₹7,000/yr unlimited); many tools; GSTN data access via GSP licensing.
- If models improve or incumbents bundle: Persists; but low willingness to pay.
- Evidence: CLM-0034 (observed, medium): Section 43B(h) tracking, free n8n template, Odoo module, Tally guidance, dedicated apps; CLM-0049 (company_reported, medium): Indian CA-firm automation, unlimited data-entry + GST recon at ₹7,000/yr; 10,000+ firms claimed

## PRB-09 Public tender discovery and bid qualification (India)
- Who: MSME bid managers
- Budget owner: MSME owner
- Trigger: New tender matching category; deadline
- Today: Alert subscriptions, manual PDF reading, consultants
- Why unsolved / obstacles: AI summaries already offered, including free bots.
- If models improve or incumbents bundle: Commoditizes as models improve.
- Evidence: CLM-0046 (observed, medium): Indian tender intelligence, Tender247 (AI analysis), TenderChief, TenderPulse (free bot), BidAssist

## PRB-10 B2B order intake in Indian distribution
- Who: Distributor order desk staff
- Budget owner: Distributor owner
- Trigger: Daily orders via WhatsApp text/voice/photos
- Today: Manual re-typing into Tally/Busy/ERP
- Why unsolved / obstacles: Several startups already; offline, support-heavy buyers.
- If models improve or incumbents bundle: Model progress helps all entrants equally.
- Evidence: CLM-0047 (observed, medium): WhatsApp order capture, ManualOut, Udyant, WizCommerce list and others

## PRB-11 Frontline SOP / work instructions
- Who: Plant supervisors, trainers
- Budget owner: Plant head/quality
- Trigger: Audit, new hires, quality defects
- Today: Paper SOPs, Word, Dozuki/SwipeGuide, Scribe for screen work
- Why unsolved / obstacles: Video-to-SOP already shipped by LeanSuite/Glitter; enterprise tools expensive.
- If models improve or incumbents bundle: Persists; capability commoditizes.
- Evidence: CLM-0044 (third_party_reported, medium): SOP/work-instruction tools, Scribe $13/seat (5 min); Dozuki ~$850/mo 50-user min; LeanSuite drafts SOP from video

## PRB-12 Freight/customs document handling
- Who: Forwarder/CHA ops staff
- Budget owner: Forwarder owner
- Trigger: Every shipment's document pack
- Today: Re-typing, CargoWise/Magaya, in-house AI
- Why unsolved / obstacles: Many operators build in-house; crowded tools.
- If models improve or incumbents bundle: Commoditizes.
- Evidence: CLM-0040 (third_party_reported, low): Freight forwarders, 23 of 32 mapped AI use cases built in-house (TI 2026 via Shipthis); CLM-0041 (observed, medium): Freight document AI, multiple document checkers listed; vendors pitching widely

## PRB-13 Agent tool access governance (MCP)
- Who: AI platform engineers
- Budget owner: CTO/CISO
- Trigger: Connecting agents to production tools
- Today: Hand-rolled auth, gateways
- Why unsolved / obstacles: 10+ gateways incl. hyperscalers and OSS.
- If models improve or incumbents bundle: Platform layer, hyperscalers win.
- Evidence: CLM-0038 (third_party_reported, medium): MCP gateways, 10+ gateways incl. Composio ($18/seat), TrueFoundry ($25/user), AWS AgentCore ($0.005/1k calls), OSS

## PRB-14 Accessibility conformance in procurement (EAA)
- Who: Product/eng at B2B SaaS
- Budget owner: CPO/CRO
- Trigger: Enterprise buyer asks for ACR/VPAT
- Today: Consultancies, scanners, Level Access/Deque
- Why unsolved / obstacles: Liability for false conformance claims; manual testing required.
- If models improve or incumbents bundle: Persists; models assist but humans must test.
- Evidence: CLM-0045 (third_party_reported, low): European Accessibility Act, complaint-driven, corrective-first; enterprises push conformance onto vendors

## PRB-15 Database change safety
- Who: Backend engineers
- Budget owner: Eng manager
- Trigger: Schema migration on large table
- Today: Squawk/strong_migrations lint, pganalyze, reviewers
- Why unsolved / obstacles: OSS linters exist; AI adds limited value over deterministic checks.
- If models improve or incumbents bundle: Persists; deterministic.
- Evidence: CLM-0048 (company_reported, medium): pganalyze, Production 149; Scale 399
