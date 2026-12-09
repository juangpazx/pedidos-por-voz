"""Score both extraction engines on the labeled cases.

    python evals/run_eval.py            # rules + Claude
    python evals/run_eval.py --rules    # rules only, free
    python evals/run_eval.py --audio    # messages come from Whisper on evals/audio/*.ogg

An order counts as correct only if every product AND every quantity match.
"""
import json
import statistics
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "app"))
from extract import CUSTOMERS, extract_claude, extract_rules  # noqa: E402

CASES = [json.loads(line) for line in (ROOT / "cases.jsonl").read_text("utf-8").splitlines()]
AUDIO = "--audio" in sys.argv
OUT = "results_audio" if AUDIO else "results"


def transcripts():
    """Whisper once per voice note; cached so re-runs only pay for Claude."""
    cache = ROOT / "transcripts.json"
    done = json.loads(cache.read_text("utf-8")) if cache.exists() else {}
    from transcribe import transcribe
    for c in CASES:
        if str(c["id"]) not in done:
            done[str(c["id"])] = transcribe((ROOT / "audio" / f'{c["id"]}.ogg').read_bytes())
            print(c["id"], done[str(c["id"])])
    cache.write_text(json.dumps(done, ensure_ascii=False, indent=1), "utf-8")
    return done


def run(engine, case):
    try:
        out = engine(case["message"], CUSTOMERS[case["customer"]], case["pending"])
    except Exception as e:  # a crash is a wrong answer, not a stopped eval
        out = {"lines": {}, "not_found": [], "ms": 0, "usd": 0.0, "error": str(e)[:200]}
    exp, got = case["expected"], out["lines"]
    hit = sum(1 for k, v in got.items() if exp.get(k) == v)
    return {
        "id": case["id"], "message": case["message"], **({"said": case["said"]} if "said" in case else {}), "tags": case["tags"], "expected": exp, "got": got,
        "exact": got == exp, "hit": hit, "n_got": len(got), "n_exp": len(exp),
        "nf_ok": bool(out["not_found"]) == case["not_found"], "ms": out["ms"], "usd": out["usd"],
        **({"error": out["error"]} if "error" in out else {}),
    }


def score(name, rows):
    ms = sorted(r["ms"] for r in rows)
    tags = sorted({t for r in rows for t in r["tags"]})
    return {
        "engine": name,
        "exact": sum(r["exact"] for r in rows) / len(rows),
        "precision": sum(r["hit"] for r in rows) / max(1, sum(r["n_got"] for r in rows)),
        "recall": sum(r["hit"] for r in rows) / sum(r["n_exp"] for r in rows),
        "not_found_flagged": sum(r["nf_ok"] for r in rows if "not_found" in r["tags"]) / max(1, sum("not_found" in r["tags"] for r in rows)),
        "p50_ms": statistics.median(ms),
        "p95_ms": ms[int(len(ms) * 0.95) - 1],
        "usd_total": sum(r["usd"] for r in rows),
        "by_tag": {t: f'{sum(r["exact"] for r in rows if t in r["tags"])}/{sum(t in r["tags"] for r in rows)}' for t in tags},
        "rows": rows,
    }


def main():
    if AUDIO:
        heard = transcripts()
        for c in CASES:
            c["said"], c["message"] = c["message"], heard[str(c["id"])]
    results = [score("rules", [run(extract_rules, c) for c in CASES])]
    if "--rules" not in sys.argv:
        with ThreadPoolExecutor(5) as pool:
            results.append(score("claude", list(pool.map(lambda c: run(extract_claude, c), CASES))))
    (ROOT / f"{OUT}.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), "utf-8")

    md = [f"# Eval results ({len(CASES)} orders)\n", "| Engine | Exact order | Line precision | Line recall | Unknown item flagged | p50 | p95 | Cost |",
          "|---|---|---|---|---|---|---|---|"]
    for r in results:
        md.append(f'| {r["engine"]} | **{r["exact"]:.0%}** | {r["precision"]:.0%} | {r["recall"]:.0%} | {r["not_found_flagged"]:.0%} '
                  f'| {r["p50_ms"]} ms | {r["p95_ms"]} ms | ${r["usd_total"]:.3f} |')
    md += ["\n## Exact match by case type\n", "| Type | " + " | ".join(r["engine"] for r in results) + " |",
           "|---|" + "---|" * len(results)]
    for t in results[0]["by_tag"]:
        md.append(f"| {t} | " + " | ".join(r["by_tag"][t] for r in results) + " |")
    for r in results:
        misses = [x for x in r["rows"] if not x["exact"]]
        md.append(f'\n## {r["engine"]}: {len(misses)} wrong\n')
        md += [f'- #{x["id"]} ' + (f'said "{x["said"]}", Whisper heard ' if "said" in x else "") + f'"{x["message"]}" expected `{x["expected"]}` got `{x["got"]}`' for x in misses]
    (ROOT / f"{OUT}.md").write_text("\n".join(md) + "\n", "utf-8")
    print("\n".join(md[:3 + len(results)]))


if __name__ == "__main__":
    main()
