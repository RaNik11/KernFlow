from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import (
    Alignment,
    Border,
    Font,
    PatternFill,
    Side,
)
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from nole_smart_assistant.application.services.offer_calculation_plan_builder import (
    MissingMaterialPosition,
)


class MissingMaterialExcelExporter:
    """
    Exports missing material positions as an Excel Anfrageliste.

    The resulting workbook is intended for office staff and contains
    no technical NSA or TAIFUN internals.
    """

    _SHEET_TITLE = "Fehlende Positionen"

    _ABSENT_REASON = "Nicht im Preisangebot enthalten"
    _ZERO_PRICE_REASON = (
        "Im Preisangebot enthalten, aber Preis ist 0"
    )

    def export(
        self,
        *,
        positions: Sequence[MissingMaterialPosition],
        target_file: Path,
        gaeb_file: Path | None = None,
        price_file: Path | None = None,
    ) -> Path:
        if not positions:
            raise ValueError(
                "Es sind keine fehlenden Positionen vorhanden."
            )

        if target_file.suffix.lower() != ".xlsx":
            target_file = target_file.with_suffix(".xlsx")

        target_file.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = self._SHEET_TITLE

        self._configure_worksheet(worksheet)
        self._write_title(worksheet)
        self._write_source_information(
            worksheet=worksheet,
            gaeb_file=gaeb_file,
            price_file=price_file,
        )
        self._write_headers(worksheet)
        self._write_positions(
            worksheet=worksheet,
            positions=positions,
        )
        self._apply_column_widths(worksheet)

        workbook.save(target_file)

        return target_file

    @staticmethod
    def _configure_worksheet(
        worksheet: Worksheet,
    ) -> None:
        worksheet.sheet_view.showGridLines = False
        worksheet.freeze_panes = "A6"
        worksheet.auto_filter.ref = "A5:E5"

        worksheet.page_setup.orientation = "landscape"
        worksheet.page_setup.fitToWidth = 1
        worksheet.page_setup.fitToHeight = 0

        worksheet.sheet_properties.pageSetUpPr.fitToPage = True

        worksheet.print_title_rows = "1:5"

    @staticmethod
    def _write_title(
        worksheet: Worksheet,
    ) -> None:
        worksheet.merge_cells("A1:E1")

        title_cell = worksheet["A1"]
        title_cell.value = "Anfrageliste – Fehlende Positionen"
        title_cell.font = Font(
            name="Calibri",
            size=16,
            bold=True,
            color="FFFFFF",
        )
        title_cell.fill = PatternFill(
            fill_type="solid",
            fgColor="1F4E78",
        )
        title_cell.alignment = Alignment(
            horizontal="left",
            vertical="center",
        )

        worksheet.row_dimensions[1].height = 30

    @staticmethod
    def _write_source_information(
        *,
        worksheet: Worksheet,
        gaeb_file: Path | None,
        price_file: Path | None,
    ) -> None:
        worksheet["A2"] = "GAEB-Datei"
        worksheet["B2"] = (
            gaeb_file.name
            if gaeb_file is not None
            else "-"
        )

        worksheet["A3"] = "Preisangebot"
        worksheet["B3"] = (
            price_file.name
            if price_file is not None
            else "-"
        )

        for cell_reference in ("A2", "A3"):
            cell = worksheet[cell_reference]
            cell.font = Font(
                bold=True,
                color="666666",
            )

        for cell_reference in ("B2", "B3"):
            cell = worksheet[cell_reference]
            cell.font = Font(
                color="008000",
            )

    @staticmethod
    def _write_headers(
        worksheet: Worksheet,
    ) -> None:
        headers = (
            "Artikelnummer",
            "Beschreibung",
            "Anzahl",
            "Einheit",
            "Grund",
        )

        header_fill = PatternFill(
            fill_type="solid",
            fgColor="D9EAF7",
        )

        header_border = Border(
            bottom=Side(
                style="thin",
                color="7F8C8D",
            )
        )

        for column_index, header in enumerate(
            headers,
            start=1,
        ):
            cell = worksheet.cell(
                row=5,
                column=column_index,
                value=header,
            )
            cell.font = Font(
                bold=True,
                color="1F1F1F",
            )
            cell.fill = header_fill
            cell.border = header_border
            cell.alignment = Alignment(
                horizontal="left",
                vertical="center",
            )

        worksheet.row_dimensions[5].height = 24

    def _write_positions(
        self,
        *,
        worksheet: Worksheet,
        positions: Sequence[MissingMaterialPosition],
    ) -> None:
        for row_index, position in enumerate(
            positions,
            start=6,
        ):
            worksheet.cell(
                row=row_index,
                column=1,
                value=position.position_number,
            )

            worksheet.cell(
                row=row_index,
                column=2,
                value=position.description,
            )

            quantity_cell = worksheet.cell(
                row=row_index,
                column=3,
                value=float(position.quantity),
            )
            quantity_cell.number_format = (
                '0.###'
            )

            worksheet.cell(
                row=row_index,
                column=4,
                value=position.unit,
            )

            reason_cell = worksheet.cell(
                row=row_index,
                column=5,
                value=position.reason,
            )

            self._format_data_row(
                worksheet=worksheet,
                row_index=row_index,
            )
            self._highlight_reason(
                reason_cell=reason_cell,
                reason=position.reason,
            )

        last_row = 5 + len(positions)
        worksheet.auto_filter.ref = f"A5:E{last_row}"

    @staticmethod
    def _format_data_row(
        *,
        worksheet: Worksheet,
        row_index: int,
    ) -> None:
        for column_index in range(1, 6):
            cell = worksheet.cell(
                row=row_index,
                column=column_index,
            )

            cell.alignment = Alignment(
                horizontal=(
                    "right"
                    if column_index == 3
                    else "left"
                ),
                vertical="top",
                wrap_text=column_index in {2, 5},
            )

            cell.font = Font(
                color="008000",
            )

        worksheet.row_dimensions[row_index].height = 30

    def _highlight_reason(
        self,
        *,
        reason_cell,
        reason: str,
    ) -> None:
        if reason == self._ZERO_PRICE_REASON:
            reason_cell.fill = PatternFill(
                fill_type="solid",
                fgColor="FCE4D6",
            )
            reason_cell.font = Font(
                color="9C5700",
                bold=True,
            )
            return

        if reason == self._ABSENT_REASON:
            reason_cell.fill = PatternFill(
                fill_type="solid",
                fgColor="F4CCCC",
            )
            reason_cell.font = Font(
                color="9C0006",
            )

    @staticmethod
    def _apply_column_widths(
        worksheet: Worksheet,
    ) -> None:
        column_widths = {
            1: 18,
            2: 70,
            3: 14,
            4: 12,
            5: 46,
        }

        for column_index, width in column_widths.items():
            column_letter = get_column_letter(column_index)
            worksheet.column_dimensions[
                column_letter
            ].width = width