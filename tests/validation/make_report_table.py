#!/usr/bin/env python3
"""Write evidence/v5_validation/results_table.md from results.json."""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "evidence" / "v5_validation"
SYM = {"correct": "✅ correct", "reason_differs": "✅ verdict (other reason)", "safe_review": "⚠️ REVIEW (safe)",
       "false_pass": "❌ false PASS", "false_fail": "❌ false FAIL", "other": "❌"}


def main():
    R = json.loads((OUT / "results.json").read_text())
    lines = ["| ID | Scenario | Expected | Test SW (photo) | Test SW (chamber) | Main SW | Outcome (Main) | Main = Test? |",
             "|---|---|---|---|---|---|---|---|"]
    for r in R:
        runs = r["runs"]

        def cell(n):
            if n not in runs:
                return "–"
            x = runs[n]
            bad = [f"{k} {v['status']}" for s in x["sides"].values() for k, v in s["parts"].items()
                   if v["status"] not in ("OK",)][:3]
            extra = [f"extra {e['cls']}" for s in x["sides"].values() for e in s["extras"] if e["status"] == "EXTRA"][:1]
            s2 = [f.split(" - ")[0] for s in x["sides"].values() for f in s["flags"] if f.startswith("S2")][:1]
            det = ", ".join(bad + extra + s2)
            return f"**{x['verdict']}**" + (f" ({det}{'…' if len(bad) == 3 else ''})" if det else "")
        lines.append(f"| {r['id']} | {r['title']} | {r['expected']} | {cell('TS-photo')} | {cell('TS-chamber')} | "
                     f"{cell('MAIN')} | {SYM[runs['MAIN']['outcome']]} | {'yes' if r['consistent_main_vs_test'] else '**no**'} |")
    (OUT / "results_table.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
