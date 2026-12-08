"""Recomendaciones basadas en indicadores agregados observados en los datos."""

import numpy as np
import pandas as pd

# Umbrales operativos orientativos; cada recomendación reporta su criterio y valor.
LOW_AVAILABILITY_THRESHOLD = 0.85
LOW_PERFORMANCE_THRESHOLD = 0.85
HIGH_DEFECT_RATE_THRESHOLD = 0.05
LOW_PLAN_ATTAINMENT_THRESHOLD = 0.90
PLANNED_TIME_MIN = 480


def _validate_columns(df: pd.DataFrame, required: set[str]) -> None:
    """Valida las columnas mínimas para evaluar recomendaciones."""
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"Faltan columnas requeridas: {', '.join(sorted(missing))}")


def _number(df: pd.DataFrame, column: str) -> pd.Series:
    """Lee una columna como numérica sin mutar el DataFrame de entrada."""
    return pd.to_numeric(df[column], errors="coerce")


def generate_recommendations(df: pd.DataFrame) -> list[dict[str, object]]:
    """Genera acciones solo cuando los indicadores agregados cruzan sus umbrales.

    Retorna una lista de diccionarios con ``category``, ``message``, ``value`` y
    ``threshold`` para facilitar su presentación en Streamlit. Los umbrales son
    referencias iniciales y deben ajustarse a la política real de la planta.
    """
    required = {
        "machine_id", "produced_units", "planned_units", "defective_units",
        "operating_time_min", "ideal_cycle_time_sec",
    }
    _validate_columns(df, required)
    if df.empty:
        return []

    produced = _number(df, "produced_units")
    planned = _number(df, "planned_units")
    defective = _number(df, "defective_units")
    operating_min = _number(df, "operating_time_min")
    cycle_sec = _number(df, "ideal_cycle_time_sec")
    if (defective > produced).fillna(False).any():
        raise ValueError("Hay registros donde defective_units supera produced_units.")

    total_produced = produced.sum(min_count=1)
    total_operating_min = operating_min.sum(min_count=1)
    indicators: dict[str, float] = {}
    indicators["availability"] = float(total_operating_min / (len(df) * PLANNED_TIME_MIN)) if pd.notna(total_operating_min) else np.nan
    operating_seconds = total_operating_min * 60
    ideal_seconds = (produced * cycle_sec).sum(min_count=1)
    indicators["performance"] = float(ideal_seconds / operating_seconds) if operating_seconds > 0 and pd.notna(ideal_seconds) else np.nan
    total_good = (produced - defective).sum(min_count=1)
    indicators["quality"] = float(total_good / total_produced) if total_produced > 0 and pd.notna(total_good) else np.nan
    total_planned = planned.sum(min_count=1)
    indicators["plan_attainment"] = float(total_produced / total_planned) if total_planned > 0 and pd.notna(total_produced) else np.nan
    indicators["defect_rate"] = float(defective.sum(min_count=1) / total_produced) if total_produced > 0 else np.nan

    recommendations: list[dict[str, object]] = []

    def add_if_below(category: str, value: float, threshold: float, message: str) -> None:
        if np.isfinite(value) and value < threshold:
            recommendations.append({"category": category, "message": message, "value": value, "threshold": threshold})

    add_if_below(
        "availability", indicators["availability"], LOW_AVAILABILITY_THRESHOLD,
        "Revisar las causas de parada y priorizar acciones sobre los tiempos improductivos.",
    )
    add_if_below(
        "performance", indicators["performance"], LOW_PERFORMANCE_THRESHOLD,
        "Revisar microparadas, velocidad de operación y consistencia del ciclo ideal registrado.",
    )
    defect_rate = indicators["defect_rate"]
    if np.isfinite(defect_rate) and defect_rate > HIGH_DEFECT_RATE_THRESHOLD:
        recommendations.append({
            "category": "quality",
            "message": "Analizar defectos por máquina y causa para priorizar acciones de control de proceso.",
            "value": defect_rate,
            "threshold": HIGH_DEFECT_RATE_THRESHOLD,
        })
    add_if_below(
        "plan_attainment", indicators["plan_attainment"], LOW_PLAN_ATTAINMENT_THRESHOLD,
        "Revisar la programación del turno y las restricciones de capacidad frente al plan.",
    )

    # Ciclo real promedio; registros sin producción no permiten definir ciclo y se omiten.
    cycle_work = df[["machine_id"]].copy()
    if "machine_name" in df.columns:
        cycle_work["machine_name"] = df["machine_name"]
    cycle_work["actual_cycle_time_sec"] = (operating_min * 60 / produced.replace(0, np.nan))
    group_keys = ["machine_id"] + (["machine_name"] if "machine_name" in cycle_work.columns else [])
    cycle_avgs = (
        cycle_work.dropna(subset=["actual_cycle_time_sec"])
        .groupby(group_keys, as_index=False, dropna=False)["actual_cycle_time_sec"]
        .mean()
    )
    if not cycle_avgs.empty:
        bottleneck = cycle_avgs.loc[cycle_avgs["actual_cycle_time_sec"].idxmax()]
        machine_name = bottleneck["machine_name"] if "machine_name" in bottleneck.index else bottleneck["machine_id"]
        recommendations.append({
            "category": "bottleneck",
            "message": f"Evaluar capacidad y acumulación de trabajo en {machine_name}, que presenta el mayor ciclo real promedio.",
            "machine_id": bottleneck["machine_id"],
            "machine_name": machine_name,
            "value": float(bottleneck["actual_cycle_time_sec"]),
            "unit": "seconds per unit",
        })

    return recommendations


# Alias descriptivo para quien prefiera nombrar explícitamente el cálculo de la lista.
calculate_recommendations = generate_recommendations
