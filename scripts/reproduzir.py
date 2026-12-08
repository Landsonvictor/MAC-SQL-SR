"""Verify and recompute the archived exploratory results offline."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify_archive():
    expected = read(DATA / "sha256.json")
    actual = {
        path.relative_to(DATA).as_posix(): sha256(path.read_bytes()).hexdigest()
        for path in DATA.rglob("*")
        if path.is_file() and path != DATA / "sha256.json"
    }
    if actual != expected:
        mismatches = sorted(key for key in actual.keys() | expected.keys()
                            if actual.get(key) != expected.get(key))
        raise ValueError(f"Arquivos ausentes, adicionais ou alterados: {mismatches}")


def count_natural(data):
    cases = data["cases"]
    ex = {arm: sum(row["ex"][arm] for row in cases) for arm in ("C1", "C2", "C3")}
    comparisons = {}
    for arm in ("C2", "C3"):
        paired = Counter((row["ex"]["C1"], row["ex"][arm]) for row in cases)
        comparisons[arm] = {
            "recoveries": paired[(0, 1)],
            "regressions": paired[(1, 0)],
            "changed_sql": sum(row["changed_sql"][arm] for row in cases),
            "mean_logical_tokens": sum(row["cost"][arm]["total_tokens"] for row in cases) / len(cases),
            "logical_calls": sum(row["cost"][arm]["calls"] for row in cases),
            "candidate_executions": sum(row["cost"][arm]["executions"] for row in cases),
        }
    labels = [row for row in data["localization"] if row["truth"] in {"positive", "negative"}]
    localization = {}
    for signal in ("suspected", "authorized"):
        counts = Counter((row["truth"], row[signal] == "positive") for row in labels)
        tp, fp, fn, tn = [counts[pair] for pair in [
            ("positive", True), ("negative", True), ("positive", False), ("negative", False)]]
        localization[signal] = {"TP": tp, "FP": fp, "FN": fn, "TN": tn,
                                "F1": 2 * tp / (2 * tp + fp + fn)}
    preservation = {
        arm: dict(Counter(f"{unit['C1']}->{unit[arm]}" for unit in data["preservation_one_case"]))
        for arm in ("C2", "C3")
    }
    return {"questions": len(cases), "correct_by_execution": ex, "vs_C1": comparisons,
            "artifact_labels": len(data["localization"]), "determinate": len(labels),
            "localization": localization, "preservation_one_case": preservation}


def count_final(cohort):
    questions, artifacts = Counter(), Counter()
    for case in cohort["cases"]:
        labels = list(case["artifacts"].values())
        artifacts.update(labels)
        if "positive" in labels:
            questions["positive"] += 1
        elif all(label == "negative" for label in labels):
            questions["negative"] += 1
        else:
            questions["indeterminate"] += 1
    return {
        "questions": dict(questions),
        "artifacts": dict(artifacts),
        "below_minimum_faults": questions["positive"] < cohort["minimum_positive_cases"],
        "minimum_controls_met": questions["negative"] >= cohort["minimum_reviewable_controls"],
        "deterministic_authorizations": cohort["deterministic_authorizations"],
        "evaluated_repair_pairs": cohort["evaluated_repair_pairs"],
        "reserve_opened": cohort["reserve_opened"],
    }


def replay_v6():
    evidence = DATA / "v6"
    with TemporaryDirectory() as directory:
        result = Path(directory) / "score.json"
        subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/score_v6.py"),
             str(evidence), str(evidence / "ledger"), str(result)],
            check=True, stdout=subprocess.DEVNULL,
        )
        actual = read(result)
    if actual != read(evidence / "published_scores.json"):
        raise ValueError("A pontuação reexecutada da V6 diverge da pontuação arquivada.")
    return actual


def main():
    verify_archive()
    data = read(DATA / "natural.json")
    d3 = count_natural(data["D3"])
    final = count_final(data["decision_cohort"])
    v6 = replay_v6()
    for observed, expected in [
        (d3["questions"], 32),
        (d3["correct_by_execution"], {"C1": 25, "C2": 25, "C3": 25}),
        (d3["determinate"], 53),
        (final["questions"], {"positive": 4, "negative": 14, "indeterminate": 6}),
        (final["artifacts"], {"positive": 10, "negative": 67, "indeterminate": 19}),
        (final["below_minimum_faults"], True),
        (v6["metrics"]["generic"]["faults_recovered"], 1),
        (v6["metrics"]["selective"]["faults_recovered"], 3),
        (v6["metrics"]["generic"]["controls_preserved"], 8),
        (v6["metrics"]["selective"]["controls_preserved"], 8),
    ]:
        if observed != expected:
            raise ValueError(f"Resultado divergente: esperado {expected!r}, obtido {observed!r}")
    print(json.dumps({"D3": d3, "V6": v6, "final_cohort": final}, indent=2))


if __name__ == "__main__":
    main()
