"""Option C (IDEA-052) technical test: signals for verifying a vendor bank-detail change request (India focus).

1. Look-alike sender domains: can simple rules catch typo/homoglyph/TLD-swap domains without flagging real ones?
2. Beneficiary name match: does normalisation match Indian legal-name variants (Pvt Ltd vs Private Limited, & vs and)
   while rejecting different companies? This is what a penny-drop API returns (account-holder name).
3. Data access: can domain creation dates be read from public RDAP? (3 lookups, polite.)
All vendor names and domains in tests 1 and 2 are synthetic. No payment API is called.
"""
import json, random, re, sys, time
from difflib import SequenceMatcher
from pathlib import Path
import httpx

random.seed(20261121)
HERE = Path(__file__).resolve().parent
BASES = ["sharmasteel", "kaveriplastics", "apexlogistics", "nilgiritextiles", "deccanpackaging", "suryaelectricals",
         "malabarchemicals", "vindhyamotors", "gangaagro", "himalayapharma", "konkanfoods", "tapticomponents"]
VENDORS = [f"{b}.co.in" if i % 2 else f"{b}.com" for i, b in enumerate(BASES)]
HOMO = {"o": "0", "l": "1", "i": "1", "e": "3", "a": "4", "s": "5", "m": "rn"}


def variants(d):
    name, tld = d.split(".", 1)
    i = random.randrange(1, len(name) - 1)
    k = random.choice(["typo", "homoglyph", "tld", "insert", "hyphen"])
    if k == "typo":
        n = name[:i] + name[i + 1] + name[i] + name[i + 2:]
    elif k == "homoglyph":
        c = next((c for c in name if c in HOMO), name[0])
        n = name.replace(c, HOMO.get(c, c), 1)
    elif k == "tld":
        return name + "." + random.choice(["in", "net", "co", "org.in", "com"] if tld != "com" else ["co.in", "in", "net"]), k
    elif k == "insert":
        n = name[:i] + random.choice("aeinrst") + name[i:]
    else:
        n = name[:i] + "-" + name[i:]
    return n + "." + tld, k


def skel(s):
    s = s.lower().replace("rn", "m").replace("-", "")
    return s.translate(str.maketrans("013457", "oleast"))


def lookalike(sender, known):
    if sender in known:
        return None
    sn = sender.split(".")[0]
    for k in known:
        kn = k.split(".")[0]
        if skel(sn) == skel(kn) or SequenceMatcher(None, skel(sn), skel(kn)).ratio() >= 0.88:
            return k
    return None


# Test 1
attacks = [variants(v) for v in VENDORS for _ in range(10)]
attacks = [(d, k) for d, k in attacks if d not in VENDORS]
legit_other = ["gmail.com", "zoho.in", "tatasteel.com", "infosys.com", "sharmaassociates.in", "kaveritravels.com", "apexbank.in", "deccanherald.com"]
caught = [d for d, k in attacks if lookalike(d, VENDORS)]
by_kind = {}
for d, k in attacks:
    by_kind.setdefault(k, [0, 0]); by_kind[k][1] += 1
    if lookalike(d, VENDORS):
        by_kind[k][0] += 1
false_flags = [d for d in VENDORS + legit_other if lookalike(d, VENDORS)]

# Test 2
SUFFIX = [(r"\bprivate limited\b|\bpvt\.? ?ltd\.?\b|\bpvt\b", "pvt ltd"), (r"\blimited\b|\bltd\.?\b", "ltd"), (r"&", " and "), (r"\bm/s\.?\b", "")]


def norm(n):
    n = n.lower()
    for p, r in SUFFIX:
        n = re.sub(p, r, n)
    n = re.sub(r"[^a-z0-9 ]", " ", n)
    return " ".join(w for w in n.split() if w not in {"the"})


def same_name(expected, returned):
    a, b = norm(expected), norm(returned)
    core = lambda x: x.replace("pvt ltd", "").replace("ltd", "").strip()  # noqa: E731
    return a == b or core(a) == core(b) or SequenceMatcher(None, core(a), core(b)).ratio() >= 0.92


pairs_same = [("Sharma Steel Private Limited", "SHARMA STEEL PVT LTD"), ("Kaveri Plastics Pvt. Ltd.", "M/S KAVERI PLASTICS PRIVATE LIMITED"),
              ("Apex Logistics & Freight LLP", "APEX LOGISTICS AND FREIGHT LLP"), ("Nilgiri Textiles Ltd", "NILGIRI TEXTILES LIMITED"),
              ("Deccan Packaging Pvt Ltd", "DECCAN PACKAGING PVT LTD"), ("Surya Electricals", "SURYA ELECTRICALS"),
              ("Malabar Chemicals Private Limited", "MALABAR CHEMICALS PVT"), ("The Konkan Foods Co", "KONKAN FOODS CO")]
pairs_diff = [("Sharma Steel Private Limited", "SHARMA STEELS AND ALLOYS PVT LTD"), ("Kaveri Plastics Pvt Ltd", "KAVYA PLASTICS PVT LTD"),
              ("Apex Logistics LLP", "RAJESH KUMAR"), ("Nilgiri Textiles Ltd", "NILGIRI TRADERS"), ("Surya Electricals", "SURYA ENTERPRISES"),
              ("Himalaya Pharma Pvt Ltd", "HIMALAYA PHARMACY"), ("Ganga Agro Pvt Ltd", "GANGA AGRO EXPORTS PVT LTD"), ("Vindhya Motors", "VINAY MOTORS")]
same_ok = sum(same_name(a, b) for a, b in pairs_same)
diff_rejected = sum(not same_name(a, b) for a, b in pairs_diff)
misses = [p for p in pairs_same if not same_name(*p)] + [p for p in pairs_diff if same_name(*p)]

# Test 3 (public RDAP, 3 lookups)
rdap = {}
with httpx.Client(timeout=20, follow_redirects=True, headers={"User-Agent": "startup-research-local/0.1"}) as c:
    for d in ["infosys.com", "zoho.com", "example.com"]:
        try:
            j = c.get(f"https://rdap.org/domain/{d}").json()
            ev = {e.get("eventAction"): e.get("eventDate") for e in j.get("events", [])}
            rdap[d] = ev.get("registration")
        except Exception as e:  # noqa
            rdap[d] = f"error: {type(e).__name__}"
        time.sleep(2)

res = {"lookalike": {"attack_domains": len(attacks), "caught": len(caught), "recall": round(len(caught) / len(attacks), 3),
                     "by_kind_caught_of_total": by_kind, "false_flags_on_real_domains": false_flags, "real_domains_checked": len(VENDORS + legit_other)},
       "name_match": {"same_company_pairs": len(pairs_same), "matched": same_ok, "different_company_pairs": len(pairs_diff), "rejected": diff_rejected, "errors": misses},
       "rdap_registration_dates": rdap,
       "not_tested": ["penny-drop API itself (needs a merchant account)", "real email headers (SPF/DKIM/DMARC)", "real vendor master data", "call-back workflow with humans"]}
(HERE / "results_vendor_change.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
