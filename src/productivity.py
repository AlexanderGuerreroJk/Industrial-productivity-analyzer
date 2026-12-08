"""Indicadores de productividad calculados por registro y por máquina."""

import numpy as np
import pandas as pd


def _validate_columns(df: pd.DataFrame, required: set[str]) -> None:
    """Comprueba que el DataFrame tenga todas las columnas requeridas."""
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"Faltan columnas requeridas: {', '.join(sorted(missing))}")


def _numeric_column(df: pd.DataFrame, column: str) -> pd.Series:
    """Convierte una columna a valores numéricos sin cambiar el DataFrame original."""
    return pd.to_numeric(df[column], errors="coerce")


def calculate_productivity(df: pd.DataFrame) -> pd.Series:
    """Devuelve unidades producidas por hora operativa para cada registro.

    Si el tiempo operativo es cero, el resultado es NaN porque la tasa no está definida.
    """
    _validate_columns(df, {"produced_units", "operating_time_min"})
    if df.empty:
        return pd.Series(index=df.index, dtype=float, name="units_per_operating_hour")

    produced = _numeric_column(df, "produced_units")
    operating_hours = _numeric_column(df, "operating_time_min") / 60
    return (produced / operating_hours.replace(0, np.nan)).rename("units_per_operating_hour")


def calculate_plan_attainment(df: pd.DataFrame) -> pd.Series:
    """Devuelve el cumplimiento del plan por registro, expresado en porcentaje.

    Un plan igual a cero produce NaN, ya que el porcentaje no está definido.
    """
    _validate_columns(df, {"produced_units", "planned_units"})
    if df.empty:
        return pd.Series(index=df.index, dtype=float, name="plan_attainment_pct")

    produced = _numeric_column(df, "produced_units")
    planned = _numeric_column(df, "planned_units").replace(0, np.nan)
    return (produced / planned * 100).rename("plan_attainment_pct")


def calculate_machine_productivity(df: pd.DataFrame) -> pd.DataFrame:
    """Resume producción, horas operativas y productividad ponderada por máquina."""
    _validate_columns(df, {"machine_id", "produced_units", "operating_time_min"})
    result_columns = ["machine_id", "produced_units", "operating_time_min", "units_per_operating_hour"]
    if "machine_name" in df.columns:
        result_columns.insert(1, "machine_name")
    if df.empty:
        return pd.DataFrame(columns=result_columns)

    group_keys = ["machine_id"]
    if "machine_name" in df.columns:
        group_keys.append("machine_name")
    working = df[group_keys].copy()
    working["produced_units"] = _numeric_column(df, "produced_units")
    working["operating_time_min"] = _numeric_column(df, "operating_time_min")
    summary = working.groupby(group_keys, as_index=False, dropna=False).agg(
        produced_units=("produced_units", "sum"),
        operating_time_min=("operating_time_min", "sum"),
    )
    hours = summary["operating_time_min"] / 60
    summary["units_per_operating_hour"] = summary["produced_units"] / hours.replace(0, np.nan)
    return summary[result_columns]
