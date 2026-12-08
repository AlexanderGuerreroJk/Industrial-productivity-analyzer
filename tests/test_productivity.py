"""Pruebas de los cálculos industriales con conjuntos pequeños y conocidos."""

import numpy as np
import pandas as pd
import pytest

from src.bottleneck import calculate_actual_cycle_time, identify_bottleneck
from src.oee import (
    calculate_availability,
    calculate_oee,
    calculate_performance,
    calculate_quality,
)
from src.productivity import calculate_plan_attainment, calculate_productivity
from src.quality import calculate_defect_rate, calculate_good_units
from src.recommendations import generate_recommendations


@pytest.fixture
def known_production_df() -> pd.DataFrame:
    """Fila de referencia: 360 de 400 unidades, 36 defectuosas y 6 h operativas."""
    return pd.DataFrame(
        {
            "machine_id": ["M01"],
            "machine_name": ["Corte"],
            "shift": ["Mañana"],
            "planned_units": [400],
            "produced_units": [360],
            "defective_units": [36],
            "operating_time_min": [360],
            "downtime_min": [120],
            "ideal_cycle_time_sec": [60],
        }
    )


def test_calculate_productivity_returns_units_per_operating_hour(known_production_df):
    # 360 unidades en 6 horas operativas equivalen a 60 unidades por hora.
    result = calculate_productivity(known_production_df)
    assert result.iloc[0] == pytest.approx(60.0)


def test_calculate_plan_attainment_returns_percentage(known_production_df):
    # El cumplimiento conserva la unidad porcentual: 360 / 400 * 100.
    result = calculate_plan_attainment(known_production_df)
    assert result.iloc[0] == pytest.approx(90.0)


def test_productivity_is_nan_when_operating_time_is_zero(known_production_df):
    data = known_production_df.assign(operating_time_min=0)
    result = calculate_productivity(data)
    assert np.isnan(result.iloc[0])


def test_plan_attainment_is_nan_when_planned_units_are_zero(known_production_df):
    data = known_production_df.assign(planned_units=0)
    result = calculate_plan_attainment(data)
    assert np.isnan(result.iloc[0])


def test_calculate_availability_uses_480_planned_minutes(known_production_df):
    # Disponibilidad = 360 min operativos / 480 min planificados.
    result = calculate_availability(known_production_df)
    assert result.iloc[0] == pytest.approx(0.75)


def test_calculate_performance_uses_ideal_cycle_and_operating_seconds(known_production_df):
    # 360 unidades * 60 s = 21 600 s ideales; el turno operó 21 600 s.
    result = calculate_performance(known_production_df)
    assert result.iloc[0] == pytest.approx(1.0)


def test_calculate_quality_uses_good_units_over_production(known_production_df):
    # Unidades buenas = 360 - 36; calidad = 324 / 360.
    result = calculate_quality(known_production_df)
    assert result.iloc[0] == pytest.approx(0.90)


def test_calculate_oee_multiplies_availability_performance_and_quality(known_production_df):
    # OEE = 0.75 * 1.00 * 0.90 = 0.675.
    result = calculate_oee(known_production_df)
    assert result.iloc[0] == pytest.approx(0.675)


def test_zero_denominators_do_not_raise_division_errors(known_production_df):
    data = known_production_df.assign(
        produced_units=0,
        planned_units=0,
        defective_units=0,
        operating_time_min=0,
    )
    assert calculate_availability(data).iloc[0] == 0
    assert np.isnan(calculate_performance(data).iloc[0])
    assert np.isnan(calculate_quality(data).iloc[0])
    assert np.isnan(calculate_oee(data).iloc[0])
    assert np.isnan(calculate_productivity(data).iloc[0])
    assert np.isnan(calculate_plan_attainment(data).iloc[0])
    assert np.isnan(calculate_defect_rate(data).iloc[0])
    assert np.isnan(calculate_actual_cycle_time(data).iloc[0])
    assert calculate_good_units(data).iloc[0] == 0


def test_calculate_good_units_subtracts_defects(known_production_df):
    result = calculate_good_units(known_production_df)
    assert result.iloc[0] == 324
    assert (result >= 0).all()


def test_calculate_defect_rate_returns_ratio(known_production_df):
    # La razón 0.10 equivale a una tasa de defectos de 10 %.
    result = calculate_defect_rate(known_production_df)
    assert result.iloc[0] == pytest.approx(0.10)


def test_quality_calculations_reject_defects_above_produced_units(known_production_df):
    data = known_production_df.assign(defective_units=361)
    # Rechazar el registro evita reportar unidades buenas negativas o tasas inválidas.
    with pytest.raises(ValueError, match="defective_units|defectuosas"):
        calculate_good_units(data)
    with pytest.raises(ValueError, match="defective_units|defectuosas"):
        calculate_defect_rate(data)
    with pytest.raises(ValueError, match="defective_units"):
        calculate_quality(data)


def test_identify_bottleneck_returns_machine_with_highest_average_cycle():
    data = pd.DataFrame(
        {
            "machine_id": ["M01", "M01", "M02", "M02"],
            "machine_name": ["Corte", "Corte", "Ensamblaje", "Ensamblaje"],
            "produced_units": [120, 120, 60, 60],
            "operating_time_min": [60, 60, 60, 60],
        }
    )
    result = identify_bottleneck(data)
    # Corte: 30 s/u; Ensamblaje: 60 s/u.
    assert result["machine_id"] == "M02"
    assert result["machine_name"] == "Ensamblaje"
    assert result["average_actual_cycle_time_sec"] == pytest.approx(60.0)


def test_actual_cycle_time_uses_operating_seconds_per_unit(known_production_df):
    result = calculate_actual_cycle_time(known_production_df)
    assert result.iloc[0] == pytest.approx(60.0)


def test_performance_and_oee_are_not_capped_at_one():
    data = pd.DataFrame(
        {
            "produced_units": [960],
            "defective_units": [0],
            "operating_time_min": [480],
            "ideal_cycle_time_sec": [60],
        }
    )
    # Un rendimiento superior al 100 % se conserva y se advierte para revisar los datos.
    with pytest.warns(RuntimeWarning, match="supera el 100 %"):
        performance = calculate_performance(data)
    with pytest.warns(RuntimeWarning, match="supera el 100 %"):
        oee = calculate_oee(data)
    assert performance.iloc[0] == pytest.approx(2.0)
    assert oee.iloc[0] == pytest.approx(2.0)


def test_calculations_handle_empty_dataframes():
    columns = [
        "machine_id", "machine_name", "shift", "planned_units", "produced_units",
        "defective_units", "operating_time_min", "downtime_min", "ideal_cycle_time_sec",
    ]
    empty = pd.DataFrame(columns=columns)
    assert calculate_productivity(empty).empty
    assert calculate_plan_attainment(empty).empty
    assert calculate_availability(empty).empty
    assert calculate_performance(empty).empty
    assert calculate_quality(empty).empty
    assert calculate_oee(empty).empty
    assert calculate_good_units(empty).empty
    assert calculate_defect_rate(empty).empty
    assert calculate_actual_cycle_time(empty).empty
    assert identify_bottleneck(empty) is None
    assert generate_recommendations(empty) == []


@pytest.mark.parametrize(
    ("calculator", "data"),
    [
        (calculate_productivity, pd.DataFrame(columns=["operating_time_min"])),
        (calculate_plan_attainment, pd.DataFrame(columns=["produced_units"])),
        (calculate_availability, pd.DataFrame()),
        (calculate_performance, pd.DataFrame(columns=["produced_units", "operating_time_min"])),
        (calculate_quality, pd.DataFrame(columns=["produced_units"])),
        (calculate_oee, pd.DataFrame()),
        (calculate_good_units, pd.DataFrame(columns=["produced_units"])),
        (calculate_defect_rate, pd.DataFrame(columns=["produced_units"])),
        (calculate_actual_cycle_time, pd.DataFrame(columns=["produced_units"])),
        (identify_bottleneck, pd.DataFrame(columns=["operating_time_min", "produced_units"])),
        (generate_recommendations, pd.DataFrame()),
    ],
)
def test_calculators_report_missing_required_columns(calculator, data):
    with pytest.raises(ValueError, match="Faltan columnas requeridas"):
        calculator(data)


def test_calculations_do_not_modify_original_dataframe(known_production_df):
    original = known_production_df.copy(deep=True)
    # Todos los módulos reciben el mismo DataFrame para verificar que no mutan sus datos.
    calculate_productivity(known_production_df)
    calculate_plan_attainment(known_production_df)
    calculate_availability(known_production_df)
    calculate_performance(known_production_df)
    calculate_quality(known_production_df)
    calculate_oee(known_production_df)
    calculate_good_units(known_production_df)
    calculate_defect_rate(known_production_df)
    calculate_actual_cycle_time(known_production_df)
    identify_bottleneck(known_production_df)
    generate_recommendations(known_production_df)
    pd.testing.assert_frame_equal(known_production_df, original)
