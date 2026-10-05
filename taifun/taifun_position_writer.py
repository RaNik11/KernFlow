from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from taifun.taifun_editor import TaifunEditor
from taifun.taifun_navigation import TaifunNavigation


_MATERIAL_PRICE_FIELD_NAME = "Einkaufspreis Material"
_MATERIAL_MULTI_FIELD_NAME = "Material Multi"
_WORK_TIME_FIELD_NAME = "Lohn: Zeit in Minuten"
_WAGE_GROUP_FIELD_NAME = "Lohngruppe"


class TaifunReadOnlyCalculationRowError(RuntimeError):
    """Текущая OZ принадлежит TV/текстовой, а не расчётной P-строке."""


@dataclass(frozen=True, slots=True)
class _FieldValue:
    field_name: str
    value: str
    description: str


class TaifunPositionWriter:
    """
    Записывает расчётные значения позиции TAIFUN.

    Есть два режима:

    1. write_*:
       самостоятельно подключиться к таблице и найти OZ.

    2. write_current_*:
       работать с уже выбранной строкой без повторного
       connect_from_focused_grid() и goto_oz().

    Внутри одной TAIFUN-сессии необходимо использовать
    методы write_current_*.
    """

    def __init__(
        self,
        navigation: TaifunNavigation,
        editor: TaifunEditor,
    ) -> None:
        self._navigation = navigation
        self._editor = editor

    def write_material_price(
        self,
        oz: str,
        value: str,
    ) -> None:
        """Найти OZ и записать Einkaufspreis Material."""
        self._write_at_oz(
            oz=oz,
            fields=(
                self._material_price_field(value),
            ),
        )

    def write_material_multi(
        self,
        oz: str,
        value: str,
    ) -> None:
        """Найти OZ и записать Material Multi."""
        self._write_at_oz(
            oz=oz,
            fields=(
                self._material_multi_field(value),
            ),
        )

    def write_work_time(
        self,
        oz: str,
        value: str,
    ) -> None:
        """Найти OZ и записать Arbeitszeit."""
        self._write_at_oz(
            oz=oz,
            fields=(
                self._work_time_field(value),
            ),
        )

    def write_wage_group(
        self,
        oz: str,
        value: str,
    ) -> None:
        """Найти OZ и записать Lohngruppe."""
        self._write_at_oz(
            oz=oz,
            fields=(
                self._wage_group_field(value),
            ),
        )

    def write_position(
            self,
            oz: str,
            material_price: str,
            material_multi: str,
            work_time: str,
            wage_group: str,
    ) -> None:
        self.write_calculation_position(
            oz=oz,
            material_price=material_price,
            material_multi=material_multi,
            work_time=work_time,
            wage_group=wage_group,
        )

    def write_calculation_position(
            self,
            *,
            oz: str,
            material_price: str | None,
            material_multi: str,
            work_time: str,
            wage_group: str,
    ) -> None:
        normalized_oz = self._normalize_required_value(
            value=oz,
            description="OZ",
        )
        normalized_material_multi = self._normalize_required_value(
            value=material_multi,
            description="Material Multi",
        )
        normalized_work_time = self._normalize_required_value(
            value=work_time,
            description="Work time",
        )
        normalized_wage_group = self._normalize_required_value(
            value=wage_group,
            description="Wage group",
        )

        normalized_material_price = None

        if material_price is not None:
            normalized_material_price = self._normalize_required_value(
                value=material_price,
                description="Material price",
            )

        self._navigation.goto_oz(normalized_oz)
        self._editor.connect_from_focused_grid()

        first_field = (
            _MATERIAL_PRICE_FIELD_NAME
            if normalized_material_price is not None
            else _MATERIAL_MULTI_FIELD_NAME
        )

        self._editor.move_grid_to_field(first_field)
        self._editor.open_editor()

        try:
            self._assert_current_field(first_field)

            if normalized_material_price is not None:
                self._editor.set_value(
                    normalized_material_price,
                )
                self._editor.move_to_field(
                    _MATERIAL_MULTI_FIELD_NAME,
                )

            self._editor.set_value(
                normalized_material_multi,
            )

            self._editor.move_to_field(
                _WORK_TIME_FIELD_NAME,
            )
            self._editor.set_value(
                normalized_work_time,
            )

            self._editor.move_to_field(
                _WAGE_GROUP_FIELD_NAME,
            )
            self._editor.set_value(
                normalized_wage_group,
            )

            self._editor.commit_and_move_down()
            self._editor.commit_and_move_up()

        finally:
            self._close_editor_if_open()

    def write_current_material_price(
        self,
        value: str,
    ) -> None:
        """
        Записать Einkaufspreis Material в уже выбранной строке.

        Не выполняет connect_from_focused_grid() и goto_oz().
        """
        self._write_current_fields(
            fields=(
                self._material_price_field(value),
            ),
        )

    def write_current_material_multi(
        self,
        value: str,
    ) -> None:
        """
        Записать Material Multi в уже выбранной строке.

        Не выполняет connect_from_focused_grid() и goto_oz().
        """
        self._write_current_fields(
            fields=(
                self._material_multi_field(value),
            ),
        )

    def write_current_work_time(
        self,
        value: str,
    ) -> None:
        """
        Записать Arbeitszeit в уже выбранной строке.

        Не выполняет connect_from_focused_grid() и goto_oz().
        """
        self._write_current_fields(
            fields=(
                self._work_time_field(value),
            ),
        )

    def write_current_wage_group(
        self,
        value: str,
    ) -> None:
        """
        Записать Lohngruppe в уже выбранной строке.

        Не выполняет connect_from_focused_grid() и goto_oz().
        """
        self._write_current_fields(
            fields=(
                self._wage_group_field(value),
            ),
        )

    def write_current_position(
        self,
        material_price: str,
        material_multi: str,
        work_time: str,
        wage_group: str,
    ) -> None:
        """
        Записать четыре поля уже выбранной строки.

        Не выполняет connect_from_focused_grid() и goto_oz().
        """
        self._write_current_fields(
            fields=self._position_fields(
                material_price=material_price,
                material_multi=material_multi,
                work_time=work_time,
                wage_group=wage_group,
            ),
        )

    def _write_at_oz(
        self,
        oz: str,
        fields: Iterable[_FieldValue],
    ) -> None:
        """
        Самостоятельная операция:

        connect
        -> goto OZ
        -> запись полей.
        """
        normalized_oz = self._normalize_oz(oz)
        normalized_fields = self._prepare_fields(fields)

        self._editor.connect_from_focused_grid()
        self._navigation.goto_oz(normalized_oz)

        self._write_normalized_fields(
            normalized_fields
        )

    def _write_current_fields(
        self,
        fields: Iterable[_FieldValue],
    ) -> None:
        """
        Записать поля уже выбранной строки.

        Повторный connect и повторный goto_oz запрещены.
        """
        normalized_fields = self._prepare_fields(fields)

        self._write_normalized_fields(
            normalized_fields
        )

    def _write_normalized_fields(
        self,
        fields: tuple[_FieldValue, ...],
    ) -> None:
        for field in fields:
            self._write_field(field)

    def _write_field(
        self,
        field: _FieldValue,
    ) -> None:
        """
        Записать одно поле в отдельной editor-сессии.

        grid
        -> нужная колонка
        -> F2
        -> SetValue
        -> DOWN
        -> UP
        -> ESC
        """
        self._editor.move_grid_to_field(
            field.field_name
        )

        self._editor.open_editor()

        try:
            self._assert_current_field(
                field.field_name
            )

            self._editor.set_value(
                field.value
            )

            # Подтвердить значение и перейти на строку ниже.
            self._editor.commit_and_move_down()

            # Вернуться на исходную строку.
            self._editor.commit_and_move_up()

        finally:
            self._close_editor_if_open()

    def _assert_current_field(
        self,
        expected_field_name: str,
    ) -> None:
        current_field_name = (
            self._editor.current_field_name()
        )

        if not self._editor.field_names_equal(
            current_field_name,
            expected_field_name,
        ):
            raise RuntimeError(
                "TAIFUN editor opened on an unexpected field. "
                f"Expected: {expected_field_name!r}. "
                f"Received: {current_field_name!r}."
            )

    def _close_editor_if_open(self) -> None:
        """Закрыть inline-editor через ESC, если он открыт."""
        if not self._editor.is_open():
            return

        self._editor.cancel()

    def write_current_calculation_position_fast(
        self,
        *,
        material_price: str | None,
        material_multi: str,
        work_time: str,
        wage_group: str,
    ) -> str:
        """
        Быстро записать расчётные поля уже выбранной P-позиции.

        Editor всегда открывается сначала в Mat.-EK. До первого SetValue
        проверяется ValuePattern.IsReadOnly. Это отличает настоящую
        расчётную P-строку от TV/текстовой строки с той же OZ без пробной
        записи.

        Возвращается исходный Mat.-EK. Он используется для безопасной
        проверки строк, где material_price=None и цена должна остаться
        неизменной.
        """
        normalized_material_multi = self._normalize_required_value(
            material_multi,
            "Material Multi",
        )
        normalized_work_time = self._normalize_required_value(
            work_time,
            "Work time",
        )
        normalized_wage_group = self._normalize_required_value(
            wage_group,
            "Wage group",
        )

        normalized_material_price = None

        if material_price is not None:
            normalized_material_price = self._normalize_required_value(
                material_price,
                "Material price",
            )

        self._editor.move_grid_to_field(
            _MATERIAL_PRICE_FIELD_NAME,
        )
        self._editor.open_editor()

        original_material_price: str | None = None

        try:
            self._assert_current_field(
                _MATERIAL_PRICE_FIELD_NAME,
            )

            if self._editor.current_value_is_read_only():
                raise TaifunReadOnlyCalculationRowError(
                    "TAIFUN reached the requested OZ on a read-only "
                    "TV/text row. No value was written."
                )

            original_material_price = str(
                self._editor.current_value()
            ).strip()

            if normalized_material_price is not None:
                self._editor.set_value(
                    normalized_material_price,
                )

            self._editor.move_to_field(
                _MATERIAL_MULTI_FIELD_NAME,
            )
            self._editor.set_value(
                normalized_material_multi,
            )
            self._editor.move_to_field(
                _WORK_TIME_FIELD_NAME,
            )
            self._editor.set_value(
                normalized_work_time,
            )
            self._editor.move_to_field(
                _WAGE_GROUP_FIELD_NAME,
            )
            self._editor.set_value(
                normalized_wage_group,
            )

            # Зафиксировать строку, перейти вниз и вернуться обратно.
            self._editor.commit_and_move_down()
            self._editor.commit_and_move_up()

        finally:
            self._close_editor_if_open()

        self._editor.move_grid_to_field(
            _MATERIAL_PRICE_FIELD_NAME,
        )

        if original_material_price is None:
            raise RuntimeError(
                "TAIFUN did not expose the original Mat.-EK value."
            )

        return original_material_price

    def write_current_position_fast(
        self,
        *,
        material_price: str,
        material_multi: str,
        work_time: str,
        wage_group: str,
    ) -> None:
        """Совместимый wrapper для прежнего fast API."""
        self.write_current_calculation_position_fast(
            material_price=material_price,
            material_multi=material_multi,
            work_time=work_time,
            wage_group=wage_group,
        )

    @classmethod
    def _prepare_fields(
        cls,
        fields: Iterable[_FieldValue],
    ) -> tuple[_FieldValue, ...]:
        normalized_fields = cls._normalize_fields(fields)

        if not normalized_fields:
            raise ValueError(
                "At least one TAIFUN field is required."
            )

        return normalized_fields

    @staticmethod
    def _position_fields(
        *,
        material_price: str,
        material_multi: str,
        work_time: str,
        wage_group: str,
    ) -> tuple[_FieldValue, ...]:
        return (
            TaifunPositionWriter._material_price_field(
                material_price
            ),
            TaifunPositionWriter._material_multi_field(
                material_multi
            ),
            TaifunPositionWriter._work_time_field(
                work_time
            ),
            TaifunPositionWriter._wage_group_field(
                wage_group
            ),
        )

    @staticmethod
    def _material_price_field(
        value: str,
    ) -> _FieldValue:
        return _FieldValue(
            field_name=_MATERIAL_PRICE_FIELD_NAME,
            value=value,
            description="Material price",
        )

    @staticmethod
    def _material_multi_field(
        value: str,
    ) -> _FieldValue:
        return _FieldValue(
            field_name=_MATERIAL_MULTI_FIELD_NAME,
            value=value,
            description="Material Multi",
        )

    @staticmethod
    def _work_time_field(
        value: str,
    ) -> _FieldValue:
        return _FieldValue(
            field_name=_WORK_TIME_FIELD_NAME,
            value=value,
            description="Work time",
        )

    @staticmethod
    def _wage_group_field(
        value: str,
    ) -> _FieldValue:
        return _FieldValue(
            field_name=_WAGE_GROUP_FIELD_NAME,
            value=value,
            description="Wage group",
        )

    @classmethod
    def _normalize_fields(
        cls,
        fields: Iterable[_FieldValue],
    ) -> tuple[_FieldValue, ...]:
        normalized: list[_FieldValue] = []
        seen_field_names: set[str] = set()

        for field in fields:
            field_name = cls._normalize_required_value(
                field.field_name,
                "Field name",
            )

            value = cls._normalize_required_value(
                field.value,
                field.description,
            )

            if field_name in seen_field_names:
                raise ValueError(
                    "TAIFUN field was provided more than once: "
                    f"{field_name!r}"
                )

            seen_field_names.add(field_name)

            normalized.append(
                _FieldValue(
                    field_name=field_name,
                    value=value,
                    description=field.description,
                )
            )

        return tuple(normalized)

    @staticmethod
    def _normalize_oz(
        oz: str,
    ) -> str:
        normalized_oz = oz.strip()

        if (
            len(normalized_oz) != 8
            or not normalized_oz.isdigit()
        ):
            raise ValueError(
                "OZ must contain exactly 8 digits: "
                f"{normalized_oz!r}"
            )

        return normalized_oz

    @staticmethod
    def _normalize_required_value(
        value: str,
        description: str,
    ) -> str:
        normalized_value = value.strip()

        if not normalized_value:
            raise ValueError(
                f"{description} must not be empty."
            )

        return normalized_value