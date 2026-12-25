import sys
from pathlib import Path

WS = Path(r"c:\Users\anike\Downloads\1797833337810-zippto_night_owl_v1.1")
sys.path.insert(0, str(WS))

import pandas as pd
import dashboard

b = dashboard.load_and_clean(WS)
o, r, a = b["orders_clean"], b["refunds_clean"], b["audit"]
pl = o[o["is_post_launch"]]
pl_cust = pl.groupby("customer_id").size()
a16_cust = o.groupby("customer_id").size()

rows = [
    ("PL Blended: Orders (173,726)", "173,726", f"{len(pl):,}"),
    ("PL Blended: AOV (gross GMV)", "558.37", f"{pl['gmv'].mean():.2f}"),
    ("PL Blended: CM A / order", "77.13", f"{pl['cm_A'].mean():.2f}"),
    ("PL Blended: On-Time % (<=)", "68.90%", f"{100 * pl['on_time_incl'].mean():.2f}%"),
    ("PL Blended: Repeat >=2 (NOT Q8)", "84.40%", f"{100 * (pl_cust >= 2).sum() / len(pl_cust):.2f}%"),
    ("16-Wk: Orders", "316,981", f"{len(o):,}"),
    ("16-Wk: Gross GMV", "179,631,206.20", f"{o['gmv'].sum():,.2f}"),
    ("16-Wk: Refunds abs", "3,374,553.45", f"{(-r['gmv']).sum():,.2f}"),
    ("16-Wk: Net GMV", "176,256,652.75", f"{(o['gmv'].sum() - (-r['gmv']).sum()):,.2f}"),
    ("16-Wk: AOV (blended)", "566.69", f"{o['gmv'].mean():.2f}"),
    ("16-Wk: CM A / order (blended)", "86.32", f"{o['cm_A'].mean():.2f}"),
    ("16-Wk: CM A total", "27,362,903.99", f"{o['cm_A'].sum():,.2f}"),
    ("16-Wk: On-Time % (<=)", "67.82%", f"{100 * o['on_time_incl'].mean():.2f}%"),
    ("16-Wk: On-Time % (<)", "57.15%", f"{100 * o['on_time_strict'].mean():.2f}%"),
    ("16-Wk: Repeat >=2 (NOT Q8)", "93.25%", f"{100 * (a16_cust >= 2).sum() / len(a16_cust):.2f}%"),
]

tbl = pd.DataFrame(
    [(m, nb, db, "yes" if nb == db else "no") for m, nb, db in rows],
    columns=["metric", "notebook_cell66", "dashboard_value", "match"],
)
print("CONSISTENCY CHECK TABLE (BLENDED POST-LAUNCH & ALL 16 WEEKS vs NOTEBOOK CELL 66):")
print(tbl.to_string(index=False))

from streamlit.testing.v1 import AppTest
at = AppTest.from_file(str(WS / "dashboard.py"), default_timeout=120).run()
print("\nAPPTEST DEFAULT (SINCE LAUNCH) - EXCEPTIONS:", len(at.exception))
for m in at.metric[:6]:
    print("  KPI:", m.label, "|", m.value, "|", m.delta)

at.sidebar.radio[0].set_value(at.sidebar.radio[0].options[1]).run()
print("\nAPPTEST ALL 16 WEEKS - EXCEPTIONS:", len(at.exception))
for m in at.metric[:6]:
    print("  KPI:", m.label, "|", m.value, "|", m.delta)
