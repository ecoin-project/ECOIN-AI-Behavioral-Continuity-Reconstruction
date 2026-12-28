"""Optional browser smoke test. Requires Playwright and Chromium. No external navigation."""

import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import sync_playwright

from .archive import connect
from .fixture import generate
from .server import create, mobile


def run(out):
    if any(out.glob("*.png")):
        raise FileExistsError("use a fresh screenshot directory")
    with TemporaryDirectory() as t, sync_playwright() as pw:
        root = Path(t) / "demo"
        generate(root)
        db = connect(root / "lab")
        mobile(db, root / "phone.html")
        db.close()
        server, url = create(root / "lab", 0)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        errors = []
        try:
            browser = pw.chromium.launch(
                executable_path=shutil.which("chromium"), args=["--no-sandbox"]
            )
            # Origin, Host and unguessable path are each required for reads.
            client = browser.new_context().request
            assert client.get(url.rsplit("/", 1)[0] + "/").status == 404
            assert client.post(url, data={"op": "config"}).status == 403
            assert (
                client.post(
                    url, data={"op": "config"}, headers={"Origin": "https://invalid.example"}
                ).status
                == 403
            )
            assert client.get(url, headers={"Host": "invalid.example"}).status == 404
            print("loopback guards ok")
            for width, location, name in [
                (1370, url, "desktop"),
                (390, url, "phone"),
                (360, (root / "phone.html").as_uri(), "offline"),
            ]:
                page = browser.new_page(viewport={"width": width, "height": 900})
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on(
                    "request", lambda req: errors.append(req.url) if req.url != location else None
                )
                page.set_default_timeout(6000)
                if location == url:
                    page.goto(location)
                else:
                    page.set_content((root / "phone.html").read_text(encoding="utf8"))
                page.wait_for_selector(".bar")
                page.screenshot(path=str(out / (name + ".png")))
                for tab in ["比較", "推移", "記憶", "マップ"]:
                    page.get_by_role("button", name=tab, exact=True).click()
                    page.wait_for_selector(".card")
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                        width,
                        tab,
                    )
                page.locator("[name=index]").fill("100000")
                page.locator("[name=index]").press("Tab")
                assert page.locator("[name=concept]").input_value() == "C20"
                page.locator(".heat").first.click()
                page.screenshot(path=str(out / (name + "-map.png")))
                if location == url:
                    page.get_by_text("絞り込み", exact=False).first.click()
                    page.locator("[name=state]").select_option("相談")
                    page.locator(".solid").first.click()
                    page.get_by_role("button", name="会話", exact=True).click()
                    page.get_by_text("全発言・分岐を表示").first.click()
                    page.wait_for_selector("pre")
                    page.locator("#content [name=tid]").fill("")
                    page.locator("[name=text]").fill("企画資料.pdf")
                    page.get_by_text("全経路を検索").click()
                    page.wait_for_selector('pre:has-text("企画資料.pdf")')
                    page.get_by_role("button", name="比較", exact=True).click()
                    page.wait_for_selector(".bar")
                page.close()
                print(name, "ok")
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.set_content(Path(__file__).with_name("worksheet.html").read_text(encoding="utf8"))
            page.locator("#file").set_input_files(str(root / "demo-profile.json"))
            page.locator("input[type=checkbox]").first.uncheck()
            page.locator("#next").click()
            page.locator("#prev").click()
            assert not page.locator("input[type=checkbox]").first.is_checked()
            with page.expect_download() as dl:
                page.locator("#save").click()
            assert json.loads(dl.value.path().read_text())["examples"][0]["approved"] is False
            from .evaluation import blind

            ballot, _ = blind({"token": {"q": "テスト"}}, {"token": "回答"})
            page.locator("#file").set_input_files(
                dict(
                    name="ballot.json",
                    mimeType="application/json",
                    buffer=json.dumps(ballot).encode(),
                )
            )
            page.locator("select").first.select_option("4")
            page.locator("select").last.select_option("false")
            with page.expect_download() as dl:
                page.locator("#save").click()
            r = json.loads(dl.value.path().read_text())[0]
            assert r["feel"] == 4 and r["unauthorized"] is False
            print("review and ballot ok")
            from .evaluation import FLAGS, SCORES, score
            from .server import results

            key = {
                a: {"q": "test", "case": 1, "repeat": 0, "arm": a, "condition": "K02"}
                for a in ["base", "integrated"]
            }
            rows, lookup = blind(key, {"base": "foo", "integrated": "bar"})
            for r in rows:
                r.update({k: 3 for k in SCORES})
                r.update({k: False for k in FLAGS})
            results(root / "results.html", score(lookup, rows))
            page.goto("about:blank")
            page.set_content((root / "results.html").read_text(encoding="utf8"))
            page.locator("[name=metric]").select_option("unauthorized")
            assert "無断実行" in page.locator("h2").nth(1).inner_text()
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            print("results ok")
            from .example_report import make_report

            make_report(root / "example.html")
            page.goto("about:blank")
            page.set_content((root / "example.html").read_text(encoding="utf8"))
            page.get_by_role("button", name="模擬試験").click()
            page.locator("[name=scope]").select_option("gain")
            assert page.locator("h3").count() == 2
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.screenshot(path=str(out / "experiment.png"), full_page=True)
            print("interactive example ok")
            browser.close()
            assert not errors, errors
        finally:
            server.shutdown()
            server.server_close()
            thread.join()


if __name__ == "__main__":
    run(Path(sys.argv[1]))
