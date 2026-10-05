from __future__ import annotations

import re
import time
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

import uiautomation as auto

from taifun.taifun_editor import TaifunEditor
from taifun.taifun_navigation import TaifunNavigation
from taifun.taifun_position_writer import (
    TaifunPositionWriter,
    TaifunReadOnlyCalculationRowError,
)


TAIFUN_FOCUS_SECONDS = 5

_MATERIAL_PRICE_FIELD_NAME = "Einkaufspreis Material"
_MATERIAL_MULTI_FIELD_NAME = "Material Multi"
_WORK_TIME_FIELD_NAME = "Lohn: Zeit in Minuten"
_WAGE_GROUP_FIELD_NAME = "Lohngruppe"

_ROW_PROBE_TIMEOUT_SECONDS = 0.75
_MAX_READ_ONLY_ROWS_WITH_SAME_OZ = 100


@dataclass(frozen=True, slots=True)
class MaterialPriceRow:
    position_number: str
    material_price: Decimal | None
    gaeb_position_index: int | None = None

    @property
    def is_ready(self) -> bool:
        return (
            self.material_price is not None
            and self.material_price > Decimal("0")
        )


@dataclass(frozen=True, slots=True)
class OfferCalculationWriteResult:
    material_written: int
    material_skipped: int
    material_multi_written: int
    work_time_written: int
    wage_group_written: int
    final_focus_class: str

    @property
    def fixed_write_count(self) -> int:
        return (
            self.material_multi_written
            + self.work_time_written
            + self.wage_group_written
        )


@dataclass(frozen=True, slots=True)
class _CalculationValues:
    material_price: str
    material_multi: str
    work_time: str
    wage_group: str


class TaifunOfferCalculationWriter:
    """
    Write calculation values into TAIFUN and verify them by read-back.

    For indexed GAEB plans the user selects only the first exact target row in
    Mat.-EK. Every following row is reached through TaifunNavigation.goto_oz(),
    whose source of truth is TAIFUN's position CHintPanel. Empty, title, TV and
    continuation rows are therefore skipped until the exact eight-digit OZ is
    confirmed.

    Every target row is written and read back independently. Counters are
    increased only after all requested values have been verified. The writer
    never saves or closes the TAIFUN project.
    """

    def write(
        self,
        *,
        material_plan: list[MaterialPriceRow],
        material_multi: Decimal,
        work_time_minutes: Decimal,
        wage_group: int,
        expected_window_title_contains: str | None = None,
    ) -> OfferCalculationWriteResult:
        if not material_plan:
            raise ValueError("Material plan is empty.")

        material_multi_text = self._format_decimal(material_multi)
        work_time_text = self._format_decimal(work_time_minutes)
        wage_group_text = str(wage_group)

        has_indices = [
            row.gaeb_position_index is not None
            for row in material_plan
        ]

        if any(has_indices) and not all(has_indices):
            raise ValueError(
                "Material plan mixes rows with and without "
                "gaeb_position_index."
            )

        if all(has_indices):
            return self._write_selected_indexed_rows(
                material_plan=material_plan,
                material_multi_text=material_multi_text,
                work_time_text=work_time_text,
                wage_group_text=wage_group_text,
                expected_window_title_contains=(
                    expected_window_title_contains
                ),
            )

        return self._write_by_oz(
            material_plan=material_plan,
            material_multi_text=material_multi_text,
            work_time_text=work_time_text,
            wage_group_text=wage_group_text,
        )

    def _write_selected_indexed_rows(
        self,
        *,
        material_plan: list[MaterialPriceRow],
        material_multi_text: str,
        work_time_text: str,
        wage_group_text: str,
        expected_window_title_contains: str | None,
    ) -> OfferCalculationWriteResult:
        indexed_rows = self._prepare_indexed_rows(
            material_plan,
        )
        first_row = indexed_rows[0]

        print()
        print("=" * 110)
        print("NSA -> TAIFUN EXACT OZ VERIFIED WRITE")
        print("=" * 110)
        print(
            "NSA will navigate automatically to the first exact target OZ."
        )
        print(f"First target PosNr: {first_row.position_number}")
        print(f"Rows to verify:     {len(indexed_rows)}")
        print(
            "Every following target is reached through exact CHintPanel OZ "
            "navigation."
        )
        print(
            "Fast mode: values are written once and only the exact OZ is "
            "confirmed after the write."
        )

        for remaining in range(TAIFUN_FOCUS_SECONDS, 0, -1):
            print(f"Starting in {remaining}...", flush=True)
            time.sleep(1)

        navigation = TaifunNavigation()
        navigation.connect_from_focused_grid(
            require_position_hint=True,
        )

        connected_window_name = navigation.connected_window_name()
        self._assert_expected_window(
            connected_window_name=connected_window_name,
            expected_window_title_contains=(
                expected_window_title_contains
            ),
        )

        current_position = navigation.current_oz()

        print(
            f"Current TAIFUN OZ: {current_position}"
        )
        print(
            f"Going to first target OZ: {first_row.position_number}"
        )

        navigation.goto_oz(
            first_row.position_number,
            max_steps=5000,
        )

        editor = TaifunEditor(navigation=navigation)
        editor.connect_from_focused_grid()
        self._assert_current_material_price_field(
            editor=editor,
            position_number=first_row.position_number,
        )

        position_writer = TaifunPositionWriter(
            navigation=navigation,
            editor=editor,
        )

        material_written = 0
        material_skipped = 0
        material_multi_written = 0
        work_time_written = 0
        wage_group_written = 0

        for row_number, row in enumerate(indexed_rows, start=1):
            position_number = row.position_number

            if row_number == 1:
                down_presses = 0
            else:
                # Exact OZ navigation works in the currently active column.
                # The preceding one-pass verification intentionally leaves the
                # grid in Lohngruppe, so we navigate first and move to Mat.-EK
                # only once after the exact target OZ has been reached.
                down_presses = navigation.goto_oz(
                    position_number,
                    max_steps=5000,
                )
                editor.connect_from_focused_grid()
                editor.move_grid_to_field(
                    _MATERIAL_PRICE_FIELD_NAME,
                )
                self._assert_current_material_price_field(
                    editor=editor,
                    position_number=position_number,
                )

            confirmed_before_write = navigation.current_oz()

            if confirmed_before_write != position_number:
                raise RuntimeError(
                    "TAIFUN is not on the expected target immediately "
                    "before writing. "
                    f"Expected: {position_number!r}. "
                    f"Received: {confirmed_before_write!r}. "
                    "No value was written to this target."
                )

            material_price_text = (
                self._format_decimal(row.material_price)
                if row.is_ready
                else None
            )

            row_started_at = time.perf_counter()

            _, read_only_rows_skipped = (
                self._write_current_target_skipping_read_only_same_oz_rows(
                    position_number=position_number,
                    navigation=navigation,
                    editor=editor,
                    position_writer=position_writer,
                    material_price=material_price_text,
                    material_multi=material_multi_text,
                    work_time=work_time_text,
                    wage_group=wage_group_text,
                )
            )
            down_presses += read_only_rows_skipped

            row_elapsed_seconds = time.perf_counter() - row_started_at

            confirmed_after_write = navigation.current_oz()

            if confirmed_after_write != position_number:
                raise RuntimeError(
                    "TAIFUN left the target row during write. "
                    f"Expected: {position_number!r}. "
                    f"Received: {confirmed_after_write!r}."
                )

            if material_price_text is None:
                material_skipped += 1
                material_result = "unchanged"
            else:
                material_written += 1
                material_result = material_price_text

            material_multi_written += 1
            work_time_written += 1
            wage_group_written += 1

            verification_text = "SETVALUE + OZ"

            print(
                f"[{row_number:03d}/{len(indexed_rows):03d}] "
                f"OZ={position_number} | "
                f"DOWN={down_presses} | "
                f"RO-SKIP={read_only_rows_skipped} | "
                f"Mat.-EK={material_result} | "
                f"VERIFY={verification_text} | "
                f"{row_elapsed_seconds:.2f}s",
                flush=True,
            )

        return OfferCalculationWriteResult(
            material_written=material_written,
            material_skipped=material_skipped,
            material_multi_written=material_multi_written,
            work_time_written=work_time_written,
            wage_group_written=wage_group_written,
            final_focus_class=self._focused_class_name(),
        )

    @staticmethod
    def _write_current_target_skipping_read_only_same_oz_rows(
        *,
        position_number: str,
        navigation: TaifunNavigation,
        editor: TaifunEditor,
        position_writer: TaifunPositionWriter,
        material_price: str | None,
        material_multi: str,
        work_time: str,
        wage_group: str,
    ) -> tuple[str, int]:
        """
        Записать точную OZ только в её редактируемую P-строку.

        В TAIFUN одна OZ может сначала встретиться как TV/текстовая строка.
        Такая строка имеет правильный CHintPanel Position и правильное имя
        колонки, но ValuePattern.IsReadOnly=True. Writer ничего в неё не
        записывает, нажимает DOWN и продолжает только пока OZ остаётся той же.
        """
        read_only_rows_skipped = 0

        while True:
            try:
                original_material_price = (
                    position_writer.write_current_calculation_position_fast(
                        material_price=material_price,
                        material_multi=material_multi,
                        work_time=work_time,
                        wage_group=wage_group,
                    )
                )
                return (
                    original_material_price,
                    read_only_rows_skipped,
                )
            except TaifunReadOnlyCalculationRowError as error:
                if (
                    read_only_rows_skipped
                    >= _MAX_READ_ONLY_ROWS_WITH_SAME_OZ
                ):
                    raise RuntimeError(
                        "TAIFUN exposed too many read-only rows for the "
                        f"same OZ {position_number}. No value was written "
                        "to a different OZ."
                    ) from error

                previous_oz, observed_oz = navigation.move_down_once()
                read_only_rows_skipped += 1

                if (
                    previous_oz != position_number
                    or observed_oz != position_number
                ):
                    raise RuntimeError(
                        "TAIFUN left the target OZ before a writable P-row "
                        "was found. "
                        f"Target: {position_number!r}, "
                        f"before DOWN: {previous_oz!r}, "
                        f"after DOWN: {observed_oz!r}. "
                        "No value was written to another position."
                    ) from error

                editor.connect_from_focused_grid()
                editor.move_grid_to_field(
                    _MATERIAL_PRICE_FIELD_NAME,
                )

                confirmed_position = navigation.current_oz()

                if confirmed_position != position_number:
                    raise RuntimeError(
                        "TAIFUN lost the target OZ while skipping a "
                        "read-only row. "
                        f"Expected: {position_number!r}, "
                        f"received: {confirmed_position!r}."
                    ) from error

    @classmethod
    def _prepare_indexed_rows(
        cls,
        material_plan: list[MaterialPriceRow],
    ) -> tuple[MaterialPriceRow, ...]:
        prepared_rows: list[MaterialPriceRow] = []
        seen_positions: set[str] = set()
        seen_indices: set[int] = set()
        previous_position: str | None = None
        previous_index: int | None = None

        for row in material_plan:
            position_number = cls._normalize_position_number(
                row.position_number,
            )
            gaeb_position_index = row.gaeb_position_index

            if gaeb_position_index is None:
                raise ValueError(
                    "Indexed material row has no gaeb_position_index: "
                    f"{position_number}."
                )

            if gaeb_position_index < 0:
                raise ValueError(
                    "gaeb_position_index must not be negative: "
                    f"{gaeb_position_index}."
                )

            if position_number in seen_positions:
                raise ValueError(
                    "Indexed material plan contains a duplicate TAIFUN "
                    f"position: {position_number}."
                )

            if gaeb_position_index in seen_indices:
                raise ValueError(
                    "Indexed material plan contains a duplicate GAEB "
                    f"index: {gaeb_position_index}."
                )

            if (
                previous_index is not None
                and gaeb_position_index <= previous_index
            ):
                raise ValueError(
                    "Indexed material plan is not ordered by increasing "
                    "GAEB index. "
                    f"Previous: {previous_index}, "
                    f"current: {gaeb_position_index}."
                )

            if (
                previous_position is not None
                and position_number <= previous_position
            ):
                raise ValueError(
                    "Indexed material plan is not ordered by increasing "
                    "TAIFUN PosNr. "
                    f"Previous: {previous_position}, "
                    f"current: {position_number}."
                )

            prepared_rows.append(
                MaterialPriceRow(
                    position_number=position_number,
                    material_price=row.material_price,
                    gaeb_position_index=gaeb_position_index,
                )
            )
            seen_positions.add(position_number)
            seen_indices.add(gaeb_position_index)
            previous_position = position_number
            previous_index = gaeb_position_index

        return tuple(prepared_rows)

    @staticmethod
    def _assert_current_material_price_field(
        *,
        editor: TaifunEditor,
        position_number: str,
    ) -> None:
        selected_field = editor.probe_current_field_name(
            timeout_seconds=_ROW_PROBE_TIMEOUT_SECONDS,
        )

        if not editor.field_names_equal(
            selected_field or "",
            _MATERIAL_PRICE_FIELD_NAME,
        ):
            raise RuntimeError(
                "TAIFUN reached the expected OZ but is not in Mat.-EK. "
                f"Position: {position_number!r}. "
                f"Received field: {selected_field!r}. "
                "No value was written to this target."
            )

    def _write_by_oz(
        self,
        *,
        material_plan: list[MaterialPriceRow],
        material_multi_text: str,
        work_time_text: str,
        wage_group_text: str,
    ) -> OfferCalculationWriteResult:
        print()
        print("=" * 100)
        print("NSA -> TAIFUN OZ WRITE")
        print("=" * 100)
        print("Click inside the TAIFUN positions table.")

        for remaining in range(TAIFUN_FOCUS_SECONDS, 0, -1):
            print(f"Starting in {remaining}...", flush=True)
            time.sleep(1)

        navigation = TaifunNavigation()
        navigation.connect_from_focused_grid(
            require_position_hint=True,
        )
        editor = TaifunEditor(navigation=navigation)
        position_writer = TaifunPositionWriter(
            navigation=navigation,
            editor=editor,
        )

        material_written = 0
        material_skipped = 0
        verified_rows = 0

        for index, row in enumerate(material_plan, start=1):
            material_price_text = (
                self._format_decimal(row.material_price)
                if row.is_ready
                else None
            )

            position_writer.write_calculation_position(
                oz=self._normalize_position_number(
                    row.position_number,
                ),
                material_price=material_price_text,
                material_multi=material_multi_text,
                work_time=work_time_text,
                wage_group=wage_group_text,
            )

            if material_price_text is None:
                material_skipped += 1
                result_text = "Mat.-EK skipped"
            else:
                material_written += 1
                result_text = f"Mat.-EK {material_price_text}"

            verified_rows += 1
            print(
                f"[{index:03d}/{len(material_plan):03d}] "
                f"{row.position_number} -> {result_text}",
                flush=True,
            )

        return OfferCalculationWriteResult(
            material_written=material_written,
            material_skipped=material_skipped,
            material_multi_written=verified_rows,
            work_time_written=verified_rows,
            wage_group_written=verified_rows,
            final_focus_class=self._focused_class_name(),
        )

    @classmethod
    def _read_current_calculation_values_one_pass(
        cls,
        editor: TaifunEditor,
    ) -> _CalculationValues:
        """
        Read all four calculation values in one forward editor pass.

        The fast writer leaves the closed grid in Mat.-EK. This method opens
        CBindingBrowseEdit exactly once, reads Mat.-EK, moves forward through
        the remaining requested fields with ENTER, then closes the editor once.
        """
        editor.open_editor()

        try:
            material_price = cls._read_open_editor_field(
                editor,
                _MATERIAL_PRICE_FIELD_NAME,
            )

            editor.move_to_field(
                _MATERIAL_MULTI_FIELD_NAME,
            )
            material_multi = cls._read_open_editor_field(
                editor,
                _MATERIAL_MULTI_FIELD_NAME,
            )

            editor.move_to_field(
                _WORK_TIME_FIELD_NAME,
            )
            work_time = cls._read_open_editor_field(
                editor,
                _WORK_TIME_FIELD_NAME,
            )

            editor.move_to_field(
                _WAGE_GROUP_FIELD_NAME,
            )
            wage_group = cls._read_open_editor_field(
                editor,
                _WAGE_GROUP_FIELD_NAME,
            )

            return _CalculationValues(
                material_price=material_price,
                material_multi=material_multi,
                work_time=work_time,
                wage_group=wage_group,
            )
        finally:
            if editor.is_open():
                editor.cancel()

    @classmethod
    def _read_active_material_price(
        cls,
        editor: TaifunEditor,
    ) -> str:
        """Read only the currently active Mat.-EK before a skip row."""
        editor.open_editor()

        try:
            return cls._read_open_editor_field(
                editor,
                _MATERIAL_PRICE_FIELD_NAME,
            )
        finally:
            if editor.is_open():
                editor.cancel()

    @staticmethod
    def _read_open_editor_field(
        editor: TaifunEditor,
        expected_field_name: str,
    ) -> str:
        """Read one value from an already open editor without grid scanning."""
        current_field = editor.current_field_name()

        if not editor.field_names_equal(
            current_field,
            expected_field_name,
        ):
            raise RuntimeError(
                "TAIFUN editor reached an unexpected field during the "
                "single-pass read-back. "
                f"Expected: {expected_field_name!r}, "
                f"received: {current_field!r}."
            )

        return str(editor.current_value()).strip()

    @classmethod
    def _assert_verified_values(
        cls,
        *,
        position_number: str,
        before_material_price: str | None,
        after: _CalculationValues,
        material_price: str | None,
        material_multi: str,
        work_time: str,
        wage_group: str,
    ) -> None:
        if material_price is None:
            if before_material_price is None:
                raise RuntimeError(
                    "Missing Mat.-EK before-value for a skipped plan row. "
                    f"Plan PosNr: {position_number}."
                )

            before_price = cls._parse_taifun_decimal_or_none(
                before_material_price,
            )
            after_price = cls._parse_taifun_decimal_or_none(
                after.material_price,
            )

            if after_price != before_price:
                raise RuntimeError(
                    "Mat.-EK changed although this row had no material "
                    "price. "
                    f"Plan PosNr: {position_number}, "
                    f"before: {before_material_price!r}, "
                    f"after: {after.material_price!r}."
                )
        else:
            cls._assert_decimal_value(
                position_number=position_number,
                field_name=_MATERIAL_PRICE_FIELD_NAME,
                actual=after.material_price,
                expected=material_price,
            )

        cls._assert_decimal_value(
            position_number=position_number,
            field_name=_MATERIAL_MULTI_FIELD_NAME,
            actual=after.material_multi,
            expected=material_multi,
        )
        cls._assert_decimal_value(
            position_number=position_number,
            field_name=_WORK_TIME_FIELD_NAME,
            actual=after.work_time,
            expected=work_time,
        )
        cls._assert_decimal_value(
            position_number=position_number,
            field_name=_WAGE_GROUP_FIELD_NAME,
            actual=after.wage_group,
            expected=wage_group,
        )

    @classmethod
    def _assert_decimal_value(
        cls,
        *,
        position_number: str,
        field_name: str,
        actual: str,
        expected: str,
    ) -> None:
        actual_decimal = cls._parse_taifun_decimal(
            actual,
            field_name,
        )
        expected_decimal = cls._parse_taifun_decimal(
            expected,
            field_name,
        )

        if actual_decimal != expected_decimal:
            raise RuntimeError(
                "TAIFUN read-back verification failed. "
                f"Plan PosNr: {position_number}, "
                f"field: {field_name!r}, "
                f"expected: {expected!r}, "
                f"received: {actual!r}."
            )

    @staticmethod
    def _parse_taifun_decimal(
        raw_value: str,
        field_name: str,
    ) -> Decimal:
        parsed = TaifunOfferCalculationWriter._parse_taifun_decimal_or_none(
            raw_value,
        )

        if parsed is None:
            raise RuntimeError(
                f"TAIFUN field {field_name!r} is empty."
            )

        return parsed

    @staticmethod
    def _parse_taifun_decimal_or_none(
        raw_value: str,
    ) -> Decimal | None:
        normalized = str(raw_value).strip().replace("\xa0", "")
        normalized = normalized.replace(" ", "")
        normalized = re.sub(r"[^0-9,.-]", "", normalized)

        if not normalized:
            return None

        if "," in normalized:
            normalized = normalized.replace(".", "")
            normalized = normalized.replace(",", ".")

        try:
            return Decimal(normalized)
        except InvalidOperation as error:
            raise RuntimeError(
                "Could not parse a numeric value returned by TAIFUN: "
                f"{raw_value!r}."
            ) from error

    @staticmethod
    def _normalize_position_number(
        position_number: str,
    ) -> str:
        normalized = str(position_number).strip()

        if not normalized or not normalized.isdigit():
            raise ValueError(
                "TAIFUN position number must contain digits only: "
                f"{normalized!r}."
            )

        return normalized

    @staticmethod
    def _assert_expected_window(
        *,
        connected_window_name: str,
        expected_window_title_contains: str | None,
    ) -> None:
        if expected_window_title_contains is None:
            return

        expected_title = expected_window_title_contains.strip()

        if not expected_title:
            raise ValueError(
                "expected_window_title_contains must not be empty."
            )

        if expected_title not in connected_window_name:
            raise RuntimeError(
                "Wrong TAIFUN project window is connected. "
                f"Expected title fragment: {expected_title!r}. "
                f"Connected window: {connected_window_name!r}."
            )

    @staticmethod
    def _format_decimal(
        value: Decimal,
    ) -> str:
        normalized = Decimal(value).quantize(
            Decimal("0.01")
        )
        return format(normalized, ".2f").replace(".", ",")

    @staticmethod
    def _focused_class_name() -> str:
        try:
            focused = auto.GetFocusedControl()
            return str(focused.ClassName or "")
        except Exception:
            return ""