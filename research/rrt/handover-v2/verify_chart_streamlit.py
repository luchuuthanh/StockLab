"""Exercise the dashboard route with the authorized historical data fixture."""
import json
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

repo = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(repo))
raw = Path(sys.argv[1]).resolve()
app = AppTest.from_string(f"""
from datetime import date
from pathlib import Path
import pandas as pd
import stock_dashboard as dashboard

raw = Path({str(raw)!r})
dashboard.vietnam_market_date = lambda: date(2026, 12, 2)
def quotes(symbol, start, end, interval="1D"):
    bars = pd.read_csv(raw / f"{{symbol}}-raw.csv", parse_dates=["date"])
    return bars.loc[bars.date.between(start, end)], "fixture"
dashboard.fetch_chart_quotes = quotes
dashboard.fetch_index_chart_quotes = lambda _symbol, start, end: quotes("CTG", start, end)
dashboard.recent_upcom_entries = lambda: []
dashboard.load_saved_market_scan = lambda: (pd.DataFrame([{{
    "Mã": "CTG", "Sàn": "HOSE", "MOM10 (FireAnt)": 5.0, "ROC14 (%)": 10,
    "Giá đóng cửa": 25.0, "EMA100": 24.0, "Khối lượng": 100000,
    "KLGD TB20": 100000, "Ngày dữ liệu": "2026-11-27",
}}]), None)
dashboard.render_stock_dashboard()
""", default_timeout=30)
app.run()
assert not app.exception, app.exception
legacy = len(app.get("iframe"))
assert legacy > 0
app.button(key="cv03_start").click().run()
app.button(key="cv03_next").click().run()
app.radio(key="cv03_mode").set_value("Lịch sử").run()
option = app.selectbox(key="cv03_target_session").value
assert option[0] == "CTG", option
app.button(key="cv03_open").click().run()
assert not app.exception and not app.error, (app.exception, app.error)
assert len(app.get("iframe")) == legacy + 1
embedded = next(frame.proto.srcdoc for frame in app.get("iframe") if 'id="heading"' in frame.proto.srcdoc)
payload = json.JSONDecoder().raw_decode(embedded.split("const data=", 1)[1])[0]
assert payload["symbol"] == "CTG"
assert payload["bars"][payload["initial"]]["date"] == option[1]
assert {"2023-12-29", "2024-02-22"} <= {note["date"] for note in payload["notes"]}
assert app.session_state["cv03_open_session"] == option[:2]
app.button(key="cv03_close").click().run()
assert app.radio(key="cv03_mode").value == "Lịch sử"
assert len(app.get("iframe")) == legacy
print("PASS Streamlit local: CV03 scan, open CTG at selected date, embed, return with filter state and existing chart preserved")
