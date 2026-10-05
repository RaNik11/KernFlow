from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from taifun.taifun_editor import TaifunEditor
from taifun.taifun_navigation import TaifunNavigation


_MATERIAL_PRICE_FIELD_NAME = "Einkaufspreis Material"
_MATERIAL_MULTI_FIELD_NAME = "Material Multi"
_WORK_TIME_FIELD_NAME = "Lohn: Zeit in Minuten"
_WAGE_GROUP_FIELD_NAME = "Lohngruppe"


@dataclass(frozen=True, slots=True)
class TaifunPositionValues:
    """Нормализованные значения одной позиции TAIFUN."""

    oz: str
    material_price: str
    material_multi: str
    work_time: str
    wage_group: str


class TaifunPositionReader:
    """
    Читает четыре расчётных поля одной позиции TAIFUN.

    Подключение к таблице выполняется один раз.

    Каждое поле читается в отдельной короткой editor-сессии:

        grid
        -> выбрать колонку
        -> F2
        -> прочитать значение
        -> ESC
        -> обратно в grid

    Переходы между полями через ENTER внутри inline-editor не используются.
    """

    def __init__(
        self,
        navigation: TaifunNavigation,
        editor: TaifunEditor,
    ) -> None:
        self._navigation = navigation
        self._editor = editor

    def read_position(
            self,
            oz: str,
    ) -> TaifunPositionValues:
        """
        Самостоятельно найти OZ и прочитать позицию.

        Не использовать несколько раз внутри одной общей TAIFUN-сессии.
        """
        normalized_oz = self._normalize_oz(oz)

        self._editor.connect_from_focused_grid()
        self._navigation.goto_oz(normalized_oz)

        return self.read_current_position(
            oz=normalized_oz,
        )

    def read_current_position(
            self,
            oz: str,
    ) -> TaifunPositionValues:
        """
        Прочитать уже выбранную строку.

        Не выполняет connect_from_focused_grid() и goto_oz().
        """
        normalized_oz = self._normalize_oz(oz)

        raw_material_price = self._read_field(
            field_name=_MATERIAL_PRICE_FIELD_NAME,
        )

        raw_material_multi = self._read_field(
            field_name=_MATERIAL_MULTI_FIELD_NAME,
        )

        raw_work_time = self._read_field(
            field_name=_WORK_TIME_FIELD_NAME,
        )

        raw_wage_group = self._read_field(
            field_name=_WAGE_GROUP_FIELD_NAME,
        )

        return TaifunPositionValues(
            oz=normalized_oz,
            material_price=self._normalize_decimal(
                raw_material_price,
                decimal_places=2,
                field_name="Material price",
            ),
            material_multi=self._normalize_decimal(
                raw_material_multi,
                decimal_places=2,
                field_name="Material Multi",
            ),
            work_time=self._normalize_decimal(
                raw_work_time,
                decimal_places=2,
                field_name="Work time",
            ),
            wage_group=self._normalize_wage_group(
                raw_wage_group,
            ),
        )

    def _read_field(
            self,
            field_name: str,
    ) -> str:
        self._editor.move_grid_to_field(
            field_name
        )
        self._editor.open_editor()

        try:
            self._assert_current_field(
                field_name
            )
            return self._editor.current_value()

        finally:
            self._close_editor_if_open()

    def _assert_current_field(
        self,
        expected_field_name: str,
    ) -> None:
        current_field_name = self._editor.current_field_name()

        if current_field_name != expected_field_name:
            raise RuntimeError(
                "TAIFUN editor is positioned on an unexpected field. "
                f"Expected: {expected_field_name!r}. "
                f"Received: {current_field_name!r}."
            )

    def _close_editor_if_open(self) -> None:
        """Закрыть inline-editor через ESC, если он ещё открыт."""
        if not self._editor.is_open():
            return

        self._editor.cancel()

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
    def _normalize_decimal(
        raw_value: str,
        decimal_places: int,
        field_name: str,
    ) -> str:
        """Нормализовать число TAIFUN в стабильный формат с запятой."""
        stripped_value = raw_value.strip()

        if not stripped_value:
            raise RuntimeError(
                f"{field_name} is empty in TAIFUN."
            )

        normalized_input = (
            stripped_value
            .replace(" ", "")
            .replace(".", "")
            .replace(",", ".")
        )

        try:
            decimal_value = Decimal(normalized_input)

        except InvalidOperation as error:
            raise RuntimeError(
                f"Could not parse {field_name} value returned by TAIFUN: "
                f"{raw_value!r}"
            ) from error

        quantizer = Decimal(1).scaleb(-decimal_places)
        normalized_decimal = decimal_value.quantize(quantizer)

        return format(
            normalized_decimal,
            f".{decimal_places}f",
        ).replace(".", ",")

    @staticmethod
    def _normalize_wage_group(
        raw_value: str,
    ) -> str:
        normalized_value = raw_value.strip()

        if not normalized_value:
            raise RuntimeError(
                "Wage group is empty in TAIFUN."
            )

        return normalized_value