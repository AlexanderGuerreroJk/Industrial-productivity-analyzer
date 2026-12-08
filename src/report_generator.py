"""Exportación de resúmenes de productividad industrial a Excel y PDF."""

from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.properties import PageSetupProperties
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    LongTable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)

from src.bottleneck import identify_bottleneck
from src.oee import calculate_availability, calculate_oee, calculate_performance, calculate_quality
from src.productivity import calculate_machine_productivity, calculate_plan_attainment, calculate_productivity
from src.quality import analyze_defects_by_machine, calculate_good_units
from src.recommendations import generate_recommendations

REQUIRED_COLUMNS = {
    "machine_id", "produced_units", "planned_units", "defective_units",
    "operating_time_min", "ideal_cycle_time_sec",
}
NUMERIC_COLUMNS = {
    "produced_units", "planned_units", "defective_units", "operating_time_min",
    "ideal_cycle_time_sec",
}
PERCENT_COLUMNS = {
    "Cumplimiento del plan (%)", "Disponibilidad (%)", "Rendimiento (%)",
    "Calidad (%)", "OEE (%)", "Porcentaje de defectos",
}
COUNT_COLUMNS = {"Unidades producidas", "Unidades defectuosas", "Unidades buenas"}


def _validate_and_copy(df: pd.DataFrame) -> pd.DataFrame:
    """Valida las columnas y conteos que requieren los reportes, sin mutar el origen."""
    if not isinstance(df, pd.DataFrame):
        raise TypeError("df debe ser un DataFrame de pandas.")
    missing = REQUIRED_COLUMNS.difference(df.columns)
    if missing:
        raise ValueError(f"Faltan columnas requeridas para el reporte: {', '.join(sorted(missing))}.")

    data = df.copy(deep=True)
    if "machine_name" not in data.columns:
        data["machine_name"] = data["machine_id"].astype(str)
    if not data.empty:
        if data["machine_id"].isna().any():
            raise ValueError("La columna machine_id contiene valores vacíos.")
        for column in NUMERIC_COLUMNS:
            converted = pd.to_numeric(data[column], errors="coerce")
            invalid = converted.isna() | ~np.isfinite(converted)
            if invalid.any():
                raise ValueError(f"La columna {column} contiene valores no numéricos o vacíos.")
            if (converted < 0).any():
                raise ValueError(f"La columna {column} no puede contener valores negativos.")
            data[column] = converted
        if (data["defective_units"] > data["produced_units"]).any():
            raise ValueError("Las unidades defectuosas no pueden superar las unidades producidas.")
        if (data["ideal_cycle_time_sec"] <= 0).any():
            raise ValueError("ideal_cycle_time_sec debe ser mayor que cero.")
        if data["machine_name"].isna().any():
            raise ValueError("La columna machine_name contiene valores vacíos.")
        data["machine_id"] = data["machine_id"].astype(str)
        data["machine_name"] = data["machine_name"].astype(str)
    return data


def _weighted_mean(values: pd.Series, weights: pd.Series) -> float:
    """Calcula un promedio ponderado e informa NaN si no hay denominador válido."""
    numeric_values = pd.to_numeric(values, errors="coerce")
    numeric_weights = pd.to_numeric(weights, errors="coerce")
    valid = numeric_values.notna() & numeric_weights.notna() & numeric_weights.gt(0)
    if not valid.any():
        return float("nan")
    return float(np.average(numeric_values.loc[valid], weights=numeric_weights.loc[valid]))


def _report_context(df: pd.DataFrame) -> dict[str, object]:
    """Calcula una sola vez los indicadores y tablas reutilizados por ambos formatos."""
    data = _validate_and_copy(df)
    machine_keys = ["machine_id", "machine_name"]

    productivity = calculate_machine_productivity(data)
    attainment_by_row = calculate_plan_attainment(data)
    attainment_rows = data[machine_keys].copy()
    attainment_rows["plan_attainment_pct"] = attainment_by_row
    attainment = (
        attainment_rows.groupby(machine_keys, as_index=False, dropna=False)["plan_attainment_pct"]
        .mean()
        .rename(columns={"plan_attainment_pct": "Cumplimiento del plan (%)"})
    )
    productivity = productivity.merge(attainment, on=machine_keys, how="left")
    productivity = productivity.rename(
        columns={
            "units_per_operating_hour": "Productividad (unidades/hora)",
            "produced_units": "Unidades producidas",
        }
    )
    productivity = productivity[[
        "machine_id", "machine_name", "Productividad (unidades/hora)",
        "Unidades producidas", "Cumplimiento del plan (%)",
    ]].rename(columns={"machine_id": "ID de máquina", "machine_name": "Máquina"})

    oee_rows = data[machine_keys].copy()
    oee_rows["Disponibilidad (%)"] = calculate_availability(data)
    oee_rows["Rendimiento (%)"] = calculate_performance(data)
    oee_rows["Calidad (%)"] = calculate_quality(data)
    oee_rows["OEE (%)"] = calculate_oee(data)
    oee_by_machine = (
        oee_rows.groupby(machine_keys, as_index=False, dropna=False)[
            ["Disponibilidad (%)", "Rendimiento (%)", "Calidad (%)", "OEE (%)"]
        ].mean()
    ).rename(columns={"machine_id": "ID de máquina", "machine_name": "Máquina"})

    quality = analyze_defects_by_machine(data).rename(
        columns={
            "machine_id": "ID de máquina",
            "machine_name": "Máquina",
            "defective_units": "Unidades defectuosas",
            "defect_rate": "Porcentaje de defectos",
            "good_units": "Unidades buenas",
        }
    )
    quality = quality[["ID de máquina", "Máquina", "Unidades defectuosas", "Porcentaje de defectos", "Unidades buenas"]]

    total_produced = float(data["produced_units"].sum())
    total_planned = float(data["planned_units"].sum())
    total_defective = float(data["defective_units"].sum())
    good_units = calculate_good_units(data)
    productivity_rows = calculate_productivity(data)
    performance_rows = calculate_performance(data)
    quality_rows = calculate_quality(data)
    oee_rows_by_record = calculate_oee(data)
    availability_rows = calculate_availability(data)
    attainment_values = calculate_plan_attainment(data)

    metrics = pd.DataFrame(
        [
            ("Producción total", total_produced),
            ("Producción planificada", total_planned),
            ("Unidades buenas", float(good_units.sum())),
            ("Unidades defectuosas", total_defective),
            ("Productividad general (unidades/hora)", _weighted_mean(productivity_rows, data["operating_time_min"])),
            ("Disponibilidad", float(availability_rows.mean()) if not data.empty else float("nan")),
            ("Rendimiento", _weighted_mean(performance_rows, data["operating_time_min"])),
            ("Calidad", _weighted_mean(quality_rows, data["produced_units"])),
            ("OEE (promedio por registro)", float(oee_rows_by_record.mean()) if not data.empty else float("nan")),
            ("Cumplimiento del plan", _weighted_mean(attainment_values, data["planned_units"]) / 100),
        ],
        columns=["Indicador", "Valor"],
    )

    return {
        "data": data,
        "metrics": metrics,
        "productivity": productivity,
        "oee": oee_by_machine,
        "quality": quality,
        "bottleneck": identify_bottleneck(data),
        "recommendations": generate_recommendations(data),
        "total_produced": total_produced,
        "total_planned": total_planned,
        "total_defective": total_defective,
        "total_good": float(good_units.sum()),
    }


def _excel_sheet_format(worksheet, sheet_name: str, title: str) -> None:
    """Aplica formato claro y consistente a una hoja del reporte Excel."""
    navy = "233B50"
    pale_blue = "E7EFF4"
    light_border = Side(style="thin", color="AABBC7")
    header_fill = PatternFill("solid", fgColor=navy)
    header_font = Font(name="Helvetica Neue", size=10, bold=True, color="FFFFFF")
    body_font = Font(name="Helvetica Neue", size=10, color="243B50")
    title_font = Font(name="Helvetica Neue", size=14, bold=True, color=navy)
    note_font = Font(name="Helvetica Neue", size=9, italic=True, color="657789")

    worksheet.sheet_view.showGridLines = False
    worksheet.column_dimensions["A"].width = 3
    worksheet.cell(row=2, column=2, value=title).font = title_font
    worksheet.cell(row=3, column=2, value=sheet_name).font = note_font
    worksheet.row_dimensions[2].height = 24
    worksheet.row_dimensions[3].height = 16
    for column in range(2, worksheet.max_column + 1):
        cell = worksheet.cell(row=2, column=column)
        cell.border = Border(bottom=light_border)
    header_row = 5
    for cell in worksheet[header_row][1:worksheet.max_column]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    worksheet.row_dimensions[header_row].height = 28

    percent_labels = PERCENT_COLUMNS
    count_labels = COUNT_COLUMNS | {"Producción total", "Producción planificada"}
    for row in worksheet.iter_rows(min_row=6, max_row=worksheet.max_row, min_col=2, max_col=worksheet.max_column):
        worksheet.row_dimensions[row[0].row].height = 18
        for cell in row:
            cell.font = body_font
            cell.alignment = Alignment(horizontal="right" if isinstance(cell.value, (int, float)) else "left", vertical="center")
        if sheet_name == "Resumen" and row[0].value in {"Disponibilidad", "Rendimiento", "Calidad", "OEE (promedio por registro)", "Cumplimiento del plan"}:
            row[1].number_format = "0.0%"
        else:
            for cell in row:
                if cell.column == 2:
                    continue
                header = worksheet.cell(row=header_row, column=cell.column).value
                if header in percent_labels:
                    cell.number_format = "0.0%"
                elif header in count_labels:
                    cell.number_format = "#,##0"
                elif header == "Productividad (unidades/hora)":
                    cell.number_format = "#,##0.00"

    headers = [worksheet.cell(row=header_row, column=col).value for col in range(2, worksheet.max_column + 1)]
    suggested_widths = {
        "Indicador": 43,
        "Valor": 22,
        "ID de máquina": 16,
        "Máquina": 23,
        "Productividad (unidades/hora)": 31,
        "Unidades producidas": 22,
        "Cumplimiento del plan (%)": 28,
        "Disponibilidad (%)": 21,
        "Rendimiento (%)": 20,
        "Calidad (%)": 16,
        "OEE (%)": 15,
        "Unidades defectuosas": 24,
        "Porcentaje de defectos": 24,
        "Unidades buenas": 18,
    }
    for column, header in enumerate(headers, start=2):
        worksheet.column_dimensions[worksheet.cell(row=header_row, column=column).column_letter].width = suggested_widths.get(header, 18)

    if worksheet.max_column >= 2:
        worksheet.freeze_panes = "B6"
        worksheet.auto_filter.ref = f"B5:{worksheet.cell(row=max(5, worksheet.max_row), column=worksheet.max_column).coordinate}"
        worksheet.print_area = f"B2:{worksheet.cell(row=max(5, worksheet.max_row), column=worksheet.max_column).coordinate}"
        worksheet.print_title_rows = "5:5"
    worksheet.page_setup.orientation = "landscape"
    worksheet.page_setup.fitToWidth = 1
    worksheet.page_setup.fitToHeight = 0
    worksheet.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True, autoPageBreaks=False)
    worksheet.page_margins.left = 0.25
    worksheet.page_margins.right = 0.25
    worksheet.page_margins.top = 0.25
    worksheet.page_margins.bottom = 0.25


def export_to_excel(df: pd.DataFrame, output_path: str | Path) -> Path:
    """Exporta cuatro hojas de indicadores y tablas a un libro Excel formateado."""
    context = _report_context(df)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    sheets = {
        "Resumen": context["metrics"],
        "Productividad": context["productivity"],
        "OEE": context["oee"],
        "Calidad": context["quality"],
    }
    titles = {
        "Resumen": "Resumen de productividad industrial",
        "Productividad": "Productividad por máquina",
        "OEE": "Indicadores OEE por máquina",
        "Calidad": "Indicadores de calidad por máquina",
    }
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        for sheet_name, frame in sheets.items():
            frame.to_excel(writer, sheet_name=sheet_name, index=False, startrow=4, startcol=1)
        for sheet_name in sheets:
            _excel_sheet_format(writer.book[sheet_name], sheet_name, titles[sheet_name])
        writer.book.active = 0
    return output


def _display_value(value: object, number_format: str = "number") -> str:
    """Formatea un número para una celda de tabla PDF o indica que no está disponible."""
    if value is None or pd.isna(value):
        return "No disponible"
    number = float(value)
    if number_format == "percent":
        return f"{number:.1%}"
    if number_format == "productivity":
        return f"{number:,.2f}"
    return f"{number:,.0f}"


def _pdf_table(rows: list[list[object]], widths: list[float], header_style, body_style) -> LongTable:
    """Construye tablas con encabezado repetido y estilo común para el PDF."""
    formatted = [[Paragraph(escape(str(cell)), header_style) for cell in rows[0]]]
    if len(rows) == 1:
        formatted.append([Paragraph("Sin datos en el período.", body_style)] + [""] * (len(rows[0]) - 1))
        style_extra = [("SPAN", (0, 1), (-1, 1))]
    else:
        formatted.extend(
            [[Paragraph(escape(str(cell)), body_style) for cell in row] for row in rows[1:]]
        )
        style_extra = []
    table = LongTable(formatted, colWidths=widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#233B50")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F6F8")]),
                ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor("#AABBC7")),
                ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.HexColor("#DCE4E9")),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ] + style_extra
        )
    )
    return table


def export_to_pdf(df: pd.DataFrame, output_path: str | Path) -> Path:
    """Exporta un informe ejecutivo en español con métricas y análisis por máquina."""
    context = _report_context(df)
    data = context["data"]
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    page_width, _ = A4
    left_margin = 16 * mm
    right_margin = 16 * mm
    usable_width = page_width - left_margin - right_margin
    doc = SimpleDocTemplate(
        str(output),
        pagesize=A4,
        leftMargin=left_margin,
        rightMargin=right_margin,
        topMargin=15 * mm,
        bottomMargin=17 * mm,
        title="Industrial Productivity Analyzer",
        author="Industrial Productivity Analyzer",
    )

    base_styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle", parent=base_styles["Title"], fontName="Helvetica-Bold",
        fontSize=20, leading=24, textColor=colors.HexColor("#233B50"), alignment=TA_LEFT,
        spaceAfter=4,
    )
    meta_style = ParagraphStyle(
        "ReportMeta", parent=base_styles["Normal"], fontName="Helvetica",
        fontSize=9, leading=12, textColor=colors.HexColor("#657789"), spaceAfter=10,
    )
    heading_style = ParagraphStyle(
        "SectionHeading", parent=base_styles["Heading2"], fontName="Helvetica-Bold",
        fontSize=12, leading=15, textColor=colors.HexColor("#233B50"),
        spaceBefore=9, spaceAfter=5, keepWithNext=True,
    )
    body_style = ParagraphStyle(
        "ReportBody", parent=base_styles["BodyText"], fontName="Helvetica",
        fontSize=9.5, leading=13, textColor=colors.HexColor("#243B50"), spaceAfter=5,
    )
    table_header_style = ParagraphStyle(
        "TableHeader", parent=body_style, fontName="Helvetica-Bold", fontSize=8.5,
        leading=10, textColor=colors.white,
    )
    table_body_style = ParagraphStyle(
        "TableBody", parent=body_style, fontSize=8.5, leading=10,
    )

    period_text = "Período: sin fechas disponibles"
    if "date" in data.columns and not data.empty:
        dates = pd.to_datetime(data["date"], errors="coerce").dropna()
        if not dates.empty:
            period_text = f"Período analizado: {dates.min():%d/%m/%Y} - {dates.max():%d/%m/%Y}"
    generated_at = datetime.now().strftime("%d/%m/%Y %H:%M")

    story = [
        Paragraph("Industrial Productivity Analyzer", title_style),
        Paragraph(f"Fecha de generación: {generated_at}<br/>{escape(period_text)}", meta_style),
        Paragraph("Resumen ejecutivo", heading_style),
    ]
    if data.empty:
        executive_text = "El conjunto de datos no contiene registros para el período seleccionado."
    else:
        bottleneck = context["bottleneck"]
        bottleneck_text = (
            f"El mayor ciclo real promedio corresponde a {escape(str(bottleneck['machine_name']))}."
            if bottleneck is not None else "No fue posible identificar un ciclo real promedio."
        )
        executive_text = (
            f"El período contiene {len(data):,} registros de producción y "
            f"{context['total_produced']:,.0f} unidades producidas. {bottleneck_text}"
        )
    story.append(Paragraph(executive_text, body_style))

    story.append(Paragraph("Indicadores principales", heading_style))
    kpi_rows: list[list[object]] = [["Indicador", "Valor"]]
    for row in context["metrics"].itertuples(index=False):
        label, value = row
        if label == "Productividad general (unidades/hora)":
            display = f"{_display_value(value, 'productivity')} unidades/hora"
        elif label in {"Disponibilidad", "Rendimiento", "Calidad", "OEE (promedio por registro)", "Cumplimiento del plan"}:
            display = _display_value(value, "percent")
        else:
            display = _display_value(value)
        kpi_rows.append([label, display])
    story.append(_pdf_table(kpi_rows, [usable_width * 0.68, usable_width * 0.32], table_header_style, table_body_style))

    story.append(Paragraph("Productividad por máquina", heading_style))
    product_rows: list[list[object]] = [["Máquina", "Productividad (unidades/hora)", "Unidades producidas", "Cumplimiento del plan"]]
    for row in context["productivity"].itertuples(index=False):
        product_rows.append([
            str(row[1]),
            _display_value(row[2], "productivity"),
            _display_value(row[3]),
            _display_value(row[4] / 100, "percent"),
        ])
    story.append(_pdf_table(product_rows, [45 * mm, 47 * mm, 39 * mm, usable_width - 131 * mm], table_header_style, table_body_style))

    story.append(Paragraph("Indicadores OEE por máquina", heading_style))
    oee_rows: list[list[object]] = [["Máquina", "Disponibilidad", "Rendimiento", "Calidad", "OEE"]]
    for row in context["oee"].itertuples(index=False):
        oee_rows.append([
            str(row[1]),
            _display_value(row[2], "percent"),
            _display_value(row[3], "percent"),
            _display_value(row[4], "percent"),
            _display_value(row[5], "percent"),
        ])
    story.append(_pdf_table(oee_rows, [46 * mm] + [32 * mm] * 4, table_header_style, table_body_style))

    story.append(Paragraph("Análisis de calidad", heading_style))
    if context["total_produced"]:
        overall_defect_rate = context["total_defective"] / context["total_produced"]
        quality_text = (
            f"Se registraron {context['total_defective']:,.0f} unidades defectuosas "
            f"({overall_defect_rate:.2%}) y {context['total_good']:,.0f} unidades buenas."
        )
    else:
        quality_text = "No hay unidades producidas para calcular la tasa de defectos."
    story.append(Paragraph(quality_text, body_style))
    quality_rows: list[list[object]] = [["Máquina", "Unidades defectuosas", "Porcentaje de defectos", "Unidades buenas"]]
    for row in context["quality"].itertuples(index=False):
        quality_rows.append([
            str(row[1]),
            _display_value(row[2]),
            _display_value(row[3], "percent"),
            _display_value(row[4]),
        ])
    story.append(_pdf_table(quality_rows, [48 * mm, 43 * mm, 48 * mm, usable_width - 139 * mm], table_header_style, table_body_style))

    story.append(Paragraph("Cuello de botella posible", heading_style))
    bottleneck = context["bottleneck"]
    if bottleneck is None:
        bottleneck_text = "No fue posible calcular un cuello de botella con los datos disponibles."
    else:
        bottleneck_text = (
            f"{escape(str(bottleneck['machine_name']))} presenta el mayor ciclo real promedio: "
            f"{bottleneck['average_actual_cycle_time_sec']:.2f} segundos por unidad."
        )
    story.append(Paragraph(bottleneck_text, body_style))

    story.append(Paragraph("Recomendaciones automáticas", heading_style))
    category_labels = {
        "availability": "Disponibilidad",
        "performance": "Rendimiento",
        "quality": "Calidad",
        "plan_attainment": "Cumplimiento del plan",
        "bottleneck": "Cuello de botella",
    }
    recommendations = context["recommendations"]
    if not recommendations:
        story.append(Paragraph("No se activaron recomendaciones con los indicadores disponibles.", body_style))
    else:
        for recommendation in recommendations:
            category = category_labels.get(recommendation["category"], recommendation["category"].title())
            story.append(Paragraph(f"<b>{escape(category)}:</b> {escape(recommendation['message'])}", body_style))
            if recommendation["category"] == "bottleneck":
                evidence = f"Ciclo real promedio: {recommendation['value']:.2f} segundos por unidad."
            else:
                evidence = (
                    f"Indicador observado: {recommendation['value']:.1%}. "
                    f"Umbral: {recommendation['threshold']:.1%}."
                )
            story.append(Paragraph(escape(evidence), meta_style))

    def draw_footer(canvas, document) -> None:
        """Añade número de página discreto al pie del documento."""
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#657789"))
        canvas.drawRightString(page_width - right_margin, 9 * mm, f"Página {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=draw_footer, onLaterPages=draw_footer)
    return output
