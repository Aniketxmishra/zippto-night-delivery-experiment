# Zippto Night Owl: Night Delivery Experiment Analysis

India AI Open, Round 2, Data Analyst (Build). Analysis of whether Zippto should extend its midnight-to-4 AM delivery window, using unit economics, an experiment readout, and an interactive dashboard.

**Headline recommendation:** do not extend free night delivery on current evidence. Night orders are contribution-margin negative (−₹21.52 per order under the headline formula), and the free-delivery lift fades to no measurable effect by Week 8.

## Data (not included in this repo)

The raw dataset is **not** committed to this repository. Download it from the link in the case brief:

https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip

Unzip it and place these files in the **project root** (the same folder as `dashboard.py`):

- `orders.csv`
- `customers.csv`
- `stores.csv`
- `riders.csv`
- `experiment_assignment.csv`
- `cost_rider_by_hour.csv`
- `cost_sheet.json`

`questions.md` (the 12 business questions) and `README.md` describe the dataset. The data files are unchanged from v1.1 of the case brief.

To keep the data elsewhere, set `ZIPPTO_DATA_DIR` to that folder (see the dashboard section below).

## Deliverables

- **`analysis_submission.ipynb`**: main deliverable. Self-contained 9-section notebook covering setup, cleaning, the 12 business questions, unit economics, the experiment, a consolidated answer table, and judgment calls.
- **`analysis_working_log.ipynb`**: process record. The full working notebook with exploratory discovery checks and approval checkpoints, kept unchanged.
- **`cleaning_log.md`**: approved cleaning decisions with rows affected before and after.
- **`dashboard.py`** and **`requirements.txt`**: interactive Streamlit dashboard and pinned dependencies.
- **`parity_check.py`** and **`parity_blended_16wk.py`**: consistency checks comparing the dashboard against notebook outputs. These confirm the rebuild matches; they are not independent verification.
- **[`CFO_memo.pdf`](CFO_memo.pdf)**: one-page executive memo summarizing the recommendation, evidence, risks, and reconsideration criteria (source: [`CFO_memo.md`](CFO_memo.md)).

## Setup

1. Create and activate a virtual environment (Python 3.11 recommended):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
   On macOS/Linux: `source .venv/bin/activate`

2. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```

3. Download and place the data as described above.

## Running the notebook

Open `analysis_submission.ipynb` and run **Restart and Run All** from the project root. It reads the data from the project root, or from `ZIPPTO_DATA_DIR` if set.

## Running the dashboard

```powershell
streamlit run dashboard.py
```

The default view opens on **Since launch (2026-09-28 to 2026-11-22)**, with **Formula A (headline)** and **inclusive `<=` on-time (headline)**. Formula B\* and strict `<` on-time are labelled as sensitivities.

To point at a data folder elsewhere on Windows PowerShell:
```powershell
$env:ZIPPTO_DATA_DIR = "C:\path\to\zippto_data"
```
On macOS/Linux: `export ZIPPTO_DATA_DIR=/path/to/zippto_data`
