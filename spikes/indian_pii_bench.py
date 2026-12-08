"""Option A (IDEA-003) technical-risk spike: Indian-identifier detection in log lines.

Corpus is fully SYNTHETIC (random, seeded). Checksum-valid Aadhaar/GSTIN strings are random digits and are not
linked to any person; no real identifiers were collected. Compares:
  1. 'validators'  : regex + checksums (Verhoeff for Aadhaar, GSTIN mod-36 check, PAN 4th-char entity type)
  2. 'presidio_default' : AnalyzerEngine() as installed (out of the box, en)
  3. 'presidio_in' : AnalyzerEngine() + every Indian (In*) predefined recognizer found in the package
Metrics per entity: recall over planted spans, precision over predicted spans of mapped types, throughput.
Usage: python indian_pii_bench.py [n_lines]   -> prints JSON, writes spikes/results_indian_pii.json
"""
import json, random, re, string, sys, time
from pathlib import Path

random.seed(20261121)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 5000

# ---------- Verhoeff ----------
_d = [[0,1,2,3,4,5,6,7,8,9],[1,2,3,4,0,6,7,8,9,5],[2,3,4,0,1,7,8,9,5,6],[3,4,0,1,2,8,9,5,6,7],[4,0,1,2,3,9,5,6,7,8],
      [5,9,8,7,6,0,4,3,2,1],[6,5,9,8,7,1,0,4,3,2],[7,6,5,9,8,2,1,0,4,3],[8,7,6,5,9,3,2,1,0,4],[9,8,7,6,5,4,3,2,1,0]]
_p = [[0,1,2,3,4,5,6,7,8,9],[1,5,7,6,2,8,3,0,9,4],[5,8,0,3,7,9,6,1,4,2],[8,9,1,6,0,4,3,5,2,7],[9,4,5,3,1,2,6,8,7,0],
      [4,2,8,6,5,7,3,9,0,1],[2,7,9,3,8,0,6,4,1,5],[7,0,4,6,9,1,3,2,5,8]]
_inv = [0,4,3,2,1,5,6,7,8,9]


def verhoeff_ok(num):
    c = 0
    for i, ch in enumerate(reversed(num)):
        c = _d[c][_p[i % 8][int(ch)]]
    return c == 0


def verhoeff_digit(num):
    c = 0
    for i, ch in enumerate(reversed(num)):
        c = _d[c][_p[(i + 1) % 8][int(ch)]]
    return str(_inv[c])


def gen_aadhaar(valid=True):
    body = str(random.randint(2, 9)) + "".join(random.choice(string.digits) for _ in range(10))
    d = verhoeff_digit(body)
    if not valid:
        d = str((int(d) + random.randint(1, 9)) % 10)
    n = body + d
    sep = random.choice(["", " ", "-"])
    return f"{n[:4]}{sep}{n[4:8]}{sep}{n[8:]}" if sep or random.random() < .5 else n


PAN_TYPES = "PCHFATBLJG"


def gen_pan():
    return "".join(random.choice(string.ascii_uppercase) for _ in range(3)) + random.choice(PAN_TYPES) + \
        random.choice(string.ascii_uppercase) + "".join(random.choice(string.digits) for _ in range(4)) + random.choice(string.ascii_uppercase)


B36 = string.digits + string.ascii_uppercase


def gstin_check(s14):
    tot = 0
    for i, ch in enumerate(s14):
        v = B36.index(ch) * (2 if i % 2 else 1)
        tot += v // 36 + v % 36
    return B36[(36 - tot % 36) % 36]


def gen_gstin():
    s = f"{random.randint(1, 37):02d}" + gen_pan() + random.choice("123456789") + "Z"
    return s + gstin_check(s)


def gen_phone():
    n = random.choice("6789") + "".join(random.choice(string.digits) for _ in range(9))
    return random.choice([n, "+91" + n, "+91 " + n, "91-" + n, f"+91-{n[:5]} {n[5:]}"])


def gen_upi():
    return random.choice(["ravi.k", "priya123", "shop.payments", "9876501234", "acme-co"]) + str(random.randint(1, 999)) + "@" + random.choice(["okaxis", "oksbi", "ybl", "paytm", "okicici", "upi"])


def gen_email():
    return random.choice(["a.sharma", "ops", "billing", "k.iyer"]) + str(random.randint(1, 99)) + "@" + random.choice(["example.in", "corp.co.in", "mail.com"])


GEN = {"AADHAAR": gen_aadhaar, "PAN": gen_pan, "GSTIN": gen_gstin, "PHONE": gen_phone, "UPI": gen_upi, "EMAIL": gen_email}


def hard_negative():
    k = random.choice(["order", "ts", "uuid", "code", "badaadhaar", "amount", "trace"])
    if k == "order":
        return f"order_id={random.randint(10**11, 10**12 - 1)}"
    if k == "ts":
        return f"epoch_ms={random.randint(1_700_000_000_000, 1_800_000_000_000)}"
    if k == "uuid":
        return "req=" + "".join(random.choice("0123456789abcdef") for _ in range(32))
    if k == "code":
        return "sku=" + "".join(random.choice(string.ascii_uppercase) for _ in range(5)) + "".join(random.choice(string.digits) for _ in range(4)) + "X"
    if k == "badaadhaar":
        return "ref=" + gen_aadhaar(valid=False).replace(" ", "").replace("-", "")
    if k == "amount":
        return f"amount_paise={random.randint(10**9, 10**10)}"
    return f"trace_id={random.randint(10**15, 10**16)}"


TEMPL = [
    lambda v: f'{{"level":"info","svc":"kyc","msg":"verified","field":"{v}"}}',
    lambda v: f"2026-11-21T10:{random.randint(10,59)}:00Z INFO user lookup value={v} status=ok",
    lambda v: f"WARN payment retry for customer {v} attempt={random.randint(1,5)}",
    lambda v: f'{{"event":"signup","contact":"{v}","plan":"pro"}}',
    lambda v: f"DEBUG request body: name=Rahul Verma id {v} city=Pune",
]


def make_corpus(n):
    lines = []
    for _ in range(n):
        parts, spans = [], []
        line = random.choice(TEMPL)("{X}")
        if random.random() < 0.6:
            ent = random.choice(list(GEN))
            val = GEN[ent]()
            pre, post = line.split("{X}")
            text = pre + val + post
            spans.append((ent, len(pre), len(pre) + len(val)))
        else:
            pre, post = line.split("{X}")
            text = pre + hard_negative() + post
        if random.random() < 0.3:
            text += " " + hard_negative()
        lines.append({"text": text, "spans": spans})
    return lines


# ---------- validators ----------
RX = {
    "AADHAAR": re.compile(r"(?<![\d])([2-9]\d{3}[ -]?\d{4}[ -]?\d{4})(?![\d])"),
    "PAN": re.compile(r"(?<![A-Z0-9])([A-Z]{3}[PCHFATBLJG][A-Z]\d{4}[A-Z])(?![A-Z0-9])"),
    "GSTIN": re.compile(r"(?<![A-Z0-9])(\d{2}[A-Z]{3}[PCHFATBLJG][A-Z]\d{4}[A-Z][1-9A-Z]Z[0-9A-Z])(?![A-Z0-9])"),
    "PHONE": re.compile(r"(?<![\w])((?:\+91[ -]?|91-)?[6-9]\d{4}[ ]?\d{5})(?![\d])"),
    "UPI": re.compile(r"(?<![\w.])([\w.\-]{2,64}@(?:okaxis|oksbi|okicici|okhdfcbank|ybl|ibl|axl|paytm|upi|apl))(?![\w.])"),
    "EMAIL": re.compile(r"(?<![\w.])([\w.+\-]+@[\w\-]+\.[\w.\-]+)"),
}


def validators(text):
    out = []
    for ent, rx in RX.items():
        for m in rx.finditer(text):
            v = m.group(1)
            if ent == "AADHAAR" and not verhoeff_ok(re.sub(r"\D", "", v)):
                continue
            if ent == "GSTIN" and gstin_check(v[:14]) != v[14]:
                continue
            out.append((ent, m.start(1), m.end(1)))
    # a GSTIN contains a PAN: drop PAN spans inside GSTIN spans
    g = [s for s in out if s[0] == "GSTIN"]
    out = [s for s in out if not (s[0] == "PAN" and any(x[1] <= s[1] and s[2] <= x[2] for x in g))]
    # a phone-shaped 10-digit UPI handle: drop PHONE inside UPI
    u = [s for s in out if s[0] == "UPI"]
    out = [s for s in out if not (s[0] == "PHONE" and any(x[1] <= s[1] and s[2] <= x[2] for x in u))]
    return out


NEG_KEY = re.compile(r"(order[_ -]?id|epoch|_ms|timestamp|\bts\b|req(uest)?[_ -]?id|\breq\b|sku|\bref\b|amount|paise|trace[_ -]?id|span[_ -]?id|invoice[_ -]?no)\s*[=:\"]*\s*$", re.I)


def validators_context(text):
    """Validators plus field-name context: drop a match whose immediately preceding key names a non-personal field."""
    return [p for p in validators(text) if not NEG_KEY.search(text[max(0, p[1] - 24):p[1]])]


PMAP = {"IN_AADHAAR": "AADHAAR", "IN_PAN": "PAN", "IN_GSTIN": "GSTIN", "PHONE_NUMBER": "PHONE", "EMAIL_ADDRESS": "EMAIL", "IN_UPI": "UPI"}


def presidio_engines():
    from presidio_analyzer import AnalyzerEngine
    from presidio_analyzer.nlp_engine import NlpEngineProvider
    import presidio_analyzer.predefined_recognizers as pr
    conf = {"nlp_engine_name": "spacy", "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}]}
    mk = lambda: AnalyzerEngine(nlp_engine=NlpEngineProvider(nlp_configuration=conf).create_engine())  # noqa
    default = mk()
    default_entities = sorted(default.get_supported_entities("en"))
    eng = mk()
    added = []
    for name in dir(pr):
        if name.startswith("In") and name.endswith("Recognizer"):
            try:
                rec = getattr(pr, name)()
                eng.registry.add_recognizer(rec); added.append(name)
            except Exception as e:  # noqa
                added.append(f"{name}(failed:{type(e).__name__})")
    return default, eng, default_entities, added


def evaluate(name, fn, corpus):
    stats = {e: {"tp": 0, "fn": 0, "fp": 0} for e in GEN}
    t0 = time.perf_counter()
    preds = [fn(r["text"]) for r in corpus]
    dt = time.perf_counter() - t0
    for r, pr in zip(corpus, preds):
        pr = [p for p in pr if p[0] in GEN]
        for ent, s, e in r["spans"]:
            hit = any(p[0] == ent and p[1] < e and s < p[2] for p in pr)
            stats[ent]["tp" if hit else "fn"] += 1
        for ent, s, e in pr:
            if not any(ent == g[0] and g[1] < e and s < g[2] for g in r["spans"]):
                stats[ent]["fp"] += 1
    rows = {}
    for ent, x in stats.items():
        rec = x["tp"] / (x["tp"] + x["fn"]) if x["tp"] + x["fn"] else None
        prec = x["tp"] / (x["tp"] + x["fp"]) if x["tp"] + x["fp"] else None
        rows[ent] = {**x, "recall": None if rec is None else round(rec, 3), "precision": None if prec is None else round(prec, 3)}
    return {"system": name, "lines_per_sec": round(len(corpus) / dt), "per_entity": rows}


def main():
    corpus = make_corpus(N)
    res = {"n_lines": N, "planted": sum(len(r["spans"]) for r in corpus), "seed": 20261121, "corpus": "synthetic", "results": []}
    res["results"].append(evaluate("validators", validators, corpus))
    res["results"].append(evaluate("validators_context", validators_context, corpus))
    # Held-out check: negatives rewritten with key names the rule has never seen, to expose overfitting.
    unseen = [{"text": re.sub(r"\b(order_id|epoch_ms|req|sku|ref|amount_paise|trace_id)=", lambda m: {"order_id": "oid=", "epoch_ms": "t=", "req": "rid=", "sku": "item=", "ref": "x=", "amount_paise": "amt=", "trace_id": "tid="}[m.group(1)], r["text"]), "spans": r["spans"]} for r in corpus]
    res["results"].append(evaluate("validators_context_unseen_keys", validators_context, unseen))
    try:
        default, eng_in, ents, added = presidio_engines()
        res["presidio_default_entities"] = ents
        res["presidio_in_recognizers_added"] = added

        def pfn(engine, thr=0.0):
            return lambda t: [(PMAP.get(r.entity_type, r.entity_type), r.start, r.end) for r in engine.analyze(text=t, language="en", score_threshold=thr)]
        sub = corpus[: min(N, 2000)]  # Presidio is slower; evaluate on first 2000 lines
        res["presidio_eval_lines"] = len(sub)
        res["results"].append(evaluate("presidio_default", pfn(default), sub))
        res["results"].append(evaluate("presidio_in", pfn(eng_in), sub))
        res["results"].append(evaluate("presidio_in_threshold_0.5", pfn(eng_in, 0.5), sub))
        res["results"].append(evaluate("validators_same_subset", validators, sub))
    except Exception as e:
        res["presidio_error"] = f"{type(e).__name__}: {e}"
    Path(__file__).with_name("results_indian_pii.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
