"""End-to-end local UI checks. Optional Playwright with installed Chromium."""
import json
from pathlib import Path
import subprocess
import sys
import os
import tempfile
import time

from playwright.sync_api import sync_playwright
from routing_optimizer.studio import setup

with sync_playwright() as pw, tempfile.TemporaryDirectory() as out:
    browser=pw.chromium.launch(executable_path=os.getenv("CHROME"),args=["--disable-gpu"])
    for width in (320,1280):
        p=browser.new_page(viewport={"width":width,"height":870})
        p.set_default_timeout(15000)
        errors=[]
        p.on("pageerror",lambda e:errors.append(str(e)))
        setup(p)
        def click(key):
            p.locator("#"+key).press("Enter")
        def solve():
            click("solve")
            p.wait_for_function('document.querySelector("#status").textContent.indexOf("Checking")!==0')
        def save(key):
            print("Export", width, f.name, key, flush=True)
            # Pace user actions to
            # avoid a burst of ten or more downloads in a one-second window.
            time.sleep(0.2)
            with p.expect_download() as download:
                click(key)
            path=Path(out)/key
            download.value.save_as(path)
            return path
        def upload(data):
            p.locator("#file").set_input_files(dict(name="case.json",mimeType="application/json",buffer=data.encode()))
            p.wait_for_function('document.querySelector("#status").textContent.match(/loaded|rejected/)')
        assert "Small" not in p.locator("#source").input_value()
        solve()
        assert "models" in p.locator("#results").inner_text()
        assert p.locator("#proposal").is_disabled()
        click("reset")
        click("graph")
        click("add")
        p.get_by_role("button",name="Move up stage4").press("Enter")
        p.get_by_role("button",name="Remove draft").press("Enter")
        solve()
        assert "stage4" in p.locator("#error").inner_text()
        click("parallel")
        solve()
        assert "500" in p.locator("#results").inner_text()
        print(width,25,flush=True)
        click("reset")
        solve()
        assert "$740" in p.locator("#results").inner_text()
        p.get_by_label("Monthly requests",exact=True).fill("2000")
        assert p.locator("#report").is_disabled()
        solve()
        assert "$180" in p.locator("#results").inner_text()
        print(width,26,flush=True)
        click("reset")
        solve()
        p.get_by_role("button",name="routine analyse Small").press("Enter")
        assert "Capable → Small → Small" in p.locator("#results").inner_text()
        assert "0.016" in p.locator("#results").inner_text()
        print(width,27,flush=True)
        rows=p.locator("#results table").last.locator("tbody tr, tr").all_text_contents()
        assert len(rows)==9 and "3334" in p.locator("#results").inner_text()
        assert p.locator("meter").count()==8
        print(width,28,flush=True)
        source=p.locator("#source").input_value()
        for bad in ['{"a":1,"a":2}', '{"schema":"routing-optimizer/99"}','{"schema":"routing-optimizer-policy/1"}']:
            upload(bad)
            assert p.locator("#source").input_value()==source
        print(width,29,flush=True)
        tie = json.loads(source)
        tie["costs"]["extra_path"] = 240
        tie["max_paths"] = 2
        tie["models"]["Small"]["usd"] = 0.01
        tie_path = Path(out) / "exact_tie.json"
        tie_path.write_text(json.dumps(tie))
        branch = json.loads(Path("examples/parallel.json").read_text())
        branch["stages"] = branch["stages"][:2]
        branch["stages"][1]["when"] = ["complex"]
        branch["max_paths"] = 1
        branch_path = Path(out) / "branch.json"
        branch_path.write_text(json.dumps(branch))
        failed = json.loads(Path("examples/parallel.json").read_text())
        failed["stages"][1]["replan"] = {"limit": 0, "failures": {"complex": 1}}
        failed["cohorts"]["complex"]["failure"] = {"rework":.05,"extra_ms":250}
        failed_path = Path(out) / "failed.json"
        failed_path.write_text(json.dumps(failed))
        for f in [*sorted(Path("examples").glob("*.json")), tie_path, branch_path, failed_path]:
            upload(f.read_text())
            solve()
            if f == failed_path:
                p.locator("#results details").filter(has_text="complex").locator("summary").click()
                diagnostic = p.locator("#results").inner_text()
                assert "Failed at breakdown · Total $0.09 · 700 ms" in diagnostic
                assert "Dispatched $0.04 · 450 ms · Additional rework $0.05 · 250 ms" in diagnostic
                assert "rule · completed" in diagnostic
                assert p.locator("#proposal").is_disabled()
            if f == branch_path:
                summary = p.locator("#results").inner_text()
                assert "1 routing choice(s) · 2 execution shape(s)" in summary
                assert "$140 per month" in summary
            if f == tie_path:
                assert p.locator("#status").inner_text().startswith("fixed")
            if f.stem=="handoff": assert "no volume advantage" in p.locator("#results").inner_text()
            if f.stem=="no_coverage":
                assert p.locator("#proposal").is_disabled()
                assert "latency" in p.locator("#results").text_content()
            actual=json.loads(save("report").read_text())
            scenario=save("export")
            expected=subprocess.run([sys.executable,"-m","routing_optimizer","optimise","--config",scenario],
                                    text=True,capture_output=True)
            assert json.loads(scenario.read_text())==json.loads(f.read_text())
            assert actual==json.loads(expected.stdout)
            if actual["policy"]: assert json.loads(save("proposal").read_text())==actual["policy"]
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert not errors,errors
        from routing_optimizer import assess
        f = Path("docs/assessment.json")
        upload(f.read_text())
        solve()
        assert "Synthetic assessment example" in p.locator("#results").inner_text()
        assert json.loads(save("report").read_text()) == assess(f)
        assert json.loads(save("export").read_text()) == json.loads(f.read_text())
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
        data = json.loads(f.read_text())
        data["workflow"]["models"]["B"]["usd"] = dict(value=None, fallback=.03,
                                                         enabled=True, reason="what-if")
        p.locator("#source").fill(json.dumps(data))
        assert p.locator("#report").is_disabled()
        click("apply")
        p.wait_for_function('document.querySelector("#status").textContent.includes("loaded")')
        solve()
        assert "Without fallbacks · incomplete" in p.locator("#results").inner_text()
        click("blank")
        assert p.locator("#results").inner_text() == ""
        assert p.locator("#proposal").is_disabled()
        assert not p.locator("#volumes").input_value()
        assert "what-if" not in p.locator("#source").input_value()
        assert not errors,errors
        from check_selection import example
        for loss in (False,True):
            data=example(loss=loss)
            upload(json.dumps(data))
            solve()
            assert p.locator("#proposal").is_disabled()==loss
            assert ("No validated savings" if loss else "Validated monthly savings · $66") in p.locator("#results").inner_text()
            assert json.loads(save("report").read_text())==assess(data)
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert not errors,errors
        print(width,30,flush=True)
        p.close()
    browser.close()
