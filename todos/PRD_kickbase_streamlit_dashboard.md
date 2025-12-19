# PRD – Kickbase Analytics Dashboard (Final)

## 1. Purpose

Build a local Streamlit analytics application for Kickbase data that:

1. Always displays the full player table (see schema below)
2. Allows sorting and per-column filtering directly in the table
3. Adds three analytical visualizations:
   - Scatter plot (value vs performance)
   - Player comparison radar chart
   - Correlation heatmap
4. Uses the existing Parquet file as the single source of truth
5. Is designed to be extended, not rewritten

---

## 2. Mandatory Precondition (IMPORTANT)

Before writing any UI or visualization code, inspect the existing notebooks to understand the dataset.

### Notebooks to review

notebooks/
- analysis-price-points.ipynb
- player-sata.ipynb

### Why this is required

- The Parquet file contains derived metrics and rolling statistics
- Column semantics (e.g. g-4, ph_mean_5, tp_per_mio) are defined in notebooks
- Agents must not guess meanings or invent schema assumptions

Do not proceed without reviewing these notebooks.

---

## 3. Data Source

Primary dataset:

data/kickbase_data.parquet

This file is the only data source for the application.

---

## 4. Mandatory Table (Non-Negotiable)

The application must include a table containing at minimum the following columns:

- name: Player name
- team: Team
- pos: Position (GK, DEF, MID, ATT)
- mv: Market value
- tp: Total points
- g-4 to g0: Matchday-specific performance values
- ph_mean_5: Mean points over last 5 games
- tp_per_mio: Points per million market value
- ph_mean_per_mio: Efficiency metric
- tp_rank: Rank by total points

### Table requirements

- Sorting by clicking column headers
- Per-column filtering:
  - numeric range filters for numeric columns
  - categorical filters for team and pos
- Multi-row selection (required for player comparison)

This table must always be present.

---

## 5. Application Structure

Do not restructure existing files.

Add only:

app/
- streamlit_app.py

Existing notebooks remain unchanged and serve as documentation and reference.

---

## 6. Visualization Requirements

All visualizations must operate on the filtered table dataset.

---

## Visualization 2 – Scatter Plot (Value vs Performance)

### Purpose

Identify:
- undervalued players
- inefficient high-cost players
- positional or team-based clusters

### Inputs

- X-axis default: mv
- Y-axis default: tp or tp_per_mio
- Axes selectable from numeric columns only

### Controls

- Dropdown: X metric
- Dropdown: Y metric
- Color by pos or team

### Behavior

- Uses only filtered rows
- Hover tooltip shows name, team, position, and metric values

---

## Visualization 3 – Player Comparison (Radar Chart)

### Purpose

Compare players across performance and efficiency metrics.

### Inputs

- Selected players from table (minimum 1, maximum 3)
- Metrics selectable from:
  - tp
  - ph_mean_5
  - tp_per_mio
  - ph_mean_per_mio
  - selected g-* columns

### Processing

- Metrics must be normalized (min–max) using the filtered dataset

### Behavior

- No player selected shows an instructional message
- More than 3 players selected shows a warning and disables the chart

---

## Visualization 6 – Correlation Heatmap

### Purpose

Understand relationships between value, performance, and efficiency.

### Inputs

- Numeric columns only
- Default metric set:
  - mv
  - tp
  - tp_per_mio
  - ph_mean_5
  - ph_mean_per_mio

### Controls

- Metric multi-select
- Toggle for signed versus absolute correlation

### Behavior

- Correlation recomputed on filter change
- Missing values handled safely

---

## 7. Interaction Rules

1. The table is the source of truth
2. All charts react to table filters
3. Charts never mutate table state
4. Selection flows from table to radar chart

---

## 8. Non-Functional Requirements

- App must start via:
  streamlit run app/streamlit_app.py
- No absolute paths
- No schema guessing
- Must work with the existing Parquet file unchanged

---

## 9. Acceptance Criteria

- Table displays all mandatory columns
- Table supports sorting and filtering
- Scatter plot updates with filters
- Radar chart reflects selected players
- Correlation heatmap renders selected metrics
- Notebooks remain unchanged
- No hardcoded assumptions about schema

---

## 10. Instructions for Codex / Agents

Before implementing anything:
1. Open and inspect analysis-price-points.ipynb and player-sata.ipynb
2. Confirm column meanings and numeric semantics
3. Do not guess or invent schema details

Proceed incrementally:
1. Load Parquet and render table
2. Add filtering and sorting
3. Add scatter plot
4. Add radar chart
5. Add correlation heatmap
