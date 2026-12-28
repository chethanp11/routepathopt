"""Browser integration against a local SQL and text-classification application."""

from pathlib import Path
import json, os, sys, tempfile, threading, time
from playwright.sync_api import sync_playwright, expect
from routing_optimizer.jobs import Workspace
from routing_optimizer.local import Source, server
from routing_optimizer.nomination import validate, digest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
from test_shortlist import Application
from test_revision import RevisionApp
from entry_app import EntryApp, capture
from owner_app import now
from owner_app import Owner, endpoint, run

with sync_playwright() as pw, tempfile.TemporaryDirectory() as temp:
    browser = pw.chromium.launch(
        executable_path=os.getenv("CHROME"), args=["--disable-gpu"]
    )
    for width in (360, 1280):
        owner = RevisionApp()
        with endpoint(owner) as url:
            ws = Workspace(Path(temp) / str(width), Source(url))
            http = server(ws)
            threading.Thread(target=http.serve_forever, daemon=True).start()
            page = browser.new_page(
                viewport={"width": width, "height": 850}, accept_downloads=True
            )
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("dialog", lambda d: d.accept("revised") if d.type=="prompt" else d.accept())
            opened = time.perf_counter()
            page.goto(http.url)
            expect(page).to_have_title("Routing Optimizer")
            expect(page.get_by_role("heading",name="Routing Optimizer",exact=True)).to_be_visible()
            expect(page.get_by_label("Project ID")).to_have_value("")

            launch = time.perf_counter() - opened
            assert launch < 5

            def click(k):
                page.locator("#" + k).press("Enter")

            page.fill("#title", "portfolio")
            click("new")
            expect(page.locator("#view")).to_contain_text("Draft saved")
            click("connect")
            expect(page.locator("#view")).to_contain_text("bigram@1")
            expect(page.locator(".slot").first).to_be_disabled()
            page.locator(".slot").nth(1).select_option(label="unigram@1")
            expect(page.locator("#match")).to_contain_text("mixed")
            click("save")
            expect(page.locator("#home")).to_contain_text("Revision 3")
            click("back")
            click("pr0")
            expect(page.locator("#match")).to_contain_text("mixed")
            click("validate")
            expect(page.locator("#start")).to_be_visible()
            assert len(owner.dispatched) == 0
            start = time.perf_counter()
            click("start")
            expect(page.locator("#export")).to_be_visible(timeout=20000)
            print(width, "completed_ms", round((time.perf_counter() - start) * 1000))
            assert len(owner.dispatched) == 23
            expect(page.locator("#view")).to_contain_text("qualified")
            expect(page.locator("#view")).to_contain_text("One entry observation")
            expect(page.locator("#send")).to_be_enabled()
            expect(page.locator("#view")).to_contain_text("Selection · best explored")
            page.locator("#inspect summary").click()
            expect(page.locator("#events")).to_contain_text("Skipped")
            expect(page.locator("#events")).to_contain_text("2 attempts")
            assert not page.evaluate("document.documentElement.scrollWidth>innerWidth")
            with page.expect_download() as event:
                click("export")
            packet = validate(json.loads(event.value.path().read_text()))
            assert packet["result"]["candidate"] == "mixed"
            assert packet["schema"] == "routing-nomination/4"
            expect(page.locator("#live")).to_contain_text("$0.429")
            page.locator("#manifest summary").click()
            expect(page.locator("#payload")).to_contain_text(packet["id"])
            assert page.locator("#payload").text_content() == event.value.path().read_text()
            assert not page.evaluate("document.documentElement.scrollWidth>innerWidth")
            expect(page.locator("#view")).to_contain_text("Pricing revision · test-rates-1")
            click("back")
            click("pr0")
            expect(page.locator("#export")).to_be_visible()
            assert len(owner.dispatched) == 23
            click("back")
            page.fill("#title", "offline")
            page.set_input_files(
                "#file",
                dict(
                    name="input.json",
                    mimeType="application/json",
                    buffer=json.dumps(run()).encode(),
                ),
            )
            click("import")
            expect(page.locator("#view")).to_contain_text("snapshot")
            assert len(owner.dispatched) == 23
            with page.expect_download() as second:
                click("export")
            validate(json.loads(second.value.path().read_text()))
            click("back")
            page.fill("#title", "opaque")
            page.set_input_files("#file", dict(name="owner.json", mimeType="application/json",
                buffer=json.dumps(dict(revision="one", visibility="final",
                                       baseline=dict(requests=3, usd=.25))).encode()))
            click("import")
            expect(page.locator("#view")).to_contain_text("Final answers only")
            expect(page.locator("#validate")).to_have_count(0)
            assert len(owner.dispatched) == 23
            expect(page.locator("#baseline")).to_have_count(0)
            click("back")
            page.fill("#title", "archive")
            summary = dict(visibility="final", source="princeton.hal.scicode",
                           historical=True, revision="sci", as_of="2025-04-23T18:15:54Z",
                           baseline=dict(requests=65, traced_requests=64, calls=284))
            page.set_input_files("#file", dict(name="summary.json", mimeType="application/json",
                                                buffer=json.dumps(summary).encode()))
            click("import")
            expect(page.locator("#view")).to_contain_text("Incomplete coverage")
            with page.expect_download() as saved:
                click("baseline")
            assert json.loads(saved.value.path().read_text()) == summary
            expect(page.locator("#send")).to_have_count(0)
            assert len(owner.dispatched) == 23
            click("back")
            start = time.perf_counter()
            page.get_by_role("button", name="portfolio", exact=True).press("Enter")
            expect(page.locator("#outcome")).to_contain_text("mixed")
            restore = time.perf_counter() - start
            assert restore < 3
            if os.getenv("ROUTING_SCREENSHOT") and width == 1280:
                page.locator("#outcome").screenshot(path=os.environ["ROUTING_SCREENSHOT"])
            page.locator("#inspect summary").press("Enter")
            start = time.perf_counter()
            page.select_option("#caseId", "selection1")
            expect(page.locator("#caseTrace")).to_contain_text("reconciles")
            case = time.perf_counter() - start
            print(width, "launch, restore, inspect ms", [round(i*1000) for i in (launch,restore,case)])
            assert case < .5
            page.select_option("#caseId","selection4")
            expect(page.locator("#caseTrace")).to_contain_text("missing")
            owner.revise(packet)
            request = dict(schema="routing-recheck/1", plan_id=packet["id"],
                           scope=digest(packet["evidence"]["scope"]), reason="deployment",
                           checks=["permissions","selection","fresh_holdout"])
            page.locator("summary",has_text="Review a reassessment").press("Enter")
            page.set_input_files("#recheckFile", dict(name="request.json",mimeType="application/json",
                                                      buffer=json.dumps(request).encode()))
            click("reviewRequest")
            expect(page.locator("#reference")).to_contain_text("Matched")
            click("change")
            expect(page.locator("#validate")).to_be_visible()
            click("validate")
            expect(page.locator("#review")).to_contain_text("Selection reused")
            expect(page.locator("#start")).to_contain_text("Run again")
            assert len(owner.dispatched) == 23
            click("start")
            expect(page.locator("#export")).to_be_visible(timeout=20000)
            with page.expect_download() as fresh:
                click("export")
            new = validate(json.loads(fresh.value.path().read_text()))
            assert new["id"] != packet["id"] and new["result"]["status"] == "qualified"
            assert len(owner.dispatched) == 34, len(owner.dispatched)
            assert len({e["run"] for e in owner.dispatched}) == 2
            expect(page.locator("#live")).to_contain_text("Reused selection")
            expect(page.locator("#view")).to_contain_text("Limited selection coverage")
            click("back")
            page.fill("#title", "no-gain")
            tied = EntryApp()
            del tied.s["plans"]["mixed"]
            page.set_input_files("#file",dict(name="tied.json",mimeType="application/json",
                                              buffer=json.dumps(capture(tied)).encode()))
            click("import")
            expect(page.locator("#outcome")).to_contain_text("Keep the current assignment")
            expect(page.locator("#send")).to_be_disabled()
            click("back")
            page.fill("#title", "long")
            large = EntryApp()
            for part, cases in large.s["cases"].items():
                for i in range(4, 80):
                    cid, prior = part + str(i), part + str(i%2)
                    cases[cid] = cases[prior]
                    events = large.s["entry"]["events"]
                    events[cid] = dict(events[prior],id="obs."+cid,at=now())
            large.s["limits"].update(requests=480,usd=60)
            page.set_input_files("#file", dict(name="large.json",mimeType="application/json",
                buffer=json.dumps(capture(large)).encode()))
            start = time.perf_counter()
            click("import")
            expect(page.locator("#outcome")).to_contain_text("mixed")
            print(width,"400 executions import ms",round(1000*(time.perf_counter()-start)))
            page.press("#inspect summary","Enter")
            assert page.locator("#events table").last.locator("tbody tr").count()==500
            page.select_option("#caseId","selection4")
            expect(page.locator("#caseTrace")).to_contain_text("obs.selection4")
            assert len(owner.dispatched)==34
            assert not errors, errors
            page.close()
            http.shutdown()
            http.server_close()

    app = Application()
    with endpoint(app) as url:
        workspace = Workspace(Path(temp) / "stream", Source(url))
        http = server(workspace)
        threading.Thread(target=http.serve_forever, daemon=True).start()
        page = browser.new_page(viewport={"width":360,"height":780})
        page.on("dialog", lambda d: d.accept("revised") if d.type=="prompt" else d.accept())
        page.goto(http.url)
        page.fill("#title", "bounded")
        page.press("#connect", "Enter")
        expect(page.locator("#view")).to_contain_text("Generated locally")
        expect(page.locator("#view")).to_contain_text("intent-1")
        page.press("#validate", "Enter")
        expect(page.locator("#review")).to_contain_text("candidate-")
        assert not app.dispatched
        page.press("#start", "Enter")
        page.press("#pause", "Enter")
        expect(page.locator("#connection")).to_contain_text("paused")
        page.wait_for_timeout(1100)
        assert app.dispatched
        def disconnect(route):
            route.abort()
        page.route("**/api", disconnect, times=1)
        page.press("#pause", "Enter")
        expect(page.locator("#connection")).to_contain_text("Disconnected")
        expect(page.locator("#export")).to_be_visible(timeout=20000)
        expect(page.locator("#live")).to_contain_text("qualified")
        assert len(app.dispatched) == len(app.receipts) == 24
        page.close()
        http.shutdown()
        http.server_close()
        print("Generated policies, paused view, lost event response and read-only reconnect passed")
    browser.close()
