"""Generación reproducible de datos sintéticos para una planta de embalajes de madera."""

from pathlib import Path
import sys

# Evita que src/bottleneck.py se confunda con la dependencia opcional de Pandas.
_SRC_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SRC_DIR.parent
if str(_SRC_DIR) in sys.path:
    sys.path.remove(str(_SRC_DIR))
sys.path.insert(0, str(_PROJECT_ROOT))

import numpy as np
import pandas as pd

# Parámetros centrales para que las suposiciones de la planta sean fáciles de ajustar.
RANDOM_SEED = 42
DAYS = 30
SHIFT_MINUTES = 480
SHIFTS = ("Mañana", "Tarde")

# El ciclo ideal distinto representa capacidades diferentes entre procesos.
MACHINES = (
    {"machine_id": "M01", "machine_name": "Corte", "ideal_cycle_time_sec": 22, "defect_rate": 0.025},
    {"machine_id": "M02", "machine_name": "Cepillado", "ideal_cycle_time_sec": 28, "defect_rate": 0.020},
    {"machine_id": "M03", "machine_name": "Canteado", "ideal_cycle_time_sec": 38, "defect_rate": 0.030},
    # El ciclo largo limita la capacidad de ensamblaje y permite observar un cuello de botella.
    {"machine_id": "M04", "machine_name": "Ensamblaje", "ideal_cycle_time_sec": 65, "defect_rate": 0.040},
    {"machine_id": "M05", "machine_name": "Acabado", "ideal_cycle_time_sec": 34, "defect_rate": 0.025},
)


def generate_production_data() -> pd.DataFrame:
    """Genera 30 días de registros por máquina y turno y guarda CSV y Excel."""
    rng = np.random.default_rng(RANDOM_SEED)
    start_date = pd.Timestamp("2026-01-01")
    records = []

    for day in pd.date_range(start=start_date, periods=DAYS, freq="D"):
        for machine in MACHINES:
            for shift in SHIFTS:
                cycle_sec = machine["ideal_cycle_time_sec"]

                # Las paradas varían por turno; se acotan para dejar tiempo productivo.
                downtime_min = int(np.clip(rng.normal(loc=28, scale=9), 8, 55))
                operating_time_min = SHIFT_MINUTES - downtime_min

                # El plan ocupa cerca del 78 % de la capacidad teórica del turno completo.
                theoretical_capacity = SHIFT_MINUTES * 60 / cycle_sec
                planned_units = int(round(theoretical_capacity * rng.uniform(0.74, 0.82)))

                # La producción real fluctúa alrededor del plan y no supera la capacidad
                # compatible con el tiempo operativo disponible y el ciclo ideal.
                operating_capacity = int(operating_time_min * 60 / cycle_sec)
                production_factor = rng.normal(loc=0.98, scale=0.07)
                produced_units = int(np.clip(
                    round(planned_units * production_factor),
                    0,
                    operating_capacity,
                ))
                defective_units = int(rng.binomial(produced_units, machine["defect_rate"]))

                records.append({
                    "date": day,
                    "machine_id": machine["machine_id"],
                    "machine_name": machine["machine_name"],
                    "shift": shift,
                    "planned_units": planned_units,
                    "produced_units": produced_units,
                    "defective_units": defective_units,
                    "operating_time_min": operating_time_min,
                    "downtime_min": downtime_min,
                    "ideal_cycle_time_sec": cycle_sec,
                })

    columns = [
        "date", "machine_id", "machine_name", "shift", "planned_units",
        "produced_units", "defective_units", "operating_time_min", "downtime_min",
        "ideal_cycle_time_sec",
    ]
    data = pd.DataFrame.from_records(records, columns=columns)

    # Guardar junto a la carpeta src; la ruta no depende del directorio de ejecución.
    project_root = Path(__file__).resolve().parent.parent
    data_dir = project_root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    data.to_csv(data_dir / "production_sample.csv", index=False, date_format="%Y-%m-%d")
    data.to_excel(data_dir / "production_sample.xlsx", index=False, sheet_name="Produccion")

    return data


if __name__ == "__main__":
    production_data = generate_production_data()
    print(production_data.head().to_string(index=False))
    print(f"\nTotal de registros: {len(production_data)}")
    print(f"Columnas: {list(production_data.columns)}")


