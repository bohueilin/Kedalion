"""Browser checks using an existing local Playwright/Chromium installation."""

import re
import shutil
import tempfile
import unittest
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


ROOT = Path(__file__).resolve().parents[3]
SITE = ROOT / "docs/design/prototype"


@unittest.skipIf(sync_playwright is None, "local browser verification uses cached Playwright")
class OfflinePrototype(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(
            headless=True,
            args=[
                "--disable-background-networking",
                "--disable-component-update",
                "--disable-domain-reliability",
                "--disable-sync",
                "--disable-media-router",
            ],
        )

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def page(self, width=1280, javascript=True):
        context = self.browser.new_context(
            offline=True,
            viewport={"width": width, "height": 850},
            java_script_enabled=javascript,
        )
        self.addCleanup(context.close)
        page = context.new_page()
        network = []
        page.on(
            "request",
            lambda req: (
                network.append(req.url) if req.url.startswith(("http:", "https:")) else None
            ),
        )
        self.addCleanup(self.assertEqual, network, [])
        return page

    def test_live_replay_on_file_url_and_mobile(self):
        for width in (360, 375, 1280):
            with self.subTest(width=width):
                page = self.page(width=width)
                page.goto((SITE / "index.html").as_uri())
                page.wait_for_selector("html[data-integrity=verified]")
                if width < 640:
                    bottom = page.locator("#lab .costs").evaluate(
                        "e => e.getBoundingClientRect().bottom"
                    )
                    self.assertLessEqual(
                        bottom, 812, "paired codec costs must be early on the phone"
                    )
                page.locator('[data-open="B"]').click()
                self.assertIn("27924", page.locator("#cohort-badge").inner_text())
                if width < 640:
                    mobile = page.locator(".mobile-plot")
                    self.assertEqual(mobile.locator("svg circle").count(), 1)
                    self.assertEqual(mobile.locator("svg polygon").count(), 1)
                page.locator('nav a[href="#lab"]').click()
                page.locator('[data-open="A"]').click()
                page.wait_for_selector("#replay.active")
                self.assertIn("78.59", page.locator("#tick-table").inner_text())
                page.locator(".skip").focus()
                page.keyboard.press("Enter")
                self.assertTrue(
                    page.locator("#replay-title").evaluate("e => e === document.activeElement")
                )
                for key in ("missing", "blank", "swap", "clean"):
                    page.select_option("#family", key)
                    if key == "missing":
                        self.assertIn(
                            "Observation absent", page.locator("#tick-table").inner_text()
                        )
                    if key == "blank":
                        self.assertIn(
                            "constant gray 20", page.locator("#card-description").inner_text()
                        )
                page.locator("#slot").focus()
                page.keyboard.press("ArrowRight")
                self.assertIn("Slot 2", page.locator("#tick-heading").inner_text())
                page.locator("[data-slot='31']").click()
                self.assertIn("Slot 31", page.locator("#tick-heading").inner_text())
                page.locator("#read-tick").click()
                self.assertIn("31", page.locator("#spoken").text_content())
                for name in ("lab", "queue", "replay", "questions", "trace", "readiness"):
                    page.locator(f'nav a[href="#{name}"]').click()
                    page.wait_for_selector(f"#{name}:visible", timeout=3000)
                    self.assertTrue(page.locator(f"#{name}").is_visible())
                    self.assertLessEqual(
                        page.evaluate("document.documentElement.scrollWidth"), width
                    )
                page.close()

    def test_corrupt_extract_hides_every_curve_and_preserves_pinned_findings(self):
        for source in (SITE / "index.html", SITE.parent / "exhibit/inspect.html"):
            with self.subTest(page=source.name), tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp) / source.name
                inspect = source.name == "inspect.html"
                for asset in ("site.css", "replay.js"):
                    shutil.copy(source.parent / asset, tmp)
                if inspect:
                    shutil.copy(source.parent / "editorial.css", tmp)
                page_html = source.read_text()
                corrupt, hits = re.subn(
                    r'(<script id="study-data" type="application/json">)(\s*\{)',
                    r"\1 \2",
                    page_html,
                )
                self.assertEqual(hits, 1)
                target.write_text(corrupt)
                page = self.page()
                page.goto(target.as_uri())
                page.wait_for_selector("html[data-integrity=failed]")
                reason = (
                    "The trace does not match its recorded digest" if inspect else "Study extract"
                )
                self.assertIn(reason, page.locator("#trace-failure").inner_text())
                self.assertEqual(page.locator("[data-curve]").count(), 0)
                if inspect:
                    self.assertTrue(page.locator("#lab .result-scope").is_visible())
                    self.assertFalse(page.locator(".coverage-panel").first.is_visible())
                else:
                    self.assertTrue(page.locator(".coverage-panel").first.is_visible())
                self.assertEqual(page.locator("#slot:disabled").count(), 1)

    def test_queue_extract_is_verified_independently_from_card_study(self):
        for source in (SITE / "index.html", SITE.parent / "exhibit/inspect.html"):
            with self.subTest(page=source.name), tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp) / source.name
                inspect = source.name == "inspect.html"
                for asset in ("site.css", "replay.js"):
                    shutil.copy(source.parent / asset, tmp)
                if inspect:
                    shutil.copy(source.parent / "editorial.css", tmp)
                html = source.read_text()
                marker = '<script id="queue-data" type="application/json">'
                self.assertIn(marker, html)
                target.write_text(html.replace(marker, marker + " "))
                page = self.page()
                page.goto(target.as_uri() + "#queue")
                page.wait_for_selector("#queue-failure:visible")
                self.assertFalse(page.locator("#queue-evidence").is_visible())
                page.goto(target.as_uri() + "#replay")
                page.wait_for_selector("html[data-integrity=verified]")
                if inspect:
                    page.locator("#next").click()  # Inspect starts at slot 0.
                self.assertIn("78.59", page.locator("#tick-table").inner_text())

    def test_queue_table_and_tick_remain_readable_on_phone(self):
        for javascript in (False, True):
            page = self.page(width=360, javascript=javascript)
            page.goto((SITE / "index.html").as_uri())
            page.locator('#lab a[href="#queue"]').click(timeout=1500)
            page.wait_for_selector("#queue-title:visible")
            self.assertIn("0.560408", page.locator("#queue-evidence").inner_text())
            self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 360)
            page.close()

    def test_each_inspect_scope_and_first_result_fit_first_phone_screen(self):
        results = {
            "lab": ".coverage-pair",
            "queue": ".queue-outcomes",
            "replay": "#card-description",
            "questions": ".coverage-pair",
            "trace": ".source-cards article dd",
            "readiness": ".ladder li",
        }
        for javascript in (True, False):
            for view, result in results.items():
                with self.subTest(javascript=javascript, view=view):
                    page = self.page(width=375, javascript=javascript)
                    page.goto((ROOT / "docs/design/exhibit/inspect.html").as_uri() + "#" + view)
                    if javascript:
                        page.wait_for_selector("html[data-integrity=verified]")
                    for selector in (".result-scope", result):
                        box = page.locator(f"#{view} {selector}").first.bounding_box()
                        self.assertIsNotNone(box, selector)
                        self.assertGreater(box["height"], 0, selector)
                        self.assertGreaterEqual(box["y"], 0, selector)
                        self.assertLessEqual(box["y"] + box["height"], 850, selector)
                    page.close()

    def test_corrupt_plate_identifies_the_failing_asset(self):
        for source in (SITE / "index.html", SITE.parent / "exhibit/inspect.html"):
            with self.subTest(page=source.name), tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp) / source.name
                for asset in ("site.css", "replay.js"):
                    shutil.copy(source.parent / asset, tmp)
                if source.name == "inspect.html":
                    shutil.copy(source.parent / "editorial.css", tmp)
                html = source.read_text()
                edited, count = re.subn(
                    r'(<source [^>]*?data-sha=")[0-9a-f]{64}', r"\g<1>" + "0" * 64, html
                )
                self.assertEqual(count, 1)
                target.write_text(edited)
                page = self.page()
                page.goto(target.as_uri())
                page.wait_for_selector("html[data-integrity=failed]")
                self.assertIn("Mobile figure", page.locator("#trace-failure").inner_text())
                self.assertEqual(page.locator("[data-curve]").count(), 0)

    def test_no_javascript_initial_replay_tables_and_mobile(self):
        page = self.page(width=360, javascript=False)
        page.goto((SITE / "index.html").as_uri() + "#replay")
        for body in ("#tick-table", "#cohort-table", "#static-frame", "#readiness"):
            self.assertTrue(page.locator(body).is_visible())
        self.assertIn("78.59", page.locator("#tick-table").inner_text())
        self.assertIn("27884", page.locator("#cohort-badge").inner_text())
        self.assertFalse(page.locator('[data-open="B"]').is_visible())
        self.assertEqual(page.locator(".mobile-plot svg circle").count(), 1)
        self.assertEqual(page.locator(".mobile-plot svg polygon").count(), 1)
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 360)


if __name__ == "__main__":
    unittest.main()
