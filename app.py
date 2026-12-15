from pathlib import Path

import matplotlib.pyplot as plt
import streamlit as st

from copilot_core import (
    DB_PATH,
    FALLBACK_CASSETTE,
    execute_readonly_sql,
    generate_analysis,
)

BASE_DIR = Path(__file__).parent

st.set_page_config(page_title="Tally", layout="wide")

# Deliberate editorial light styling: single teal accent (#0F766E), high contrast, no glow.
st.markdown(
    """
    <style>
    .stButton > button { cursor: pointer; border-radius: 6px; }
    .stMetric { border: 1px solid #E5E7EB; padding: 12px; border-radius: 6px; background: #FFFFFF; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Tally")
st.caption(
    "Read-only SQL analytics and data governance assistant backed by SQLite, Pydantic schema validation, and PostgreSQL/Metabase parity."
)

if not DB_PATH.exists():
    st.error("Database file data/tally.db not found. Run python load_sqlite.py first.")
    st.stop()

kpi_df = execute_readonly_sql(
    "SELECT COUNT(*) AS orders, ROUND(SUM(sales), 2) AS sales, "
    "ROUND(SUM(profit), 2) AS profit, "
    "ROUND(100.0 * SUM(profit) / NULLIF(SUM(sales), 0), 2) AS margin "
    "FROM retail_orders"
)
row = kpi_df.iloc[0]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Clean Orders", f"{int(row['orders']):,}")
c2.metric("Total Sales", f"${row['sales']:,.2f}")
c3.metric("Total Profit", f"${row['profit']:,.2f}")
c4.metric("Gross Margin", f"{row['margin']:.2f}%")

st.subheader("Ask a business question")
preset_labels = list(FALLBACK_CASSETTE.keys())
selected_preset = st.selectbox(
    "Choose a preset analytical question or type your own below",
    options=[""] + preset_labels,
    format_func=lambda x: "Select a preset question..." if x == "" else x.capitalize(),
)

with st.form("query_form"):
    user_question = st.text_input(
        "Business question (English or Indonesian)",
        value=selected_preset,
        placeholder="Example: Why did November Furniture margin drop?",
    )
    run_clicked = st.form_submit_button("Run Read-Only Analysis", type="primary")

if run_clicked:
    if not user_question.strip():
        st.info("Enter a business question or select a preset above to run an analysis.")
    else:
        with st.spinner("Validating question and executing read-only SQL..."):
            try:
                analysis, source_mode = generate_analysis(user_question)
                result_df = execute_readonly_sql(analysis.sql_query)
            except (ValueError, PermissionError) as err:
                st.error(f"Request blocked: {err}")
            except Exception as err:
                st.error(f"Query execution failed: {err}")
            else:
                st.caption(f"Execution mode: `{source_mode}` | Returned `{len(result_df)}` rows")
                st.markdown(f"**Insight:** {analysis.business_insight}")
                st.markdown(f"**Caveat:** {analysis.caveat}")

                with st.expander("Inspect validated SQL query", expanded=True):
                    st.code(analysis.sql_query, language="sql")

                if result_df.empty:
                    st.warning("The query succeeded but returned zero matching rows.")
                else:
                    st.dataframe(result_df, width="stretch")
                    st.download_button(
                        label="Download result CSV",
                        data=result_df.to_csv(index=False).encode("utf-8"),
                        file_name="tally_query_result.csv",
                        mime="text/csv",
                    )

                    numeric_cols = result_df.select_dtypes(include="number").columns.tolist()
                    if analysis.chart_type in ("bar", "line") and len(result_df) > 1 and numeric_cols:
                        x_col = result_df.columns[0]
                        y_col = numeric_cols[-1]
                        fig, ax = plt.subplots(figsize=(8, 3.5))
                        if analysis.chart_type == "line":
                            ax.plot(result_df[x_col].astype(str), result_df[y_col], marker="o", color="#0F766E")
                        else:
                            ax.bar(result_df[x_col].astype(str), result_df[y_col], color="#0F766E")
                        ax.set_title(f"{y_col} by {x_col}")
                        ax.tick_params(axis="x", rotation=30)
                        fig.tight_layout()
                        st.pyplot(fig)

dict_path = BASE_DIR / "DATA_DICTIONARY.md"
if dict_path.exists():
    with st.expander("Data Dictionary & KPI Governance Reference"):
        st.markdown(dict_path.read_text(encoding="utf-8"))
