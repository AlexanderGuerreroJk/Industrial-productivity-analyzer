"""Componentes del Overall Equipment Effectiveness (OEE)."""

import warnings

import numpy as np
import pandas as pd

PLANNED_TIME_MIN = 480


def _validate_columns(df: pd.DataFrame, required: set[str]) -> None:
    """Comprueba que el DataFrame tenga todas las columnas requeridas."""
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"Faltan columnas requeridas: {', '.join(sorted(missing))}")


def _numeric_column(df: pd.DataFrame, column: str) -> pd.Series:
    """Convierte una columna a valores numéricos sin modificar el origen."""
    return pd.to_numeric(df[column], errors="coerce")


def calculate_availability(df: pd.DataFrame) -> pd.Series:
    """Calcula disponibilidad como minutos operativos / 480 minutos planificados."""
    _validate_columns(df, {"operating_time_min"})
    if df.empty:
        return pd.Series(index=df.index, dtype=float, name="availability")
    return (_numeric_column(df, "operating_time_min") / PLANNED_TIME_MIN).rename("availability")


def calculate_performance(df: pd.DataFrame) -> pd.Series:
    """Calcula rendimiento sin limitarlo a 1; emite advertencia si lo supera.

    Rendimiento = unidades producidas * ciclo ideal / tiempo operativo en segundos.
    El resultado es una razón (por ejemplo, 1.05 equivale a 105 %).
    """
    required = {"produced_units", "ideal_cycle_time_sec", "operating_time_min"}
    _validate_columns(df, required)
    if df.empty:
        return pd.Series(index=df.index, dtype=float, name="performance")

    produced = _numeric_column(df, "produced_units")
    ideal_cycle = _numeric_column(df, "ideal_cycle_time_sec")
    operating_seconds = _numeric_column(df, "operating_time_min") * 60
    performance = (produced * ideal_cycle / operating_seconds.replace(0, np.nan)).rename("performance")
    exceeds_ideal = performance.gt(1).fillna(False)
    if exceeds_ideal.any():
        count = int(exceeds_ideal.sum())
        warnings.warn(
            f"El rendimiento supera el 100 % en {count} registro(s); revise la producción, "
            "el ciclo ideal y el tiempo operativo.",
            RuntimeWarning,
            stacklevel=2,
        )
    return performance


def calculate_quality(df: pd.DataFrame) -> pd.Series:
    """Calcula calidad como unidades buenas / unidades producidas, como razón."""
    required = {"produced_units", "defective_units"}
    _validate_columns(df, required)
    if df.empty:
        return pd.Series(index=df.index, dtype=float, name="quality")

    produced = _numeric_column(df, "produced_units")
    defective = _numeric_column(df, "defective_units")
    good_units = produced - defective
    invalid = good_units.lt(0) & good_units.notna()
    if invalid.any():
        raise ValueError("Hay registros donde defective_units supera produced_units.")
    return (good_units / produced.replace(0, np.nan)).rename("quality")


def calculate_oee(df: pd.DataFrame) -> pd.Series:
    """Calcula OEE por registro multiplicando disponibilidad, rendimiento y calidad.

    El resultado se expresa como razón y no se recorta al 100 %.
    """
    _validate_columns(df, {"operating_time_min", "produced_units", "ideal_cycle_time_sec", "defective_units"})
    if df.empty:
        return pd.Series(index=df.index, dtype=float, name="oee")
    oee = calculate_availability(df) * calculate_performance(df) * calculate_quality(df)
    return oee.rename("oee")
