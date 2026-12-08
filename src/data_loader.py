"""Carga y validación de archivos de producción Excel y CSV."""

from pathlib import Path
from typing import BinaryIO

import numpy as np
import pandas as pd

REQUIRED_COLUMNS = {
    "date", "machine_id", "machine_name", "shift", "planned_units",
    "produced_units", "defective_units", "operating_time_min", "downtime_min",
    "ideal_cycle_time_sec",
}
NUMERIC_COLUMNS = {
    "planned_units", "produced_units", "defective_units", "operating_time_min",
    "downtime_min", "ideal_cycle_time_sec",
}


def load_production_data(source: str | Path | BinaryIO) -> pd.DataFrame:
    """Lee y valida la estructura y los valores básicos de un XLSX o CSV.

    ``source`` puede ser una ruta o un archivo binario con atributo ``name``
    (como el objeto que entrega st.file_uploader). Devuelve una copia normalizada.
    """
    filename = getattr(source, "name", str(source))
    suffix = Path(filename).suffix.lower()
    if suffix == ".xlsx":
        data = pd.read_excel(source)
    elif suffix == ".csv":
        data = pd.read_csv(source)
    else:
        raise ValueError("Formato no admitido. Selecciona un archivo .xlsx o .csv.")

    missing_columns = REQUIRED_COLUMNS.difference(data.columns)
    if missing_columns:
        raise ValueError(f"Faltan columnas requeridas: {', '.join(sorted(missing_columns))}.")
    if data.empty:
        return data.copy()

    data = data.copy()
    parsed_dates = pd.to_datetime(data["date"], errors="coerce")
    if parsed_dates.isna().any():
        raise ValueError(f"La columna date contiene {int(parsed_dates.isna().sum())} fecha(s) inválida(s).")
    data["date"] = parsed_dates

    for column in NUMERIC_COLUMNS:
        converted = pd.to_numeric(data[column], errors="coerce")
        invalid = converted.isna() | ~np.isfinite(converted)
        if invalid.any():
            raise ValueError(f"La columna {column} contiene {int(invalid.sum())} valor(es) no numérico(s) o vacío(s).")
        if (converted < 0).any():
            raise ValueError(f"La columna {column} no puede contener valores negativos.")
        data[column] = converted

    if (data["defective_units"] > data["produced_units"]).any():
        raise ValueError("Hay registros donde las unidades defectuosas superan las producidas.")
    if (data["ideal_cycle_time_sec"] <= 0).any():
        raise ValueError("El tiempo de ciclo ideal debe ser mayor que cero.")
    for column in ("machine_id", "machine_name", "shift"):
        if data[column].isna().any():
            raise ValueError(f"La columna {column} contiene valores vacíos.")
        data[column] = data[column].astype(str)

    return data
