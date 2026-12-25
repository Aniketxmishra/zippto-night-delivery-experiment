# Zippto Night Owl dataset (v1.1)

India AI Open, Round 2, Data Analyst (Build).

- `orders.csv`: about 340,000 raw order rows over 16 weeks (from 3 August 2026), with promo codes, delivery fees, promised and delivered minutes, refunds (negative rows, status REFUNDED) and real-world mess: duplicates, city spellings, UTC and IST timestamps mixed (`source_system`), test orders.
- `customers.csv`, `stores.csv`, `riders.csv`: dimensions.
- `experiment_assignment.csv`: each customer's group (`free_delivery` or `control`) for the night free-delivery experiment.
- `cost_sheet.json`, `cost_rider_by_hour.csv`: margin, packaging, night store and rider costs.
- `questions.md`: the 12 business questions and the definitions to use.

v1.1 adds `questions.md` and this README. The data files are unchanged from v1.

## Deliverables & Notebooks

- **`analysis_submission.ipynb`** — **Main deliverable:** clean, self-contained 9-section submission notebook (setup via `ZIPPTO_DATA_DIR`, named cleaning functions, dynamic Data Quality summary, Q1–Q12 answers, unit economics, experiment deep dive, dynamic consolidated Q1–Q12 table & recommendation, and judgment calls/interpretations).
- **`analysis_working_log.ipynb`** — **Process record:** full original working notebook containing all exploratory discovery checks and step-by-step approval checkpoints (contents preserved unchanged).
- **`cleaning_log.md`** — Full approved cleaning decision log and data-quality notes.
- **`dashboard.py`** & **`requirements.txt`** — Interactive Streamlit M5 dashboard and pinned dependencies.

## Running the M5 Dashboard (`dashboard.py`) on a New Machine

1. **Create and activate a virtual environment (Python 3.11+ recommended):**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
   *(On macOS/Linux: `source .venv/bin/activate`)*

2. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

3. **Set the data folder (optional):**
   By default, `dashboard.py` looks for `orders.csv`, `customers.csv`, `stores.csv`, `riders.csv`, `experiment_assignment.csv`, `cost_rider_by_hour.csv`, and `cost_sheet.json` in the same folder as `dashboard.py`. To point to another directory, set `ZIPPTO_DATA_DIR`:
   ```powershell
   $env:ZIPPTO_DATA_DIR = "C:\path\to\zippto_data"
   ```
   *(On macOS/Linux: `export ZIPPTO_DATA_DIR=/path/to/zippto_data`)*

4. **Launch the dashboard:**
   ```powershell
   streamlit run dashboard.py
   ```
   Default view opens on **Since launch (`2026-09-28` to `2026-11-22`)**, **Formula A (Headline)**, and **Inclusive `<=` On-Time (Headline)**. Formula B\* and Strict `<` on-time toggles are labelled as sensitivities.

