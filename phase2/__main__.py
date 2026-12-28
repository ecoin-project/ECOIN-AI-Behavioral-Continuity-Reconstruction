"""Run from repository root with python -m phase2."""

import argparse
import json
import os
from pathlib import Path

from .analysis import contrast, page, stats
from .archive import audit, build, connect, digest, fresh, save, timestamp
from .engine import candidate, compile_spec, preview
from .evaluation import agreement, blind, counterexamples, prepare, score
from .fixture import generate
from .server import create, mobile


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def main():
    if hasattr(os, "umask"):
        os.umask(0o077)
    p = argparse.ArgumentParser(description="ECOIN • local archive")
    sub = p.add_subparsers(dest="cmd", required=True)

    def command(name, *args):
        s = sub.add_parser(name)
        for arg in args:
            s.add_argument(arg)
        return s

    command("demo", "folder")
    imp = command("import", "folder")
    imp.add_argument(
        "--input",
        nargs=4,
        action="append",
        required=True,
        metavar=("SOURCE", "FILE", "OWNER", "ENV"),
    )
    command("audit", "db")
    command("serve", "db").add_argument("--port", type=int, default=0)
    command("mobile", "db", "output")
    command("contrast", "db", "factor", "left", "right").add_argument("--filters", default="{}")
    for op in ("search", "stats"):
        s = command(op, "db")
        s.add_argument("--filters", default="{}")
    s = command("review", "db", "owner", "cutoff", "output")
    s.add_argument("--model")
    s.add_argument("--limit", type=int, default=50)
    s.add_argument("--after", type=int, default=0)
    command("compile", "db", "profile", "output")
    s = command("preview", "db", "profile", "request", "output")
    s = command("prepare", "db", "profile", "model", "output")
    s.add_argument("--limit", type=int, default=40)
    s.add_argument("--repeats", type=int, default=2)
    s.add_argument("--variants")
    s.add_argument("--documents")
    command("agreement", "trial", "first", "second")
    command("blind", "trial")
    command("link", "trial", "ballot", "plan", "output")
    command("score", "trial", "ballot")
    command("failures", "trial", "ballot")
    command("results", "trial", "ballot", "output")
    a = p.parse_args()
    if a.cmd == "demo":
        return generate(a.folder)
    if a.cmd == "import":
        if any(src not in ("export", "app", "external") for src, *_ in a.input):
            p.error("use export, app, external")
        files = []
        for source, filename, owner, env in a.input:
            path = Path(filename).expanduser()
            if not owner.strip() or not env.strip():
                p.error("owner and env required")
            if source == "export" and path.is_dir():
                split = sorted(path.glob("conversations*.json"))
                if not split:
                    p.error("no conversations*.json in input directory")
                files.extend((source, f, owner, env) for f in split)
            else:
                files.append((source, path, owner, env))
        return build(a.folder, files)
    if a.cmd in ("blind", "score", "agreement", "failures", "results", "link"):
        d = Path(a.trial)
        if a.cmd == "agreement":
            return agreement(read(d / "grading/private-key.json"), read(a.first), read(a.second))
        if a.cmd == "blind":
            design = read(d / "design.json")
            if (
                digest(read(d / "secret.json")) != design["key_hash"]
                or digest(read(d / "jobs.json")) != design["jobs_hash"]
            ):
                raise ValueError("trial changed")
            ballot, key = blind(read(d / "secret.json"), read(d / "answers.json"))
            out = fresh(d / "grading")
            save(out / "private-key.json", key)
            save(out / "ballot.json", ballot)
            return len(ballot)
        lookup = read(d / "grading/private-key.json")
        rows = read(a.ballot)
        if a.cmd == "link":
            from .observation import observations

            return save(a.output, observations(lookup, rows, read(a.plan)))
        if a.cmd == "failures":
            return counterexamples(lookup, rows)
        if a.cmd == "results":
            from .server import results

            return results(a.output, score(lookup, rows))
        return score(lookup, rows)
    db = connect(a.db)
    try:
        if a.cmd == "audit":
            return audit(db)
        if a.cmd == "serve":
            with_server, url = create(a.db, a.port)
            with with_server:
                print(url, flush=True)
                try:
                    with_server.serve_forever()
                except KeyboardInterrupt:
                    pass
        if a.cmd == "mobile":
            mobile(db, a.output)
        if a.cmd == "contrast":
            return contrast(db, json.loads(a.filters), a.factor, a.left, a.right)
        if a.cmd in ("search", "stats"):
            return (page if a.cmd == "search" else stats)(db, json.loads(a.filters))
        if a.cmd == "review":
            t = timestamp(a.cutoff)
            if t is None or not 1 <= a.limit <= 1000:
                p.error("use ISO UTC or Unix seconds and limit 1..1000")
            rows = db.execute(
                'SELECT * FROM samples WHERE owner=? AND ts<? AND source!="external" AND selected AND repeat_of IS NULL AND id>? AND (? IS NULL OR model=?) ORDER BY id LIMIT ?',
                (a.owner, t, a.after, a.model, a.model, a.limit),
            )
            save(
                a.output,
                dict(
                    owner=a.owner,
                    cutoff=t,
                    rules=[],
                    memory=[],
                    examples=[candidate(r) for r in rows],
                ),
            )
        if a.cmd == "compile":
            save(a.output, compile_spec(db, read(a.profile)))
        if a.cmd == "preview":
            req = read(a.request)
            save(a.output, preview(compile_spec(db, read(a.profile)), **req))
        if a.cmd == "prepare":
            return prepare(
                db,
                read(a.profile),
                a.model,
                a.output,
                a.repeats,
                a.limit,
                read(a.variants) if a.variants else None,
                read(a.documents) if a.documents else None,
            )
    finally:
        db.close()


if __name__ == "__main__":
    result = main()
    if result is not None:
        print(json.dumps(result, ensure_ascii=False, indent=2))
