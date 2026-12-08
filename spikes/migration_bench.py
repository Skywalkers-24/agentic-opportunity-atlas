"""Option C (IDEA-006) spike: does Squawk already catch what my lock-risk rules catch on real migrations?

Data: 50 randomly sampled (seed 20261121) migration.sql files from cal.com's public Prisma migrations folder.
Method: my regex rule list (below) vs `squawk --reporter json`. Findings compared at (file, category) level.
Kill criterion from the plan: drop the idea if Squawk covers >=90% of my rule findings.
Caveat: table sizes are unknown here, so this measures pattern coverage, not real-world risk.
"""
import json, random, re, subprocess, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
MIG = HERE / "calcom" / "packages" / "prisma" / "migrations"
SQUAWK = HERE / ".venv-spike" / "bin" / "squawk"

RULES = {
    "index_not_concurrent": re.compile(r"\bCREATE\s+(UNIQUE\s+)?INDEX\s+(?!CONCURRENTLY)(?:IF\s+NOT\s+EXISTS\s+)?\"?(\w+)\"?\s+ON\s+\"?(?:\w+\"?\.\"?)?(\w+)", re.I),
    "add_column_not_null_or_default": re.compile(r"\bALTER\s+TABLE\s+\"?(\w+)\"?[^;]*\bADD\s+COLUMN\b[^;]*\b(NOT\s+NULL|DEFAULT)\b", re.I),
    "change_column_type": re.compile(r"\bALTER\s+TABLE\s+\"?(\w+)\"?[^;]*\bALTER\s+COLUMN\s+\"?\w+\"?\s+(SET\s+DATA\s+)?TYPE\b", re.I),
    "set_not_null": re.compile(r"\bALTER\s+TABLE\s+\"?(\w+)\"?[^;]*\bSET\s+NOT\s+NULL\b", re.I),
    "fk_without_not_valid": re.compile(r"\bALTER\s+TABLE\s+\"?(\w+)\"?[^;]*\bFOREIGN\s+KEY\b(?![^;]*NOT\s+VALID)", re.I),
    "check_without_not_valid": re.compile(r"\bALTER\s+TABLE\s+\"?(\w+)\"?[^;]*\bADD\s+CONSTRAINT\b[^;]*\bCHECK\b(?![^;]*NOT\s+VALID)", re.I),
    "rename": re.compile(r"\bALTER\s+TABLE\s+\"?(\w+)\"?[^;]*\bRENAME\b", re.I),
    "drop_column_or_table": re.compile(r"\b(?:ALTER\s+TABLE\s+\"?(\w+)\"?[^;]*\bDROP\s+COLUMN|DROP\s+TABLE\s+(?:IF\s+EXISTS\s+)?\"?(\w+))", re.I),
    "unique_constraint": re.compile(r"\bALTER\s+TABLE\s+\"?(\w+)\"?[^;]*\bADD\s+CONSTRAINT\b[^;]*\bUNIQUE\b", re.I),
}
# Squawk rule name -> my category (squawk rule names as documented by the project)
SQ_MAP = {
    "require-concurrent-index-creation": "index_not_concurrent", "adding-required-field": "add_column_not_null_or_default",
    "adding-field-with-default": "add_column_not_null_or_default", "adding-not-nullable-field": "set_not_null",
    "changing-column-type": "change_column_type", "adding-foreign-key-constraint": "fk_without_not_valid",
    "constraint-missing-not-valid": "check_without_not_valid", "renaming-column": "rename", "renaming-table": "rename",
    "ban-drop-column": "drop_column_or_table", "ban-drop-table": "drop_column_or_table", "disallowed-unique-constraint": "unique_constraint",
}


def created_tables(sql):
    return {m.lower() for m in re.findall(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?\"?(\w+)\"?", sql, re.I)}


def mine(sql):
    new = created_tables(sql)
    hits = set()
    for stmt in sql.split(";"):
        for cat, rx in RULES.items():
            m = rx.search(stmt)
            if not m:
                continue
            tables = [g for g in m.groups() if g and g.upper() not in ("UNIQUE ", "NOT NULL", "DEFAULT")]
            tbl = (tables[-1] if cat == "index_not_concurrent" else tables[0]).lower() if tables else ""
            if tbl in new:  # brand-new table in the same migration: no lock risk on existing rows
                continue
            hits.add(cat)
    return hits


def squawk(path):
    r = subprocess.run([str(SQUAWK), "--reporter", "json", str(path)], capture_output=True, text=True)
    out = r.stdout.strip()
    try:
        data = json.loads(out) if out else []
    except json.JSONDecodeError:
        return None, out[:200] + r.stderr[:200]
    items = data if isinstance(data, list) else data.get("violations", data.get("files", []))
    names = set()
    for v in items:
        for k in ("rule_name", "rule", "code"):
            if isinstance(v, dict) and k in v:
                names.add(v[k])
    return names, None


def main():
    files = sorted(MIG.glob("*/migration.sql"))
    random.seed(20261121)
    sample = random.sample(files, min(50, len(files)))
    rows, errors, sq_unmapped = [], [], Counter()
    for f in sample:
        sql = f.read_text(errors="replace")
        m = mine(sql)
        names, err = squawk(f)
        if err:
            errors.append({"file": f.parent.name, "error": err}); continue
        sq = {SQ_MAP[n] for n in names if n in SQ_MAP}
        sq_unmapped.update(n for n in names if n not in SQ_MAP)
        rows.append({"file": f.parent.name, "mine": sorted(m), "squawk_mapped": sorted(sq), "squawk_raw": sorted(names)})
    mine_pairs = {(r["file"], c) for r in rows for c in r["mine"]}
    sq_pairs = {(r["file"], c) for r in rows for c in r["squawk_mapped"]}
    covered = mine_pairs & sq_pairs
    res = {"repo": "calcom/cal.com packages/prisma/migrations", "total_migration_files": len(files), "sampled": len(sample), "evaluated": len(rows),
           "squawk_errors": errors[:10], "my_findings": len(mine_pairs), "squawk_findings_mapped": len(sq_pairs),
           "my_findings_also_flagged_by_squawk": len(covered),
           "squawk_coverage_of_my_findings": round(len(covered) / len(mine_pairs), 3) if mine_pairs else None,
           "only_mine_by_category": dict(Counter(c for (_, c) in mine_pairs - sq_pairs)),
           "only_squawk_by_category": dict(Counter(c for (_, c) in sq_pairs - mine_pairs)),
           "my_findings_by_category": dict(Counter(c for (_, c) in mine_pairs)),
           "squawk_rules_not_in_my_list": dict(sq_unmapped.most_common(15)),
           "files_with_any_finding_mine": sum(1 for r in rows if r["mine"]),
           "files_with_any_finding_squawk": sum(1 for r in rows if r["squawk_raw"])}
    res["kill_criterion_met"] = res["squawk_coverage_of_my_findings"] is not None and res["squawk_coverage_of_my_findings"] >= 0.9
    (HERE / "results_migrations.json").write_text(json.dumps({"summary": res, "rows": rows}, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
