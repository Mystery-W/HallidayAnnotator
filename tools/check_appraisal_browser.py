"""Optional Playwright smoke test of appraisal lanes against a running local workbench."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright


def main() -> None:
    """Test a new discourse, turn the generated layer off, and verify operator-configured entries."""
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url",default="http://127.0.0.1:8769/")
    parser.add_argument("--browser",type=Path)
    args=parser.parse_args()
    errors=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=str(args.browser) if args.browser else None)
        page=browser.new_page(viewport={"width":1280,"height":900})
        page.set_default_timeout(90000)
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(args.url)
        page.locator("#results").wait_for()
        page.locator("[data-language]").select_option("zh")
        page.locator("#source").fill("I thought the draft was awful. Now it looks good.")
        def submit():
            """Wait for both the server result and the accessible completion feedback."""
            with page.expect_response(lambda r:r.url.endswith("/api/analyze")) as response:
                page.locator("#submit").click()
            assert response.value.ok
            page.wait_for_function("document.querySelector('#progress').textContent === '分析完成'")
            return response.value.json()
        data=submit()
        assert data["software_version"]==page.request.get(args.url.rstrip("/")+"/api/setup").json()["software_version"]
        assert len(data["appraisal"]["changes"])==1
        page.locator(".band").filter(has_text="负向 → 正向").first.click()
        page.get_by_role("button",name="转到 s2").click()
        assert page.locator("#original").inner_text()=="Now it looks good."
        page.locator("#params summary").click()
        page.locator('#layers input[value="exchange"]').uncheck()
        assert "appraisal" not in submit()
        assert page.locator(".band").filter(has_text="负向 → 正向").count()==0
        page.locator('#layers input[value="exchange"]').check()
        page.locator("#source").fill("The frame is not modular.")
        page.locator("#appraisalExample").click()
        mention,=submit()["appraisal"]["mentions"]
        assert (mention["target"]["text"],mention["polarity"],mention["lexicon"])==("frame","negative","user")
        page.locator(".band").filter(has_text="负向 · 鉴赏").first.click()
        assert page.locator("#original mark").all_inner_texts()==["not","modular"]
        with page.expect_download() as download:
            page.locator("#download").click()
        assert json.loads(Path(download.value.path()).read_text("utf8"))["appraisal"]["mentions"]==[mention]
        page.locator("#source").fill("The keyboard and touchpad are reliable but ugly.")
        coordinated=submit()["appraisal"]
        assert len(coordinated["contrasts"])==2
        for target in ("keyboard","touchpad"):
            assert page.locator(".band").filter(has_text=target+" ← reliable").count()==1
        page.locator(".band").filter(has_text="维度并存").first.click()
        page.set_viewport_size({"width":375,"height":812})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert not errors, errors
        print("PASS: automatic shift, cross-sentence jump, filters, custom polarity, negator alignment, export and mobile width.")
        browser.close()


if __name__=="__main__":
    main()
