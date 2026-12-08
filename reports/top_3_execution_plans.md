# Top 3 execution plans (research as of 2026-11-21, final session)

130 ideas competed for the top 30: the original 30 plus 100 agentic ideas. Every idea went through the same crowding check against 2,343 YC and Antler companies. The top tier was searched specifically for products that already do the job. No idea passes every gate, and "test" is the highest decision any idea can get until a paid pilot exists.

These three are the best "test" candidates that also differ from each other in buyer, geography and model. All three sit in band B (57.5 to 60), so the numbers do not rank them against each other. Each has had a technical test on synthetic data. None has buyer or payment evidence.

| | Option A | Option B | Option C |
|---|---|---|---|
| Idea | IDEA-003 Indian-ID scanner for logs (DPDP) | IDEA-129 Job-queue failure triage agent | IDEA-052 Vendor bank-change verification agent |
| Buyer | Indian startups' platform teams | Python backend teams worldwide | Indian mid-market finance (AP) teams |
| Model | OSS core + paid report/pilot | OSS CLI + paid team features | SaaS per company, India first |
| Your fit | Redaction, observability | Async workers, Redis, Python | Backend, data verification; new domain |
| Technical test | Detection no better than Presidio; field-name context helps only if learned per customer | 4 of 4 causes separated; crash-safe re-enqueue with no duplicates | 120 of 120 look-alike domains caught; one dangerous name false-accept |
| Biggest risk | People won't pay for packaging | Sentry/Datadog alerts feel "good enough" | Trust: buyers must let a small vendor touch payments |

Shared rules: personal equipment and public or volunteer data only. No employer code, data, time or contacts. Contact nobody until you decide to.

---

## Option A: IDEA-003, Indian-ID scanner for logs

**Evidence so far.** Two tests (spikes/results_indian_pii.json):
- Presidio, with its Indian recognizers at score ≥0.5, matched my validators exactly on Aadhaar, PAN and GSTIN. Detection is not an edge.
- Field-name context lifted precision to 0.97 to 1.0 when the field names were known, but fell back to 0.70 to 0.89 on renamed fields.
- What survives: speed (about 140k vs 550 lines a second), UPI handling, and a per-customer field-review step that teaches the scanner which fields are not personal data.

**Product shape.** A container scans a log export or a read-only Loki/Elasticsearch query. It shows the top fields holding identifiers and asks the owner to mark false positives. It then generates OTel or Fluent Bit redaction rules and a DPDP-oriented report. Only hashes and redacted previews are stored.

**Next step without anyone else (8 h).** Build the field-review loop on the synthetic corpus and measure how many owner clicks it takes to reach precision ≥0.95.

**Payment test (needs your go-ahead).** Three free scans of volunteer teams' own logs, then a 3-month pilot offer at ₹10,000/month. Pass if ≥2 of 3 accept.

**Outreach draft (not sent).**
> Hi <name>. I'm an engineer in Bengaluru building a small open-source scanner that finds Aadhaar, PAN, GSTIN, UPI IDs and phone numbers in application logs before DPDP obligations start in May 2027. It runs inside your environment and nothing leaves it. Could you run it on a log sample and tell me whether the findings are useful? 20 minutes.

**First decision.** Open-source the scanner core or not.

---

## Option B: IDEA-129, job-queue failure triage agent (Celery, RQ, later Sidekiq)

**Why it ranks.** It's the only top-30 idea with no failed or unknown gates, it matches your async-worker work closely, and the core is deterministic. One targeted search found only monitoring guides (AppSignal, OneUptime), not a product that triages and safely re-queues failed jobs. One search is weak evidence that no such product exists.

**Technical test (spikes/results_queue_triage.json).**
- 300 synthetic RQ jobs produced 105 failures across four planted causes: transient timeouts, poison payloads, a regression introduced by a deploy, and a database unique-key conflict.
- Grouping by exception type, message template and top frame formed 4 groups, each holding exactly one cause.
- The rules picked the right action for every failed job: retry, quarantine, flag as regression since the deploy, or send to a human.
- Re-queueing through a Redis ledger survived a deliberate crash. It sent 22 before the crash and 23 after resuming, and a second run sent 0, so nothing went twice. All 45 retried jobs then succeeded.
- Not tested: messy real tracebacks, real Celery or Redis, several workers racing each other, and the LLM summary step (no model API key is authorised).

**Workflow specification.**
1. Read-only connection to the broker or result backend (Redis/RabbitMQ) and worker logs.
2. Group failures by signature. Add deploy time from Git tags or the CI API, and the first-seen time.
3. Classify each group as retryable, poison, regression since deploy, or data conflict. The rules decide; an LLM only writes the explanation and a suggested fix from the stack trace and diff.
4. Propose a plan: re-queue group X, quarantine group Y, open an issue for Z with a reproduction.
5. A human approves in Slack or the CLI. Re-queue runs through the idempotent ledger.
6. Everything is logged. The tool never deletes jobs.

**Next test without anyone else (10 h).** Run real Celery with Redis in Docker, 3 workers and messy tracebacks (chained exceptions, varying IDs in messages), and re-measure group purity. Kill the idea if purity falls below 90% and simple rules can't recover it.

**Payment test (needs your go-ahead).** Publish the OSS CLI with a short write-up, "Your failed Celery jobs, grouped and safely retried". Offer a $99/month team version with Slack approvals, history and multiple queues. Pass if ≥200 installs or stars, ≥5 issues from real users, and ≥1 paying team within 10 weeks.

**Outreach draft (not sent).**
> I'm building a small open-source tool that groups failed Celery/RQ jobs by cause and re-queues only the safe ones, with a ledger so nothing is sent twice. When jobs fail in your stack today, how do you decide what to retry?

**Interview questions.** How often do failed jobs pile up? Who handles them? What did the last bad retry cost? What do Sentry or Flower not tell you?

**First decision.** Python only (Celery and RQ) for the first 3 months. Recommended: yes.

---

## Option C: IDEA-052, vendor bank-detail change verification agent (India first)

**Why it ranks.** The pain is concrete and costly. Indian cases include an MHA advisory on "boss scams" and a Pune CFO who lost ₹56 lakh, where a phone call-back stopped a second demand for ₹1.5 crore. Incumbents (Eftsure, Trustpair) serve larger and mostly non-Indian buyers. Indian penny-drop APIs (Cashfree, Razorpay) return the account-holder name, so the core check is buildable.

**Technical test (spikes/results_vendor_change.json).**
- Look-alike sender domains: 120 of 120 synthetic attacks caught, with 0 false flags on 20 real domains.
- Name match: 8 of 8 same-company pairs matched, and 7 of 8 different-company pairs rejected. The one false accept ("Himalaya Pharma Pvt Ltd" vs "HIMALAYA PHARMACY") means fuzzy matches must never approve a payment.
- Public RDAP returned domain registration dates for 3 of 3 lookups.
- Not tested: real penny-drop calls (they need a merchant account), real email headers, real vendor masters.

**Workflow specification.**
1. A forwarded email or ERP event says "vendor X changed bank details".
2. The agent checks the sender domain against the vendor's known domains (look-alike rules, RDAP age, SPF/DKIM/DMARC).
3. It runs a penny-drop on the new account, normalises the returned name and compares it with the vendor's legal name and GSTIN record.
4. An exact normalised match plus a clean domain lets the AP lead approve. Anything else triggers a call-back task to the phone number already on file, never one from the email.
5. Payment stays on hold until a human records the outcome. Every step is logged as audit evidence.

**Next test without anyone else (6 h).** Collect 50 public Indian company names from MCA listings and build harder name pairs (abbreviations, transliteration variants, group companies). Tune so that false accepts are 0 at the cost of more call-backs.

**Payment test (needs your go-ahead).** Interview 8 finance leads or CA partners serving mid-market clients. Offer a 3-month pilot at ₹10,000/month covering up to 50 changes a month. Pass if ≥2 accept.

**Outreach draft (not sent).**
> Many finance teams change a vendor's bank account after a single email. I'm building a tool that checks the request (sender domain, account-holder name via the bank, call-back to the known number) before the next payment goes out. How does your team verify bank changes today?

**First decision.** Whether you're willing to operate something that sits in a payment workflow. It carries liability, and you'd need a merchant account with a penny-drop provider.

---

## Recommended order
1. Run B's next test (real Celery in Docker, about 10 h). It's your strongest skill fit and needs no one else.
2. Run C's name-pair test (about 6 h) and A's field-review test (about 8 h).
3. Pick the option whose test holds up, then authorise outreach for that one only.

Kill criteria are in each section. Record outcomes in `data/validation_experiments.jsonl`.
