from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class GaebPositionKey:
    """
    Eindeutiger Schlüssel einer GAEB-Position.

    В GAEB локальный номер позиции RNoPart повторяется в разных разделах.
    Поэтому для точного определения позиции всегда используются:

    - номер раздела;
    - номер позиции внутри раздела.

    Beispiel:
        title_number="01"
        item_number="6"

    Полная позиция:
        01.000006
    """

    title_number: str
    item_number: str

    def __post_init__(self) -> None:
        normalized_title_number = self.title_number.strip()
        normalized_item_number = self.item_number.strip()

        if not normalized_title_number:
            raise ValueError(
                "Die GAEB-Titelnummer darf nicht leer sein."
            )

        if not normalized_item_number:
            raise ValueError(
                "Die GAEB-Positionsnummer darf nicht leer sein."
            )

        object.__setattr__(
            self,
            "title_number",
            normalized_title_number,
        )

        object.__setattr__(
            self,
            "item_number",
            normalized_item_number,
        )

    @property
    def display_number(self) -> str:
        """
        Liefert eine eindeutige, lesbare Positionsnummer.

        Beispiel:
            01.000006
        """

        title_number = (
            self.title_number.zfill(2)
            if self.title_number.isdigit()
            else self.title_number
        )

        item_number = (
            self.item_number.zfill(6)
            if self.item_number.isdigit()
            else self.item_number
        )

        return f"{title_number}.{item_number}"


@dataclass(frozen=True)
class TaifunOfferPosition:
    """
    Данные одной позиции для переноса в TAIFUN.

    Важно:

    None означает:
        значение не задано;
        существующее поле TAIFUN нельзя изменять.

    Decimal("0") означает:
        пользователь сознательно указал ноль;
        в TAIFUN необходимо записать 0.

    Программа не рассчитывает цены.
    Она только переносит введённые значения.
    """

    key: GaebPositionKey
    description: str

    material_purchase_price: Decimal | None
    surcharge_percent: Decimal | None
    work_time: Decimal | None
    hourly_rate: Decimal | None

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "description",
            self.description.strip(),
        )

        self._validate_non_negative(
            field_name="Mat.-EK",
            value=self.material_purchase_price,
        )

        self._validate_non_negative(
            field_name="Zuschlag",
            value=self.surcharge_percent,
        )

        self._validate_non_negative(
            field_name="Arbeitszeit",
            value=self.work_time,
        )

        self._validate_non_negative(
            field_name="Stundenlohn",
            value=self.hourly_rate,
        )

        if (
            self.surcharge_percent is not None
            and self.surcharge_percent > Decimal("50")
        ):
            raise ValueError(
                "Der Zuschlag darf nicht größer als 50 % sein."
            )

        if (
            self.work_time is not None
            and self.work_time > Decimal("9")
        ):
            raise ValueError(
                "Die Arbeitszeit darf nicht größer als 9 sein."
            )

    @staticmethod
    def _validate_non_negative(
        field_name: str,
        value: Decimal | None,
    ) -> None:
        if value is not None and value < Decimal("0"):
            raise ValueError(
                f"{field_name} darf nicht negativ sein."
            )

    @property
    def has_values_for_transfer(self) -> bool:
        """
        True, wenn mindestens ein Wert tatsächlich übertragen werden soll.

        Настоящий ноль считается заданным значением.
        """

        return any(
            value is not None
            for value in (
                self.material_purchase_price,
                self.surcharge_percent,
                self.work_time,
                self.hourly_rate,
            )
        )

    