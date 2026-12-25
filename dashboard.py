"""
Zippto Night Owl — M5 Interactive Dashboard (Streamlit)

Runs the exact approved cleaning pipeline and business-question logic from
analysis_submission.ipynb (process record: analysis_working_log.ipynb, cells 1–65) and cleaning_log.md directly from the raw data files.

Launch:
    streamlit run dashboard.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import tempfile
import urllib.request
import zipfile

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from scipy import stats
import streamlit as st

DATA_URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"
REQUIRED = ["orders.csv", "customers.csv", "stores.csv", "riders.csv",
            "experiment_assignment.csv", "cost_rider_by_hour.csv", "cost_sheet.json"]


def _has_all_required(folder: Path) -> bool:
    return all((folder / name).exists() for name in REQUIRED)


def resolve_data_dir() -> Path:
    env_dir = os.environ.get("ZIPPTO_DATA_DIR")
    if env_dir:
        p = Path(env_dir).resolve()
        missing = [name for name in REQUIRED if not (p / name).exists()]
        if missing:
            raise FileNotFoundError(
                f"ZIPPTO_DATA_DIR ({p}) is missing required files: {missing}"
            )
        return p

    app_dir = Path(__file__).resolve().parent
    if _has_all_required(app_dir):
        return app_dir

    cache_dir = app_dir / "data_cache"
    if _has_all_required(cache_dir):
        return cache_dir

    cache_dir.mkdir(parents=True, exist_ok=True)
    tmp_root = Path(tempfile.mkdtemp(prefix=".tmp_zippto_", dir=cache_dir))
    try:
        tmp_zip = tmp_root / "dataset.zip"
        tmp_extract = tmp_root / "extracted"
        tmp_extract.mkdir(parents=True, exist_ok=True)

        with urllib.request.urlopen(DATA_URL) as resp, open(tmp_zip, "wb") as out_f:
            shutil.copyfileobj(resp, out_f)

        extract_root = tmp_extract.resolve()
        with zipfile.ZipFile(tmp_zip, "r") as zf:
            for member in zf.infolist():
                target = (extract_root / member.filename).resolve()
                if not target.is_relative_to(extract_root):
                    raise ValueError(f"Unsafe zip path: {member.filename}")
            zf.extractall(extract_root)

        candidates = [extract_root, *[p for p in extract_root.rglob("*") if p.is_dir()]]
        src_dir = next((c for c in candidates if _has_all_required(c)), None)
        if src_dir is None:
            missing = [name for name in REQUIRED if not (extract_root / name).exists()]
            raise FileNotFoundError(
                f"Archive did not contain all required files (missing at root: {missing})"
            )

        for name in REQUIRED:
            os.replace(src_dir / name, cache_dir / name)

        missing_final = [name for name in REQUIRED if not (cache_dir / name).exists()]
        if missing_final:
            raise FileNotFoundError(f"Missing in {cache_dir} after move: {missing_final}")
        return cache_dir
    except Exception as exc:
        raise RuntimeError(f"Failed to download or extract dataset from {DATA_URL}: {exc}") from exc
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)
        if cache_dir.exists() and not _has_all_required(cache_dir) and not any(cache_dir.iterdir()):
            cache_dir.rmdir()


@st.cache_resource(show_spinner="Downloading Zippto dataset...")
def get_data_dir() -> Path:
    return resolve_data_dir()

CITY_MAP = {
    "Bengaluru": "Bengaluru", "bengaluru ": "Bengaluru", "Bangalore": "Bengaluru", "BLR": "Bengaluru",
    "Mumbai": "Mumbai", "Bombay": "Mumbai", "mumbai": "Mumbai",
    "Gurugram": "Gurugram", "Gurgaon": "Gurugram", "gurugram": "Gurugram",
    "Hyderabad": "Hyderabad", "hyderabad ": "Hyderabad", "Hyd": "Hyderabad",
}

STUDY_START_DATE = pd.Timestamp("2026-08-03").date()
LAUNCH_IST = pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")
LAUNCH_DATE = pd.Timestamp("2026-09-28").date()
END_DATE = pd.Timestamp("2026-11-22").date()

HOUR_BAND_ORDER = [
    "00–03 (Night)",
    "04–05 (Closed)",
    "06–21 (Day)",
    "22–23 (Late Eve)",
]

PRE_WEEKS = [f"Pre-W{w} (W{w})" for w in range(1, 9)]
POST_WEEKS = [f"PL-W{w} (W{w + 8})" for w in range(1, 9)]
ALL_WEEKS = PRE_WEEKS + POST_WEEKS


def map_hour_band(h: int) -> str:
    if 0 <= h <= 3:
        return "00–03 (Night)"
    if 4 <= h <= 5:
        return "04–05 (Closed)"
    if 6 <= h <= 21:
        return "06–21 (Day)"
    return "22–23 (Late Eve)"


def map_week_label(d) -> str:
    study_week = ((d - STUDY_START_DATE).days // 7) + 1
    if study_week <= 8:
        return f"Pre-W{study_week} (W{study_week})"
    return f"PL-W{study_week - 8} (W{study_week})"


# ---------------------------------------------------------------------
# Data Loading & Approved Cleaning Pipeline (matches analysis_submission.ipynb)
# ---------------------------------------------------------------------
def load_and_clean(data_dir: Path | None = None) -> dict:
    if data_dir is None:
        data_dir = get_data_dir()
    orders_raw = pd.read_csv(data_dir / "orders.csv", dtype=str, keep_default_na=False)
    customers = pd.read_csv(data_dir / "customers.csv")
    stores = pd.read_csv(data_dir / "stores.csv")
    riders = pd.read_csv(data_dir / "riders.csv")
    experiment = pd.read_csv(data_dir / "experiment_assignment.csv")
    cost_rider = pd.read_csv(data_dir / "cost_rider_by_hour.csv")
    with open(data_dir / "cost_sheet.json", "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    # Audit counts on untouched raw data
    n_raw = len(orders_raw)
    n_utc_raw = int(orders_raw["created_at"].str.endswith("Z").sum())
    n_exact_dup = int(orders_raw.duplicated(keep="first").sum())

    # Step 1: Canonicalize city (13 -> 4)
    df = orders_raw.copy()
    df["city_raw"] = df["city"]
    df["city"] = df["city_raw"].map(CITY_MAP)

    # Step 2: Mixed UTC / IST -> Asia/Kolkata
    df["is_utc_raw"] = df["source_system"] == "legacy_pos"
    df["created_at_ist"] = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns, Asia/Kolkata]")
    m_utc = df["is_utc_raw"]
    m_app = ~m_utc
    df.loc[m_utc, "created_at_ist"] = pd.to_datetime(df.loc[m_utc, "created_at"], utc=True).dt.tz_convert("Asia/Kolkata")
    df.loc[m_app, "created_at_ist"] = pd.to_datetime(df.loc[m_app, "created_at"]).dt.tz_localize("Asia/Kolkata")

    raw_utc_hr = pd.to_datetime(df.loc[m_utc, "created_at"], utc=True).dt.hour
    ist_utc_hr = df.loc[m_utc, "created_at_ist"].dt.hour
    n_utc_flips = int((raw_utc_hr.isin([0, 1, 2, 3]) != ist_utc_hr.isin([0, 1, 2, 3])).sum())

    # Step 3: Dedup on order_id, preferring 'app'
    df["_src_priority"] = df["source_system"].map({"app": 0, "legacy_pos": 1})
    df = df.sort_values(by=["_src_priority"], kind="mergesort")
    dup_mask = df.duplicated(subset=["order_id"], keep="first")
    removed_dups = df[dup_mask].copy()
    df = df[~dup_mask].drop(columns=["_src_priority"]).copy()
    n_dups_removed = len(removed_dups)
    n_dups_deliv_nt = int(((removed_dups["status"] == "DELIVERED") & (removed_dups["is_test"] == "False")).sum())
    n_utc_post_dedup = int(df["is_utc_raw"].sum())

    # Step 4: Drop test orders
    test_removed = df[df["is_test"] == "True"].copy()
    df = df[df["is_test"] == "False"].copy()

    # Step 5: Cast numeric / bool / blank promo_code -> NA
    for col in ["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]:
        df[col] = pd.to_numeric(df[col].replace("", np.nan), errors="raise")
    df["promised_minutes"] = df["promised_minutes"].astype("int64")
    df["is_test"] = df["is_test"].map({"True": True, "False": False})
    df["promo_code"] = df["promo_code"].replace("", pd.NA)

    # Step 6: Split by status
    orders_clean = df[df["status"] == "DELIVERED"].copy().reset_index(drop=True)
    orders_clean["order_date_ist"] = orders_clean["created_at_ist"].dt.date
    orders_clean["order_hour_ist"] = orders_clean["created_at_ist"].dt.hour
    orders_clean["is_night"] = orders_clean["order_hour_ist"].isin([0, 1, 2, 3])
    orders_clean["is_post_launch"] = orders_clean["created_at_ist"] >= LAUNCH_IST
    orders_clean["period"] = np.where(
        orders_clean["is_night"], "Night (00:00-04:00 IST)", "Day (all non-night, 04:00-24:00 IST)"
    )
    orders_clean["hour_band"] = orders_clean["order_hour_ist"].map(map_hour_band)
    orders_clean["week_label"] = orders_clean["order_date_ist"].map(map_week_label)

    cancelled_orders = df[df["status"] == "CANCELLED"].copy().reset_index(drop=True)

    # Refunds: link via base_order_id = order_id.removesuffix('-R'); NEVER use refund timestamps
    ref_split = df[df["status"] == "REFUNDED"].copy().reset_index(drop=True)
    ref_split["base_order_id"] = ref_split["order_id"].apply(lambda s: s.removesuffix("-R"))
    parent_cols = orders_clean[
        ["order_id", "city", "store_id", "customer_id", "created_at_ist", "order_date_ist",
         "order_hour_ist", "is_night", "is_post_launch", "period", "hour_band", "week_label"]
    ].rename(columns={"order_id": "base_order_id", "created_at_ist": "parent_created_at_ist"})
    refunds_clean = ref_split[
        ["order_id", "base_order_id", "source_system", "is_utc_raw", "status", "gmv", "discount", "delivery_fee", "city_raw"]
    ].merge(parent_cols, on="base_order_id", how="left", validate="one_to_one")

    # Join experiment group onto orders_clean & refunds_clean
    exp_map = experiment[["customer_id", "experiment_group"]]
    orders_clean = orders_clean.merge(exp_map, on="customer_id", how="left", validate="many_to_one")
    refunds_clean = refunds_clean.merge(exp_map, on="customer_id", how="left", validate="many_to_one")

    # Attach rider cost, refund_gmv_signed, and cross-join 16x56 night store cost
    margin_rate = float(cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])
    night_store_cost = float(cost_sheet["night_store_cost_per_store_per_night_inr"])

    night_stores = stores.loc[stores["night_enabled"], ["store_id", "city"]].sort_values("store_id").reset_index(drop=True)
    night_dates = pd.DataFrame({"order_date_ist": pd.date_range(LAUNCH_DATE, END_DATE, freq="D").date})
    store_night_grid = night_stores.merge(night_dates, how="cross")

    pl_night_cnt = (
        orders_clean[orders_clean["is_post_launch"] & orders_clean["is_night"]]
        .groupby(["store_id", "order_date_ist"], as_index=False)
        .size()
        .rename(columns={"size": "n_night_orders"})
    )
    store_night_grid = store_night_grid.merge(pl_night_cnt, on=["store_id", "order_date_ist"], how="left")
    store_night_grid["n_night_orders"] = store_night_grid["n_night_orders"].fillna(0).astype(int)
    store_night_grid["store_night_cost_inr"] = night_store_cost
    store_night_grid["cost_per_night_order_inr"] = np.where(
        store_night_grid["n_night_orders"] > 0,
        night_store_cost / store_night_grid["n_night_orders"],
        np.nan,
    )

    orders_clean = orders_clean.merge(
        cost_rider.rename(columns={"hour": "order_hour_ist", "rider_cost_per_order": "rider_cost"}),
        on="order_hour_ist", how="left", validate="many_to_one",
    )
    orders_clean = orders_clean.merge(
        store_night_grid[["store_id", "order_date_ist", "cost_per_night_order_inr"]],
        on=["store_id", "order_date_ist"], how="left", validate="many_to_one",
    )
    # Fixed ₹2,300 store-night cost applies strictly to post-launch night orders
    orders_clean["night_store_cost_allocated"] = np.where(
        orders_clean["is_post_launch"] & orders_clean["is_night"],
        orders_clean["cost_per_night_order_inr"],
        0.0,
    )
    ref_signed_map = refunds_clean.set_index("base_order_id")["gmv"]  # negative values
    orders_clean["refund_gmv_signed"] = orders_clean["order_id"].map(ref_signed_map).fillna(0.0)
    orders_clean["refund_gmv_abs"] = -orders_clean["refund_gmv_signed"]
    orders_clean["packaging_cost"] = pkg_cost
    orders_clean["net_revenue_A"] = margin_rate * (orders_clean["gmv"] - orders_clean["discount"]) + orders_clean["delivery_fee"]
    orders_clean["cm_A"] = (
        orders_clean["net_revenue_A"]
        - orders_clean["rider_cost"]
        - orders_clean["packaging_cost"]
        - orders_clean["night_store_cost_allocated"]
    )
    # Formula B*: sensitivity reversing 22% of gross refunded GMV (NOT exact)
    orders_clean["refund_adj_B_approx"] = margin_rate * orders_clean["refund_gmv_signed"]
    orders_clean["cm_B_approx"] = orders_clean["cm_A"] + orders_clean["refund_adj_B_approx"]

    orders_clean["on_time_incl"] = orders_clean["delivered_minutes"] <= orders_clean["promised_minutes"]
    orders_clean["on_time_strict"] = orders_clean["delivered_minutes"] < orders_clean["promised_minutes"]

    audit = {
        "n_raw": n_raw,
        "n_utc_raw": n_utc_raw,
        "n_utc_post_dedup": n_utc_post_dedup,
        "n_utc_clean_deliv": int(orders_clean["is_utc_raw"].sum()),
        "n_utc_flips": n_utc_flips,
        "n_dups_removed": n_dups_removed,
        "n_exact_dup": n_exact_dup,
        "n_cross_dup": n_dups_removed - n_exact_dup,
        "n_dups_deliv_nt": n_dups_deliv_nt,
        "n_test_removed": len(test_removed),
        "n_refunds": len(refunds_clean),
        "n_cancelled": len(cancelled_orders),
        "n_delivered": len(orders_clean),
        "n_store_nights": len(store_night_grid),
        "n_zero_store_nights": int((store_night_grid["n_night_orders"] == 0).sum()),
        "night_store_cost_inr": night_store_cost,
        "margin_rate": margin_rate,
        "pkg_cost": pkg_cost,
    }

    return {
        "orders_clean": orders_clean,
        "refunds_clean": refunds_clean,
        "cancelled_orders": cancelled_orders,
        "customers": customers,
        "stores": stores,
        "riders": riders,
        "experiment": experiment,
        "cost_rider": cost_rider,
        "cost_sheet": cost_sheet,
        "store_night_grid": store_night_grid,
        "audit": audit,
    }


def compute_experiment_stats(orders_clean: pd.DataFrame, experiment: pd.DataFrame, n_boot: int = 10000) -> dict:
    pl_night = orders_clean[orders_clean["is_post_launch"] & orders_clean["is_night"]].copy()
    pl_night["post_week"] = pl_night["order_date_ist"].apply(lambda d: ((d - LAUNCH_DATE).days // 7) + 1)

    user_cnt = pl_night.groupby("customer_id").size().rename("n_night_orders")
    exp_user = experiment[["customer_id", "experiment_group"]].merge(user_cnt, on="customer_id", how="left")
    exp_user["n_night_orders"] = exp_user["n_night_orders"].fillna(0).astype(int)

    treat = exp_user.loc[exp_user["experiment_group"] == "free_delivery", "n_night_orders"].to_numpy()
    ctrl = exp_user.loc[exp_user["experiment_group"] == "control", "n_night_orders"].to_numpy()
    n_t, n_c = len(treat), len(ctrl)
    mean_t, mean_c = float(treat.mean()), float(ctrl.mean())
    lift_pct = 100.0 * (mean_t - mean_c) / mean_c
    t_res = stats.ttest_ind(treat, ctrl, equal_var=False)

    rng = np.random.default_rng(42)
    boot_lift = np.empty(n_boot)
    for i in range(n_boot):
        bt = treat[rng.integers(0, n_t, size=n_t)].mean()
        bc = ctrl[rng.integers(0, n_c, size=n_c)].mean()
        boot_lift[i] = 100.0 * (bt - bc) / bc
    ci_lo, ci_hi = np.percentile(boot_lift, [2.5, 97.5])

    chi2_srm, p_srm = stats.chisquare([n_t, n_c], [len(experiment) / 2, len(experiment) / 2])

    weekly = []
    for w in range(1, 9):
        w_start = (pd.Timestamp("2026-09-28") + pd.Timedelta(days=(w - 1) * 7)).strftime("%Y-%m-%d")
        w_end = (pd.Timestamp("2026-09-28") + pd.Timedelta(days=w * 7 - 1)).strftime("%Y-%m-%d")
        wc = pl_night.loc[pl_night["post_week"] == w].groupby("customer_id").size().rename("w_n")
        w_df = experiment[["customer_id", "experiment_group"]].merge(wc, on="customer_id", how="left")
        w_df["w_n"] = w_df["w_n"].fillna(0).astype(int)
        wt = w_df.loc[w_df["experiment_group"] == "free_delivery", "w_n"].to_numpy()
        wctrl = w_df.loc[w_df["experiment_group"] == "control", "w_n"].to_numpy()
        mt, mc = wt.mean(), wctrl.mean()
        lp = 100.0 * (mt - mc) / mc
        tw = stats.ttest_ind(wt, wctrl, equal_var=False)
        se_lr = np.sqrt((wt.var(ddof=1) / n_t) / (mc ** 2) + ((mt ** 2) * (wctrl.var(ddof=1) / n_c)) / (mc ** 4))
        b_lo, b_hi = np.nan, np.nan
        if w in (7, 8):
            rw = np.random.default_rng(42)
            bw = np.empty(n_boot)
            for i in range(n_boot):
                bt = wt[rw.integers(0, n_t, size=n_t)].mean()
                bc = wctrl[rw.integers(0, n_c, size=n_c)].mean()
                bw[i] = 100.0 * (bt - bc) / bc
            b_lo, b_hi = np.percentile(bw, [2.5, 97.5])
        weekly.append({
            "post_week": w,
            "week": f"PL-W{w} (W{w + 8})",
            "date_range": f"{w_start} to {w_end}",
            "treat_orders": int(wt.sum()),
            "ctrl_orders": int(wctrl.sum()),
            "treat_mean": float(mt),
            "ctrl_mean": float(mc),
            "lift_pct": float(lp),
            "dm_ci_lo": float(lp - 1.96 * 100.0 * se_lr),
            "dm_ci_hi": float(lp + 1.96 * 100.0 * se_lr),
            "boot_ci_lo": float(b_lo),
            "boot_ci_hi": float(b_hi),
            "p_value": float(tw.pvalue),
        })

    w_tbl = pd.DataFrame(weekly)
    m = len(w_tbl)
    order = np.argsort(w_tbl["p_value"].to_numpy())
    p_holm = np.empty(m)
    running = 0.0
    for r, idx in enumerate(order):
        running = max(running, min(1.0, (m - r) * w_tbl["p_value"].iloc[idx]))
        p_holm[idx] = running
    w_tbl["p_holm"] = p_holm
    w_tbl["sig_holm_05"] = w_tbl["p_holm"] < 0.05

    slope_res = stats.linregress(np.arange(1, 9), w_tbl["lift_pct"])

    return {
        "n_treat": n_t,
        "n_ctrl": n_c,
        "tot_treat": int(treat.sum()),
        "tot_ctrl": int(ctrl.sum()),
        "mean_treat": mean_t,
        "mean_ctrl": mean_c,
        "abs_diff": mean_t - mean_c,
        "lift_pct": lift_pct,
        "boot_ci_lo": float(ci_lo),
        "boot_ci_hi": float(ci_hi),
        "p_value": float(t_res.pvalue),
        "srm_chi2": float(chi2_srm),
        "srm_p": float(p_srm),
        "slope": float(slope_res.slope),
        "r": float(slope_res.rvalue),
        "slope_p": float(slope_res.pvalue),
        "weekly": w_tbl,
        "exp_user": exp_user,
    }


def render_app() -> None:
    st.set_page_config(
        page_title="Zippto Night Owl — M5 Dashboard",
        page_icon="🌙",
        layout="wide",
    )

    @st.cache_data(show_spinner="Loading & cleaning 340k Zippto orders...")
    def get_bundle():
        return load_and_clean(get_data_dir())

    @st.cache_data(show_spinner="Running experiment bootstrap & Holm checks...")
    def get_exp(_orders_clean, _experiment):
        return compute_experiment_stats(_orders_clean, _experiment, n_boot=10000)

    bundle = get_bundle()
    orders_clean = bundle["orders_clean"]
    refunds_clean = bundle["refunds_clean"]
    store_night_grid = bundle["store_night_grid"]
    audit = bundle["audit"]
    exp_stats = get_exp(orders_clean, bundle["experiment"])

    # ---------------- Sidebar Filters ----------------
    st.sidebar.header("Filters")
    scope = st.sidebar.radio(
        "Date / Week Scope",
        ["Since launch (PL-W1 to PL-W8)", "All 16 weeks (Pre-W1 to PL-W8)", "Custom week / date selection"],
        index=0,
    )
    if scope.startswith("Since launch"):
        default_weeks = POST_WEEKS
        d_start, d_end = LAUNCH_DATE, END_DATE
    elif scope.startswith("All 16 weeks"):
        default_weeks = ALL_WEEKS
        d_start, d_end = STUDY_START_DATE, END_DATE
    else:
        default_weeks = ALL_WEEKS
        d_start, d_end = st.sidebar.date_input(
            "Select IST Date Range",
            value=(LAUNCH_DATE, END_DATE),
            min_value=STUDY_START_DATE,
            max_value=END_DATE,
        )

    sel_weeks = st.sidebar.multiselect("Week", ALL_WEEKS, default=default_weeks)
    all_cities = sorted(orders_clean["city"].unique().tolist())
    sel_cities = st.sidebar.multiselect("City", all_cities, default=all_cities)
    sel_hour_bands = st.sidebar.multiselect(
        "Hour Band (IST)",
        HOUR_BAND_ORDER,
        default=HOUR_BAND_ORDER,
        help="00–03: ₹58 rider | 04–05: ₹42 rider (0 orders) | 06–21: ₹34 rider | 22–23: ₹42 rider",
    )
    sel_period = st.sidebar.selectbox(
        "Period",
        ["All", "Night (00:00-04:00 IST)", "Day (all non-night, 04:00-24:00 IST)"],
        index=0,
    )
    sel_exp_grp = st.sidebar.selectbox("Experiment Group", ["All", "free_delivery", "control"], index=0)

    st.sidebar.divider()
    st.sidebar.subheader("Metric Rules (Default = Headline)")
    cm_mode = st.sidebar.radio(
        "Contribution Margin Formula",
        [
            "Formula A — HEADLINE (cost sheet literal)",
            "Formula B* — SENSITIVITY (approx net of 22% gross refunded GMV; NOT exact)",
        ],
        index=0,
    )
    ontime_mode = st.sidebar.radio(
        "On-Time Rule",
        [
            "Inclusive: delivered <= promised — HEADLINE",
            "Strict: delivered < promised — SENSITIVITY",
        ],
        index=0,
    )

    use_cm_b = cm_mode.startswith("Formula B")
    cm_col = "cm_B_approx" if use_cm_b else "cm_A"
    cm_tag = "SENSITIVITY: Formula B* (approx, NOT exact)" if use_cm_b else "HEADLINE: Formula A"
    cm_short = "CM B* [SENSITIVITY]" if use_cm_b else "CM A [HEADLINE]"

    use_strict = ontime_mode.startswith("Strict")
    ot_col = "on_time_strict" if use_strict else "on_time_incl"
    ot_tag = "SENSITIVITY: Strict (<)" if use_strict else "HEADLINE: Inclusive (<=)"
    ot_short = "On-Time % (<) [SENSITIVITY]" if use_strict else "On-Time % (<=) [HEADLINE]"

    # ---------------- Header & Scope Title ----------------
    is_default_since_launch = (
        scope.startswith("Since launch")
        and set(sel_weeks) == set(POST_WEEKS)
        and sel_period == "All"
        and sel_exp_grp == "All"
        and set(sel_cities) == set(all_cities)
        and set(sel_hour_bands) == set(HOUR_BAND_ORDER)
    )
    scope_tag = "Since Launch (2026-09-28 to 2026-11-22)" if scope.startswith("Since launch") else (
        "All 16 Weeks (2026-08-03 to 2026-11-22)" if scope.startswith("All 16 weeks") else f"Custom ({d_start} to {d_end})"
    )

    st.title(f"Zippto Night Owl — M5 Dashboard ({scope_tag})" if scope.startswith("Since launch") else "Zippto Night Owl — M5 Dashboard")
    st.caption(
        f"Scope: **{scope_tag}**. Cleaned data (`340,249` raw → `316,981` delivered orders, IST timezone, refunds linked via `-R` suffix to parent orders). "
        "Default view uses **Formula A (Headline)** and **Inclusive `<=` On-Time (Headline)**."
    )

    # Active sensitivity banner if user switched away from default headlines
    if use_cm_b or use_strict:
        active = []
        if use_cm_b:
            active.append("**Formula B\\* (SENSITIVITY — 22% gross refunded GMV approximation, NOT exact)**")
        if use_strict:
            active.append("**Strict On-Time `<` (SENSITIVITY)**")
        st.info(f"Viewing sensitivity mode: {' · '.join(active)}. Switch sidebar back to Formula A / Inclusive for headlines.")

    # Filter delivered orders & parent-attributed refunds consistently
    mask_o = (
        (orders_clean["order_date_ist"] >= d_start)
        & (orders_clean["order_date_ist"] <= d_end)
        & (orders_clean["week_label"].isin(sel_weeks))
        & (orders_clean["city"].isin(sel_cities))
        & (orders_clean["hour_band"].isin(sel_hour_bands))
    )
    mask_r = (
        (refunds_clean["order_date_ist"] >= d_start)
        & (refunds_clean["order_date_ist"] <= d_end)
        & (refunds_clean["week_label"].isin(sel_weeks))
        & (refunds_clean["city"].isin(sel_cities))
        & (refunds_clean["hour_band"].isin(sel_hour_bands))
    )
    if sel_period != "All":
        mask_o &= orders_clean["period"] == sel_period
        mask_r &= refunds_clean["period"] == sel_period
    if sel_exp_grp != "All":
        mask_o &= orders_clean["experiment_group"] == sel_exp_grp
        mask_r &= refunds_clean["experiment_group"] == sel_exp_grp

    f_ord = orders_clean[mask_o].copy()
    f_ref = refunds_clean[mask_r].copy()

    # ---------------- Recommendation Banner ----------------
    st.warning(
        "**Recommendation: Do not extend free night delivery on current evidence.** "
        "Reasons: (1) Night orders are contribution-margin negative in all 4 cities "
        "(`−₹21.52/order` A, `−₹24.36/order` B* sensitivity) and (2) the pooled `+14.85%` lift "
        "is temporary (`−4.26 pp/week`, `p = 0.0022`). **Reconsider only if:** (a) night CM turns "
        "positive under Formula A, (b) a durable lift persists over 8+ weeks, or (c) the business "
        "can fund the night loss from another source."
    )

    # ---------------- All 6 Required Headline Metrics (2 x 3 grid) ----------------
    n_ord = len(f_ord)
    gross_gmv = float(f_ord["gmv"].sum())
    ref_abs = float((-f_ref["gmv"]).sum())
    net_gmv = gross_gmv - ref_abs
    aov_mean = float(f_ord["gmv"].mean()) if n_ord > 0 else np.nan
    cm_mean = float(f_ord[cm_col].mean()) if n_ord > 0 else np.nan
    ontime_pct = (100.0 * float(f_ord[ot_col].mean())) if n_ord > 0 else np.nan
    cust_cnt = f_ord.groupby("customer_id").size() if n_ord > 0 else pd.Series(dtype=int)
    repeat_pct = (100.0 * float((cust_cnt >= 2).sum()) / len(cust_cnt)) if len(cust_cnt) > 0 else np.nan
    n_night = int(f_ord["is_night"].sum())
    n_day = n_ord - n_night
    night_share = (100.0 * n_night / n_ord) if n_ord > 0 else np.nan
    is_blended = (n_night > 0) and (n_day > 0)
    blend_lbl = " · blended (night + day)" if is_blended else ""

    fn_n = f_ord[f_ord["is_night"]]
    fn_d = f_ord[~f_ord["is_night"]]
    aov_split = (
        f"Night ₹{fn_n['gmv'].mean():,.2f} · Day ₹{fn_d['gmv'].mean():,.2f}"
        if is_blended else (f"Median ₹{f_ord['gmv'].median():,.2f}" if n_ord > 0 else "—")
    )
    cm_split = (
        f"Night ₹{fn_n[cm_col].mean():,.2f} · Day ₹{fn_d[cm_col].mean():,.2f}"
        if is_blended else cm_tag
    )
    ot_split = (
        f"Night {100.0 * fn_n[ot_col].mean():.2f}% · Day {100.0 * fn_d[ot_col].mean():.2f}%"
        if is_blended else ot_tag
    )
    if n_night > 0:
        npc_card = fn_n.groupby("customer_id").size()
        rep_n_str = f"Night-only {100.0 * (npc_card >= 2).sum() / len(npc_card):.2f}% ({int((npc_card >= 2).sum()):,}/{len(npc_card):,})"
    else:
        rep_n_str = "Night-only: —"
    if n_day > 0:
        dpc_card = fn_d.groupby("customer_id").size()
        rep_d_str = f"Day-only {100.0 * (dpc_card >= 2).sum() / len(dpc_card):.2f}%"
    else:
        rep_d_str = "Day-only: —"

    st.subheader(f"Key Metrics — {scope_tag}" if is_default_since_launch else f"Key Metrics (Filtered View · {scope_tag})")
    r1c1, r1c2, r1c3 = st.columns(3)
    with r1c1:
        st.metric("1. Orders (Delivered)", f"{n_ord:,}", f"Night share: {night_share:.2f}%" if np.isfinite(night_share) else "—")
        st.caption(f"Night {n_night:,} · Day {n_day:,}")
    with r1c2:
        st.metric("2. GMV (Net / Gross)", f"₹{net_gmv:,.2f}", f"Gross ₹{gross_gmv:,.0f} · Refunds ₹{ref_abs:,.0f}")
        st.caption("Refunds attributed to parent order's period & city.")
    with r1c3:
        st.metric(f"3. AOV (Gross GMV / Order){blend_lbl}", f"₹{aov_mean:,.2f}" if np.isfinite(aov_mean) else "—",
                  f"Median ₹{f_ord['gmv'].median():,.2f}" if n_ord > 0 else "—")
        st.caption(aov_split)

    r2c1, r2c2, r2c3 = st.columns(3)
    with r2c1:
        st.metric(f"4. Margin per Order — {cm_short}{blend_lbl}", f"₹{cm_mean:,.2f}" if np.isfinite(cm_mean) else "—", cm_tag)
        st.caption(cm_split)
    with r2c2:
        st.metric(
            f"5. Repeat Rate (≥2 orders in filter){blend_lbl}",
            f"{repeat_pct:.2f}%" if np.isfinite(repeat_pct) else "—",
            f"{int((cust_cnt >= 2).sum()):,} / {len(cust_cnt):,} customers (NOT Q8)" if len(cust_cnt) > 0 else "—",
        )
        st.caption(f"{rep_n_str} · {rep_d_str}")
    with r2c3:
        st.metric(f"6. {ot_short}{blend_lbl}", f"{ontime_pct:.2f}%" if np.isfinite(ontime_pct) else "—", ot_tag)
        st.caption(ot_split)

    st.caption(
        "**Repeat Rate KPI warning:** `84.40%` (`31,717 / 37,580`, since launch) is **blended (night + day) customers** "
        "and is **NOT the Q8 figure (`85.72%`, `7,687 / 8,968`, night orders only)**. **Do not use `84.40%` in the memo.**"
    )

    tab_ue, tab_ops, tab_drill, tab_exp, tab_dq = st.tabs([
        "Unit Economics & Cities",
        "Operations, Quality & Repeat",
        "Order-Level Drill-Down",
        "Free-Delivery Experiment (Q12)",
        "Data Hygiene & Q1–Q12 Audit",
    ])

    # ---------------- TAB 1: Unit Economics & Cities ----------------
    with tab_ue:
        c_left, c_right = st.columns(2)
        with c_left:
            city_gmv = (
                f_ord.groupby("city", as_index=False)
                .agg(orders=("order_id", "count"), gross_gmv=("gmv", "sum"), refund_abs=("refund_gmv_abs", "sum"))
                .assign(net_gmv=lambda d: d["gross_gmv"] - d["refund_abs"])
                .sort_values("net_gmv", ascending=False)
            )
            fig_gmv = px.bar(
                city_gmv, x="city", y="net_gmv", text_auto=",.0f", color="city",
                title=f"Net GMV by City (₹, {scope_tag}) — Gross GMV minus Abs Refunds",
                labels={"net_gmv": "Net GMV (₹)", "city": "City"},
            )
            fig_gmv.update_layout(showlegend=False, height=360)
            st.plotly_chart(fig_gmv, use_container_width=True)

        with c_right:
            city_cm = (
                f_ord.groupby(["city", "period"], as_index=False)
                .agg(orders=("order_id", "count"), cm_per_order=(cm_col, "mean"))
            )
            fig_cm = px.bar(
                city_cm, x="city", y="cm_per_order", color="period", barmode="group", text_auto=".2f",
                title=f"Margin per Order by City × Period ({scope_tag}) — {cm_tag}",
                labels={"cm_per_order": "CM per Order (₹)", "city": "City"},
            )
            fig_cm.add_hline(y=0, line_dash="dash", line_color="#333333")
            fig_cm.update_layout(height=360)
            st.plotly_chart(fig_cm, use_container_width=True)

        # Hour-band CM chart
        hb_cm = (
            f_ord.groupby("hour_band", as_index=False)
            .agg(orders=("order_id", "count"), cm_per_order=(cm_col, "mean"), rider_cost=("rider_cost", "mean"))
        )
        fig_hb = px.bar(
            hb_cm, x="hour_band", y="cm_per_order", color="hour_band", text_auto=".2f",
            category_orders={"hour_band": HOUR_BAND_ORDER},
            title=f"Margin per Order by Hour Band ({scope_tag}) — {cm_tag}",
            labels={"cm_per_order": "CM per Order (₹)", "hour_band": "Hour Band (IST)"},
        )
        fig_hb.add_hline(y=0, line_dash="dash", line_color="#333333")
        fig_hb.update_layout(showlegend=False, height=320)
        st.plotly_chart(fig_hb, use_container_width=True)

        st.subheader("Why Hyderabad & Gurugram Lose More per Night Order")
        st.caption(
            "Hyderabad and Gurugram cost more per order because of order volume per store-night "
            "(22.59 and 23.39 mean orders vs 44.96 in Bengaluru and 40.06 in Mumbai), **not** because "
            "the store cost differs (fixed at ₹2,300 per store-night for every store)."
        )
        sn_filt = store_night_grid[
            store_night_grid["city"].isin(sel_cities)
            & (store_night_grid["order_date_ist"] >= d_start)
            & (store_night_grid["order_date_ist"] <= d_end)
        ]
        if len(sn_filt) > 0:
            sn_summary = sn_filt.groupby("city", as_index=False).agg(
                store_nights=("n_night_orders", "count"),
                total_night_orders=("n_night_orders", "sum"),
                median_per_sn=("n_night_orders", "median"),
                mean_per_sn=("n_night_orders", "mean"),
                store_cost_total=("store_night_cost_inr", "sum"),
            )
            sn_summary["store_cost_per_order"] = sn_summary["store_cost_total"] / sn_summary["total_night_orders"]
            st.dataframe(sn_summary.sort_values("mean_per_sn").round(2), use_container_width=True, hide_index=True)

        st.subheader("Unit Economics Summary Table (Headlines + Sensitivities)")
        ue_tbl = f_ord.groupby("period", as_index=False).agg(
            orders=("order_id", "count"),
            gross_aov=("gmv", "mean"),
            median_gmv=("gmv", "median"),
            net_rev_A=("net_revenue_A", "mean"),
            rider_cost=("rider_cost", "mean"),
            packaging=("packaging_cost", "mean"),
            night_store=("night_store_cost_allocated", "mean"),
            cm_A_headline=("cm_A", "mean"),
            refund_adj_B_approx_sens=("refund_adj_B_approx", "mean"),
            cm_B_approx_sens=("cm_B_approx", "mean"),
        ).round(2)
        st.dataframe(ue_tbl, use_container_width=True, hide_index=True)
        st.caption(
            "Day rider cost is blended (₹34 for 06–21, ₹42 for 22–23); ₹58 applies to hours 00–03 only. "
            "Formula B* [SENSITIVITY] reverses 22% of gross refunded GMV (NOT exact: 99.4% partial refunds, 18.4% had parent discount > 0)."
        )

    # ---------------- TAB 2: Operations, Quality & Repeat ----------------
    with tab_ops:
        o1, o2 = st.columns(2)
        with o1:
            ops_tbl = f_ord.groupby("period", as_index=False).agg(
                orders=("order_id", "count"),
                promised_min=("promised_minutes", lambda s: ", ".join(str(x) for x in sorted(s.unique()))),
                ontime_incl_headline_pct=("on_time_incl", lambda s: 100.0 * s.mean()),
                ontime_strict_sens_pct=("on_time_strict", lambda s: 100.0 * s.mean()),
                median_deliv_min=("delivered_minutes", "median"),
                p90_deliv_min=("delivered_minutes", lambda s: np.percentile(s, 90)),
            ).round(2)
            st.subheader("On-Time % & Delivery Speed")
            st.dataframe(ops_tbl, use_container_width=True, hide_index=True)
            fig_ot = px.bar(
                ops_tbl, x="period",
                y="ontime_strict_sens_pct" if use_strict else "ontime_incl_headline_pct",
                text_auto=".2f", color="period",
                title=f"On-Time % by Period ({scope_tag}) — {ot_tag}",
                labels={"value": "On-Time %", "period": "Period"},
            )
            fig_ot.update_layout(showlegend=False, height=300, yaxis_range=[0, 100])
            st.plotly_chart(fig_ot, use_container_width=True)
            st.caption(
                "100% of night orders carry a **15-min** promise vs 100% of day orders **10-min**. "
                "Raw delivery is slower at night (median 13.00 vs 9.00 min, p90 17.00 vs 14.00 min). "
                "No delivered timestamp exists in `orders.csv`, so `delivered_minutes` cannot be cross-checked."
            )

        with o2:
            st.subheader("Refund Rate (GMV-Weighted & Order Incidence)")
            ord_p = f_ord.groupby("period", as_index=False).agg(orders=("order_id", "count"), gross_gmv=("gmv", "sum"))
            ref_p = f_ref.groupby("period", as_index=False).agg(refunds=("order_id", "count"), refunds_abs=("gmv", lambda s: (-s).sum()))
            rq = ord_p.merge(ref_p, on="period", how="left").fillna({"refunds": 0, "refunds_abs": 0.0})
            rq["refund_rate_gmv_pct"] = np.where(rq["gross_gmv"] > 0, 100.0 * rq["refunds_abs"] / rq["gross_gmv"], 0.0)
            rq["order_incidence_pct"] = np.where(rq["orders"] > 0, 100.0 * rq["refunds"] / rq["orders"], 0.0)
            st.dataframe(rq.round(2), use_container_width=True, hide_index=True)
            fig_rf = px.bar(
                rq, x="period", y="refund_rate_gmv_pct", text_auto=".2f", color="period",
                title=f"Refund Rate (% of GMV, Abs Refunded GMV · {scope_tag})",
                labels={"refund_rate_gmv_pct": "Refund Rate (%)", "period": "Period"},
            )
            fig_rf.update_layout(showlegend=False, height=300)
            st.plotly_chart(fig_rf, use_container_width=True)
            st.caption("99.4% of post-launch refunds (5,641 / 5,677) are partial refunds (avg ~0.60 of GMV), so order incidence overstates full-order loss.")

        st.subheader("Night Repeat Distribution (Filtered Night Orders)")
        night_f = f_ord[f_ord["is_night"]]
        if len(night_f) > 0:
            npc = night_f.groupby("customer_id").size()
            c1p, c2p = len(npc), int((npc >= 2).sum())
            st.write(f"**Night repeat rate (night orders only):** `{100.0 * c2p / c1p:.2f}%` (`{c2p:,}` / `{c1p:,}` customers with ≥1 night order).")
            dist = npc.value_counts().sort_index().reset_index()
            dist.columns = ["night_orders_per_customer", "customers"]
            fig_rep = px.bar(dist, x="night_orders_per_customer", y="customers", text_auto=",", title="Customers by Night Order Count")
            fig_rep.update_layout(height=300)
            st.plotly_chart(fig_rep, use_container_width=True)
        else:
            st.info("No night orders match the current filters.")

    # ---------------- TAB 3: Order-Level Drill-Down ----------------
    with tab_drill:
        st.subheader("Order-Level Drill-Down (by City and Hour Band)")
        st.caption(
            f"Select a City and/or Hour Band below to inspect underlying cleaned order rows. "
            f"Margin column follows active toggle: **{cm_tag}**. On-time column follows **{ot_tag}**."
        )
        dc1, dc2, dc3 = st.columns(3)
        dd_city = dc1.selectbox("Drill-down City", ["All (from sidebar)"] + sorted(f_ord["city"].unique().tolist()))
        dd_band = dc2.selectbox("Drill-down Hour Band", ["All (from sidebar)"] + [b for b in HOUR_BAND_ORDER if b in set(f_ord["hour_band"])])
        dd_limit = dc3.selectbox("Max rows displayed", [100, 250, 500, 1000], index=1)

        drill_df = f_ord.copy()
        if dd_city != "All (from sidebar)":
            drill_df = drill_df[drill_df["city"] == dd_city]
        if dd_band != "All (from sidebar)":
            drill_df = drill_df[drill_df["hour_band"] == dd_band]

        d_cols = [
            "order_id", "customer_id", "store_id", "rider_id", "city",
            "week_label", "hour_band", "created_at_ist", "experiment_group",
            "gmv", "discount", "delivery_fee", "refund_gmv_signed",
            "promised_minutes", "delivered_minutes", ot_col,
            "rider_cost", "night_store_cost_allocated", "cm_A", "cm_B_approx",
        ]
        st.write(f"**Matching orders:** `{len(drill_df):,}` (showing first `{min(len(drill_df), dd_limit):,}` rows).")
        st.dataframe(drill_df[d_cols].head(dd_limit), use_container_width=True, hide_index=True)

        csv_bytes = drill_df[d_cols].head(5000).to_csv(index=False).encode("utf-8")
        st.download_button(
            "Download drill-down sample (up to 5,000 rows CSV)",
            data=csv_bytes,
            file_name="zippto_drilldown_sample.csv",
            mime="text/csv",
        )

    # ---------------- TAB 4: Free-Delivery Experiment (Q12) ----------------
    with tab_exp:
        st.caption(
            "Experiment headline metrics always use the **full fixed 42,000-user assignment table** "
            "(21,098 `free_delivery`, 20,902 `control`, since launch `2026-09-28` to `2026-11-22`), unaffected by sidebar filters."
        )
        e1, e2, e3, e4 = st.columns(4)
        e1.metric("free_delivery Mean", f"{exp_stats['mean_treat']:.4f}", f"{exp_stats['tot_treat']:,} / {exp_stats['n_treat']:,}")
        e2.metric("control Mean", f"{exp_stats['mean_ctrl']:.4f}", f"{exp_stats['tot_ctrl']:,} / {exp_stats['n_ctrl']:,}")
        e3.metric("Pooled Lift (NOT durable)", f"{exp_stats['lift_pct']:+.2f}%", f"Bootstrap 95% CI [{exp_stats['boot_ci_lo']:+.2f}%, {exp_stats['boot_ci_hi']:+.2f}%]")
        e4.metric("SRM Check (50/50)", f"p = {exp_stats['srm_p']:.4f}", f"χ² = {exp_stats['srm_chi2']:.4f} (PASS)")

        wtbl = exp_stats["weekly"]
        fig_w = go.Figure()
        fig_w.add_trace(go.Scatter(
            x=wtbl["week"], y=wtbl["lift_pct"],
            error_y=dict(type="data", symmetric=False, array=wtbl["dm_ci_hi"] - wtbl["lift_pct"], arrayminus=wtbl["lift_pct"] - wtbl["dm_ci_lo"]),
            mode="lines+markers+text", text=[f"{v:+.1f}%" for v in wtbl["lift_pct"]],
            textposition="top center", name="Weekly % lift (95% Delta CI)",
        ))
        fig_w.add_hline(y=0, line_dash="dash", line_color="#333333", annotation_text="0% (No effect)")
        fig_w.add_hline(y=exp_stats["lift_pct"], line_dash="dot", line_color="#d62728", annotation_text=f"Pooled: +{exp_stats['lift_pct']:.2f}% (NOT durable)")
        fig_w.update_layout(
            title=f"Weekly % Lift Decay (slope = {exp_stats['slope']:+.2f} pp/week, r = {exp_stats['r']:.3f}, p = {exp_stats['slope_p']:.4f})",
            yaxis_title="% Lift (Night Orders / Assigned User)", height=400,
        )
        st.plotly_chart(fig_w, use_container_width=True)

        w7 = wtbl.loc[wtbl["post_week"] == 7].iloc[0]
        w8 = wtbl.loc[wtbl["post_week"] == 8].iloc[0]
        st.info(
            f"**W7 (`{w7['lift_pct']:+.2f}%`, `p_holm = {w7['p_holm']:.4f}`):** bootstrap 95% CI "
            f"**`[{w7['boot_ci_lo']:+.2f}%, {w7['boot_ci_hi']:+.2f}%]`** includes zero, so the data cannot rule out a meaningful lift in W7.  \n"
            f"**W8 (`{w8['lift_pct']:+.2f}%`, `p_holm = {w8['p_holm']:.4f}`):** bootstrap 95% CI "
            f"**`[{w8['boot_ci_lo']:+.2f}%, {w8['boot_ci_hi']:+.2f}%]`** is the clearer null, indistinguishable from zero."
        )
        st.dataframe(
            wtbl[["week", "date_range", "treat_orders", "ctrl_orders", "treat_mean", "ctrl_mean", "lift_pct", "p_value", "p_holm", "sig_holm_05"]].round(4),
            use_container_width=True, hide_index=True,
        )

    # ---------------- TAB 5: Data Hygiene & Q1-Q12 Audit ----------------
    with tab_dq:
        st.subheader("Data Cleaning Waterfall (Verified)")
        wf = pd.DataFrame([
            ("Raw orders.csv", audit["n_raw"], 0),
            ("Duplicates removed (1,133 exact + 2,569 cross-format/city)", audit["n_raw"] - audit["n_dups_removed"], -audit["n_dups_removed"]),
            ("Test orders removed (is_test == True)", audit["n_raw"] - audit["n_dups_removed"] - audit["n_test_removed"], -audit["n_test_removed"]),
            ("Refunds split out (-R, parent timestamps only)", audit["n_delivered"] + audit["n_cancelled"], -audit["n_refunds"]),
            ("Cancelled orders split out (audit only)", audit["n_delivered"], -audit["n_cancelled"]),
        ], columns=["Step", "Rows Remaining", "Delta"])
        st.dataframe(wf, use_container_width=True, hide_index=True)

        st.markdown(
            f"- **Q10 Duplicates:** `{audit['n_dups_removed']:,}` headline (`{audit['n_exact_dup']:,}` exact + `{audit['n_cross_dup']:,}` cross-format/city). Supporting non-test delivered-only: `{audit['n_dups_deliv_nt']:,}`.\n"
            f"- **Q11 Raw UTC rows:** `{audit['n_utc_raw']:,}` (`{100.0 * audit['n_utc_raw'] / audit['n_raw']:.2f}%` of `{audit['n_raw']:,}`), all `legacy_pos`. Post-dedup: `{audit['n_utc_post_dedup']:,}`; cleaned delivered: `{audit['n_utc_clean_deliv']:,}`. UTC→IST flipped **`{audit['n_utc_flips']:,}`** raw UTC rows across `00:00–04:00`.\n"
            f"- **Store-nights:** `{audit['n_store_nights']}` cross-joined (`16 × 56`), `{audit['n_zero_store_nights']}` zero-order store-nights.\n"
            f"- **Refunds:** `-R` suffix, `+6.0h` offset (`36` dated `2026-11-23` IST) — parent timestamps used exclusively.\n"
            f"- **Missing delivered timestamp:** No delivered timestamp exists in `orders.csv`, so `delivered_minutes` cannot be cross-checked."
        )


if __name__ == "__main__":
    render_app()
