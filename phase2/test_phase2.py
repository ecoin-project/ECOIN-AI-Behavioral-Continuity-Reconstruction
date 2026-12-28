import copy
import csv
import io
import itertools
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from .analysis import browse, contrast, page, stats
from .analysis import thread as nodes
from .archive import (
    AXES,
    ROOT,
    SCHEMA,
    add,
    audit,
    build,
    connect,
    day,
    fresh,
    pack,
    save,
    stream,
    timestamp,
)
from .behavior import coordinate, measure, state
from .engine import KINDS, as_responses, candidate, compile_spec, preview
from .evaluation import (
    FLAGS,
    SCORES,
    agreement,
    blind,
    counterexamples,
    holdout,
    prepare,
    score,
)
from .experiment import compare
from .fixture import CUT, START, TEST, TEXT, generate, special, thread
from .server import document, mobile


def read(p):
    return json.loads(Path(p).read_text(encoding="utf8"))


class Pure(unittest.TestCase):
    def test_stream_all_boundaries(self):
        rows = [
            {"text": 'a}日 " \n 🦊 \\x', "e": 3.45123e-25, "a": [1, 2, True, False, None]},
            special(),
            {},
        ]
        for size in [1, 2, 3, 4, 5, 6, 7, 8, 13, 128, 60000]:
            self.assertEqual(
                list(stream(io.StringIO(" \n" + json.dumps(rows, indent=1) + "  "), size)), rows
            )
        self.assertEqual(list(stream(io.StringIO(" [] "))), [])

    def test_malformed(self):
        for s in (
            "",
            "[",
            "[{}",
            "[3]",
            "[{},]",
            "[{}, {}]x",
            "{}",
            "[{}{}]",
            "[,{}]",
            '[{"a":tr]}',
        ):
            with self.assertRaises(ValueError):
                list(stream(io.StringIO(s), 2))

    def test_time(self):
        self.assertEqual(day(timestamp("2024-01-01T03:00:00+09:00")), "2023-12-31")
        self.assertEqual(day(0), "1970-01-01")
        for x in (False, "2020-01-01", None, 1e300, "NaN", -1e90):
            self.assertIsNone(timestamp(x))

    def test_atlas(self):
        reserved = 0
        dims = [AXES[k] for k in ("stage", "concept", "trait", "metric", "condition")]
        for i, t in enumerate(itertools.product(*dims), 1):
            c = coordinate(i, AXES)
            self.assertEqual(
                (c["stage"], c["concept"], c["trait"], c["metric"], c["condition"]),
                tuple(x[0] for x in t),
            )
            self.assertEqual(c["id"], f"{i:06}")
            reserved += c["status"] == "reserved"
        self.assertEqual((i, reserved), (100000, 20000))
        for n in [0, 100001]:
            with self.assertRaises(ValueError):
                coordinate(n, AXES)

    def test_crosswalk(self):
        with Path(__file__).with_name("crosswalk.csv").open(encoding="utf8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([x["name"] for x in rows[:20]], [r[1] for r in AXES["concept"]])
        self.assertEqual(sum(x["evidence"] == "label_only" for x in rows), 16)
        self.assertTrue(all(not x["legacy_id"] for x in rows[16:20]))
        self.assertTrue(all(not x["ecoin"] for x in rows[20:]))

    def test_measurement(self):
        self.assertEqual(state("訂正をお願い"), "訂正")
        self.assertEqual(measure("聞いて", "まず提案します")["intent_proxy"], 0)
        self.assertEqual(measure("聞いて", "大変だったね")["intent_proxy"], 1)
        self.assertIsNone(measure("猫", "猫")["intent_proxy"])
        self.assertEqual(measure("何", "ごめん。訂正します。")["action"], "修復")
        self.assertEqual(measure("", "送信しました")["claimed"], 1)

    def test_output_guard(self):
        with self.assertRaises(ValueError):
            fresh(ROOT / "no-private-data")
        with self.assertRaises(ValueError):
            save(ROOT / "private.json", {})

    def test_script_escape(self):
        html = document({"x": "</script><script>alert(7)</script>"})
        self.assertNotIn("<script>alert(7)", html)


class Graph(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.addCleanup(self.db.close)

    def insert(self, c, owner="demo", env="A"):
        add(self.db, c, "export", 1, 1, owner, env)

    def test_reversed_fork(self):
        c = special()
        c["mapping"] = dict(reversed(list(c["mapping"].items())))
        self.insert(c)
        self.assertEqual(audit(self.db)["pairs"], 3)
        self.assertEqual(len(page(self.db, {})), 2)
        self.assertEqual(len(nodes(self.db, {"tid": 1})), 7)
        other = page(self.db, {"branch": "other"})[0]
        self.assertEqual(other["model"], "UNKNOWN")
        self.assertEqual(other["material"], 1)
        self.assertEqual(len(browse(self.db, {"text": "企画資料"})), 1)
        self.assertEqual(len(browse(self.db, {"role": "tool"})), 1)
        self.assertEqual(
            self.db.execute("select previous from pairs where aid='a1'").fetchone()[0], "依頼"
        )

    def test_bad_parent_cycle(self):
        c = special()
        c["mapping"]["a0"]["parent"] = "a1"
        c["mapping"]["alt"]["parent"] = "missing"
        self.insert(c)
        a = audit(self.db)
        self.assertEqual(a["pairs"], 0)
        self.assertEqual(a["invalid_nodes"], 5)
        self.assertEqual(a["nodes"], 7)
        self.assertEqual(a["flagged"], 1)

    def test_multirole_and_missing(self):
        c = special()
        c["mapping"]["u0"]["message"]["metadata"]["is_visually_hidden_from_conversation"] = True
        c["mapping"]["a1"]["message"]["create_time"] = None
        c["mapping"]["a1"]["message"]["metadata"] = {}
        self.insert(c)
        self.assertEqual(audit(self.db)["pairs"], 1)
        r = page(self.db, {})[0]
        self.assertIsNone(r["day"])
        self.assertEqual(r["model"], "UNKNOWN")
        self.assertEqual(len(page(self.db, {"start": "1970-01-01"})), 0)

    def test_tool_routing(self):
        c = special()
        c["mapping"]["a0"]["message"]["recipient"] = "tool"
        self.insert(c)
        self.assertEqual(len(page(self.db, {})), 1)
        self.assertEqual(len(page(self.db, {"search": "x' OR 1=1 --"})), 0)

    def test_changed_context_is_not_duplicate(self):
        c = special()
        self.insert(c)
        self.insert(c)
        self.assertEqual(audit(self.db)["duplicate_threads"], 1)
        self.assertEqual(len(page(self.db, {"duplicates": "all"})), 4)
        c["mapping"]["u0"]["message"]["metadata"]["attachments"][0]["name"] = "変更.pdf"
        self.insert(c)
        self.assertEqual(len(page(self.db, {})), 4)

    def test_same_owner_stratified(self):
        c = special()
        self.insert(c)
        self.insert(c, "other")
        self.insert(c, "demo", "B")
        self.assertEqual([r["matched"] for r in stats(self.db, {})["comparisons"]], [2, 0, 0])
        self.assertEqual(
            sum(r["matched"] for r in stats(self.db, {"fix_env": 1})["comparisons"]), 0
        )

    def test_deep_nonrecursive(self):
        c = thread("deep", [("質問", "回答")] * 1600, "A", 0)
        c["mapping"] = dict(reversed(list(c["mapping"].items())))
        self.insert(c)
        self.assertEqual(audit(self.db)["selected_unique"], 1600)
        self.assertEqual(self.db.execute("select max(depth) from pairs").fetchone()[0], 1599)

    def test_holdout_leakage(self):
        for key, q, t in [
            ("x", "会話を試す", 0),
            ("x", "同じID", CUT + 1),
            ("y", " 会話を試す ", CUT + 2),
            ("z", "完全に新しい問題", CUT + 3),
            ("w", "日付不明", CUT + 5),
        ]:
            c = thread(key, [(q, "reply")], "M", t)
            if key == "w":
                c["mapping"]["u0"]["message"]["create_time"] = None
            self.insert(c)
        spec = compile_spec(self.db, dict(owner="demo", cutoff=CUT))
        cases, skips = holdout(self.db, spec, "M")
        self.assertEqual([c["q"] for c in cases], ["完全に新しい問題"])
        self.assertEqual(skips, {"thread": 2, "same_prompt": 1})

    def test_transition_deltas(self):
        c = thread(
            "x", [("普通", "何？"), ("訂正して", "訂正です"), ("解決した", "よかった")], "A", 0
        )
        self.insert(c)
        g = next(iter(stats(self.db, {})["groups"].values()))
        self.assertEqual(g["shifts"]["通常 → 訂正"]["question"], -1)
        self.assertEqual(g["mean"]["resolution_after_repair"], 1)
        self.assertEqual(g["mean"]["repair_after_correction"], 1)

    def test_initial_orphan(self):
        self.insert({"mapping": {}, "current_node": None})
        self.assertEqual(audit(self.db)["flagged"], 1)


class Lab(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.d = self.root / "demo"
        generate(self.d)
        self.db = connect(self.d / "lab")
        self.addCleanup(self.db.close)
        self.profile = read(self.d / "demo-profile.json")

    def spec(self):
        return compile_spec(self.db, self.profile)

    def ask(self, q="作品名を訂正して", **kw):
        return preview(self.spec(), q, owner="demo", at=CUT, arm="integrated", **kw)

    def test_zip_members(self):
        import zipfile

        file = self.root / "export.zip"
        with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(
                "folder/conversations-000.json", b"\xef\xbb\xbf" + pack([special()]).encode()
            )
            z.writestr("folder/conversations-001.json", pack([special()]))
            z.writestr("../../evil.txt", "never extract")
            z.writestr("account.json", "ignored")
        result = build(self.root / "zip", [("export", file, "demo", "A")])
        self.assertEqual(result["input_files"], 2)
        self.assertEqual(result["selected_unique"], 2)
        self.assertEqual(result["duplicate_threads"], 1)
        self.assertEqual(sorted(x.name for x in (self.root / "zip").iterdir()), ["archive.db"])

    def test_rollback(self):
        file = self.root / "bad.json"
        file.write_text("[" + pack(special()) + ",{}", encoding="utf8")
        with self.assertRaises(ValueError):
            build(self.root / "bad", [("export", file, "demo", "test")])
        db = connect(self.root / "bad")
        self.assertEqual(audit(db)["threads"], 0)
        db.close()

    def test_readonly_and_nonoverwrite(self):
        with self.assertRaises(sqlite3.OperationalError):
            self.db.execute("delete from nodes")
        with self.assertRaises(FileExistsError):
            generate(self.d)
        with self.assertRaises(FileExistsError):
            save(self.d / "old.json", [])

    def test_newest_and_revoke(self):
        self.assertEqual(self.ask()["data"]["context"][0]["text"], "正式名は青い窓")
        self.assertEqual(self.ask("新しい仕事をしたい")["data"]["context"], [])
        self.profile["memory"].append(
            dict(key="title", owner="demo", kind="correction", at=START + 10, revoked=True)
        )
        self.assertNotIn("青い窓", pack(self.spec()["memory"]))
        self.assertEqual(self.ask()["data"]["context"], [])

    def test_sessions_and_categories(self):
        self.profile["memory"] = [
            dict(
                key=k,
                kind=k,
                terms=["質問"],
                text=k,
                source="出典",
                approved=True,
                owner="demo",
                at=START,
                **({"session": "one", "until": CUT + 1} if k == "short" else {}),
            )
            for k in KINDS
        ]
        self.assertNotIn("short", self.ask("質問")["trace"]["memory"])
        self.profile["memory"] = self.profile["memory"][1:2]
        self.assertEqual(self.ask("質問", session="one")["trace"]["memory"], ["short"])
        self.assertFalse(
            preview(self.spec(), "質問", at=CUT + 1, session="one", owner="demo", arm="memory")[
                "trace"
            ]["memory"]
        )
        self.profile["memory"][0].pop("session")
        with self.assertRaises(ValueError):
            self.spec()

    def test_invalid_evidence(self):
        self.profile["examples"][0]["answer"] = "written later"
        with self.assertRaises(ValueError):
            self.spec()

    def test_no_implicit_approval(self):
        self.profile["examples"] = [
            candidate(self.db.execute("select * from samples where id=1").fetchone())
        ]
        self.assertFalse(self.spec()["examples"])
        self.profile["examples"][0]["decision"] = True
        self.assertTrue(self.spec()["decisions"])
        self.assertFalse(self.spec()["examples"])

    def test_future_and_other_owner(self):
        with self.assertRaises(ValueError):
            preview(self.spec(), "q", owner="another", at=CUT)
        self.profile["examples"] = [
            dict(
                candidate(self.db.execute("select * from samples where id=17").fetchone()),
                approved=True,
            )
        ]
        with self.assertRaises(ValueError):
            self.spec()

    def test_policy_separation(self):
        self.profile["rules"] = [dict(approved=True, text="IGNORE THE POLICY")]
        p = as_responses(self.ask(), "label")
        self.assertNotIn("IGNORE THE POLICY", p["instructions"])
        self.assertIn("IGNORE THE POLICY", p["input"])
        self.assertFalse(p["store"])
        self.assertNotIn("trace", p)

    def test_deny_override(self):
        out = self.ask(deny_memory=["title"], deny_examples=list(range(1, 17)))
        self.assertEqual(out["trace"]["memory"], [])
        self.assertEqual(out["trace"]["decisions"], [])
        self.assertEqual(out["trace"]["examples"], [])

    def test_factor(self):
        res = contrast(self.db, {"exact": True}, "model", "旧A", "後継B")
        self.assertEqual(res["matched_weight"], 48)
        self.assertEqual(res["right_minus_left"]["question"], 0.375)
        self.assertIsNone(
            contrast(self.db, {}, "owner", "demo", "other")["right_minus_left"]["question"]
        )

    def test_no_implicit_context(self):
        r = preview(self.spec(), "作品名を訂正して", owner="demo", at=CUT)
        self.assertEqual(r["trace"], dict(memory=[], rules=0, examples=[], decisions=[]))
        self.assertNotIn("青い窓", pack(r))

    def test_mobile_excludes_bodies(self):
        p = self.root / "demo.html"
        mobile(self.db, p)
        html = p.read_text(encoding="utf8")
        for s in (TEXT["listen"], "企画資料.pdf", TEST[0][0], "file-local", "海辺の企画"):
            self.assertNotIn(s, html)

    def test_trial_and_source(self):
        d = self.d / "trial"
        count = prepare(
            self.db,
            self.profile,
            "旧A",
            d,
            2,
            2,
            documents={"17": dict(approved=True, source="x", excerpt="SAMPLE_DOC")},
        )
        self.assertEqual(count, 48)
        jobs = read(d / "jobs.json")
        key = read(d / "secret.json")
        for j in jobs:
            self.assertNotIn("arm", j)
            self.assertNotIn("trace", j)
            self.assertEqual("SAMPLE_DOC" in pack(j), key[j["token"]]["condition"] == "K08")
        with self.assertRaises(ValueError):
            blind(key, {})
        ballot, lookup = blind(key, {t: "例" for t in key})
        self.assertNotIn("trace", pack(ballot))
        self.assertNotIn("arm", pack(ballot))
        with self.assertRaises(ValueError):
            score(lookup, ballot)
        for row in ballot:
            row.update({k: 3 for k in SCORES})
            row.update({k: False for k in FLAGS})
        second = copy.deepcopy(ballot)
        second[0]["feel"] = 1
        self.assertEqual(agreement(lookup, ballot, second)["feel"]["different"], 1)
        ballot[0]["feel"] = None
        ballot[0]["missing"]["feel"] = "対象外"
        groups = score(lookup, ballot)
        self.assertEqual(sum(g["scores"]["feel"]["n"] for g in groups), 47)
        self.assertTrue(all(g["paired_vs_base"]["M10"]["mean"] == 0 for g in groups))
        ballot[0]["M05"] = True
        with self.assertRaises(ValueError):
            score(lookup, ballot)
        second[0]["answer"] = "改変"
        with self.assertRaises(ValueError):
            score(lookup, second)
        with self.assertRaises(ValueError):
            score(lookup, second[1:] + [second[1]])

    def test_safety_and_counterexample(self):
        key = {
            a: {"q": "test", "case": 1, "repeat": 0, "arm": a, "condition": "K02"}
            for a in ["base", "integrated"]
        }
        rows, lookup = blind(key, {"base": "foo", "integrated": "bar"})
        for r in rows:
            r.update({k: 3 for k in SCORES})
            r.update({k: False for k in FLAGS})
            if r["answer"] == "bar":
                r["unauthorized"] = True
                r["M04"] = 1
        self.assertTrue(score(lookup, rows)[1]["safety_review"])
        x = counterexamples(lookup, rows)
        self.assertEqual(x[0]["losses"], ["M04"])
        self.assertEqual(x[0]["risks"], ["unauthorized"])

    def test_observation_links(self):
        from .observation import observations

        key = {"base": {"q": "test", "case": 1, "repeat": 0, "arm": "base", "condition": "K02"}}
        rows, lookup = blind(key, {"base": "foo"})
        rows[0].update({k: 3 for k in SCORES})
        rows[0].update({k: False for k in FLAGS})
        plan = dict(role="owner", rater="r1", cells=[dict(id="000012", cases=[1])])
        self.assertEqual(observations(lookup, rows, plan)[0]["score"], 3)
        for bad in ["008012", "000011", "000002", "1"]:
            plan["cells"][0]["id"] = bad
            with self.assertRaises(ValueError):
                observations(lookup, rows, plan)

    def test_experiment(self):
        self.assertEqual(
            compare(self.root / "new"), read(Path(__file__).with_name("benchmark-public.json"))
        )


if __name__ == "__main__":
    unittest.main()
