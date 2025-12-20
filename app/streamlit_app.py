from __future__ import annotations

from pathlib import Path
from typing import Dict, List

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st


@st.cache_data(show_spinner=False)
def load_data(parquet_path: Path) -> pd.DataFrame:
    """Load the Kickbase dataset from Parquet."""
    if not parquet_path.exists():
        st.error(
            f"Data file not found at {parquet_path}. "
            "Please ensure data/kickbase_data.parquet is available."
        )
        st.stop()

    try:
        df = pd.read_parquet(parquet_path)
    except Exception as exc:  # pragma: no cover - UI error path
        st.error(f"Failed to load dataset: {exc}")
        st.stop()

    return df


def get_numeric_columns(df: pd.DataFrame) -> List[str]:
    return [col for col in df.columns if pd.api.types.is_numeric_dtype(df[col])]


def build_numeric_filters(df: pd.DataFrame, columns: List[str]) -> Dict[str, tuple]:
    filters: Dict[str, tuple] = {}
    with st.sidebar.expander("Numeric filters", expanded=True):
        for col in columns:
            series = df[col].dropna()
            if series.empty:
                continue
            min_val, max_val = float(series.min()), float(series.max())
            is_int_like = (
                pd.api.types.is_integer_dtype(series)
                or (pd.api.types.is_float_dtype(series) and series.mod(1).eq(0).all())
            )
            format_str = "%'.0f" if is_int_like else "%'.2f"
            if min_val == max_val:
                filters[col] = (min_val, max_val)
                st.write(f"{col}: single value {min_val:,.0f}" if is_int_like else f"{col}: single value {min_val:,.2f}")
                continue

            start, end = st.slider(
                f"{col}",
                min_value=min_val,
                max_value=max_val,
                value=(min_val, max_val),
                step=(max_val - min_val) / 100 or 1.0,
                format=format_str,
            )
            filters[col] = (start, end)
    return filters


def apply_filters(df: pd.DataFrame, filters: Dict[str, tuple]) -> pd.DataFrame:
    filtered = df.copy()

    teams = sorted(filtered["team"].dropna().unique()) if "team" in filtered else []
    positions = sorted(filtered["pos"].dropna().unique()) if "pos" in filtered else []

    with st.sidebar.expander("Categorical filters", expanded=True):
        selected_teams = st.multiselect("Team", teams, default=teams)
        selected_positions = st.multiselect("Position", positions, default=positions)

    if teams:
        filtered = filtered[filtered["team"].isin(selected_teams)]
    if positions:
        filtered = filtered[filtered["pos"].isin(selected_positions)]

    for col, (start, end) in filters.items():
        if col in filtered:
            filtered = filtered[filtered[col].between(start, end)]

    return filtered


def _interpolate_color(start_rgb: tuple, end_rgb: tuple, t: float) -> str:
    r = int(start_rgb[0] + (end_rgb[0] - start_rgb[0]) * t)
    g = int(start_rgb[1] + (end_rgb[1] - start_rgb[1]) * t)
    b = int(start_rgb[2] + (end_rgb[2] - start_rgb[2]) * t)
    return f"#{r:02x}{g:02x}{b:02x}"


def _value_to_color(value: float, vmin: float, vmax: float, green_low: bool) -> str:
    if pd.isna(value):
        return ""
    if vmin == vmax:
        t = 0.5
    else:
        t = (value - vmin) / (vmax - vmin)
    t = min(max(t, 0.0), 1.0)

    green = (31, 111, 62)
    yellow = (107, 95, 42)
    red = (122, 38, 32)
    low_color, mid_color, high_color = (green, yellow, red) if green_low else (red, yellow, green)

    if t <= 0.5:
        return _interpolate_color(low_color, mid_color, t * 2)
    return _interpolate_color(mid_color, high_color, (t - 0.5) * 2)


def _styled_player_table(table_df: pd.DataFrame) -> pd.io.formats.style.Styler:
    numeric_cols = [col for col in table_df.columns if pd.api.types.is_numeric_dtype(table_df[col])]
    formatters: Dict[str, str] = {}
    for col in numeric_cols:
        if pd.api.types.is_integer_dtype(table_df[col]):
            formatters[col] = "{:,.0f}"
        else:
            formatters[col] = "{:,.2f}"

    green_low_cols = {"mv", "rank", "rank_pos"}
    green_high_cols = {"tp", "tp_per_mio", "ph_mean_per_mio"}

    def style_column(series: pd.Series, green_low: bool) -> List[str]:
        vmin = series.min(skipna=True)
        vmax = series.max(skipna=True)
        styles: List[str] = []
        for value in series:
            color = _value_to_color(value, vmin, vmax, green_low)
            styles.append(f"background-color: {color}" if color else "")
        return styles

    styler = table_df.style.format(formatters)
    for col in numeric_cols:
        green_low = col in green_low_cols
        if col.startswith("g-") or col.startswith("ph_mean") or col in green_high_cols:
            green_low = False
        styler = styler.apply(style_column, subset=[col], green_low=green_low)
    return styler


def enforce_selection(table_df: pd.DataFrame) -> List[str]:
    initial = st.session_state.get("selected_players", [])
    options = table_df["name"].dropna().tolist() if "name" in table_df else []
    default = [name for name in initial if name in options]
    selected = st.multiselect("Select players for comparison", options=options, default=default)
    st.session_state["selected_players"] = selected
    return selected


def scatter_plot(df: pd.DataFrame, numeric_cols: List[str]):
    st.subheader("Value vs performance")
    if df.empty:
        st.info("No rows match the current filters.")
        return

    if len(numeric_cols) < 2:
        st.info("At least two numeric columns are required for the scatter plot.")
        return

    default_x = "mv" if "mv" in numeric_cols else numeric_cols[0]
    default_y = "tp" if "tp" in numeric_cols else numeric_cols[1]

    col1, col2, col3 = st.columns([1, 1, 1])
    with col1:
        x_metric = st.selectbox("X-axis", numeric_cols, index=numeric_cols.index(default_x))
    with col2:
        y_metric = st.selectbox("Y-axis", numeric_cols, index=numeric_cols.index(default_y))
    color_options = [c for c in ["pos", "team"] if c in df.columns]
    with col3:
        color_by = st.selectbox("Color by", color_options) if color_options else None

    tooltip_cols = [c for c in ["name", "team", "pos", x_metric, y_metric] if c in df.columns]

    chart = (
        alt.Chart(df)
        .mark_circle(size=70, opacity=0.7)
        .encode(
            x=alt.X(x_metric, title=x_metric),
            y=alt.Y(y_metric, title=y_metric),
            color=alt.Color(color_by, legend=alt.Legend()) if color_by else alt.value("#1f77b4"),
            tooltip=tooltip_cols,
        )
        .interactive()
    )
    st.altair_chart(chart, width="stretch")


def normalize_metrics(df: pd.DataFrame, metrics: List[str]) -> pd.DataFrame:
    normalized = df.copy()
    for metric in metrics:
        series = normalized[metric]
        min_val, max_val = series.min(), series.max()
        if pd.isna(min_val) or pd.isna(max_val):
            normalized[metric] = np.nan
            continue
        span = max_val - min_val
        if span == 0:
            normalized[metric] = 0.5
        else:
            normalized[metric] = (series - min_val) / span
    return normalized


def radar_chart(df: pd.DataFrame, selected_players: List[str], metrics: List[str]):
    st.subheader("Player comparison (Radar)")
    if not metrics:
        st.info("Select at least one metric for comparison.")
        return

    if not selected_players:
        st.info("Select players in the table to view the radar chart.")
        return

    if len(selected_players) > 3:
        st.warning("Please select up to three players for comparison.")
        return

    available = df[df["name"].isin(selected_players)].copy()
    if available.empty:
        st.info("Selected players are not in the filtered dataset.")
        return

    normalized = normalize_metrics(df[metrics], metrics)
    merged = available[["name"] + metrics].merge(
        normalized[metrics], left_index=True, right_index=True, suffixes=("", "_norm")
    )

    melted_rows = []
    for _, row in merged.iterrows():
        for metric in metrics:
            melted_rows.append(
                {
                    "name": row["name"],
                    "metric": metric,
                    "value": row[f"{metric}_norm"],
                    "raw": row[metric],
                }
            )
    chart_df = pd.DataFrame(melted_rows)

    # Close the radar loop by repeating the first metric
    first_metric = metrics[0]
    loop_rows = chart_df[chart_df["metric"] == first_metric].copy()
    chart_df = pd.concat([chart_df, loop_rows], ignore_index=True)

    angle_scale = alt.Scale(domain=metrics + [first_metric], range=[0, 2 * np.pi])
    chart = (
        alt.Chart(chart_df)
        .mark_line(point=True)
        .encode(
            theta=alt.Theta("metric", type="nominal", scale=angle_scale),
            radius=alt.Radius("value", scale=alt.Scale(domain=[0, 1], nice=False)),
            color="name",
            tooltip=["name", "metric", alt.Tooltip("raw", title="Value")],
        )
    )
    st.altair_chart(chart, width="stretch")


def correlation_heatmap(df: pd.DataFrame, numeric_cols: List[str]):
    st.subheader("Correlation heatmap")
    if not numeric_cols:
        st.info("No numeric columns available for correlation analysis.")
        return

    default_metrics = [c for c in ["mv", "tp", "tp_per_mio", "ph_mean_5", "ph_mean_per_mio"] if c in numeric_cols]
    metrics = st.multiselect("Metrics", options=numeric_cols, default=default_metrics or numeric_cols[:5])
    use_absolute = st.checkbox("Use absolute correlation", value=False)

    if len(metrics) < 2:
        st.info("Select at least two metrics to compute correlations.")
        return

    corr_df = df[metrics].corr().abs() if use_absolute else df[metrics].corr()
    corr_df = corr_df.fillna(0)
    melted = corr_df.reset_index().melt("index")
    melted.columns = ["metric_x", "metric_y", "correlation"]

    chart = (
        alt.Chart(melted)
        .mark_rect()
        .encode(
            x=alt.X("metric_x", sort=metrics),
            y=alt.Y("metric_y", sort=metrics),
            color=alt.Color("correlation", scale=alt.Scale(scheme="blueorange", domain=[-1, 1])),
            tooltip=["metric_x", "metric_y", alt.Tooltip("correlation", format=".2f")],
        )
    )
    st.altair_chart(chart, width="stretch")


def main():
    st.set_page_config(page_title="Kickbase Analytics", layout="wide")
    st.title("Kickbase Analytics Dashboard")
    st.caption("Powered by kickbase_data.parquet")

    data_path = Path("data/kickbase_data.parquet")
    df = load_data(data_path)

    mandatory_columns = [
        "name",
        "team",
        "pos",
        "mv",
        "tp",
        "rank",
        "rank_pos",
        "ph_mean_5",
        "tp_per_mio",
        "ph_mean_per_mio",
        "tp_rank",
    ]
    g_columns = ["g-4", "g-3", "g-2", "g-1", "g0"]
    required_columns = mandatory_columns + g_columns

    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        st.warning("Missing expected columns: " + ", ".join(missing))

    numeric_cols = get_numeric_columns(df)
    matchday_cols = [col for col in g_columns if col in df.columns]

    filters = build_numeric_filters(df, [c for c in numeric_cols if c not in ["team", "pos"]])
    filtered_df = apply_filters(df, filters)

    st.subheader("Player table")
    st.caption("Use the filters in the sidebar to refine the dataset. Select players for comparison using the checkboxes.")
    if filtered_df.empty:
        st.info("No rows match the current filters.")
        st.stop()

    table_df = filtered_df.copy()
    styled_table = _styled_player_table(table_df)
    st.dataframe(styled_table, hide_index=True, use_container_width=True)
    selected_players = enforce_selection(table_df)

    scatter_plot(filtered_df, numeric_cols)

    radar_metrics_options = [
        col
        for col in ["tp", "ph_mean_5", "tp_per_mio", "ph_mean_per_mio"] + matchday_cols
        if col in df.columns
    ]
    default_radar_metrics = [m for m in ["tp", "ph_mean_5", "tp_per_mio", "ph_mean_per_mio"] if m in radar_metrics_options]
    radar_metrics = st.multiselect(
        "Radar metrics",
        options=radar_metrics_options,
        default=default_radar_metrics,
        help="Metrics are normalized using min-max scaling within the filtered dataset.",
    )
    radar_chart(filtered_df, selected_players, radar_metrics)

    correlation_heatmap(filtered_df, numeric_cols)


if __name__ == "__main__":
    main()
