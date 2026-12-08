"""Cálculo del ciclo real y detección del mayor ciclo promedio por máquina."""

import numpy as np
import pandas as pd


def _validate_columns(df: pd.DataFrame, required: set[str]) -> None:
    """Comprueba que el DataFrame tenga todas las columnas requeridas."""
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"Faltan columnas requeridas: {', '.join(sorted(missing))}")


def _numeric_column(df: pd.DataFrame, column: str) -> pd.Series:
    """Convierte una columna a números sin tocar los datos originales."""
    return pd.to_numeric(df[column], errors="coerce")


def calculate_actual_cycle_time(df: pd.DataFrame) -> pd.Series:
    """Calcula segundos operativos por unidad producida en cada registro.

    El ciclo real no se define cuando no hay unidades producidas; en ese caso retorna NaN.
    """
    _validate_columns(df, {"operating_time_min", "produced_units"})
    if df.empty:
        return pd.Series(index=df.index, dtype=float, name="actual_cycle_time_sec")
    operating_seconds = _numeric_column(df, "operating_time_min") * 60
    produced = _numeric_column(df, "produced_units").replace(0, np.nan)
    return (operating_seconds / produced).rename("actual_cycle_time_sec")


def identify_bottleneck(df: pd.DataFrame) -> dict | None:
    """Devuelve la máquina con mayor ciclo real promedio, o None si no es calculable.

    La identificación es un indicador de posible cuello de botella; confirmar un cuello
    real requiere también el orden de proceso, colas y demanda de cada etapa.
    """
    _validate_columns(df, {"machine_id", "operating_time_min", "produced_units"})
    if df.empty:
        return None

    working = df[["machine_id"]].copy()
    if "machine_name" in df.columns:
        working["machine_name"] = df["machine_name"]
    working["actual_cycle_time_sec"] = calculate_actual_cycle_time(df)
    keys = ["machine_id"] + (["machine_name"] if "machine_name" in working.columns else [])
    averages = (
        working.dropna(subset=["actual_cycle_time_sec"])
        .groupby(keys, as_index=False, dropna=False)["actual_cycle_time_sec"]
        .mean()
    )
    if averages.empty:
        return None
    bottleneck = averages.loc[averages["actual_cycle_time_sec"].idxmax()]
    return {
        "machine_id": bottleneck["machine_id"],
        "machine_name": bottleneck["machine_name"] if "machine_name" in bottleneck.index else str(bottleneck["machine_id"]),
        "average_actual_cycle_time_sec": float(bottleneck["actual_cycle_time_sec"]),
    }
