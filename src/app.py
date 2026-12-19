"""Dashboard interattiva di Business Intelligence realizzata con Streamlit e Plotly.

Espone i KPI di sintesi, l'andamento temporale, la classifica dei primi 5
fornitori per fatturato, la distribuzione per zona e categoria di servizio,
con filtri dinamici combinabili nella barra laterale.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from queries import AnalyticsRepository


st.set_page_config(
    page_title="BI Dashboard – Startup Servizi On-Demand",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


class DashboardApp:
    """Interfaccia analitica interattiva della startup on-demand."""

    def __init__(self, repo: AnalyticsRepository) -> None:
        self.repo = repo

    @staticmethod
    def apply_chart_style(figure: go.Figure) -> None:
        """Uniforma font, sfondi e griglie dei grafici Plotly."""
        figure.update_layout(
            font=dict(
                family="Segoe UI, Arial, sans-serif",
                size=10,
                color="#26364A",
            ),
            paper_bgcolor="rgba(0, 0, 0, 0)",
            plot_bgcolor="rgba(0, 0, 0, 0)",
            legend=dict(font=dict(color="#425168")),
        )
        figure.update_xaxes(
            gridcolor="#E5E9EF",
            linecolor="#D8DEE8",
            zerolinecolor="#D8DEE8",
        )
        figure.update_yaxes(
            gridcolor="#E5E9EF",
            linecolor="#D8DEE8",
            zerolinecolor="#D8DEE8",
        )

    def render_sidebar_filters(self, options: dict[str, Any]) -> dict[str, Any]:
        """Renderizza i filtri dinamici nella barra laterale."""
        logo_path = Path(__file__).resolve().parent.parent / "img" / "bi_startup_logo.png"
        st.sidebar.image(str(logo_path), width=220)
        st.sidebar.header("Filtri di Analisi")
        st.sidebar.caption(
            "Periodo, zona e categoria"
        )

        min_dt = datetime.strptime(options["min_date"], "%Y-%m-%d").date()
        max_dt = datetime.strptime(options["max_date"], "%Y-%m-%d").date()

        date_selection = st.sidebar.date_input(
            "Intervallo temporale",
            value=(min_dt, max_dt),
            min_value=min_dt,
            max_value=max_dt,
        )
        if isinstance(date_selection, tuple) and len(date_selection) == 2:
            start_date, end_date = date_selection
        else:
            start_date = end_date = (
                date_selection[0] if isinstance(date_selection, tuple) else date_selection
            )

        selected_zones = st.sidebar.multiselect(
            "Area geografica (Zona)",
            options=options["zones"],
            default=options["zones"],
        )

        selected_categories = st.sidebar.multiselect(
            "Categoria di servizio",
            options=options["categories"],
            default=options["categories"],
        )

        st.sidebar.divider()
        st.sidebar.caption("Dati sintetici · SQLite · Star Schema")

        return {
            "data_inizio": start_date.strftime("%Y-%m-%d"),
            "data_fine": end_date.strftime("%Y-%m-%d"),
            "zone": selected_zones,
            "categorie": selected_categories,
        }

    def render_kpi_cards(self, kpis: dict[str, Any]) -> None:
        """Visualizza la fascia superiore degli indicatori chiave di prestazione."""
        c1, c2, c3, c4, c5 = st.columns(5)

        c1.metric(
            label="Richieste Totali",
            value=f"{int(kpis['totale_richieste']):,}".replace(",", "."),
            help="Numero complessivo di richieste nel segmento selezionato.",
        )
        c2.metric(
            label="Incassi Complessivi",
            value=f"€ {float(kpis['incassi_totali']):,.2f}"
            .replace(",", "X")
            .replace(".", ",")
            .replace("X", "."),
            help="Somma degli importi delle richieste non annullate.",
        )
        c3.metric(
            label="Tempo Medio Erogazione",
            value=f"{float(kpis['tempo_medio_min']):.1f} min",
            help="Durata media di erogazione calcolata sulle richieste valide.",
        )
        c4.metric(
            label="Clienti Attivi",
            value=f"{int(kpis['clienti_attivi']):,}".replace(",", "."),
            help="Clienti distinti con almeno una richiesta non annullata.",
        )
        c5.metric(
            label="Tasso di Fidelizzazione",
            value=f"{float(kpis['tasso_fidelizzazione_pct']):.1f}%",
            help="Quota di clienti attivi con almeno 2 richieste valide nel periodo.",
        )

    def render_charts(self, filters: dict[str, Any]) -> None:
        """Renderizza i quattro grafici principali in una griglia compatta."""
        df_time = self.repo.get_time_series(filters)
        df_top = self.repo.get_top_suppliers(filters, limit=5)
        df_zone = self.repo.get_zone_distribution(filters)
        df_cat = self.repo.get_category_distribution(filters)
        df_slot = self.repo.get_time_slot_status(filters)

        col_left, col_right = st.columns([1.2, 1.0])

        with col_left:
            with st.container(border=True):
                st.markdown("**Andamento delle richieste nel tempo**")
                if not df_time.empty:
                    df_time["data"] = pd.to_datetime(df_time["data"])
                    df_weekly = (
                        df_time.set_index("data")
                        .resample("W-MON")
                        .agg({"richieste": "sum", "incassi": "sum"})
                        .reset_index()
                    )
                    mesi_italiani = {
                        1: "Gennaio",
                        2: "Febbraio",
                        3: "Marzo",
                        4: "Aprile",
                        5: "Maggio",
                        6: "Giugno",
                        7: "Luglio",
                        8: "Agosto",
                        9: "Settembre",
                        10: "Ottobre",
                        11: "Novembre",
                        12: "Dicembre",
                    }
                    mesi_presenti = df_weekly["data"].dt.to_period("M")
                    tickvals = [
                        df_weekly.loc[mesi_presenti == mese, "data"].iloc[0]
                        for mese in mesi_presenti.drop_duplicates()
                    ]
                    ticktext = [
                        f"{mesi_italiani[data.month]} {data.year}" for data in tickvals
                    ]
                    fig_time = px.line(
                        df_weekly,
                        x="data",
                        y="richieste",
                        markers=True,
                        labels={"data": "Mese", "richieste": "Richieste"},
                        color_discrete_sequence=["#16B58A"],
                        line_shape="spline",
                    )
                    fig_time.update_traces(
                        line=dict(width=2.5, color="#16B58A"),
                        marker=dict(size=4, color="#16B58A"),
                        fill="tozeroy",
                        fillcolor="rgba(22, 181, 138, 0.20)",
                        hovertemplate="Settimana: %{x|%d/%m/%Y}<br>"
                        "Richieste: %{y}<extra></extra>",
                    )
                    fig_time.update_layout(
                        height=205,
                        margin=dict(l=8, r=8, t=5, b=5),
                        hovermode="x unified",
                        xaxis=dict(
                            tickmode="array",
                            tickvals=tickvals,
                            ticktext=ticktext,
                            tickangle=-30,
                            title=None,
                            automargin=True,
                        ),
                        yaxis=dict(title=None, rangemode="tozero"),
                    )
                    self.apply_chart_style(fig_time)
                    st.plotly_chart(
                        fig_time, use_container_width=True, config={"displayModeBar": False}
                    )
                else:
                    st.info("Nessun dato temporale per i filtri selezionati.")

        with col_right:
            with st.container(border=True):
                st.markdown("**Top 5 fornitori per incassi**")
                if not df_top.empty:
                    df_top_sorted = df_top.sort_values("incassi_totali", ascending=True)
                    fig_top = px.bar(
                        df_top_sorted,
                        x="incassi_totali",
                        y="fornitore",
                        orientation="h",
                        text="incassi_totali",
                        custom_data=["categoria_servizio"],
                        labels={
                            "incassi_totali": "Incassi (€)",
                            "fornitore": "Fornitore",
                            "categoria_servizio": "Categoria",
                        },
                        color_discrete_sequence=["#294B78"],
                    )
                    fig_top.update_traces(
                        texttemplate="€ %{text:,.0f}",
                        textposition="outside",
                        cliponaxis=False,
                        textfont_size=10,
                        hovertemplate=(
                            "%{y}<br>Incassi: € %{x:,.2f}<br>"
                            "Categoria: %{customdata[0]}<extra></extra>"
                        ),
                    )
                    fig_top.update_layout(
                        height=205,
                        margin=dict(l=5, r=45, t=5, b=5),
                        showlegend=False,
                        xaxis=dict(title=None, showgrid=True, zeroline=False),
                        yaxis=dict(title=None, automargin=True),
                    )
                    self.apply_chart_style(fig_top)
                    st.plotly_chart(
                        fig_top, use_container_width=True, config={"displayModeBar": False}
                    )
                else:
                    st.info("Nessun fornitore con incassi nel segmento selezionato.")

        col_z, col_c = st.columns(2)

        with col_z:
            with st.container(border=True):
                st.markdown("**Distribuzione delle richieste per zona**")
                if not df_zone.empty:
                    fig_zone = px.bar(
                        df_zone,
                        x="zona",
                        y="richieste",
                        text="richieste",
                        color="tempo_medio_min",
                        color_continuous_scale=["#C8EEE2", "#16B58A"],
                        labels={
                            "zona": "Zona",
                            "richieste": "Richieste",
                            "tempo_medio_min": "Tempo medio (min)",
                        },
                    )
                    fig_zone.update_traces(
                        textposition="outside",
                        cliponaxis=False,
                        marker_line_width=0,
                    )
                    fig_zone.update_layout(
                        height=205,
                        margin=dict(l=5, r=5, t=5, b=5),
                        coloraxis_colorbar=dict(
                            title="Minuti",
                            thickness=10,
                            len=0.7,
                        ),
                        xaxis=dict(title=None),
                        yaxis=dict(title=None, rangemode="tozero"),
                    )
                    self.apply_chart_style(fig_zone)
                    st.plotly_chart(
                        fig_zone, use_container_width=True, config={"displayModeBar": False}
                    )
                else:
                    st.info("Nessun dato territoriale disponibile.")

        with col_c:
            with st.container(border=True):
                st.markdown("**Richieste per categoria di servizio**")
                if not df_cat.empty:
                    fig_cat = px.pie(
                        df_cat,
                        names="categoria",
                        values="richieste",
                        hole=0.55,
                        color="categoria",
                        color_discrete_map={
                            "Consegna Express": "#16B58A",
                            "Manutenzione Casa": "#F5A623",
                            "Assistenza IT": "#E85B5B",
                            "Pulizie": "#438FCD",
                            "Benessere": "#C361A8",
                        },
                    )
                    fig_cat.update_traces(
                        textposition="inside",
                        textinfo="percent",
                        hole=0.55,
                        marker_line_color="white",
                        marker_line_width=2,
                    )
                    fig_cat.update_layout(
                        height=205,
                        margin=dict(l=5, r=5, t=5, b=5),
                        legend=dict(
                            orientation="v",
                            yanchor="middle",
                            y=0.5,
                            xanchor="left",
                            x=1.0,
                            font=dict(size=10),
                        ),
                    )
                    self.apply_chart_style(fig_cat)
                    st.plotly_chart(
                        fig_cat, use_container_width=True, config={"displayModeBar": False}
                    )
                else:
                    st.info("Nessuna categoria disponibile per i filtri correnti.")

        with st.expander("Dettagli aggiuntivi: fasce orarie e dati dei fornitori"):
            detail_slot, detail_suppliers = st.columns(2)
            with detail_slot:
                st.markdown("**Richieste per fascia oraria e stato**")
                if not df_slot.empty:
                    slot_order = [
                        "Mattina (07-10)",
                        "Pranzo (11-14)",
                        "Pomeriggio (15-17)",
                        "Sera (18-21)",
                        "Notte (22-06)",
                    ]
                    fig_slot = px.bar(
                        df_slot,
                        x="fascia_oraria",
                        y="richieste",
                        color="stato",
                        barmode="stack",
                        category_orders={"fascia_oraria": slot_order},
                        color_discrete_map={
                            "Completata": "#2e7d32",
                            "In ritardo": "#ed6c02",
                            "Annullata": "#c62828",
                        },
                        labels={
                            "fascia_oraria": "Fascia oraria",
                            "richieste": "Richieste",
                            "stato": "Stato",
                        },
                    )
                    fig_slot.update_layout(
                        height=240,
                        margin=dict(l=5, r=5, t=5, b=5),
                    )
                    st.plotly_chart(
                        fig_slot,
                        use_container_width=True,
                        config={"displayModeBar": False},
                    )
                else:
                    st.info("Nessuna richiesta nelle fasce orarie selezionate.")
            with detail_suppliers:
                st.markdown("**Dettaglio Top 5 fornitori**")
                if not df_top.empty:
                    st.dataframe(
                        df_top.rename(
                            columns={
                                "fornitore": "Fornitore",
                                "categoria_servizio": "Categoria",
                                "zona": "Zona",
                                "richieste_evase": "Richieste",
                                "incassi_totali": "Incassi (€)",
                                "tempo_medio_min": "Tempo medio (min)",
                            }
                        ),
                        use_container_width=True,
                        hide_index=True,
                    )

    def main(self) -> None:
        """Punto di ingresso principale dell'applicazione Streamlit."""
        st.markdown(
            """
            <style>
            html, body, [data-testid="stAppViewContainer"] {
                background-color: #F4F6FA;
                color: #26364A;
                font-family: "Segoe UI", Arial, sans-serif;
            }
            [data-testid="stAppViewContainer"] .main .block-container {
                max-width: 100%;
                padding: 0.8rem 1.35rem 0.35rem;
            }
            [data-testid="stHeader"] {
                height: 0.4rem;
                background: transparent;
            }
            [data-testid="stSidebar"] {
                min-width: 265px;
                max-width: 265px;
                background: #ffffff;
                border-right: 1px solid #dce2eb;
            }
            [data-testid="stSidebar"] .block-container {
                padding-top: 1rem;
            }
            [data-testid="stSidebar"] [data-testid="stDateInput"] {
                width: calc(100% + 1rem) !important;
                max-width: none !important;
            }
            [data-testid="stSidebar"] .react-aria-ComboBox:has(
                input[aria-label="Area geografica (Zona)"]
            ) {
                width: calc(100% + 1rem) !important;
                max-width: none !important;
            }
            [data-testid="stSidebar"] .react-aria-ComboBox:has(
                input[aria-label="Area geografica (Zona)"]
            ) > [role="group"] {
                width: 100% !important;
                box-sizing: border-box !important;
            }
            [data-testid="stSidebar"] .react-aria-ComboBox:has(
                input[aria-label="Categoria di servizio"]
            ) {
                width: calc(100% + 1rem) !important;
                max-width: none !important;
            }
            [data-testid="stSidebar"] .react-aria-ComboBox:has(
                input[aria-label="Categoria di servizio"]
            ) > [role="group"] {
                height: auto !important;
                min-height: 11rem !important;
                width: 100% !important;
                box-sizing: border-box !important;
            }
            [data-testid="stSidebar"] [data-testid="stMultiSelect"]:has(
                input[aria-label="Categoria di servizio"]
            ) [data-testid="stMultiSelectTagsContainer"] {
                height: auto !important;
                min-height: 11rem !important;
                max-height: none !important;
                overflow: visible !important;
                align-content: flex-start !important;
                box-sizing: border-box !important;
            }
            [data-testid="stVerticalBlock"] {
                gap: 0.55rem;
            }
            .stApp h1 {
                color: #24466f;
                font-size: 1.55rem;
                margin-bottom: 0;
                padding-bottom: 0;
                letter-spacing: 0.015em;
                text-transform: uppercase;
            }
            .stApp [data-testid="stCaptionContainer"] {
                color: #5d6878;
                font-size: 0.8rem;
            }
            [data-testid="stSidebar"] [data-testid="stMultiSelectTagsContainer"]
                span[aria-label]:not([aria-label="Selected values"]) {
                background-color: #DCE8F5 !important;
                color: #24466F !important;
                border: 1px solid #B7C9DF !important;
                border-radius: 0.35rem !important;
            }
            [data-testid="stMetric"] {
                height: 100%;
                padding: 0.65rem 0.75rem;
                background: #ffffff;
                border: 1px solid #d8dee8;
                border-radius: 0.6rem;
                box-shadow: 0 1px 3px rgba(34, 55, 80, 0.08);
            }
            [data-testid="stMetricLabel"] p {
                color: #4b586a;
                font-size: 0.76rem;
            }
            [data-testid="stMetricValue"] {
                color: #24466f;
                font-size: 1.45rem;
            }
            [data-testid="stVerticalBlockBorderWrapper"] {
                background: #ffffff;
                border-color: #d8dee8;
                border-radius: 0.6rem;
                box-shadow: 0 1px 3px rgba(34, 55, 80, 0.07);
            }
            [data-testid="stPlotlyChart"] {
                margin-top: -0.2rem;
            }
            @media (max-height: 800px) {
                [data-testid="stAppViewContainer"] .main .block-container {
                    padding-top: 0.45rem;
                    padding-bottom: 0.2rem;
                }
                .stApp h1 {
                    font-size: 1.35rem;
                }
                [data-testid="stMetric"] {
                    padding: 0.45rem 0.6rem;
                }
            }
            </style>
            """,
            unsafe_allow_html=True,
        )
        st.title("Startup Servizi On-Demand — Dashboard BI")
        st.caption(
            "Monitoraggio operativo e finanziario · Project Work"
        )

        if not self.repo.db_exists():
            st.error(
                "Archivio analitico SQLite non trovato. Eseguire prima da terminale:\n\n"
                "`python src/generate_data.py && python src/etl_pipeline.py`"
            )
            return

        options = self.repo.get_filter_options()
        filters = self.render_sidebar_filters(options)
        kpis = self.repo.get_kpi_summary(filters)

        if int(kpis["totale_richieste"]) == 0:
            self.render_kpi_cards(kpis)
            st.warning(
                "Nessuna richiesta corrisponde alla combinazione di filtri selezionata. "
                "Ampliare l'intervallo temporale o selezionare almeno una zona e una categoria."
            )
            return

        self.render_kpi_cards(kpis)
        st.caption(
            f"Richieste in ritardo: **{kpis['tasso_ritardi_pct']}%**"
            f"  ·  Annullamenti: **{kpis['tasso_annullamenti_pct']}%**"
        )
        self.render_charts(filters)


if __name__ == "__main__":
    repository = AnalyticsRepository()
    app = DashboardApp(repository)
    app.main()
