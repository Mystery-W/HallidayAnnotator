"""Exercise bilingual display, search, persistence and source fidelity in a real browser."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright


def choose(page: Page, language: str) -> None:
    """Switch with the visible native control and wait for the document language."""
    page.locator("[data-language]").select_option(language)
    expect(page.locator("html")).to_have_attribute("lang", "en" if language == "en" else "zh-CN")


def check_workbench(page: Page, base: str) -> None:
    """Changing language must preserve the active evidence, input and exported analysis."""
    page.goto(base)
    expect(page.get_by_role("heading", name="Discourse annotation workbench")).to_be_visible()
    expect(page.locator("#progress")).to_have_text("Analysis complete", timeout=90000)
    utterance = "I argue that you are a fool."
    page.locator("#source").fill(utterance)
    with page.expect_response(lambda r: r.url.endswith("/api/analyze")) as response:
        page.get_by_role("button", name="Run analysis").click()
    document = response.value.json()
    page.locator(".band").filter(has_text="Negative · Judgement · Capacity").click()
    expect(page.locator("#original mark")).to_have_text("fool")
    page.locator("#source").fill(utterance + " Draft edits.")
    choose(page, "zh")
    expect(page.get_by_role("button", name="运行分析")).to_be_visible()
    expect(page.locator("#inspect")).to_contain_text("负向 · 判断 · 能力")
    expect(page.locator("#source")).to_have_value(utterance + " Draft edits.")
    expect(page.locator("#original mark")).to_have_text("fool")
    with page.expect_download() as download:
        page.locator("#download").click()
    assert json.loads(Path(download.value.path()).read_text("utf8")) == document
    page.reload()
    expect(page.locator("h1")).to_have_text("语篇标注工作台")
    expect(page.locator("#progress")).to_have_text("分析完成", timeout=90000)


def check_readers(page: Page, base: str) -> None:
    """Test the family tree, bilingual search, source views and example-tree state."""
    page.goto(base + "framework#H-001")
    expect(page.locator("#inspector h2")).to_have_text("范围：距离")
    before = page.locator("#graph [aria-expanded=true]").count()
    choose(page, "en")
    expect(page.locator("#inspector h2")).to_have_text("Extent: distance")
    expect(page.locator("#inspector")).to_contain_text("Enhancing › Extent")
    assert before == page.locator("#graph [aria-expanded=true]").count()
    page.locator("#query").fill("Appraisal")
    expect(page.locator("#catalog .navlink").first).to_be_visible()
    choose(page, "zh")
    expect(page.locator("#query")).to_have_value("Appraisal")
    choose(page, "en")
    page.goto(base + "framework#f4-24")
    expect(page.locator("#context h2")).to_have_text("Figure 4-24")
    page.goto(base + "reference#luck")
    expect(page.locator("h1")).to_have_text("Annotation trees")
    page.locator("#catalog").click()
    page.locator("#search").fill("Vocative")
    page.locator("button.leaf").filter(has_text=re.compile(r"D-021")).click()
    expect(page.locator("#detail")).to_contain_text("Vocative")
    choose(page, "zh")
    expect(page.locator("#search")).to_have_value("Vocative")
    expect(page.locator("#detail")).to_contain_text("呼语")


def main() -> None:
    """Run against an existing local checkout and its offline knowledge-base page."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8769/")
    parser.add_argument("--browser", type=Path)
    args = parser.parse_args()
    base = args.url.rstrip("/") + "/"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=str(args.browser) if args.browser else None)
        page = browser.new_page(locale="zh-CN", viewport={"width":1140, "height":800})
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        check_workbench(page, base)
        check_readers(page, base)
        offline = browser.new_page()
        offline_path = Path(__file__).resolve().parents[1] / "workbench" / "framework.html"
        offline.goto(offline_path.as_uri() + "#D-021")
        expect(offline.locator("#inspector h2")).to_have_text("Vocative")
        choose(offline, "zh")
        expect(offline.locator("#inspector h2")).to_have_text("呼语")
        assert not errors, errors
        browser.close()
        print("PASS: default English, bilingual navigation, selection, input, export and offline lookup.")


if __name__ == "__main__":
    main()
