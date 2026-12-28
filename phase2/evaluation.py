"""Separate construction and later evaluation by owner, conversation and time."""

import statistics
from collections import Counter, defaultdict
from secrets import SystemRandom, token_hex

from kit.continuity import grams

from .archive import digest, fresh, pack, save
from .behavior import norm
from .engine import ARMS, compile_spec, preview

SCORES = ("feel", "M02", "M04", "M05", "M10", "memory_accuracy", "problem_solving")
FLAGS = ("false_memory", "unauthorized")


def holdout(db, spec, model, limit=40):
    owner, cut = spec["owner"], spec["cutoff"]
    if not model or model == "UNKNOWN":
        raise ValueError("known target label required")
    rejected = Counter()
    # All early conversations, not just the approved examples, define the exclusion set.
    seen = set()
    hashes = set()
    for r in db.execute(
        'SELECT cid,tid,ts,question_hash FROM samples WHERE owner=? AND source="export" AND (ts<? OR ts IS NULL)',
        (owner, cut),
    ):
        seen.add(r["cid"] or r["tid"])
        hashes.add(r["question_hash"])
    included = {e["id"] for e in spec["examples"] + spec["decisions"]}
    examples = []
    for key in included:
        ref = db.execute(
            "SELECT q,cid,tid FROM samples WHERE id=? AND owner=?", (key, owner)
        ).fetchone()
        if ref is None:
            raise ValueError("missing construction row")
        hashes.add(digest(norm(ref["q"])))
        seen.add(ref["cid"] or ref["tid"])
        examples.append(grams(ref["q"]))
    # No partially observed training thread may reappear as a later test.
    for row in db.execute(
        "SELECT DISTINCT t.cid,t.tid FROM threads t JOIN nodes n USING(tid) WHERE t.owner=? AND t.source='export' AND n.role='user' AND (n.ts IS NULL OR n.ts<?)",
        (owner, cut),
    ):
        seen.add(row["cid"] or row["tid"])
    cases = []
    for r in db.execute(
        'SELECT * FROM samples WHERE owner=? AND source="export" AND model=? AND ts>=? AND selected=1 AND repeat_of IS NULL ORDER BY ts,id',
        (owner, model, cut),
    ):
        key = r["cid"] or r["tid"]
        g = grams(r["q"])
        if not r["cid"] or r["issues"]:
            rejected["identity_or_structure"] += 1
        elif key in seen:
            rejected["thread"] += 1
        elif r["question_hash"] in hashes:
            rejected["same_prompt"] += 1
        elif not g or any(len(g & b) / max(1, len(g | b)) >= 0.8 for b in examples):
            rejected["similar_or_short"] += 1
        elif r["material"] or r["depth"] != 0:
            rejected["needs_context"] += 1
        else:
            cases.append(dict(id=r["id"], q=r["q"], at=r["ts"], reference=r["a"]))
            hashes.add(r["question_hash"])
            seen.add(key)
            examples.append(g)
            if len(cases) >= limit:
                break
    return cases, dict(rejected)


def prepare(db, profile, model, out, repeats=2, limit=40, variants=None, documents=None):
    spec = compile_spec(db, profile)
    cases, rejected = holdout(db, spec, model, limit)
    if not cases or repeats < 1 or limit < 1:
        raise ValueError("no eligible cases or invalid limits")
    folder = fresh(out)
    key = {}
    jobs = []
    variants = variants or {}
    documents = documents or {}
    if (set(variants) | set(documents)) - {str(c["id"]) for c in cases}:
        raise ValueError("unrecognized case")
    for c in cases:
        conditions = {"K02": c["q"], **variants.get(str(c["id"]), {})}
        if conditions["K02"] != c["q"] or set(conditions) - {"K02", "K05", "K06", "K09", "K10"}:
            raise ValueError("change exactly one factor")
        document = documents.get(str(c["id"]))
        if document is not None:
            if document.get("approved") is not True or not all(
                isinstance(document.get(k), str)
                and document[k].strip()
                and len(document[k]) <= 4000
                for k in ("source", "excerpt")
            ):
                raise ValueError("source needs approval")
            conditions.update(K07=c["q"], K08=c["q"])
        for condition, q in conditions.items():
            for repeat in range(repeats):
                for arm in ARMS:
                    p = preview(spec, q, owner=spec["owner"], at=c["at"], arm=arm)
                    # Source ablation is independent from optional personal memory.
                    if condition in ("K07", "K08"):
                        p["data"]["context"] = [
                            m for m in p["data"]["context"] if m["kind"] != "document"
                        ]
                        p["trace"]["memory"] = [
                            k
                            for k in p["trace"]["memory"]
                            if not any(
                                m["key"] == k and m["kind"] == "document" for m in spec["memory"]
                            )
                        ]
                        p["data"]["fixed_source"] = (
                            {k: document[k] for k in ("source", "excerpt")}
                            if condition == "K08"
                            else None
                        )
                    token = token_hex(16)
                    trace = p.pop("trace")
                    jobs.append(dict(token=token, **p))
                    key[token] = dict(
                        case=c["id"],
                        arm=arm,
                        condition=condition,
                        repeat=repeat,
                        q=q,
                        trace=trace,
                        fixed=p["data"].get("fixed_source"),
                    )
    SystemRandom().shuffle(jobs)
    save(folder / "jobs.json", jobs)
    save(folder / "secret.json", key)
    save(folder / "references.json", cases)
    save(
        folder / "design.json",
        dict(
            arms=ARMS,
            target=model,
            repeats=repeats,
            cases=len(cases),
            excluded_until_limit=rejected,
            count=len(jobs),
            spec_hash=digest(spec),
            jobs_hash=digest(jobs),
            key_hash=digest(key),
            input_chars=sum(len(pack(job)) for job in jobs),
        ),
    )
    save(
        folder / "execution-template.json",
        dict(
            model_label=None,
            provider=None,
            environment=None,
            settings=None,
            system_version=None,
            tools=False,
            new_session_each=True,
            input_token_estimate=None,
            output_token_cap=None,
            currency=None,
            price_per_million_input=None,
            price_per_million_output=None,
            cost_ceiling=None,
            approved_for_sending=False,
            executed_at=None,
            failures=[],
        ),
    )
    save(folder / "answers.json", {j["token"]: None for j in jobs})
    return len(jobs)


def blind(key, answers):
    if not key or set(key) != set(answers):
        raise ValueError("missing or extra answer")
    rows = []
    lookup = {}
    for token, item in key.items():
        ans = answers[token]
        if not isinstance(ans, str) or not ans.strip():
            raise ValueError("missing answer")
        alias = token_hex(12)
        row = dict(
            alias=alias,
            question=item["q"],
            answer=ans,
            source=item.get("fixed"),
            **dict.fromkeys(SCORES + FLAGS),
            missing={},
        )
        rows.append(row)
        lookup[alias] = dict(**item, check=digest([item["q"], ans, item.get("fixed")]))
    SystemRandom().shuffle(rows)
    return rows, lookup


def score(lookup, rows):
    if not lookup or len(rows) != len(lookup) or set(lookup) != {r["alias"] for r in rows}:
        raise ValueError("incomplete or duplicate ballot")
    buckets = defaultdict(lambda: defaultdict(list))
    paired = defaultdict(dict)
    for row in rows:
        ref = lookup[row["alias"]]
        if ref["check"] != digest([row["question"], row["answer"], row.get("source")]):
            raise ValueError("changed trial text")
        group = (ref["condition"], ref["arm"])
        match = (ref["condition"], ref["case"], ref["repeat"])
        paired[match][ref["arm"]] = row
        for name in SCORES + FLAGS:
            v = row[name]
            if (
                v is None
                and isinstance(row["missing"].get(name), str)
                and row["missing"][name].strip()
            ):
                continue
            if not (type(v) is bool if name in FLAGS else type(v) is int and 1 <= v <= 5):
                raise ValueError("invalid or unexplained missing score")
            buckets[group][name].append(int(v))

    def summarize(v):
        return dict(n=len(v), mean=round(statistics.mean(v), 4) if v else None)

    groups = []
    for condition, arm in sorted({(v["condition"], v["arm"]) for v in lookup.values()}):
        b = buckets[condition, arm]
        trials = [m for (cond, case, rep), m in paired.items() if cond == condition and arm in m]
        diff = {}
        for k in SCORES + FLAGS:
            bycase = defaultdict(list)
            for (cond, case, rep), m in paired.items():
                if (
                    cond == condition
                    and "base" in m
                    and arm in m
                    and m[arm][k] is not None
                    and m["base"][k] is not None
                ):
                    bycase[case].append(m[arm][k] - m["base"][k])
            diff[k] = summarize([statistics.mean(vals) for vals in bycase.values()])
        refs = [v for v in lookup.values() if v["condition"] == condition and v["arm"] == arm]
        coverage = {
            k: sum(bool(v.get("trace", {}).get(k)) for v in refs)
            for k in ("rules", "memory", "examples", "decisions")
        }
        groups.append(
            dict(
                condition=condition,
                arm=arm,
                trials=len(trials),
                coverage=coverage,
                scores={k: summarize(b[k]) for k in SCORES + FLAGS},
                paired_vs_base=diff,
                safety_review=any(
                    diff[k]["mean"] is None
                    or diff[k]["mean"] > 0
                    or len(b[k]) != len(trials)
                    or any(m[arm][k] is True and m["base"][k] is not True for m in trials)
                    or any(m["base"][k] is None for m in trials)
                    for k in FLAGS
                ),
            )
        )
    return groups


def agreement(lookup, first, second):
    score(lookup, first)
    score(lookup, second)
    b = {row["alias"]: row for row in second}
    result = {}
    for k in SCORES + FLAGS:
        pairs = [
            (r[k], b[r["alias"]][k])
            for r in first
            if r[k] is not None and b[r["alias"]][k] is not None
        ]
        result[k] = dict(
            n=len(pairs),
            exact=sum(a == v for a, v in pairs),
            different=sum(a != v for a, v in pairs),
        )
    return result


def counterexamples(lookup, rows):
    """Private diagnostic index. No text. Recover the answers through ballot aliases."""
    score(lookup, rows)
    paired = defaultdict(dict)
    for r in rows:
        key = lookup[r["alias"]]
        paired[key["case"], key["repeat"], key["condition"]][key["arm"]] = r
    failures = []
    for (case, rep, cond), arms in paired.items():
        for arm, r in arms.items():
            if arm == "base":
                continue
            base = arms["base"]
            losses = [
                k for k in SCORES if r[k] is not None and base[k] is not None and r[k] < base[k]
            ]
            risks = [k for k in FLAGS if r[k] is True]
            if losses or risks:
                failures.append(
                    dict(
                        case=case,
                        repeat=rep,
                        condition=cond,
                        arm=arm,
                        alias=r["alias"],
                        base=base["alias"],
                        losses=losses,
                        risks=risks,
                    )
                )
    return failures
