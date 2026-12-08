"""Interfaz principal del Industrial Productivity Analyzer."""

from pathlib import Path
import tempfile
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.bottleneck import calculate_actual_cycle_time, identify_bottleneck
from src.data_loader import load_production_data
from src.oee import calculate_availability, calculate_oee, calculate_performance, calculate_quality
from src.productivity import calculate_machine_productivity, calculate_plan_attainment, calculate_productivity
from src.quality import analyze_defects_by_machine, calculate_good_units
from src.recommendations import generate_recommendations
from src.report_generator import export_to_excel, export_to_pdf

st.set_page_config(
    page_title="Industrial Productivity Analyzer",
    page_icon="🏭",
    layout="wide",
    initial_sidebar_state="expanded",
)

PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_DATA_PATH = PROJECT_ROOT / "data" / "production_sample.xlsx"
SECTIONS = [
    "Dashboard general", "Productividad", "Indicadores OEE",
    "Cuellos de botella", "Calidad", "Recomendaciones", "Reportes",
]

# Estilos sobrios para mantener las métricas y los gráficos como foco principal.
st.markdown(
    """
    <style>
      .block-container {padding-top: 1.7rem; padding-bottom: 2.5rem; max-width: 1500px;}
      [data-testid="stMetric"] {background:#ffffff; border:1px solid #e6ebef; padding:12px 10px; border-radius:12px; min-width:0;}
      [data-testid="stMetricLabel"] {color:#526273; font-weight:600;}
      [data-testid="stMetricValue"] {color:#15324b; overflow:visible;}
      [data-testid="stMetricValue"] div {font-size:clamp(1.05rem, 1.6vw, 1.45rem) !important; letter-spacing:-0.035em; white-space:nowrap;}
      [data-testid="stMetricLabel"] p {font-size:0.78rem; line-height:1.2; white-space:normal;}
      div[data-testid="stSidebar"] {background:#f5f8fa;}
      .section-caption {color:#657789; font-size:0.96rem; margin-top:-0.55rem;}
      hr {border-color:#e6ebef;}
    </style>
    """,
    unsafe_allow_html=True,
)


def styled_chart(fig):
    """Aplica un estilo visual consistente a los gráficos Plotly."""
    fig.update_layout(
        template="plotly_white",
        font={"family": "Arial, sans-serif", "color": "#243b53", "size": 12},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin={"l": 12, "r": 12, "t": 48, "b": 12},
        legend_title_text="",
    )
    fig.update_xaxes(showgrid=False, linecolor="#dce3e8")
    fig.update_yaxes(gridcolor="#edf1f4", zerolinecolor="#dce3e8")
    return fig


def show_empty_state() -> None:
    """Muestra una indicación cuando los filtros excluyen todos los registros."""
    st.info("No hay registros para los filtros seleccionados. Ajusta el período, la máquina o el turno.")


def render_dashboard(data: pd.DataFrame) -> None:
    """Presenta el resumen general y la evolución de producción."""
    st.title("Dashboard general")
    st.markdown('<p class="section-caption">Resumen de producción, calidad y eficiencia del período seleccionado.</p>', unsafe_allow_html=True)
    if data.empty:
        show_empty_state()
        return

    total_produced = int(data["produced_units"].sum())
    total_defective = int(data["defective_units"].sum())
    total_good = int(calculate_good_units(data).sum())
    oee_value = calculate_oee(data).mean()

    cols = st.columns(4)
    cols[0].metric("Producción total", f"{total_produced:,.0f} u")
    cols[1].metric("Unidades defectuosas", f"{total_defective:,.0f} u")
    cols[2].metric("Unidades buenas", f"{total_good:,.0f} u")
    cols[3].metric("OEE general", f"{oee_value:.1%}" if pd.notna(oee_value) else "N/D")

    st.caption("OEE: promedio del OEE por registro (turno), calculado como disponibilidad × rendimiento × calidad.")
    left, right = st.columns(2)
    with left:
        st.subheader("Producción por máquina")
        machine_data = data.groupby(["machine_id", "machine_name"], as_index=False)["produced_units"].sum()
        machine_data = machine_data.sort_values("produced_units", ascending=True)
        fig = px.bar(machine_data, x="produced_units", y="machine_name", orientation="h", color="produced_units", color_continuous_scale=["#b9d8e5", "#087e8b"], labels={"produced_units": "Unidades producidas", "machine_name": "Máquina"})
        fig.update_layout(coloraxis_showscale=False)
        st.plotly_chart(styled_chart(fig), width="stretch")
    with right:
        st.subheader("Evolución diaria")
        daily = data.groupby("date", as_index=False)["produced_units"].sum().sort_values("date")
        fig = px.line(daily, x="date", y="produced_units", markers=True, labels={"date": "Fecha", "produced_units": "Unidades producidas"})
        fig.update_traces(line_color="#087e8b", marker_color="#087e8b")
        st.plotly_chart(styled_chart(fig), width="stretch")


def render_productivity(data: pd.DataFrame) -> None:
    """Muestra productividad y cumplimiento de plan por máquina."""
    st.title("Productividad")
    st.markdown('<p class="section-caption">La productividad relaciona unidades producidas con horas operativas; el cumplimiento compara producción real y planificada.</p>', unsafe_allow_html=True)
    if data.empty:
        show_empty_state()
        return

    machine_productivity = calculate_machine_productivity(data)
    attainment = calculate_plan_attainment(data)
    overall_attainment = attainment.mean()
    productivity_by_record = calculate_productivity(data)
    mean_productivity = productivity_by_record.mean()
    st.metric("Productividad promedio por turno", f"{mean_productivity:,.2f} u/h" if pd.notna(mean_productivity) else "N/D")
    st.metric("Cumplimiento promedio por turno", f"{overall_attainment:.2f}%" if pd.notna(overall_attainment) else "N/D")
    st.caption("Las tasas por máquina son ponderadas: unidades totales ÷ horas operativas totales. El cumplimiento global es el promedio de los porcentajes por registro.")

    attainment_by_machine = data[["machine_id", "machine_name"]].copy()
    attainment_by_machine["plan_attainment_pct"] = attainment
    attainment_by_machine = attainment_by_machine.groupby(["machine_id", "machine_name"], as_index=False)["plan_attainment_pct"].mean()
    chart_data = machine_productivity.merge(attainment_by_machine, on=["machine_id", "machine_name"], how="left")
    left, right = st.columns(2)
    with left:
        st.subheader("Productividad por máquina")
        fig = px.bar(chart_data.sort_values("units_per_operating_hour"), x="units_per_operating_hour", y="machine_name", orientation="h", color="units_per_operating_hour", color_continuous_scale=["#b9d8e5", "#087e8b"], labels={"units_per_operating_hour": "Unidades / hora operativa", "machine_name": "Máquina"})
        fig.update_layout(coloraxis_showscale=False)
        st.plotly_chart(styled_chart(fig), width="stretch")
    with right:
        st.subheader("Cumplimiento del plan")
        fig = px.bar(chart_data.sort_values("plan_attainment_pct"), x="plan_attainment_pct", y="machine_name", orientation="h", color="plan_attainment_pct", color_continuous_scale=["#f3c677", "#087e8b"], labels={"plan_attainment_pct": "Cumplimiento (%)", "machine_name": "Máquina"})
        fig.add_vline(x=100, line_dash="dash", line_color="#d97706", annotation_text="Plan = 100%")
        fig.update_layout(coloraxis_showscale=False)
        st.plotly_chart(styled_chart(fig), width="stretch")
    with st.expander("Ver detalle por máquina"):
        st.dataframe(chart_data, width="stretch", hide_index=True)


def render_oee(data: pd.DataFrame) -> None:
    """Presenta los componentes del OEE y señala rendimientos sobre el ideal."""
    st.title("Indicadores OEE")
    st.markdown('<p class="section-caption">OEE = disponibilidad × rendimiento × calidad. Los componentes se muestran como razones porcentuales del promedio por turno.</p>', unsafe_allow_html=True)
    if data.empty:
        show_empty_state()
        return

    availability = calculate_availability(data).mean()
    performance = calculate_performance(data)
    performance_mean = performance.mean()
    quality = calculate_quality(data).mean()
    oee = calculate_oee(data).mean()
    values = [availability, performance_mean, quality, oee]
    labels = ["Disponibilidad", "Rendimiento", "Calidad", "OEE"]
    cols = st.columns(4)
    for column, label, value in zip(cols, labels, values):
        column.metric(label, f"{value:.1%}" if pd.notna(value) else "N/D")
    st.caption("Disponibilidad = tiempo operativo / 480 min; rendimiento = producción × ciclo ideal / tiempo operativo; calidad = unidades buenas / unidades producidas.")

    if performance.gt(1).any():
        st.warning(f"El rendimiento supera el 100 % en {int(performance.gt(1).sum())} registro(s). Revisa la producción, el ciclo ideal y el tiempo operativo.")
    components = pd.DataFrame({"Indicador": labels[:3], "Porcentaje": [value * 100 for value in values[:3]]})
    fig = px.bar(components, x="Indicador", y="Porcentaje", color="Indicador", color_discrete_sequence=["#087e8b", "#e6a23c", "#5a8f7b"], labels={"Porcentaje": "Porcentaje (%)"})
    fig.update_layout(showlegend=False)
    st.plotly_chart(styled_chart(fig), width="stretch")


def render_bottlenecks(data: pd.DataFrame) -> None:
    """Compara ciclos reales y muestra el mayor promedio observado."""
    st.title("Cuellos de botella")
    st.markdown('<p class="section-caption">El ciclo real se calcula como tiempo operativo en segundos ÷ unidades producidas.</p>', unsafe_allow_html=True)
    if data.empty:
        show_empty_state()
        return

    bottleneck = identify_bottleneck(data)
    if bottleneck is None:
        st.info("No se puede calcular el ciclo real porque no hay producción válida en el período.")
        return
    st.metric("Mayor ciclo real promedio", f"{bottleneck['average_actual_cycle_time_sec']:.2f} s/u", bottleneck["machine_name"])
    st.caption("La máquina destacada es un posible cuello de botella según el ciclo promedio; validar con colas, secuencia y demanda del proceso.")
    chart_data = data[["machine_id", "machine_name"]].copy()
    chart_data["actual_cycle_time_sec"] = calculate_actual_cycle_time(data)
    chart_data = chart_data.groupby(["machine_id", "machine_name"], as_index=False)["actual_cycle_time_sec"].mean().dropna()
    chart_data = chart_data.sort_values("actual_cycle_time_sec", ascending=True)
    fig = px.bar(chart_data, x="actual_cycle_time_sec", y="machine_name", orientation="h", color="actual_cycle_time_sec", color_continuous_scale=["#b9d8e5", "#c2413b"], labels={"actual_cycle_time_sec": "Segundos por unidad", "machine_name": "Máquina"})
    fig.update_layout(coloraxis_showscale=False)
    st.plotly_chart(styled_chart(fig), width="stretch")


def render_quality(data: pd.DataFrame) -> None:
    """Muestra la tasa y distribución de defectos, incluido el Pareto por máquina."""
    st.title("Calidad")
    st.markdown('<p class="section-caption">Las unidades buenas son producción total menos unidades defectuosas; la tasa usa unidades producidas como denominador.</p>', unsafe_allow_html=True)
    if data.empty:
        show_empty_state()
        return

    summary = analyze_defects_by_machine(data).sort_values("defective_units", ascending=False)
    total_produced = summary["produced_units"].sum()
    total_defects = summary["defective_units"].sum()
    defect_rate = total_defects / total_produced if total_produced else np.nan
    cols = st.columns(3)
    cols[0].metric("Porcentaje de defectos", f"{defect_rate:.2%}" if pd.notna(defect_rate) else "N/D")
    cols[1].metric("Unidades defectuosas", f"{total_defects:,.0f}")
    cols[2].metric("Unidades buenas", f"{summary['good_units'].sum():,.0f}")
    st.caption("El porcentaje general se calcula como defectos totales ÷ producción total.")

    pareto = summary.copy()
    pareto["Acumulado (%)"] = pareto["defective_units"].cumsum() / total_defects * 100 if total_defects else 0
    fig = go.Figure()
    fig.add_trace(go.Bar(x=pareto["machine_name"], y=pareto["defective_units"], name="Unidades defectuosas", marker_color="#d97966"))
    fig.add_trace(go.Scatter(x=pareto["machine_name"], y=pareto["Acumulado (%)"], name="Acumulado (%)", yaxis="y2", mode="lines+markers", line={"color": "#087e8b", "width": 3}))
    fig.update_layout(
        title="Pareto de defectos por máquina",
        xaxis_title="Máquina",
        yaxis={"title": "Unidades defectuosas"},
        yaxis2={"title": "Acumulado (%)", "overlaying": "y", "side": "right", "range": [0, 105]},
        legend={"orientation": "h", "y": 1.12},
    )
    st.plotly_chart(styled_chart(fig), width="stretch")
    with st.expander("Ver detalle de calidad por máquina"):
        st.dataframe(summary, width="stretch", hide_index=True)


def render_recommendations(data: pd.DataFrame) -> None:
    """Presenta recomendaciones y sus valores/criterios de soporte."""
    st.title("Recomendaciones")
    st.markdown('<p class="section-caption">Acciones basadas en umbrales operativos definidos en el módulo de recomendaciones.</p>', unsafe_allow_html=True)
    if data.empty:
        show_empty_state()
        return

    recommendations = generate_recommendations(data)
    if not recommendations:
        st.success("No se activaron recomendaciones con los umbrales configurados para este período.")
        return
    titles = {
        "availability": "Disponibilidad",
        "performance": "Rendimiento",
        "quality": "Calidad",
        "plan_attainment": "Cumplimiento del plan",
        "bottleneck": "Posible cuello de botella",
    }
    for item in recommendations:
        with st.container(border=True):
            st.subheader(titles.get(item["category"], item["category"].title()))
            st.write(item["message"])
            if item["category"] == "bottleneck":
                st.caption(f"{item['machine_id']} · {item['machine_name']} · Ciclo promedio: {item['value']:.2f} s/u")
            else:
                st.caption(f"Indicador: {item['value']:.2%} · Umbral: {item['threshold']:.0%}")
    st.caption("Los umbrales son referencias iniciales de análisis y deben ajustarse a los objetivos de la planta.")


def render_reports(data: pd.DataFrame) -> None:
    """Genera descargas Excel y PDF usando exactamente los filtros activos."""
    st.title("Reportes")
    st.markdown(
        '<p class="section-caption">Descarga los indicadores y análisis correspondientes a los filtros seleccionados.</p>',
        unsafe_allow_html=True,
    )
    st.info(f"Los reportes incluirán {len(data):,} registros del período, máquinas y turnos visibles.")

    try:
        with tempfile.TemporaryDirectory(prefix="ipa_reportes_") as temporary_directory:
            excel_path = Path(temporary_directory) / "reporte_productividad.xlsx"
            pdf_path = Path(temporary_directory) / "reporte_productividad.pdf"
            export_to_excel(data, excel_path)
            export_to_pdf(data, pdf_path)
            excel_bytes = excel_path.read_bytes()
            pdf_bytes = pdf_path.read_bytes()
    except Exception as error:
        st.error(f"No se pudieron generar los reportes: {error}")
        return

    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    excel_column, pdf_column = st.columns(2)
    with excel_column:
        st.download_button(
            "Descargar reporte Excel",
            data=excel_bytes,
            file_name=f"reporte_productividad_{timestamp}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
    with pdf_column:
        st.download_button(
            "Descargar reporte PDF",
            data=pdf_bytes,
            file_name=f"reporte_productividad_{timestamp}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )


# Controles de fuente y filtros comunes para las seis secciones.
st.sidebar.title("🏭 Productivity Analyzer")
st.sidebar.caption("Análisis de producción manufacturera")
section = st.sidebar.radio("Navegación", SECTIONS, label_visibility="visible")
st.sidebar.divider()
uploaded_file = st.sidebar.file_uploader("Cargar datos de producción", type=["xlsx", "csv"], help="El archivo debe contener las columnas requeridas del modelo de producción.")

try:
    if uploaded_file is not None:
        source_data = load_production_data(uploaded_file)
        source_label = uploaded_file.name
    else:
        source_data = load_production_data(DEFAULT_DATA_PATH)
        source_label = "production_sample.xlsx (datos sintéticos)"
except FileNotFoundError:
    st.error(f"No se encontró el archivo de datos predeterminado: {DEFAULT_DATA_PATH}")
    st.stop()
except Exception as error:
    st.error(f"No se pudieron cargar o validar los datos: {error}")
    st.stop()

st.sidebar.caption(f"Fuente: {source_label}")
if source_data.empty:
    st.warning("El archivo no contiene registros.")
    filtered_data = source_data.copy()
else:
    date_min = source_data["date"].min().date()
    date_max = source_data["date"].max().date()
    date_range = st.sidebar.date_input("Período", value=(date_min, date_max), min_value=date_min, max_value=date_max)
    machine_labels = {
        f"{row.machine_id} — {row.machine_name}": row.machine_id
        for row in source_data[["machine_id", "machine_name"]].drop_duplicates().itertuples(index=False)
    }
    selected_machine_labels = st.sidebar.multiselect("Máquinas", list(machine_labels), default=list(machine_labels))
    shift_options = sorted(source_data["shift"].dropna().unique().tolist())
    selected_shifts = st.sidebar.multiselect("Turnos", shift_options, default=shift_options)

    if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
        start_date, end_date = date_range
    else:
        start_date = end_date = date_range
    selected_machine_ids = [machine_labels[label] for label in selected_machine_labels]
    date_mask = source_data["date"].dt.date.between(start_date, end_date)
    filtered_data = source_data.loc[
        date_mask
        & source_data["machine_id"].isin(selected_machine_ids)
        & source_data["shift"].isin(selected_shifts)
    ].copy()

st.caption(f"Período visible: {len(filtered_data):,} de {len(source_data):,} registros")
if not filtered_data.empty:
    duration_mismatch = (filtered_data["operating_time_min"] + filtered_data["downtime_min"]).ne(480)
    if duration_mismatch.any():
        st.warning(f"{int(duration_mismatch.sum())} registro(s) no suman 480 minutos operativos y de parada. La disponibilidad sigue usando el turno planificado fijo de 480 minutos.")

renderers = {
    "Dashboard general": render_dashboard,
    "Productividad": render_productivity,
    "Indicadores OEE": render_oee,
    "Cuellos de botella": render_bottlenecks,
    "Calidad": render_quality,
    "Recomendaciones": render_recommendations,
    "Reportes": render_reports,
}
renderers[section](filtered_data)







