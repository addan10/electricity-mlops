"""Export one saved forecast to Excel or CSV.

Two sheets for Excel:
  "Forecast" -> one row per hour with the predicted value + nine quantile
                bands when the model has them.
  "Metadata" -> provenance block so the file is self-describing.

CSV is single-sheet by nature, so it inlines the metadata as a leading
comment block (lines starting with "#") that spreadsheet software
treats as text rows but humans can still read.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone

from backend.app.schemas.forecast import ForecastResponse


_HEADER = [
    "timestamp_utc",
    "predicted_demand_mw",
    "q10",
    "q20",
    "q30",
    "q40",
    "q50",
    "q60",
    "q70",
    "q80",
    "q90",
]


def _row_for(point) -> list:
    q = point.quantiles
    return [
        _stringify_ts(point.timestamp_utc),
        round(point.predicted_demand_mw, 3),
        _q(q, "q10"),
        _q(q, "q20"),
        _q(q, "q30"),
        _q(q, "q40"),
        _q(q, "q50"),
        _q(q, "q60"),
        _q(q, "q70"),
        _q(q, "q80"),
        _q(q, "q90"),
    ]


def _q(quantiles, key: str):
    if quantiles is None:
        return ""
    value = getattr(quantiles, key, None)
    return round(value, 3) if value is not None else ""


def _stringify_ts(value) -> str:
    """Timestamps come from Mongo as str OR datetime depending on how the
    payload was written. Return an ISO-8601 string either way."""
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.isoformat()
    return str(value)


def to_csv_bytes(forecast: ForecastResponse) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    # Leading comment block is optional metadata; `#` rows survive most
    # spreadsheet tools' auto-import. Users who do not want them can
    # strip any row starting with "#".
    writer.writerow([f"# Region: {forecast.region}"])
    writer.writerow([f"# Model: {forecast.model_version}"])
    writer.writerow([f"# Horizon hours: {forecast.horizon_hours}"])
    writer.writerow([f"# Weather source: {forecast.weather_source}"])
    writer.writerow([f"# Points: {forecast.forecast_count}"])
    writer.writerow(_HEADER)
    for p in forecast.forecast:
        writer.writerow(_row_for(p))
    return buf.getvalue().encode("utf-8")


def to_xlsx_bytes(forecast: ForecastResponse) -> bytes:
    """Build a two-sheet .xlsx file: Forecast + Metadata."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "Forecast"

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="2563EB")

    ws.append(_HEADER)
    for i, cell in enumerate(ws[1], start=1):
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")

    for p in forecast.forecast:
        ws.append(_row_for(p))

    # Reasonable column widths.
    ws.column_dimensions["A"].width = 22
    for col_letter in ["B", "C", "D", "E", "F", "G", "H", "I", "J", "K"]:
        ws.column_dimensions[col_letter].width = 14

    # Freeze the header row.
    ws.freeze_panes = "A2"

    meta = wb.create_sheet(title="Metadata")
    meta.append(["Field", "Value"])
    for i, cell in enumerate(meta[1], start=1):
        cell.font = header_font
        cell.fill = header_fill
    meta.append(["Region", forecast.region])
    meta.append(["Model version", forecast.model_version])
    meta.append(["Model name", forecast.model_name or ""])
    meta.append(["Model mode", forecast.model_mode or ""])
    meta.append(["Weather source", forecast.weather_source])
    meta.append(["Horizon hours", forecast.horizon_hours])
    meta.append(["Point count", forecast.forecast_count])
    meta.append(["Forecast id", forecast.forecast_id or ""])
    meta.append(
        ["Generated at (UTC)", datetime.now(timezone.utc).isoformat()]
    )
    meta.column_dimensions["A"].width = 22
    meta.column_dimensions["B"].width = 40

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
