#!/usr/bin/env python3
"""Pre-deployment checks for Sulabham's latest daily current-affairs edition."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import threading
from datetime import date
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def fail(message: str) -> None:
    raise SystemExit(f"QUALITY GATE FAILED: {message}")


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"Invalid JSON in {path.relative_to(ROOT)}: {exc}")


def check_source() -> tuple[str, dict]:
    required = [
        "index.html", "current.html", "today.html", "CNAME",
        "dp777/index.html", "dp777/data/results.json",
        "dp777/data/charts.json", "cad/index.json",
    ]
    for name in required:
        if not (ROOT / name).is_file():
            fail(f"Required site file is missing: {name}")

    # Validate the two free advanced District Judiciary Polity lessons and their bilingual MCQ banks.
    lesson_files = [
        ("district-court-course/junior-assistant/lesson-01-constitution.html", 20),
        ("district-court-course/junior-assistant/lesson-02-fundamental-rights.html", 20),
    ]
    course_home = (ROOT / "district-court-course/index.html").read_text(encoding="utf-8")
    for lesson_name, minimum_questions in lesson_files:
        lesson_path = ROOT / lesson_name
        if not lesson_path.is_file():
            fail(f"District Court lesson is missing: {lesson_name}")
        lesson_html = lesson_path.read_text(encoding="utf-8")
        if lesson_name.split("/")[-1] not in course_home:
            fail(f"District Court course home does not link to {lesson_name}")
        match = re.search(
            r"<script>const qs=(.*?);let i=0,score=0,done=false,answers=\[\];",
            lesson_html,
            re.S,
        )
        if not match:
            fail(f"Could not locate bilingual question bank in {lesson_name}")
        try:
            questions = json.loads(match.group(1))
        except json.JSONDecodeError as exc:
            fail(f"Invalid question-bank JSON in {lesson_name}: {exc}")
        if not isinstance(questions, list) or len(questions) < minimum_questions:
            fail(f"{lesson_name} must contain at least {minimum_questions} questions")
        for number, question in enumerate(questions, 1):
            if not all(question.get(key) for key in ("q", "te", "e", "teE", "x")):
                fail(f"{lesson_name} question {number} is missing bilingual explanations")
            if not isinstance(question.get("o"), list) or len(question["o"]) != 4:
                fail(f"{lesson_name} question {number} must have four English options")
            if not isinstance(question.get("ot"), list) or len(question["ot"]) != 4:
                fail(f"{lesson_name} question {number} must have four Telugu options")
            if not isinstance(question.get("a"), int) or question["a"] not in range(4):
                fail(f"{lesson_name} question {number} has an invalid answer index")
        scripts = re.findall(r"<script>([\s\S]*?)</script>", lesson_html, re.I)
        if not scripts:
            fail(f"No interactive quiz script found in {lesson_name}")
        for i, body in enumerate(scripts, 1):
            temp = ROOT / f".district-lesson-check-{i}.js"
            try:
                temp.write_text(body, encoding="utf-8")
                result = subprocess.run(["node", "--check", str(temp)], capture_output=True, text=True)
                if result.returncode:
                    fail(f"JavaScript syntax error in {lesson_name} block {i}:\\n{result.stderr}")
            finally:
                temp.unlink(missing_ok=True)
        print(f"Lesson checks passed: {lesson_name}, {len(questions)} bilingual advanced questions.")

    index = load_json(ROOT / "cad/index.json")
    if not isinstance(index, list) or not index:
        fail("cad/index.json must be a non-empty array")
    latest = index[0]
    try:
        date.fromisoformat(latest)
    except Exception:
        fail(f"Latest CAD index entry is not an ISO date: {latest!r}")

    edition_path = ROOT / "cad" / f"{latest}.json"
    if not edition_path.is_file():
        fail(f"Latest indexed edition does not exist: {edition_path.relative_to(ROOT)}")
    edition = load_json(edition_path)
    if edition.get("date") != latest:
        fail("Latest CAD JSON date does not match cad/index.json")
    items = edition.get("items")
    quiz = edition.get("quiz")
    if not isinstance(items, list) or not items:
        fail("Latest edition has no current-affairs items")
    if not isinstance(quiz, list) or len(quiz) != 10:
        fail("Latest edition must contain exactly 10 quiz questions")
    for i, item in enumerate(items, 1):
        title = item.get("title", {})
        if not title.get("en") or not title.get("te"):
            fail(f"Current-affairs item {i} is missing English or Telugu title")
    for i, question in enumerate(quiz, 1):
        if not question.get("q") or not question.get("st"):
            fail(f"Quiz question {i} is missing bilingual question text")
        if not isinstance(question.get("o"), list) or len(question["o"]) != 4:
            fail(f"Quiz question {i} must have four options")
        if not isinstance(question.get("a"), int) or question["a"] not in range(4):
            fail(f"Quiz question {i} has an invalid answer index")

    page = (ROOT / "current.html").read_text(encoding="utf-8")
    if f'"cad/{latest}.json":' not in page:
        fail(f"current.html does not embed latest edition {latest}")
    if "function drawDay()" not in page or 'id="pane"' not in page:
        fail("Current Affairs page is missing its daily renderer or content pane")

    # Parse-check every inline JavaScript block before the browser test.
    blocks = re.findall(r"<script\b([^>]*)>([\s\S]*?)</script\s*>", page, re.I)
    inline = [body for attrs, body in blocks if not re.search(r"\bsrc\s*=", attrs, re.I) and body.strip()]
    if not inline:
        fail("No inline JavaScript found in current.html")
    for i, body in enumerate(inline, 1):
        temp = ROOT / f".sulabham-inline-check-{i}.js"
        try:
            temp.write_text(body, encoding="utf-8")
            result = subprocess.run(["node", "--check", str(temp)], capture_output=True, text=True)
            if result.returncode:
                fail(f"JavaScript syntax error in current.html block {i}:\n{result.stderr}")
        finally:
            temp.unlink(missing_ok=True)

    print(f"Source checks passed: {latest}, {len(items)} bilingual topics, {len(quiz)} quiz questions, {len(inline)} JavaScript block(s).")
    return latest, edition


def check_browser(latest: str, edition: dict) -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        fail("Playwright is not installed; install it before running the browser smoke test")

    class QuietHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(ROOT), **kwargs)

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    errors: list[str] = []
    try:
        url = f"http://127.0.0.1:{server.server_port}/current.html?d={latest}&quality=1"
        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context()
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            response = page.goto(url, wait_until="domcontentloaded", timeout=30000)
            if response is None or response.status != 200:
                fail(f"Current Affairs page returned HTTP {response.status if response else 'no response'}")
            page.locator("#pane .dayh").wait_for(state="visible", timeout=15000)
            pane = page.locator("#pane")
            first_en = edition["items"][0]["title"]["en"]
            if first_en not in pane.inner_text():
                fail("English edition title is not rendered in the page")
            if page.locator("#pane .cats a").count() != len(edition["items"]):
                fail("Rendered topic navigation count does not match the edition data")
            if page.locator("#pane .qq").count() != 10:
                fail("All 10 quiz questions were not rendered")
            if "Loading" in pane.inner_text():
                fail("Loading placeholder remained after page render")

            page.locator('.seg button[data-m="te"]').click()
            page.wait_for_function(
                "(title) => document.querySelector('#pane')?.innerText.includes(title)",
                arg=edition["items"][0]["title"]["te"],
                timeout=10000,
            )
            if "Loading" in pane.inner_text():
                fail("Loading placeholder returned after switching to Telugu")
            if errors:
                fail("Browser JavaScript errors: " + " | ".join(errors))

            # Open both District Court lessons at phone width and exercise the interactive MCQ UI.
            for lesson_name, expected_questions in (
                ("lesson-01-constitution.html", 21),
                ("lesson-02-fundamental-rights.html", 31),
            ):
                lesson_page = context.new_page()
                lesson_page.set_viewport_size({"width": 390, "height": 844})
                lesson_page.on("pageerror", lambda error: errors.append(str(error)))
                lesson_url = f"http://127.0.0.1:{server.server_port}/district-court-course/junior-assistant/{lesson_name}"
                lesson_response = lesson_page.goto(lesson_url, wait_until="domcontentloaded", timeout=30000)
                if lesson_response is None or lesson_response.status != 200:
                    fail(f"District Court lesson returned HTTP {lesson_response.status if lesson_response else 'no response'}: {lesson_name}")
                lesson_page.locator("#qcount").wait_for(state="visible", timeout=10000)
                if lesson_page.locator("#qcount").inner_text() != f"Question 1 of {expected_questions}":
                    fail(f"Question bank count did not render correctly in {lesson_name}")
                if lesson_page.locator("#opts .opt").count() != 4:
                    fail(f"Four answer options did not render in {lesson_name}")
                if not lesson_page.locator("#qtelugu").inner_text().strip():
                    fail(f"Telugu question text is missing in {lesson_name}")
                lesson_page.locator("#opts .opt").first.click()
                lesson_page.locator("#explain.show").wait_for(state="visible", timeout=5000)
                if "తెలుగు వివరణ" not in lesson_page.locator("#explain").inner_text():
                    fail(f"Bilingual answer explanation is missing in {lesson_name}")
                lesson_page.locator("#next").click()
                if lesson_page.locator("#qcount").inner_text() != "Question 2 of " + str(expected_questions):
                    fail(f"Next-question navigation failed in {lesson_name}")
                lesson_page.close()
            if errors:
                fail("Browser JavaScript errors: " + " | ".join(errors))
            print("Browser smoke test passed: Current Affairs English/Telugu and both District Court lesson quizzes render and respond at phone width; no page errors.")
            context.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime", action="store_true", help="also run the Chromium browser smoke test")
    args = parser.parse_args()
    latest, edition = check_source()
    if args.runtime:
        check_browser(latest, edition)
    print("Sulabham quality gate passed.")


if __name__ == "__main__":
    main()
