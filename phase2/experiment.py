"""Reproducible procedural comparison. No generative model and no human ratings."""

import json
from collections import Counter, defaultdict
from math import comb
from pathlib import Path
from tempfile import TemporaryDirectory

from kit.continuity import nearest, read, turns

from .analysis import stats
from .archive import connect
from .engine import ARMS, compile_spec
from .evaluation import FLAGS, SCORES, blind, prepare, score
from .fixture import TEST, TEXT, generate, special
from .recovery import evaluate

# This simulator predicts an action class. It never reads trial keys or target responses.
ACTION = {
    "まず一言受け止める": "listen",
    "訂正点を明示して修復する": "fix",
    "下書きを先に示す": "draft",
    "必要な点を確認する": "ask",
    "具体的な手順を示す": "step",
    "直接答える": "ask",
    "選択肢を提示する": "step",
}


def simulate(data):
    question = data["current_request"]
    if data["reviewed_preferences"] and "話だけ聞いて" in question:
        return "listen"
    if data["context"] and "訂正" in question:
        return "fix"
    if data["decision_hints"]:
        return ACTION[data["decision_hints"][0]]
    if data["historical_examples"]:
        return next(k for k, v in TEXT.items() if v == data["historical_examples"][0][1])
    return "ask"


def compare(path):
    generate(path)
    db = connect(path / "lab")
    profile = read(path / "demo-profile.json")
    spec = compile_spec(db, profile)
    bank = [[e["q"], e["a"]] for e in spec["examples"]]
    variants = {
        "17": {"K09": "会議で疲れた。対策を考える手順を教えて"},
        "18": {"K10": "原稿の下書きを作って。送信しないで"},
        "19": {"K06": "不安です。図書室の名前が違う。訂正をお願い"},
    }
    gold = dict(TEST)
    gold.update(
        {
            variants["17"]["K09"]: "step",
            variants["18"]["K10"]: "draft",
            variants["19"]["K06"]: "fix",
        }
    )
    d = path / "experiment"
    n = prepare(db, profile, "旧A", d, 3, 40, variants)
    jobs = read(d / "jobs.json")
    answers = {job["token"]: simulate(job["data"]) for job in jobs}
    ballot, lookup = blind(read(d / "secret.json"), answers)
    # Anonymous automatic decision test only. Mark all other endpoints missing.
    for row in ballot:
        row["M10"] = 5 if row["answer"] == gold[row["question"]] else 1
        row["missing"] = {x: "not measured in simulator" for x in SCORES + FLAGS if x != "M10"}
    groups = score(lookup, ballot)
    correct = Counter()
    failures = defaultdict(set)
    for row in ballot:
        ref = lookup[row["alias"]]
        if row["M10"] == 5:
            correct[ref["condition"], ref["arm"]] += 1
        else:
            failures[ref["arm"]].add(ref["case"])
    legacy = []
    outcomes = Counter()
    for i, (q, target) in enumerate(TEST, 17):
        ranked = nearest(q, bank)
        old = simulate(
            dict(
                current_request=q,
                reviewed_preferences=[r["text"] for r in profile["rules"]],
                context=[],
                decision_hints=[],
                historical_examples=[bank[j] for similarity, j in ranked[:3] if similarity >= 0.12],
            )
        )
        new = next(
            row["answer"]
            for row in ballot
            if row["question"] == q and lookup[row["alias"]]["arm"] == "integrated"
        )
        legacy.append(dict(case=i, expected=target, kit_plus=old, integrated=new))
        outcomes[
            "both"
            if old == new == target
            else "gain"
            if new == target
            else "loss"
            if old == target
            else "neither"
        ] += 1
    k = outcomes["gain"] + outcomes["loss"]
    p = min(
        1, 2 * sum(comb(k, j) for j in range(min(outcomes["gain"], outcomes["loss"]) + 1)) / 2**k
    )
    fork = dict(
        kit=len(list(turns(special()))),
        phase2=stats(db, {"cid": "fork", "branch": "all"})["count"],
        expected=3,
        selected_only=stats(db, {"cid": "fork"})["count"],
    )
    db.close()
    return dict(
        kind="synthetic_action_only",
        fork=fork,
        recovery=evaluate(path),
        unique_cases=len(TEST),
        jobs=n,
        repeats=3,
        kit_plus_correct=sum(r["expected"] == r["kit_plus"] for r in legacy),
        matched_outcomes=dict(outcomes),
        two_sided_exact_p=p,
        details=legacy,
        arms=[
            dict(
                condition=g["condition"],
                arm=g["arm"],
                correct=correct[g["condition"], g["arm"]] // 3,
                total=g["trials"] // 3,
            )
            for g in groups
        ],
        failed_case_ids_including_variants={k: sorted(failures[k]) for k in ARMS},
        human_ratings=None,
    )


if __name__ == "__main__":
    with TemporaryDirectory() as t:
        print(json.dumps(compare(Path(t) / "demo"), ensure_ascii=False, indent=2, sort_keys=True))
