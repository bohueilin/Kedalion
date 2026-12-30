"""Browser checks using an existing local Playwright/Chromium installation."""

import re
import shutil
import tempfile
import unittest
import zlib
from pathlib import Path
from urllib.parse import quote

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
                for asset in [*source.parent.glob("*.css"), *source.parent.glob("*.js")]:
                    shutil.copy(asset, tmp)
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
                for asset in [*source.parent.glob("*.css"), *source.parent.glob("*.js")]:
                    shutil.copy(asset, tmp)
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
                shown = "343.20" if inspect else "78.59"  # Each page opens at its own step.
                self.assertIn(shown, page.locator("#replay").inner_text())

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
            "questions": ".figure-header + p",
            "trace": ".source-cards article dd",
            "readiness": ".ladder li",
        }
        needs_script = dict.fromkeys(("replay", "questions"), "noscript .failure")
        for javascript in (True, False):
            for view, result in (results if javascript else results | needs_script).items():
                with self.subTest(javascript=javascript, view=view):
                    page = self.page(width=375, javascript=javascript)
                    page.goto((ROOT / "docs/design/exhibit/inspect.html").as_uri() + "#" + view)
                    group = page.locator(f"#{view} > .group > summary")
                    if javascript:
                        page.wait_for_selector("html[data-integrity=verified]")
                    elif group.count():
                        group.click()  # Only the script opens the group that a link names.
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
                for asset in (*source.parent.glob("*.css"), source.parent / "replay.js"):
                    shutil.copy(asset, tmp)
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

    def test_home_lets_go_and_starts_a_message(self):
        page = self.page()
        page.goto((SITE.parent / "exhibit/index.html").as_uri())
        picture = page.locator(".hero canvas")
        self.assertIn("looks as if it has closed", picture.get_attribute("aria-label"))
        place = page.get_by_role("button", name="Let go").bounding_box()
        page.get_by_role("button", name="Let go").click()
        again = page.get_by_role("button", name="Try once more")
        again.wait_for()
        moved = [again.bounding_box()[side] - place[side] for side in ("x", "y")]
        self.assertEqual(moved, [0, 0])  # A second press at the same spot lands on it.
        page.locator("#view").fill("0")  # Back to the front view, where it had looked like a grip.
        self.assertIn("closed on the air", picture.get_attribute("aria-label"))
        page.get_by_role("button", name="I build grippers.").click()
        self.assertIn("I build grippers.", page.locator("#letter").inner_text())

    def test_words_can_be_read_wherever_scrolling_stops(self):
        page = self.page()
        page.goto((SITE.parent / "exhibit/index.html").as_uri())
        for name, percents in (("hero", (30, 42, 46, 60)), ("ball", (70, 75, 78, 85))):
            section = page.locator("." + name)
            for percent in percents:
                section.evaluate(
                    """(section, percent) => {
                        const top = section.getBoundingClientRect().top + scrollY;
                        const length = section.offsetHeight - innerHeight;
                        scrollTo({ top: top + (length * percent) / 100, behavior: "instant" });
                    }""",
                    percent,
                )
                page.wait_for_timeout(1500)  # Day breaks in 0.9 seconds.
                # One pixel of the drawing, clear of the words. Its color follows a filter byte.
                png = page.screenshot(clip={"x": 8, "y": 840, "width": 1, "height": 1})
                pixel = zlib.decompressobj().decompress(png.split(b"IDAT")[1][:-8])[1:4]
                dark_words = section.evaluate("section => section.classList.contains('day')")
                with self.subTest(section=name, percent=percent):
                    self.assertTrue(min(pixel) > 180 if dark_words else max(pixel) < 60, [*pixel])

    def test_a_phone_turned_sideways_goes_back_to_the_start(self):
        page = self.page(width=390)
        page.goto((SITE.parent / "exhibit/index.html").as_uri())
        page.evaluate("scrollTo({ top: 330, behavior: 'instant' })")
        page.locator(".hero.day").wait_for()
        page.set_viewport_size({"width": 844, "height": 390})
        page.locator(".hero:not(.day)").wait_for()
        self.assertIn("one camera and one button", page.locator("#deck").inner_text())

    def test_choosing_a_camera_starts_paused_clocks_again(self):
        page = self.page()
        page.goto((SITE.parent / "exhibit/index.html").as_uri())
        page.locator("#cameras").scroll_into_view_if_needed()
        page.get_by_role("button", name="Pause").click()
        page.locator(".feeds button").first.click()
        clock = page.locator(".clock").first
        before = clock.inner_text()
        page.wait_for_timeout(400)
        self.assertNotEqual(clock.inner_text(), before)

    def test_the_card_is_on_screen_when_the_keyboard_reaches_it(self):
        page = self.page(width=390)
        page.goto((SITE.parent / "exhibit/index.html").as_uri())
        link = page.get_by_role("link", name="Email me")
        link.focus()  # From the top of the page, as the Tab key or a screen reader may.
        page.wait_for_timeout(2000)  # The card needs at most 1.5 seconds to slide in.
        box = link.bounding_box()
        self.assertTrue(0 < box["x"] < 390 - box["width"], box)
        self.assertTrue(80 < box["y"] < 850 - box["height"], box)

    def test_the_hand_stays_open_after_a_tap_on_the_card(self):
        context = self.browser.new_context(
            offline=True, viewport={"width": 390, "height": 850}, has_touch=True
        )
        self.addCleanup(context.close)
        page = context.new_page()
        page.goto((SITE.parent / "exhibit/index.html").as_uri())
        page.locator("#card").evaluate("e => e.scrollIntoView({ block: 'center' })")
        page.wait_for_timeout(2500)  # The page glides there, and the card slides in.
        card = page.locator("#card").bounding_box()
        jaws = {
            "x": 310,
            "y": 300,
            "width": 80,
            "height": 330,
        }  # Only the hand shows beside the card.
        closed = page.screenshot(clip=jaws)
        page.touchscreen.tap(card["x"] + 40, card["y"] + 40)
        page.wait_for_timeout(1000)  # The jaws need 0.42 seconds.
        self.assertFalse(page.screenshot(clip=jaws) == closed)

    def test_the_one_plot_on_a_phone_says_which_arm_is_which(self):
        page = self.page(width=390)
        page.goto((SITE.parent / "exhibit/inspect.html").as_uri() + "#replay")
        page.wait_for_selector("html[data-integrity=verified]")
        names = page.locator(".mobile-plot .plot-title").inner_text()
        self.assertIn("○ Without the check", names)  # The marks at the ends of the two paths.
        self.assertIn("▲ With the check", names)
        self.assertIn("Seen from the side, 720 mm across.", page.locator("#plots").inner_text())

    def test_the_list_of_findings_reads_across_and_goes_down_on_a_phone(self):
        for width, side in ((1280, "y"), (390, "x")):
            page = self.page(width=width)
            page.goto((SITE.parent / "exhibit/findings.html").as_uri())
            first, second = (page.locator(".jump li").nth(n).bounding_box() for n in (0, 1))
            self.assertEqual(first[side], second[side], width)

    def test_a_print_leaves_out_words_about_the_slider(self):
        page = self.page()
        page.goto((SITE.parent / "exhibit/how.html").as_uri())
        page.emulate_media(media="print")
        self.assertFalse(page.get_by_text("Move the slider to walk").is_visible())

    def test_the_still_picture_of_the_bench_fills_a_wide_screen(self):
        page = self.page(width=1440, javascript=False)
        page.goto((SITE.parent / "exhibit/rig.html").as_uri())
        self.assertEqual(page.locator(".stage img").bounding_box()["width"], 1440)

    def test_an_email_opens_with_the_words_the_reader_pressed(self):
        page = self.page()
        page.goto((SITE.parent / "exhibit/index.html").as_uri())
        page.get_by_role("button", name="I build grippers.").click()
        page.get_by_role("button", name="I think something here is wrong.").click()
        link = page.get_by_role("link", name="Email these words").get_attribute("href")
        letter = quote("Hello Bo-Huei. I build grippers. I think something here is wrong.")
        self.assertEqual(
            link, f"mailto:bohueilin@originphysicalai.com?subject=About%20Kedalion&body={letter}"
        )

    def test_the_next_step_is_on_screen_after_a_press(self):
        page = self.page()
        page.goto((SITE.parent / "exhibit/index.html").as_uri())
        page.get_by_role("button", name="I build grippers.").click()
        page.evaluate("document.onclick = () => false")  # No mail program opens during a test.
        for press, step in (
            ("Email these words", "No email opened?"),
            ("Copy these words", "LinkedIn"),
        ):
            with self.subTest(press=press):
                page.get_by_text(press, exact=True).click()
                page.wait_for_timeout(1000)  # The page glides to the answer.
                answer = page.locator("#copied")
                self.assertIn(step, answer.inner_text())
                box = answer.bounding_box()
                self.assertLess(box["y"] + box["height"], 850, box)
        answer.get_by_text(
            "bohueilin@originphysicalai.com"
        ).click()  # One press picks up the whole address.
        self.assertEqual(
            page.evaluate("getSelection().toString()"), "bohueilin@originphysicalai.com"
        )

    def test_words_enlarged_on_the_open_page_do_not_cover_the_note_under_the_card(self):
        page = self.page(width=390)
        page.goto((SITE.parent / "exhibit/index.html").as_uri())
        page.wait_for_function("card.style.width")  # The card has been drawn.
        page.evaluate("card.firstElementChild.style.fontSize = '30px'")
        page.wait_for_timeout(500)
        buttons, note = (page.locator(part).bounding_box() for part in (".ways", ".hint"))
        self.assertLess(buttons["y"] + buttons["height"], note["y"])

    def test_the_red_for_enlarged_words_does_not_show_under_normal_words(self):
        for javascript, height in ((True, 850), (False, 240)):
            with self.subTest(javascript=javascript):
                page = self.page(javascript=javascript)
                page.emulate_media(reduced_motion="reduce")  # The card is there at once.
                page.set_viewport_size({"width": 375, "height": height})
                page.goto((SITE.parent / "exhibit/index.html").as_uri())
                page.locator(".hint").evaluate("e => e.scrollIntoView({ block: 'end' })")
                page.wait_for_timeout(500)
                words = page.locator("#card > div")
                box = words.bounding_box()
                bottom = round(box["y"] + box["height"])
                edge = {"x": 0, "y": bottom - 5, "width": 375, "height": 10}
                shown = page.screenshot(clip=edge)
                words.evaluate("e => (e.style.background = 'none')")
                self.assertTrue(page.screenshot(clip=edge) == shown)

    def test_the_card_comes_in_before_a_phone_shows_an_empty_place(self):
        for width, height in ((390, 850), (850, 390)):  # The second phone is turned after opening.
            with self.subTest(width=width):
                page = self.page()
                page.set_viewport_size({"width": width, "height": height})
                page.goto((SITE.parent / "exhibit/how.html").as_uri())
                page.set_viewport_size({"width": 390, "height": 850})
                page.evaluate(
                    "scrollTo({ behavior: 'instant', top: document.querySelector('.reach')"
                    ".getBoundingClientRect().top - innerHeight * 0.75 })"
                )
                page.wait_for_timeout(2000)  # The card needs at most 1.5 seconds to slide in.
                box = page.locator("#card").bounding_box()
                self.assertLess(box["x"] + box["width"], 390, box)

    def test_a_running_slider_stops_when_pressed(self):
        for name, button, slider in (("how", "#play", "#time"), ("inspect", "#run", "#slot")):
            with self.subTest(page=name):
                page = self.page()
                page.goto((SITE.parent / f"exhibit/{name}.html").as_uri() + "#replay")
                page.locator(button).click()
                page.wait_for_timeout(400)
                page.locator(slider).dispatch_event("pointerdown")  # A press changes no value.
                held = page.locator(slider).input_value()
                page.wait_for_timeout(400)
                self.assertEqual(page.locator(slider).input_value(), held)

    def test_a_double_click_on_a_link_presses_nothing_else(self):
        page = self.page()
        page.goto((SITE.parent / "exhibit/roadmap.html").as_uri())
        opened = page.evaluate("""() => {
            document.querySelector('main a[href="#step-30"]').click();
            const section = document.querySelector("main details:not([open])");
            section.firstElementChild.click();  // The glide may have brought it here.
            return section.open;
        }""")
        self.assertFalse(opened)

    def test_home_shows_stills_when_a_script_is_missing(self):
        for name in ("parts.js", "stage.js", "site.js"):
            page = self.page()
            page.route(f"**/{name}", lambda route: route.abort())
            page.goto((SITE.parent / "exhibit/index.html").as_uri())
            self.assertTrue(page.locator(".stills img").first.is_visible(), name)
            if name != "site.js":  # That file also starts the message.
                page.get_by_role("button", name="I build grippers.").click()
                self.assertIn("I build grippers.", page.locator("#letter").inner_text())

    def test_a_reload_keeps_the_place_on_the_replay_page(self):
        page = self.page(width=390)
        page.goto((SITE.parent / "exhibit/inspect.html").as_uri() + "#replay")
        page.wait_for_timeout(1500)
        page.evaluate("scrollBy({ top: 700, behavior: 'instant' })")
        before = page.evaluate("scrollY")
        page.reload()
        page.wait_for_timeout(1500)
        self.assertAlmostEqual(page.evaluate("scrollY"), before, delta=40)

    def test_a_busy_server_or_a_missing_list_is_not_a_changed_file(self):
        context = self.browser.new_context()
        self.addCleanup(context.close)
        page = context.new_page()
        base = "http://localhost/"  # Answered from the folder below, so nothing reaches a network.
        page.route(
            "**/*",
            lambda route: route.fulfill(
                path=SITE.parent / "exhibit" / route.request.url.removeprefix(base)
            ),
        )
        page.goto(base + "trust.html")
        for name, answer in (
            ("stage.js", lambda route: route.fulfill(status=503)),
            ("SHA256SUMS", lambda route: route.fulfill(status=404)),
        ):
            page.route(f"**/{name}", answer)
            page.get_by_role("button", name="Check").click()
            page.get_by_text("The browser couldn’t read the files.").wait_for()
            page.unroute(f"**/{name}")
        self.assertEqual(page.locator("#files .same").count(), 0)  # The first round's circles.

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
