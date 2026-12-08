"""Pruebas de exportación Excel y PDF con datos de fabricación conocidos."""

from pathlib import Path

import pandas as pd
import pytest
from openpyxl import load_workbook
from pypdf import PdfReader

from src.report_generator import export_to_excel, export_to_pdf


@pytest.fixture
def small_production_df() -> pd.DataFrame:
    """Dos máquinas con métricas conocidas y un cuello de botella en M02."""
    return pd.DataFrame(
        {
            "machine_id": ["M01", "M02"],
            "machine_name": ["Corte", "Ensamblaje"],
            "date": pd.to_datetime(["2026-01-01", "2026-01-01"]),
            "shift": ["Mañana", "Tarde"],
            "planned_units": [100, 50],
            "produced_units": [80, 20],
            "defective_units": [8, 2],
            "operating_time_min": [240, 120],
            "downtime_min": [240, 360],
            "ideal_cycle_time_sec": [180, 180],
        }
    )


def test_export_to_excel_creates_four_readable_sheets(tmp_path, small_production_df):
    output = tmp_path / "reports" / "industrial_report.xlsx"
    original = small_production_df.copy(deep=True)

    returned_path = export_to_excel(small_production_df, output)

    assert returned_path == output
    assert output.is_file()
    workbook = load_workbook(output, data_only=True, read_only=True)
    assert workbook.sheetnames == ["Resumen", "Productividad", "OEE", "Calidad"]

    summary = workbook["Resumen"]
    assert summary["B5"].value == "Indicador"
    assert summary["C5"].value == "Valor"
    values = {summary.cell(row, 2).value: summary.cell(row, 3).value for row in range(6, summary.max_row + 1)}
    assert values["Producción total"] == 100
    assert values["Producción planificada"] == 150
    assert values["Unidades buenas"] == 90
    assert values["Unidades defectuosas"] == 10
    assert values["Productividad general (unidades/hora)"] == pytest.approx(100 / 6)
    assert values["Disponibilidad"] == pytest.approx(0.375)
    # Rendimiento global ponderado: (80*180 + 20*180) / (360*60) = 83.33%.
    assert values["Rendimiento"] == pytest.approx(5 / 6)
    assert values["Calidad"] == pytest.approx(0.9)
    assert values["OEE (promedio por registro)"] == pytest.approx(0.28125)
    assert values["Cumplimiento del plan"] == pytest.approx(100 / 150)

    productivity = workbook["Productividad"]
    assert productivity["D5"].value == "Productividad (unidades/hora)"
    assert productivity["C7"].value == "Ensamblaje"
    assert productivity["F6"].value == pytest.approx(80.0)
    assert productivity["F7"].value == pytest.approx(40.0)
    assert workbook["OEE"]["B5"].value == "ID de máquina"
    assert workbook["Calidad"]["F5"].value == "Unidades buenas"
    workbook.close()

    # Los exportadores no deben cambiar el DataFrame que recibió el usuario.
    pd.testing.assert_frame_equal(small_production_df, original)


def test_export_to_pdf_creates_readable_report_and_identifies_bottleneck(tmp_path, small_production_df):
    output = tmp_path / "industrial_report.pdf"

    returned_path = export_to_pdf(small_production_df, output)

    assert returned_path == output
    assert output.is_file()
    reader = PdfReader(output)
    assert len(reader.pages) >= 1
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "Industrial Productivity Analyzer" in text
    assert "Indicadores principales" in text
    assert "Productividad por máquina" in text
    assert "Indicadores OEE por máquina" in text
    assert "Análisis de calidad" in text
    assert "Ensamblaje" in text
    assert "Recomendaciones automáticas" in text


def test_exports_handle_empty_dataframe(tmp_path):
    columns = [
        "machine_id", "produced_units", "planned_units", "defective_units",
        "operating_time_min", "ideal_cycle_time_sec", "machine_name", "date", "shift",
    ]
    empty = pd.DataFrame(columns=columns)
    excel_path = export_to_excel(empty, tmp_path / "empty.xlsx")
    pdf_path = export_to_pdf(empty, tmp_path / "empty.pdf")

    workbook = load_workbook(excel_path, read_only=True)
    assert workbook.sheetnames == ["Resumen", "Productividad", "OEE", "Calidad"]
    workbook.close()
    assert len(PdfReader(pdf_path).pages) >= 1


def test_export_rejects_missing_columns(tmp_path):
    with pytest.raises(ValueError, match="Faltan columnas requeridas"):
        export_to_excel(pd.DataFrame({"produced_units": [10]}), tmp_path / "invalid.xlsx")


def test_export_rejects_defects_greater_than_production(tmp_path, small_production_df):
    invalid = small_production_df.copy()
    invalid.loc[0, "defective_units"] = 81
    with pytest.raises(ValueError, match="defectuosas"):
        export_to_pdf(invalid, tmp_path / "invalid.pdf")
