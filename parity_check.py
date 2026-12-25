import importlib.metadata as m
import sys
from pathlib import Path

WS = Path(r"c:\Users\anike\Downloads\1797833337810-zippto_night_owl_v1.1")
sys.path.insert(0, str(WS))

pkgs = ["streamlit", "pandas", "numpy", "plotly", "scipy", "pyarrow"]
lines = [f"{p}=={m.version(p)}" for p in pkgs]
(WS / "requirements.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("WROTE requirements.txt:")
print("\n".join(lines))

import pandas as pd
import dashboard

b = dashboard.load_and_clean(WS)
o, r, a = b["orders_clean"], b["refunds_clean"], b["audit"]
e = dashboard.compute_experiment_stats(o, b["experiment"], n_boot=10000)

pl = o[o["is_post_launch"]]
plr = r[r["is_post_launch"]]
pln = pl[pl["is_night"]]
pld = pl[~pl["is_night"]]
plrn = plr[plr["is_night"]]
plrd = plr[~plr["is_night"]]

city_gmv = pl.groupby("city")["gmv"].sum() - plr.groupby("city")["gmv"].apply(lambda s: (-s).sum())
city_cm = pln.groupby("city")["cm_A"].mean().round(2).to_dict()
city_cm_b = pln.groupby("city")["cm_B_approx"].mean().round(2).to_dict()
rep = pln.groupby("customer_id").size()
w7 = e["weekly"].loc[e["weekly"]["post_week"] == 7].iloc[0]
w8 = e["weekly"].loc[e["weekly"]["post_week"] == 8].iloc[0]

rows = [
    ("Q1: Delivered orders (16 wks)", "316,981", f"{a['n_delivered']:,}"),
    ("Q1: Pre-launch orders", "143,255", f"{int((~o['is_post_launch']).sum()):,}"),
    ("Q1: Post-launch orders", "173,726", f"{len(pl):,}"),
    ("Q2: Net GMV — Total", "95,121,024.41", f"{pl['gmv'].sum() - (-plr['gmv']).sum():,.2f}"),
    ("Q2: Net GMV — Bengaluru", "32,123,771.74", f"{city_gmv['Bengaluru']:,.2f}"),
    ("Q2: Net GMV — Mumbai", "29,164,027.49", f"{city_gmv['Mumbai']:,.2f}"),
    ("Q2: Net GMV — Gurugram", "17,017,372.66", f"{city_gmv['Gurugram']:,.2f}"),
    ("Q2: Net GMV — Hyderabad", "16,815,852.52", f"{city_gmv['Hyderabad']:,.2f}"),
    ("Q3: Night order share (%)", "16.89%", f"{100 * len(pln) / len(pl):.2f}%"),
    ("Q4: Night AOV (gross GMV)", "475.08", f"{pln['gmv'].mean():,.2f}"),
    ("Q4: Day AOV (gross GMV)", "575.30", f"{pld['gmv'].mean():,.2f}"),
    ("Q5: Night on-time % (<=, headline)", "80.31%", f"{100 * pln['on_time_incl'].mean():.2f}%"),
    ("Q5: Day on-time % (<=, headline)", "66.58%", f"{100 * pld['on_time_incl'].mean():.2f}%"),
    ("Q5: Night on-time % (<, sens.)", "71.66%", f"{100 * pln['on_time_strict'].mean():.2f}%"),
    ("Q5: Day on-time % (<, sens.)", "55.62%", f"{100 * pld['on_time_strict'].mean():.2f}%"),
    ("Q6: Night CM / order (A, headline)", "-21.52", f"{pln['cm_A'].mean():.2f}"),
    ("Q6: Day CM / order (A, headline)", "97.17", f"{pld['cm_A'].mean():.2f}"),
    ("Q6: Night CM / order (B*, sens.)", "-24.36", f"{pln['cm_B_approx'].mean():.2f}"),
    ("Q6: Day CM / order (B*, sens.)", "94.88", f"{pld['cm_B_approx'].mean():.2f}"),
    ("Q6: Total night CM (A)", "-631,513.43", f"{pln['cm_A'].sum():,.2f}"),
    ("Q6: Total day CM (A)", "14,030,313.76", f"{pld['cm_A'].sum():,.2f}"),
    ("Q7: Night CM A — Hyderabad", "-52.14", f"{city_cm['Hyderabad']:.2f}"),
    ("Q7: Night CM A — Gurugram", "-50.65", f"{city_cm['Gurugram']:.2f}"),
    ("Q7: Night CM A — Mumbai", "-9.41", f"{city_cm['Mumbai']:.2f}"),
    ("Q7: Night CM A — Bengaluru", "-1.77", f"{city_cm['Bengaluru']:.2f}"),
    ("Q7: Night CM B* — Hyderabad", "-54.67", f"{city_cm_b['Hyderabad']:.2f}"),
    ("Q7: Gurugram total night CM A", "-265,379.95", f"{pln.loc[pln['city'] == 'Gurugram', 'cm_A'].sum():,.2f}"),
    ("Q8: Night repeat rate (%)", "85.72%", f"{100 * (rep >= 2).sum() / len(rep):.2f}%"),
    ("Q9: Night refund rate (% GMV)", "2.72%", f"{100 * (-plrn['gmv']).sum() / pln['gmv'].sum():.2f}%"),
    ("Q9: Day refund rate (% GMV)", "1.81%", f"{100 * (-plrd['gmv']).sum() / pld['gmv'].sum():.2f}%"),
    ("Q10: Duplicate rows removed", "3,702", f"{a['n_dups_removed']:,}"),
    ("Q10: Delivered-only dups", "3,461", f"{a['n_dups_deliv_nt']:,}"),
    ("Q11: Raw UTC rows", "102,224", f"{a['n_utc_raw']:,}"),
    ("Q11: Raw UTC night/day flips", "17,710", f"{a['n_utc_flips']:,}"),
    ("Q12: free_delivery mean", "0.7467", f"{e['mean_treat']:.4f}"),
    ("Q12: control mean", "0.6501", f"{e['mean_ctrl']:.4f}"),
    ("Q12: Pooled % lift", "+14.85%", f"{e['lift_pct']:+.2f}%"),
    ("Q12: Pooled bootstrap 95% CI", "[+10.06%, +19.73%]", f"[{e['boot_ci_lo']:+.2f}%, {e['boot_ci_hi']:+.2f}%]"),
    ("Q12: W7 % lift", "+7.47%", f"{w7['lift_pct']:+.2f}%"),
    ("Q12: W7 bootstrap 95% CI", "[-0.49%, +16.01%]", f"[{w7['boot_ci_lo']:+.2f}%, {w7['boot_ci_hi']:+.2f}%]"),
    ("Q12: W7 Holm p", "0.1239", f"{w7['p_holm']:.4f}"),
    ("Q12: W8 % lift", "-0.03%", f"{w8['lift_pct']:+.2f}%"),
    ("Q12: W8 bootstrap 95% CI", "[-7.13%, +7.56%]", f"[{w8['boot_ci_lo']:+.2f}%, {w8['boot_ci_hi']:+.2f}%]"),
    ("Q12: W8 Holm p", "0.9940", f"{w8['p_holm']:.4f}"),
]

print("\nPARITY TABLE:")
tbl = pd.DataFrame([(m, nb, db, "yes" if nb == db else "no") for m, nb, db in rows],
                   columns=["metric", "notebook_value", "dashboard_value", "match"])
print(tbl.to_string(index=False))
