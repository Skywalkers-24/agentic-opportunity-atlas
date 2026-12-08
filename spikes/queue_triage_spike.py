"""Option B (IDEA-129) technical test: failed-job triage and safe re-enqueue for RQ, using fakeredis.

What is tested (deterministic core only; no LLM is called because no model API key is authorised):
 1. Grouping: do failure signatures (exception type + message template + top frame) separate the planted causes?
 2. Classification: retryable vs poison vs regression vs data conflict, using rules only.
 3. Safety: re-enqueue only the retryable group through a ledger; a second triage run must re-send nothing,
    and a crash halfway through must resume without duplicates.
Ground truth is stored in job.meta['truth'] and is read only by the scorer, never by the triage code.
"""
import json, os, re, sys
from collections import Counter, defaultdict
from pathlib import Path
import logging
import fakeredis
from rq import Queue, SimpleWorker
logging.disable(logging.CRITICAL)
from rq.registry import FailedJobRegistry

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import qtasks  # noqa: E402

r = fakeredis.FakeStrictRedis()
q = Queue("payments", connection=r)
import random
random.seed(20261121)
truth_counts = Counter()
for n in range(300):
    kind = random.choices(["ok", "transient", "poison", "regression", "dependency"], [55, 15, 10, 12, 8])[0]
    deploy = "v2" if n >= 150 else "v1"
    order = {"id": f"o{n}", "kind": kind, "deploy": deploy, "amount": {"value": "12.50"} if kind == "poison" else {"value": 12.5}}
    truth = kind if not (kind == "regression" and deploy == "v1") else "ok"
    j = q.enqueue(qtasks.charge, order, job_id=f"job-{n}", meta={"truth": truth, "deploy": deploy})
    truth_counts[truth] += 1
SimpleWorker([q], connection=r).work(burst=True, logging_level="CRITICAL")
reg = FailedJobRegistry(queue=q)
failed = [q.fetch_job(i) for i in reg.get_job_ids()]


def signature(job):
    exc = (job.latest_result().exc_string if job.latest_result() else job.exc_info) or ""
    last = [l for l in exc.strip().splitlines() if l.strip()][-1]
    etype = last.split(":")[0].strip()
    msg = re.sub(r"\d+", "N", last.split(":", 1)[1] if ":" in last else "")[:80]
    frames = re.findall(r'File "([^"]+)", line \d+, in (\w+)', exc)
    top = f"{Path(frames[-1][0]).name}:{frames[-1][1]}" if frames else "?"
    return f"{etype}|{msg.strip()}|{top}"


RETRYABLE = ("ConnectionError", "TimeoutError")
groups = defaultdict(list)
for j in failed:
    groups[signature(j)].append(j)
plan = {}
for sig, jobs in groups.items():
    etype = sig.split("|")[0]
    deploys = Counter(j.meta.get("deploy") for j in jobs)
    if etype in RETRYABLE:
        cls = "retry"
    elif "unique constraint" in sig:
        cls = "data_conflict_needs_human"
    elif len(deploys) == 1 and "v2" in deploys:
        cls = "regression_since_deploy"
    else:
        cls = "poison_quarantine"
    plan[sig] = {"class": cls, "count": len(jobs), "deploys": dict(deploys)}

# purity: each group should hold one ground-truth cause
purity = {sig: dict(Counter(j.meta["truth"] for j in jobs)) for sig, jobs in groups.items()}
pure = sum(1 for v in purity.values() if len(v) == 1)
label_map = {"retry": "transient", "data_conflict_needs_human": "dependency", "regression_since_deploy": "regression", "poison_quarantine": "poison"}
correct = sum(c for sig, jobs in groups.items() for t, c in Counter(j.meta["truth"] for j in jobs).items() if label_map[plan[sig]["class"]] == t)

# safe re-enqueue with a ledger (Redis set) so reruns and crashes never double-send
LEDGER = "triage:requeued"


def requeue_retryable(crash_after=None):
    sent = 0
    for sig, jobs in groups.items():
        if plan[sig]["class"] != "retry":
            continue
        for j in jobs:
            if r.sismember(LEDGER, j.id):
                continue
            if crash_after is not None and sent >= crash_after:
                raise RuntimeError("simulated crash")
            reg.requeue(j.id)
            r.sadd(LEDGER, j.id)
            sent += 1
    return sent


retry_total = sum(v["count"] for v in plan.values() if v["class"] == "retry")
first = 0
try:
    first = requeue_retryable(crash_after=max(1, retry_total // 2))
except RuntimeError:
    first = r.scard(LEDGER)
resumed = requeue_retryable()
again = requeue_retryable()
os.environ["RETRY_PHASE"] = "1"
SimpleWorker([q], connection=r).work(burst=True, logging_level="CRITICAL")
still_failed = Counter(q.fetch_job(i).meta["truth"] for i in FailedJobRegistry(queue=q).get_job_ids())
qlen_dupes = len(r.smembers(LEDGER)) - retry_total

res = {"jobs": 300, "ground_truth": dict(truth_counts), "failed_first_pass": len(failed), "groups": len(groups),
       "pure_groups": pure, "jobs_classified_correctly": correct, "classification_accuracy": round(correct / len(failed), 3),
       "plan": plan, "requeue": {"retryable": retry_total, "sent_before_crash": first, "sent_after_resume": resumed, "sent_on_second_run": again,
                                 "ledger_size_minus_retryable": qlen_dupes},
       "after_retry_still_failed_by_truth": dict(still_failed),
       "not_tested": ["LLM-written summaries and fix suggestions (no model API key authorised)", "real Celery/Sidekiq, real Redis, multi-worker races", "real production logs"]}
(HERE / "results_queue_triage.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
