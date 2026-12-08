"""Métricas de defectos y unidades conformes."""

import numpy as np
import pandas as pd


def _validate_columns(df: pd.DataFrame, required: set[str]) -> None:
    """Comprueba que el DataFrame tenga las columnas requeridas."""
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"Faltan columnas requeridas: {', '.join(sorted(missing))}")


def _numeric_column(df: pd.DataFrame, column: str) -> pd.Series:
    """Devuelve una vista numérica segura sin alterar el DataFrame original."""
    return pd.to_numeric(df[column], errors="coerce")


def calculate_defect_rate(df: pd.DataFrame) -> pd.Series:
    """Devuelve defective_units / produced_units como razón por registro.

    Para una producción de cero, la tasa queda como NaN porque no está definida.
    """
    _validate_columns(df, {"defective_units", "produced_units"})
    if df.empty:
        return pd.Series(index=df.index, dtype=float, name="defect_rate")
    produced = _numeric_column(df, "produced_units")
    defective = _numeric_column(df, "defective_units")
    if (defective > produced).fillna(False).any():
        raise ValueError("Hay registros donde defective_units supera produced_units.")
    return (defective / produced.replace(0, np.nan)).rename("defect_rate")


def calculate_good_units(df: pd.DataFrame) -> pd.Series:
    """Devuelve unidades buenas por registro y rechaza conteos físicamente inválidos."""
    _validate_columns(df, {"produced_units", "defective_units"})
    if df.empty:
        return pd.Series(index=df.index, dtype=float, name="good_units")
    good_units = _numeric_column(df, "produced_units") - _numeric_column(df, "defective_units")
    if good_units.lt(0).fillna(False).any():
        raise ValueError("Las unidades defectuosas no pueden superar las unidades producidas.")
    return good_units.rename("good_units")


def analyze_defects_by_machine(df: pd.DataFrame) -> pd.DataFrame:
    """Agrupa unidades producidas, defectuosas, buenas y tasa de defectos por máquina."""
    _validate_columns(df, {"machine_id", "produced_units", "defective_units"})
    columns = ["machine_id", "produced_units", "defective_units", "good_units", "defect_rate"]
    if "machine_name" in df.columns:
        columns.insert(1, "machine_name")
    if df.empty:
        return pd.DataFrame(columns=columns)

    if (_numeric_column(df, "defective_units") > _numeric_column(df, "produced_units")).fillna(False).any():
        raise ValueError("Hay registros donde defective_units supera produced_units.")
    keys = ["machine_id"]
    if "machine_name" in df.columns:
        keys.append("machine_name")
    working = df[keys].copy()
    working["produced_units"] = _numeric_column(df, "produced_units")
    working["defective_units"] = _numeric_column(df, "defective_units")
    summary = working.groupby(keys, as_index=False, dropna=False).agg(
        produced_units=("produced_units", "sum"),
        defective_units=("defective_units", "sum"),
    )
    summary["good_units"] = summary["produced_units"] - summary["defective_units"]
    summary["defect_rate"] = summary["defective_units"] / summary["produced_units"].replace(0, np.nan)
    return summary[columns]
