"""Exercise the separate chart in Chromium at iPhone viewport size."""
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

previews = Path(sys.argv[1]).resolve()
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.getenv("CV03_CHROMIUM"), args=["--no-sandbox"])
    page = browser.new_page(**playwright.devices["iPhone 13"])
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def assert_cutoff():
        assert page.evaluate("""() => {
            const day = document.getElementById('date').value;
            return document.getElementById('plot').data.every(trace =>
                trace.x.every(time => time <= day));
        }""")

    def select(day):
        page.locator("#date").fill(day)
        page.wait_for_function("(day) => document.querySelector('#detail').textContent.startsWith(day)", arg=day)
        assert_cutoff()

    page.goto((previews / "CTG.html").as_uri())
    page.wait_for_function("document.querySelector('#plot .main-svg')")
    assert page.locator("#date").input_value() == "2023-12-29"
    assert "Theo dõi vượt đỉnh N+4" in page.locator("#detail").inner_text()
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    assert page.locator("#top button").count() == 7
    assert page.locator("#bottom button").count() == 5
    assert page.locator("#trade option").count() == 5
    assert page.locator("#trade").input_value() == "Bộ 4"

    select("2023-12-28")
    assert "Theo dõi vượt đỉnh N+4" not in page.locator("#detail").inner_text()
    page.locator("#next").tap()
    assert page.locator("#date").input_value() == "2023-12-29"
    page.locator("#next").tap()
    assert "Theo dõi vượt đỉnh N+5" in page.locator("#detail").inner_text()
    page.locator("#next").tap()
    assert "Theo dõi vượt đỉnh N+6" in page.locator("#detail").inner_text()
    assert_cutoff()

    for value in ["Bộ 1", "Bộ 2", "Bộ 3", "Bộ 4", "Mua bán sớm"]:
        page.locator("#trade").select_option(value)
        assert_cutoff()
    page.locator("#trade").select_option("Bộ 4")

    def candle_height():
        return page.evaluate("document.getElementById('plot')._fullLayout.yaxis._length")

    initial_height = candle_height()
    for name in ["Khối lượng", "MACD", "RSI14", "OBV", "MOM"]:
        chart = page.locator("#plot")
        height = chart.bounding_box()["height"]
        page.locator("#bottom").get_by_role("button", name=name, exact=True).tap()
        assert round(height - chart.bounding_box()["height"]) == 100
        assert abs(candle_height() - initial_height) < 1
    for name in ["Khối lượng", "MACD", "RSI14", "OBV", "MOM"]:
        page.locator("#bottom").get_by_role("button", name=name, exact=True).tap()

    page.locator("#zoomIn").tap()
    page.locator("#zoomOut").tap()
    page.locator("#speed").select_option("375")
    page.locator("#play").tap()
    page.wait_for_function("document.getElementById('date').value > '2024-01-03'")
    page.locator("#play").tap()
    assert page.locator("#play").inner_text() == "Phát"
    assert_cutoff()

    select("2024-02-22")
    for _ in range(4):
        page.locator("#zoomIn").tap()
    note = page.locator("#plot .annotation").filter(has_text="N+4").last
    note.tap()
    assert page.locator("#detail").inner_text().startswith("2024-02-20")
    assert "Theo dõi vượt đỉnh N+4" in page.locator("#detail").inner_text()
    print("PASS CTG Chromium iPhone viewport: date, 5 trade sets, 5 collapsible panels, fixed candle height, zoom, speed, play/pause, touch annotation, causal cutoff")

    page.goto((previews / "BMP.html").as_uri())
    page.wait_for_function("document.querySelector('#plot .main-svg')")
    select("2023-12-19")
    assert "Gom tiếp" not in page.locator("#detail").inner_text()
    page.locator("#next").tap()
    assert "Gom tiếp" in page.locator("#detail").inner_text()
    select("2024-02-01")
    assert "Gom tiếp" in page.locator("#detail").inner_text()
    assert not errors, errors
    print("PASS BMP Chromium: both reference notes, no early note, no JavaScript page errors")
    browser.close()
