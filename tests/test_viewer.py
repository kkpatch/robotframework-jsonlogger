"""Opens a real log.html in a browser and uses the viewer"""
import ast
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from robot.api import TestSuite

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    raise unittest.SkipTest("playwright is not installed")

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "examples"))
sys.path.insert(0, str(HERE))
import odd  # noqa: E402
from orders import get_orders  # noqa: E402


class Viewer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        run = subprocess.run([sys.executable, "-m", "robot", "-L", "TRACE", "-d", cls.temp.name, str(HERE / "viewer.robot")],
                             capture_output=True, text=True)
        assert run.returncode == 0, run.stdout + run.stderr
        cls.play = sync_playwright().start()
        cls.addClassCleanup(cls.play.stop)
        cls.browser = cls.play.chromium.launch(channel=os.environ.get("BROWSER_CHANNEL", "msedge"))
        cls.addClassCleanup(cls.browser.close)

    def open(self, test, scheme="dark"):
        context = self.browser.new_context(color_scheme=scheme, viewport={"width": 1400, "height": 900})
        self.addCleanup(context.close)
        self.page = context.new_page()
        self.errors = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.goto((Path(self.temp.name) / "log.html").as_uri())
        # Opened the way a person does it, because the log adds messages to the page only then
        self.page.locator(".test", has=self.page.locator(f'.name:text-is("{test}")')).locator(".element-header").first.click()
        self.page.locator(".keyword", has=self.page.locator('.name:text-is("Log Json")')).locator(".element-header").first.click()
        box = self.page.locator(".jsonlog[data-ready]")
        box.wait_for()
        self.addCleanup(lambda: self.assertEqual(self.errors, []))
        return box

    def search_now(self, search, word):
        # Types and presses Enter in one step. With a pause between them, Enter would go to the second result.
        search.evaluate("(e, word) => { e.value = word; e.oninput(); e.onkeydown(new KeyboardEvent('keydown', {key: 'Enter'})); }", word)

    def capture_copy(self):
        self.page.evaluate("navigator.clipboard.writeText = t => { window.copied = t; return Promise.resolve(); }")

    def test_text_and_path(self):
        box = self.open("Viewer")
        expected = json.dumps(get_orders(), indent=2, ensure_ascii=False)
        self.assertEqual("\n".join(box.locator(".jl-row").all_text_contents()), expected)
        box.locator(".jl-row", has_text='"PAID"').first.click()
        self.assertEqual(box.locator(".jl-path").inner_text(), "${json}[data][orders][0][status]")
        self.assertEqual(box.locator(".jl-crumbs").text_content(), "json›data›orders›[0]›status")
        self.capture_copy()
        for name, path in [("Robot", "${json}[data][orders][0][status]"), ("JSONPath", "$.data.orders[0].status"),
                           ("Python", 'json["data"]["orders"][0]["status"]')]:
            box.get_by_label("Path format").select_option(name)
            box.get_by_role("button", name=f"Copy Path as {name}").click()
            self.assertEqual(self.page.evaluate("copied"), path)
        box.get_by_role("button", name="Copy JSON").click()
        self.assertEqual(self.page.evaluate("copied"), expected)
        box.locator(".jl-crumbs button", has_text="orders").click()
        self.assertEqual(box.locator(".jl-on").text_content().strip(), '"orders": [')

    def test_copy_buttons_say_copied(self):
        box = self.open("Viewer")
        self.capture_copy()
        for name in ("Copy JSON", "Copy Path as Robot"):
            box.get_by_role("button", name=name).click()
            box.get_by_role("button", name="Copied!", exact=True).wait_for()
            box.get_by_role("button", name=name).wait_for()
            self.assertEqual(box.get_by_role("button", name="Copied!").count(), 0)

    def test_search(self):
        box = self.open("Viewer")
        total = json.dumps(get_orders()).count("SHIPPED")
        search, count = box.locator("input"), box.locator(".jl-count")
        search.fill("shipped")
        box.get_by_text(f"1/{total}").wait_for()
        before = self.page.evaluate("scrollY")
        search.press("Shift+Enter")
        self.assertEqual(count.inner_text(), f"{total}/{total}")
        self.assertEqual(box.locator("mark.jl-now").count(), 1)
        visible = box.locator("mark.jl-now").evaluate(
            "m => { const a = m.getBoundingClientRect(), b = m.closest('.jl-code').getBoundingClientRect(); return a.top >= b.top && a.bottom <= b.bottom }")
        self.assertTrue(visible)
        self.assertEqual(self.page.evaluate("scrollY"), before)
        search.press("Enter")
        self.assertEqual(count.inner_text(), f"1/{total}")
        search.fill("(nothing[")
        box.get_by_text("No Result").wait_for()
        self.assertEqual(box.locator("mark").count(), 0)

    def test_search_in_keys_or_values(self):
        box = self.open("Viewer")
        search, scope, count = box.locator("input"), box.get_by_label("Search in"), box.locator(".jl-count")
        for word, keys, values in [("name", 70, 0), ("customer", 20, 10), ("[", 0, 0), ('"status"', 11, 0), ("PAID", 0, 4)]:
            scope.select_option("All")
            self.search_now(search, word)
            for name, expected in (("Keys", keys), ("Values", values)):
                with self.subTest(word=word, scope=name):
                    scope.select_option(name)
                    self.assertEqual(count.inner_text(), f"1/{expected}" if expected else "No Result")

    def test_search_with_regex(self):
        box = self.open("Viewer")
        search, count, regex = box.locator("input"), box.locator(".jl-count"), box.locator(".jl-regex")
        self.search_now(search, "null|qq")
        self.assertEqual(count.inner_text(), "No Result")
        regex.click()
        self.assertEqual(count.inner_text(), "1/60")
        box.get_by_label("Search in").select_option("Values")
        for word, expected in [(r'^"ORD-.*0[1-3]"$', "1/3"), ("(", "Invalid regex"), ("z*", "No Result"), ("^200$", "1/1")]:
            with self.subTest(word):
                self.search_now(search, word)
                self.assertEqual(count.inner_text(), expected)
                self.assertEqual(box.locator("mark").count() > 0, "/" in expected)
        regex.click()
        self.assertEqual(count.inner_text(), "No Result")

    def test_fold(self):
        box = self.open("Viewer")
        shown = box.locator(".jl-row:visible")
        total = shown.count()
        orders = box.locator(".jl-row", has_text='"orders"')
        orders.locator(".jl-arrow").click()
        self.assertEqual(shown.count(), 10)
        more = orders.locator("> span").evaluate("e => getComputedStyle(e, '::after').content")
        self.assertEqual(more, '" 10 items ]"')
        orders.locator(".jl-arrow").click()
        self.assertEqual(shown.count(), total)
        # Inner folds stay folded when the outer one is opened again
        customer = box.locator(".jl-row", has_text='"customer":').first
        customer.locator(".jl-arrow").click()
        partly = shown.count()
        self.assertEqual(partly, total - 11)
        orders.locator(".jl-arrow").click()
        orders.locator(".jl-arrow").click()
        self.assertEqual(shown.count(), partly)
        box.get_by_role("button", name="Unfold All").click()
        self.assertEqual(shown.count(), total)
        box.get_by_role("button", name="Fold All", exact=True).click()
        self.assertEqual(shown.count(), 5)
        # A search result in a folded part is unfolded, and nothing else
        box.locator("input").fill("ORD-2026-000002")
        box.get_by_text("1/1").wait_for()
        self.assertTrue(box.locator("mark").is_visible())
        self.assertLess(shown.count(), 30)
        box.get_by_role("button", name="Unfold All").click()
        self.assertEqual(shown.count(), total)

    def test_copy_value(self):
        box = self.open("Viewer")
        self.capture_copy()
        order = get_orders()["data"]["orders"][0]
        rows = box.locator(".jl-row")
        customer = json.dumps(order["customer"], indent=2, ensure_ascii=False)
        for row, expected in [(rows.nth(22), "PAID"), (rows.nth(3), "200"), (rows.nth(15), "true"), (rows.nth(10), customer), (rows.nth(21), customer)]:
            row.click()
            box.get_by_role("button", name="Copy Value").click()
            self.assertEqual(self.page.evaluate("copied"), expected)
            box.get_by_role("button", name="Copy Value").wait_for()

    def test_title(self):
        self.assertEqual(self.open("Viewer").locator(".jl-title").inner_text(), "JSON")
        box = self.open("Titled")
        self.assertEqual(box.locator(".jl-title").inner_text(), 'A <b> & "c"')
        self.assertEqual(box.locator(".jl-path").inner_text(), "${json}")

    def test_masked(self):
        box = self.open("Masked")
        self.assertIn('"password": "***"', box.text_content())
        self.assertIn("4 lines, 2 masked", box.text_content())
        self.assertNotIn("SECRETVAL", box.text_content())
        self.assertNotIn("masked", self.open("Viewer").locator(".jl-bar").first.text_content())

    def test_buttons(self):
        box = self.open("Viewer")
        box.get_by_role("button", name="Guides").click()
        self.assertEqual(box.locator(".jl-guides").count(), 0)
        box.get_by_role("button", name="Scroll").click()
        self.assertEqual(box.locator(".jl-wrap").count(), 1)

    def test_theme_follows_the_log(self):
        color = "e => getComputedStyle(e).backgroundColor"
        dark, light = "rgb(30, 30, 30)", "rgb(255, 255, 255)"
        for scheme, colors in [("dark", (dark, light)), ("light", (light, dark))]:
            with self.subTest(scheme):
                box = self.open("Viewer", scheme)
                self.assertEqual(box.evaluate(color), colors[0])
                if self.page.locator("body[data-theme]").count():
                    self.page.evaluate("document.querySelector('#theme-toggle').click()")
                    self.assertEqual(box.evaluate(color), colors[1])

    def test_odd_keys_work_in_robot(self):
        box = self.open("Odd Keys")
        box.locator(".jl-row", has_text="7").click()
        path = box.locator(".jl-path").inner_text()
        # Written to a file, so that the path goes through Robot's own parser
        source = Path(self.temp.name) / "path.robot"
        source.write_text(f"*** Settings ***\nLibrary    {(HERE / 'odd.py').as_posix()}\n*** Test Cases ***\nT\n"
                          f"    ${{odd}} =    Get Odd Keys\n    Should Be Equal As Integers    {path}    7\n", encoding="utf-8")
        test = TestSuite.from_file_system(source).run(output=None, stdout=None).suite.tests[0]
        self.assertEqual(test.status, "PASS", f"{path}: {test.message}")

    def test_hostile_keys_cannot_change_the_test(self):
        # Pasting a copied path must never add lines or run anything, whatever the JSON contains
        keys = list(odd.get_hostile_keys())
        self.open("Hostile Keys")
        paths = {}
        for name in ("Robot", "Python"):
            self.page.locator(".jsonlog select[aria-label='Path format']").select_option(name)
            paths[name] = self.page.evaluate("[...document.querySelectorAll('.jl-row')].slice(1, -1)"
                                             ".map(r => { r.click(); return document.querySelector('.jl-path').textContent })")
            self.assertEqual(len(paths[name]), len(keys))
        source = Path(self.temp.name) / "hostile.robot"
        source.write_text(f"*** Settings ***\nLibrary    {(HERE / 'odd.py').as_posix()}\n*** Test Cases ***\n" + "".join(
            f"T{n}\n    ${{d}} =    Get Hostile Keys\n    Should Be Equal As Integers    {path}    {n}\n" for n, path in enumerate(paths["Robot"])),
            encoding="utf-8")
        suite = TestSuite.from_file_system(source)
        self.assertEqual([(t.name, len(t.body)) for t in suite.tests], [(f"T{n}", 2) for n in range(len(keys))])
        with open(os.devnull, "w", encoding="utf-8") as quiet:
            tests = suite.run(output=None, stdout=quiet, stderr=quiet).suite.tests
        self.assertEqual([(ascii(keys[n]), t.message) for n, t in enumerate(tests) if not t.passed], [])
        for key, path in zip(keys, paths["Python"]):
            self.assertEqual(ast.literal_eval(path[2:-1]), key)

    def test_hostile_html_is_only_text(self):
        box = self.open("Hostile HTML")
        for row in box.locator(".jl-row").all():
            row.click()
        box.locator("input").fill("img")
        box.get_by_text("1/", exact=False).first.wait_for()
        self.assertIsNone(self.page.evaluate("window.pwned || ({}).polluted || null"))
        self.assertEqual(box.locator("img, svg, script").count(), 0)

    def test_string_values(self):
        box = self.open("String Values")
        rows = box.locator(".jl-row")
        self.assertEqual(rows.count(), 10)
        rows.nth(8).click()
        self.assertEqual(box.locator(".jl-path").inner_text(), "${tricky}[7]")
        rows.nth(9).click()
        self.assertEqual(box.locator(".jl-path").inner_text(), "${tricky}")
        self.assertEqual(box.locator("b", has_text="hi").count(), 0)

    def test_name_of_a_string_variable(self):
        box = self.open("JSON String Variable")
        box.locator(".jl-row").nth(1).click()
        self.assertEqual(box.locator(".jl-path").inner_text(), "${body_text}[code]")

    def test_long_lines_can_be_scrolled_to_the_end(self):
        box = self.open("Long Lines")
        code = box.locator(".jl-code")
        box.locator("input").fill("the end")
        for expected in ("1/2", "2/2"):
            box.get_by_text(expected).wait_for()
            inside = box.locator("mark.jl-now").evaluate(
                "m => { const a = m.getBoundingClientRect(), b = m.closest('.jl-block').getBoundingClientRect(), c = m.closest('.jl-code').getBoundingClientRect();"
                " return a.right <= b.right && a.right <= c.right && a.left >= c.left && a.top >= c.top && a.bottom <= c.bottom }")
            self.assertTrue(inside, expected)
            box.locator("input").press("Enter")
        height = code.evaluate("e => e.scrollHeight")
        self.assertAlmostEqual(height, box.locator(".jl-row").count() * 18, delta=20)
        box.get_by_role("button", name="Fold All", exact=True).click()
        # The browser may need a few frames to update the height
        self.page.wait_for_function("document.querySelector('.jl-code').scrollHeight < 200", timeout=5000)

    def test_real_clipboard(self):
        # Uses the clipboard of the computer, so what was on it is put back
        for secure in (True, False):
            with self.subTest(secure=secure):
                box = self.open("Viewer")
                self.page.context.grant_permissions(["clipboard-read", "clipboard-write"])
                old = self.page.evaluate("navigator.clipboard.readText().catch(() => '')")
                try:
                    if not secure:
                        # What a log opened over http sees
                        self.page.evaluate("Object.defineProperty(window, 'isSecureContext', {value: false})")
                    box.locator(".jl-row", has_text='"PAID"').first.click()
                    for name, expected in [("Copy JSON", json.dumps(get_orders(), indent=2, ensure_ascii=False)),
                                           ("Copy Path as Robot", "${json}[data][orders][0][status]"), ("Copy Value", "PAID")]:
                        box.get_by_role("button", name=name).click()
                        box.get_by_role("button", name="Copied!", exact=True).wait_for()
                        self.assertEqual(self.page.evaluate("navigator.clipboard.readText()").replace("\r\n", "\n"), expected)
                        box.get_by_role("button", name=name).wait_for()
                finally:
                    self.page.evaluate("t => navigator.clipboard.writeText(t)", old)

    def test_large(self):
        start = time.time()
        box = self.open("Large")
        self.assertGreater(box.locator(".jl-row").count(), 30000)
        box.locator("input").fill("e")
        self.page.wait_for_function("document.querySelector('.jl-count').textContent.startsWith('1/')")
        print(f"large JSON opened and searched in {time.time() - start:.1f}s")


if __name__ == "__main__":
    unittest.main()
