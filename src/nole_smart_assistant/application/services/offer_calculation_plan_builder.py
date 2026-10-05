from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
import re
import time
import unicodedata
import xml.etree.ElementTree as ET

from nole_smart_assistant.application.extractors.bosch_offer_extractor import (
    BoschOfferExtractor,
)
from nole_smart_assistant.application.extractors.penka_component_offer_extractor import (
    PenkaComponentOfferExtractor,
)
from nole_smart_assistant.application.extractors.penka_offer_position_extractor import (
    PenkaOfferPositionExtractor,
)
from nole_smart_assistant.application.matchers.gaeb_position_matcher import (
    GaebPositionMatcher,
)
from nole_smart_assistant.infrastructure.gaeb.gaeb_x83_reader import (
    GaebX83Reader,
)
from nole_smart_assistant.infrastructure.pdf.pdf_reader import PdfReader
from taifun.offer_calculation_writer import MaterialPriceRow


@dataclass(frozen=True, slots=True)
class MissingMaterialPosition:
    position_number: str
    description: str
    quantity: Decimal
    unit: str
    reason: str


@dataclass(frozen=True, slots=True)
class OfferCalculationPlan:
    material_rows: tuple[MaterialPriceRow, ...]
    extracted_position_count: int
    unique_position_count: int
    gaeb_position_count: int
    matched_position_count: int
    missing_material_price_count: int
    missing_material_positions: tuple[MissingMaterialPosition, ...] = ()

    @property
    def material_written_count(self) -> int:
        return sum(row.is_ready for row in self.material_rows)

    @property
    def material_skipped_count(self) -> int:
        return len(self.material_rows) - self.material_written_count


@dataclass(frozen=True, slots=True)
class _GaebPosition:
    title_number: str
    item_number: str
    quantity: Decimal
    unit: str
    short_text: str


class OfferCalculationPlanBuilder:
    """Build the ordered TAIFUN material plan from Penka PDF and GAEB X83."""

    def __init__(
            self,
            *,
            pdf_reader: PdfReader | None = None,
            position_extractor: PenkaOfferPositionExtractor | None = None,
            component_extractor: PenkaComponentOfferExtractor | None = None,
            bosch_extractor: BoschOfferExtractor | None = None,
            gaeb_reader: GaebX83Reader | None = None,
            matcher: GaebPositionMatcher | None = None,
    ) -> None:
        self._pdf_reader = pdf_reader or PdfReader()
        self._position_extractor = (
                position_extractor or PenkaOfferPositionExtractor()
        )
        self._component_extractor = (
                component_extractor or PenkaComponentOfferExtractor()
        )
        self._bosch_extractor = (
                bosch_extractor or BoschOfferExtractor()
        )
        self._gaeb_reader = gaeb_reader or GaebX83Reader()
        self._matcher = matcher or GaebPositionMatcher()

    def build(
            self,
            *,
            manufacturer_pdf: Path,
            gaeb_x83: Path,
    ) -> OfferCalculationPlan:
        total_started_at = time.perf_counter()

        manufacturer_pdf = Path(manufacturer_pdf)
        gaeb_x83 = Path(gaeb_x83)

        if not manufacturer_pdf.is_file():
            raise FileNotFoundError(
                f"Herstellerangebot wurde nicht gefunden: {manufacturer_pdf}"
            )

        if not gaeb_x83.is_file():
            raise FileNotFoundError(
                f"GAEB-Datei wurde nicht gefunden: {gaeb_x83}"
            )

        stage_started_at = time.perf_counter()
        taifun_breakdown_lengths = (
            self._read_taifun_breakdown_lengths(gaeb_x83)
        )
        print(
            f"[NSA TIMING] GAEB breakdown: "
            f"{time.perf_counter() - stage_started_at:.3f}s",
            flush=True,
        )

        stage_started_at = time.perf_counter()
        extracted_text = self._pdf_reader.read(manufacturer_pdf)
        print(
            f"[NSA TIMING] PDF read: "
            f"{time.perf_counter() - stage_started_at:.3f}s",
            flush=True,
        )
        if not extracted_text.text.strip():
            raise ValueError(
                "Das Herstellerangebot enthält keinen lesbaren Text."
            )

        stage_started_at = time.perf_counter()
        is_component_offer = self._component_extractor.supports(
            extracted_text.text
        )
        is_bosch_offer = self._bosch_extractor.supports(
            extracted_text.text
        )
        print(
            f"[NSA TIMING] Offer detection: "
            f"{time.perf_counter() - stage_started_at:.3f}s "
            f"(component={is_component_offer}, bosch={is_bosch_offer})",
            flush=True,
        )

        stage_started_at = time.perf_counter()
        try:
            raw_gaeb_positions = self._gaeb_reader.read_positions(
                gaeb_x83
            )
        except RuntimeError as error:
            if (
                    is_component_offer
                    and "contains 3 levels" in str(error)
            ):
                raw_gaeb_positions = ()
            else:
                raise
        print(
            f"[NSA TIMING] GAEB read_positions: "
            f"{time.perf_counter() - stage_started_at:.3f}s "
            f"({len(raw_gaeb_positions)} raw rows)",
            flush=True,
        )

        stage_started_at = time.perf_counter()
        gaeb_positions = self._normalize_gaeb_positions(
            raw_gaeb_positions
        )
        print(
            f"[NSA TIMING] GAEB normalize: "
            f"{time.perf_counter() - stage_started_at:.3f}s "
            f"({len(gaeb_positions)} rows)",
            flush=True,
        )

        if not gaeb_positions and is_component_offer:
            gaeb_positions = self._repair_nested_gaeb_positions(
                raw_positions=raw_gaeb_positions,
                gaeb_x83=gaeb_x83,
            )

        if not gaeb_positions:
            raise ValueError(
                "Die GAEB-Datei enthält keine gültigen Positionen."
            )

        if is_component_offer:
            return self._build_component_plan(
                extracted_text=extracted_text,
                gaeb_positions=gaeb_positions,
                taifun_breakdown_lengths=taifun_breakdown_lengths,
            )

        if is_bosch_offer:
            stage_started_at = time.perf_counter()
            plan = self._build_bosch_plan(
                extracted_text=extracted_text,
                gaeb_positions=gaeb_positions,
                taifun_breakdown_lengths=taifun_breakdown_lengths,
            )
            print(
                f"[NSA TIMING] Bösch plan: "
                f"{time.perf_counter() - stage_started_at:.3f}s "
                f"({len(plan.material_rows)} rows)",
                flush=True,
            )
            print(
                f"[NSA TIMING] TOTAL build: "
                f"{time.perf_counter() - total_started_at:.3f}s",
                flush=True,
            )
            return plan

        return self._build_legacy_plan(
            extracted_text=extracted_text,
            gaeb_positions=gaeb_positions,
            taifun_breakdown_lengths=taifun_breakdown_lengths,
        )

    def build_first_group_description_expanded(
            self,
            *,
            manufacturer_pdf: Path,
            gaeb_x83: Path,
            source_top_group: str = "101",
    ) -> OfferCalculationPlan:
        """
        Build a complete ordered plan from prices of one TAIFUN top group.

        The normal ``build`` result remains the source of truth for extracted
        Penka prices. Only ready rows from ``source_top_group`` are used as
        sources. Their Mat.-EK values are copied to every complete GAEB row
        whose normalized Beschreibung and Einheit are identical. Quantity and
        OZ are intentionally not part of the matching key.

        The returned rows are unique, ordered by the complete GAEB sequence and
        carry the real ``gaeb_position_index`` required by the TAIFUN writer.
        """
        manufacturer_pdf = Path(manufacturer_pdf)
        gaeb_x83 = Path(gaeb_x83)
        source_top_group = self._validate_source_top_group(source_top_group)

        seed_plan = self.build(
            manufacturer_pdf=manufacturer_pdf,
            gaeb_x83=gaeb_x83,
        )
        source_rows = tuple(
            row
            for row in seed_plan.material_rows
            if (
                    row.is_ready
                    and self._top_group(row.position_number) == source_top_group
            )
        )

        if not source_rows:
            raise ValueError(
                "Die Quellgruppe enthält keine bereiten Materialpreise: "
                f"{source_top_group}"
            )

        breakdown_lengths = self._read_taifun_breakdown_lengths(gaeb_x83)
        complete_gaeb_positions = self._normalize_gaeb_positions(
            self._read_nested_gaeb_positions(gaeb_x83)
        )

        if not complete_gaeb_positions:
            raise ValueError(
                "Die vollständige GAEB-Datei enthält keine Positionen."
            )

        gaeb_rows_by_position: dict[str, tuple[int, object]] = {}

        for gaeb_index, position in enumerate(complete_gaeb_positions):
            position_number = self._build_taifun_position_number(
                title_number=position.title_number,
                item_number=position.item_number,
                breakdown_lengths=breakdown_lengths,
            )

            if position_number in gaeb_rows_by_position:
                raise ValueError(
                    "Doppelte TAIFUN-Position in der vollständigen "
                    f"GAEB-Datei: {position_number}"
                )

            gaeb_rows_by_position[position_number] = (
                gaeb_index,
                position,
            )

        source_prices_by_key: dict[tuple[str, str], set[Decimal]] = (
            defaultdict(set)
        )
        source_positions_by_key: dict[tuple[str, str], list[str]] = (
            defaultdict(list)
        )

        for source_row in source_rows:
            gaeb_entry = gaeb_rows_by_position.get(source_row.position_number)

            if gaeb_entry is None:
                raise ValueError(
                    "Quellposition fehlt in der vollständigen GAEB-Datei: "
                    f"{source_row.position_number}"
                )

            _, gaeb_position = gaeb_entry
            description_key = self._description_key(
                description=gaeb_position.short_text,
                unit=gaeb_position.unit,
            )

            if not all(description_key):
                raise ValueError(
                    "Quellposition hat keine nutzbare Beschreibung oder "
                    f"Einheit: {source_row.position_number}"
                )

            if source_row.material_price is None:
                raise AssertionError(
                    "Ready source row has no material price: "
                    f"{source_row.position_number}"
                )

            source_prices_by_key[description_key].add(
                Decimal(source_row.material_price)
            )
            source_positions_by_key[description_key].append(
                source_row.position_number
            )

        conflicts = {
            key: tuple(sorted(prices))
            for key, prices in source_prices_by_key.items()
            if len(prices) > 1
        }

        if conflicts:
            conflict_lines = []

            for key, prices in sorted(conflicts.items()):
                positions = tuple(sorted(source_positions_by_key[key]))
                conflict_lines.append(
                    f"key={key!r}, positions={positions!r}, "
                    f"prices={prices!r}"
                )

            raise ValueError(
                "Die Quellgruppe enthält mehrere Mat.-EK-Werte für "
                "dieselbe Beschreibung + Einheit:\n"
                + "\n".join(conflict_lines)
            )

        source_price_by_key = {
            key: next(iter(prices))
            for key, prices in source_prices_by_key.items()
        }

        material_rows: list[MaterialPriceRow] = []
        seen_target_positions: set[str] = set()

        for gaeb_index, position in enumerate(complete_gaeb_positions):
            description_key = self._description_key(
                description=position.short_text,
                unit=position.unit,
            )
            material_price = source_price_by_key.get(description_key)

            if material_price is None:
                continue

            position_number = self._build_taifun_position_number(
                title_number=position.title_number,
                item_number=position.item_number,
                breakdown_lengths=breakdown_lengths,
            )

            if position_number in seen_target_positions:
                raise ValueError(
                    "Doppelte Zielposition im erweiterten Materialplan: "
                    f"{position_number}"
                )

            seen_target_positions.add(position_number)
            material_rows.append(
                MaterialPriceRow(
                    position_number=position_number,
                    material_price=material_price,
                    gaeb_position_index=gaeb_index,
                )
            )

        if not material_rows:
            raise ValueError(
                "Der erweiterte TAIFUN-Materialplan ist leer."
            )

        gaeb_indices = tuple(
            row.gaeb_position_index
            for row in material_rows
        )

        if any(index is None for index in gaeb_indices):
            raise AssertionError(
                "Expanded material row has no GAEB index."
            )

        normalized_indices = tuple(
            int(index)
            for index in gaeb_indices
            if index is not None
        )

        if normalized_indices != tuple(sorted(normalized_indices)):
            raise AssertionError(
                "Der erweiterte Materialplan ist nicht in GAEB-Reihenfolge."
            )

        if len(set(normalized_indices)) != len(normalized_indices):
            raise AssertionError(
                "Der erweiterte Materialplan enthält doppelte GAEB-Indizes."
            )

        return OfferCalculationPlan(
            material_rows=tuple(material_rows),
            extracted_position_count=seed_plan.extracted_position_count,
            unique_position_count=seed_plan.unique_position_count,
            gaeb_position_count=len(complete_gaeb_positions),
            matched_position_count=len(material_rows),
            missing_material_price_count=0,
            missing_material_positions=(),
        )

    def build_safe_description_expanded(
            self,
            *,
            manufacturer_pdf: Path,
            gaeb_x83: Path,
    ) -> OfferCalculationPlan:
        """Build the complete safe TAIFUN calculation plan.

        Every ready row from the normal ``build`` result keeps its own
        Mat.-EK. A price is copied to additional GAEB positions only when all
        ready source rows with the same normalized Beschreibung + Einheit have
        exactly one unique Mat.-EK.

        The returned plan contains every GAEB position. Rows without a safe
        Mat.-EK carry ``material_price=None`` so the TAIFUN writer leaves their
        Mat.-EK unchanged while still writing Material Multi, Arbeitszeit and
        Lohngruppe to the complete offer.
        """
        manufacturer_pdf = Path(manufacturer_pdf)
        gaeb_x83 = Path(gaeb_x83)

        seed_plan = self.build(
            manufacturer_pdf=manufacturer_pdf,
            gaeb_x83=gaeb_x83,
        )
        ready_seed_rows = tuple(
            row
            for row in seed_plan.material_rows
            if row.is_ready
        )

        if not ready_seed_rows:
            raise ValueError(
                "Der ursprüngliche TAIFUN-Materialplan enthält keine "
                "bereiten Materialpreise."
            )

        breakdown_lengths = self._read_taifun_breakdown_lengths(gaeb_x83)
        complete_gaeb_positions = self._normalize_gaeb_positions(
            self._read_nested_gaeb_positions(gaeb_x83)
        )

        if not complete_gaeb_positions:
            raise ValueError(
                "Die vollständige GAEB-Datei enthält keine Positionen."
            )

        gaeb_rows_by_position: dict[str, tuple[int, object]] = {}

        for gaeb_index, position in enumerate(complete_gaeb_positions):
            position_number = self._build_taifun_position_number(
                title_number=position.title_number,
                item_number=position.item_number,
                breakdown_lengths=breakdown_lengths,
            )

            if position_number in gaeb_rows_by_position:
                raise ValueError(
                    "Doppelte TAIFUN-Position in der vollständigen "
                    f"GAEB-Datei: {position_number}"
                )

            gaeb_rows_by_position[position_number] = (
                gaeb_index,
                position,
            )

        ready_seed_by_position: dict[str, MaterialPriceRow] = {}
        prices_by_description_key: dict[
            tuple[str, str],
            set[Decimal],
        ] = defaultdict(set)

        for seed_row in ready_seed_rows:
            if seed_row.position_number in ready_seed_by_position:
                raise ValueError(
                    "Doppelte bereite Quellposition im ursprünglichen "
                    f"Materialplan: {seed_row.position_number}"
                )

            gaeb_entry = gaeb_rows_by_position.get(
                seed_row.position_number
            )

            if gaeb_entry is None:
                raise ValueError(
                    "Bereite Quellposition fehlt in der vollständigen "
                    f"GAEB-Datei: {seed_row.position_number}"
                )

            ready_seed_by_position[seed_row.position_number] = seed_row
            _, gaeb_position = gaeb_entry
            description_key = self._description_key(
                description=gaeb_position.short_text,
                unit=gaeb_position.unit,
            )

            if not all(description_key):
                continue

            if seed_row.material_price is None:
                raise AssertionError(
                    "Ready source row has no material price: "
                    f"{seed_row.position_number}"
                )

            prices_by_description_key[description_key].add(
                Decimal(seed_row.material_price)
            )

        safe_price_by_description_key = {
            description_key: next(iter(prices))
            for description_key, prices
            in prices_by_description_key.items()
            if len(prices) == 1
        }
        conflicting_description_keys = {
            description_key
            for description_key, prices
            in prices_by_description_key.items()
            if len(prices) > 1
        }

        material_rows: list[MaterialPriceRow] = []
        missing_material_positions: list[MissingMaterialPosition] = []
        seen_target_positions: set[str] = set()

        for gaeb_index, position in enumerate(complete_gaeb_positions):
            position_number = self._build_taifun_position_number(
                title_number=position.title_number,
                item_number=position.item_number,
                breakdown_lengths=breakdown_lengths,
            )
            seed_row = ready_seed_by_position.get(position_number)
            description_key = self._description_key(
                description=position.short_text,
                unit=position.unit,
            )

            if seed_row is not None:
                if seed_row.material_price is None:
                    raise AssertionError(
                        "Ready source row has no material price: "
                        f"{seed_row.position_number}"
                    )

                material_price: Decimal | None = Decimal(
                    seed_row.material_price
                )
            elif all(description_key):
                material_price = safe_price_by_description_key.get(
                    description_key
                )
            else:
                material_price = None

            if position_number in seen_target_positions:
                raise ValueError(
                    "Doppelte Zielposition im sicheren Materialplan: "
                    f"{position_number}"
                )

            seen_target_positions.add(position_number)
            material_row = MaterialPriceRow(
                position_number=position_number,
                material_price=material_price,
                gaeb_position_index=gaeb_index,
            )
            material_rows.append(material_row)

            if material_row.is_ready:
                continue

            if not all(description_key):
                reason = "Beschreibung oder Einheit nicht verwendbar"
            elif description_key in conflicting_description_keys:
                reason = (
                    "Mehrere unterschiedliche Mat.-EK für "
                    "Beschreibung + Einheit"
                )
            else:
                reason = (
                    "Kein sicherer Mat.-EK für Beschreibung + Einheit"
                )

            missing_material_positions.append(
                MissingMaterialPosition(
                    position_number=position_number,
                    description=str(position.short_text).strip(),
                    quantity=Decimal(position.quantity),
                    unit=str(position.unit).strip(),
                    reason=reason,
                )
            )

        if len(material_rows) != len(complete_gaeb_positions):
            raise AssertionError(
                "Der vollständige sichere Materialplan enthält nicht alle "
                "GAEB-Positionen."
            )

        missing_ready_seed_positions = tuple(
            sorted(
                set(ready_seed_by_position)
                - seen_target_positions
            )
        )

        if missing_ready_seed_positions:
            raise AssertionError(
                "Bereite Quellpositionen fehlen im sicheren Materialplan: "
                f"{missing_ready_seed_positions!r}"
            )

        gaeb_indices = tuple(
            row.gaeb_position_index
            for row in material_rows
        )

        if any(index is None for index in gaeb_indices):
            raise AssertionError(
                "Complete safe material row has no GAEB index."
            )

        normalized_indices = tuple(
            int(index)
            for index in gaeb_indices
            if index is not None
        )

        if normalized_indices != tuple(range(len(material_rows))):
            raise AssertionError(
                "Der vollständige sichere Materialplan ist nicht in "
                "lückenloser GAEB-Reihenfolge."
            )

        position_numbers = tuple(
            row.position_number
            for row in material_rows
        )

        if len(set(position_numbers)) != len(position_numbers):
            raise AssertionError(
                "Der vollständige sichere Materialplan enthält doppelte "
                "TAIFUN-Positionen."
            )

        ready_count = sum(row.is_ready for row in material_rows)
        missing_count = len(material_rows) - ready_count

        if missing_count != len(missing_material_positions):
            raise AssertionError(
                "Die Anzahl fehlender Mat.-EK stimmt nicht mit der "
                "Fehlerliste überein."
            )

        return OfferCalculationPlan(
            material_rows=tuple(material_rows),
            extracted_position_count=seed_plan.extracted_position_count,
            unique_position_count=seed_plan.unique_position_count,
            gaeb_position_count=len(complete_gaeb_positions),
            matched_position_count=ready_count,
            missing_material_price_count=missing_count,
            missing_material_positions=tuple(missing_material_positions),
        )

    @staticmethod
    def _validate_source_top_group(value: str) -> str:
        source_top_group = str(value).strip()

        if len(source_top_group) != 3 or not source_top_group.isdigit():
            raise ValueError(
                "source_top_group muss genau drei Ziffern enthalten: "
                f"{source_top_group!r}."
            )

        return source_top_group

    def _build_component_plan(
            self,
            *,
            extracted_text,
            gaeb_positions: list,
            taifun_breakdown_lengths: tuple[int, ...],
    ) -> OfferCalculationPlan:
        extracted_positions = self._component_extractor.extract(
            extracted_text
        )
        if not extracted_positions:
            raise ValueError(
                "Im Herstellerangebot wurden keine Komponenten gefunden."
            )

        price_by_oz = self._component_extractor.build_price_map(
            extracted_positions
        )

        if price_by_oz and all(
            "." not in str(base_oz)
            for base_oz in price_by_oz
        ):
            return self._build_compact_component_plan(
                extracted_positions=extracted_positions,
                price_by_oz=price_by_oz,
                gaeb_positions=gaeb_positions,
                taifun_breakdown_lengths=taifun_breakdown_lengths,
            )
        has_nested_component_positions = any(
            len(
                [
                    part
                    for part in str(position.title_number).split(".")
                    if part.strip()
                ]
            ) == 3
            and str(position.title_number).split(".")[0].strip() == "1"
            for position in gaeb_positions
        )

        component_gaeb_positions = tuple(
            position
            for position in gaeb_positions
            if (
                    not has_nested_component_positions
                    or (
                            len(
                                [
                                    part
                                    for part in str(position.title_number).split(".")
                                    if part.strip()
                                ]
                            ) == 3
                            and str(position.title_number).split(".")[0].strip() == "1"
                    )
            )
        )
        gaeb_oz_values = {
            self._component_gaeb_oz(position)
            for position in component_gaeb_positions
        }
        matched_price_by_oz = {
            base_oz: material_price
            for base_oz, material_price in price_by_oz.items()
            if base_oz in gaeb_oz_values
        }
        covered_titles = {
            ".".join(base_oz.split(".")[:-1])
            for base_oz in matched_price_by_oz
        }

        if not matched_price_by_oz:
            raise ValueError(
                "Zwischen Penka-Angebot und GAEB "
                "wurden keine gemeinsamen Positionen gefunden."
            )
        planned_gaeb_positions = tuple(
            position
            for position in component_gaeb_positions
            if (
                self._component_gaeb_oz(position)
                in matched_price_by_oz
                if has_nested_component_positions
                else ".".join(
                    self._component_gaeb_oz(position).split(".")[:-1]
                ) in covered_titles
            )
        )

        gaeb_position_index_by_key = (
            self._gaeb_position_index_by_key(
                gaeb_positions
            )
        )

        material_rows = tuple(
            MaterialPriceRow(
                position_number=self._build_taifun_position_number(
                    title_number=position.title_number,
                    item_number=position.item_number,
                    breakdown_lengths=taifun_breakdown_lengths,
                ),
                material_price=matched_price_by_oz.get(
                    self._component_gaeb_oz(position)
                ),
                gaeb_position_index=(
                    gaeb_position_index_by_key[
                        self._gaeb_position_key(position)
                    ]
                ),
            )
            for position in planned_gaeb_positions
        )

        missing_material_positions = tuple(
            MissingMaterialPosition(
                position_number=row.position_number,
                description=position.short_text,
                quantity=position.quantity,
                unit=position.unit,
                reason=self._missing_material_reason(row),
            )
            for position, row in zip(
                planned_gaeb_positions,
                material_rows,
                strict=True,
            )
            if not row.is_ready
        )

        matched_count = sum(row.is_ready for row in material_rows)

        return OfferCalculationPlan(
            material_rows=material_rows,
            extracted_position_count=len(extracted_positions),
            unique_position_count=len(price_by_oz),
            gaeb_position_count=len(gaeb_positions),
            matched_position_count=matched_count,
            missing_material_price_count=(
                    len(material_rows) - matched_count
            ),
            missing_material_positions=missing_material_positions,
        )

    def _build_compact_component_plan(
            self,
            *,
            extracted_positions,
            price_by_oz: dict[str, Decimal],
            gaeb_positions: list,
            taifun_breakdown_lengths: tuple[int, ...],
    ) -> OfferCalculationPlan:
        """
        Build a safe plan for the newer Penka table format.

        New Penka offers use IDs such as 10.1, 10.2, ... . The first
        number is a Penka/LV row group and is not itself a GAEB OZ.
        Within one continuous Penka block the groups follow the GAEB
        positions in the same order. We only accept a block when its
        quantity/unit consistency against one contiguous GAEB window is
        strong enough. This prevents a guessed offset from being written.
        """
        aggregated = tuple(
            position
            for position in self._component_extractor.aggregate(
                extracted_positions
            )
            if "." not in str(position.base_oz)
        )

        if not aggregated:
            raise ValueError(
                "Im Penka-Angebot wurden keine kompakten "
                "Positionsgruppen erkannt."
            )

        groups = sorted(
            aggregated,
            key=lambda position: int(position.base_oz),
        )
        blocks = self._split_compact_penka_groups(groups)
        matches: list[tuple[object, object]] = []
        gaeb_cursor = 0

        for block in blocks:
            if len(block) == 1:
                single_match = self._match_single_compact_group(
                    group=block[0],
                    gaeb_positions=gaeb_positions,
                    start_index=gaeb_cursor,
                )
                if single_match is None:
                    continue

                gaeb_index, gaeb_position = single_match
                matches.append((block[0], gaeb_position))
                gaeb_cursor = gaeb_index + 1
                continue

            window_match = self._match_compact_group_block(
                groups=block,
                gaeb_positions=gaeb_positions,
                start_index=gaeb_cursor,
            )
            if window_match is None:
                continue

            start_index = window_match
            for offset, group in enumerate(block):
                matches.append(
                    (
                        group,
                        gaeb_positions[start_index + offset],
                    )
                )
            gaeb_cursor = start_index + len(block)

        if not matches:
            raise ValueError(
                "Zwischen dem kompakten Penka-Angebot und GAEB "
                "wurden keine sicher zuordenbaren Positionen gefunden."
            )

        gaeb_position_index_by_key = self._gaeb_position_index_by_key(
            gaeb_positions
        )

        matched_by_gaeb_key = {
            self._gaeb_position_key(gaeb_position): group
            for group, gaeb_position in matches
        }

        planned_gaeb_positions = tuple(
            position
            for position in gaeb_positions
            if self._gaeb_position_key(position) in matched_by_gaeb_key
        )

        material_rows = tuple(
            MaterialPriceRow(
                position_number=self._build_taifun_position_number(
                    title_number=position.title_number,
                    item_number=position.item_number,
                    breakdown_lengths=taifun_breakdown_lengths,
                ),
                material_price=price_by_oz[
                    matched_by_gaeb_key[
                        self._gaeb_position_key(position)
                    ].base_oz
                ],
                gaeb_position_index=gaeb_position_index_by_key[
                    self._gaeb_position_key(position)
                ],
            )
            for position in planned_gaeb_positions
        )

        return OfferCalculationPlan(
            material_rows=material_rows,
            extracted_position_count=len(extracted_positions),
            unique_position_count=len(price_by_oz),
            gaeb_position_count=len(gaeb_positions),
            matched_position_count=len(material_rows),
            missing_material_price_count=0,
            missing_material_positions=(),
        )

    @staticmethod
    def _split_compact_penka_groups(groups: list) -> tuple[tuple, ...]:
        """Split obvious jumps in Penka's compact running IDs."""
        blocks: list[list] = []

        for group in groups:
            if not blocks:
                blocks.append([group])
                continue

            previous = int(blocks[-1][-1].base_oz)
            current = int(group.base_oz)

            if current - previous > 10:
                blocks.append([group])
            else:
                blocks[-1].append(group)

        return tuple(tuple(block) for block in blocks)

    @classmethod
    def _match_compact_group_block(
            cls,
            *,
            groups: tuple,
            gaeb_positions: list,
            start_index: int,
    ) -> int | None:
        """
        Find one contiguous GAEB window for a compact Penka block.

        A window is accepted only when at least 90% of units and 75% of
        quantities agree. This deliberately tolerates packaging cases such
        as flexible ducts where Penka's sales quantity differs from LV Menge.
        """
        block_size = len(groups)
        if block_size == 0:
            return None

        max_start = len(gaeb_positions) - block_size
        if start_index > max_start:
            return None

        candidates: list[tuple[int, int, int]] = []

        for candidate_start in range(start_index, max_start + 1):
            unit_matches = 0
            quantity_matches = 0
            description_score = 0

            for offset, group in enumerate(groups):
                gaeb_position = gaeb_positions[candidate_start + offset]
                group_quantity, group_unit = cls._compact_group_measure(group)

                if cls._normalize_compact_unit(group_unit) == cls._normalize_compact_unit(
                    gaeb_position.unit
                ):
                    unit_matches += 1

                if group_quantity == Decimal(gaeb_position.quantity):
                    quantity_matches += 1

                description_score += cls._compact_description_score(
                    cls._compact_group_description(group),
                    gaeb_position.short_text,
                )

            minimum_unit_matches = max(
                1,
                (block_size * 9 + 9) // 10,
            )
            minimum_quantity_matches = max(
                1,
                (block_size * 3 + 3) // 4,
            )

            if (
                unit_matches < minimum_unit_matches
                or quantity_matches < minimum_quantity_matches
            ):
                continue

            total_score = (
                unit_matches * 100
                + quantity_matches * 50
                + description_score
            )
            candidates.append(
                (total_score, -candidate_start, candidate_start)
            )

        if not candidates:
            return None

        candidates.sort(reverse=True)

        if (
            len(candidates) > 1
            and candidates[0][0] == candidates[1][0]
        ):
            return None

        return candidates[0][2]

    @classmethod
    def _match_single_compact_group(
            cls,
            *,
            group,
            gaeb_positions: list,
            start_index: int,
    ) -> tuple[int, object] | None:
        group_quantity, group_unit = cls._compact_group_measure(group)
        compatible: list[tuple[int, int, object]] = []
        description = cls._compact_group_description(group)

        for gaeb_index in range(start_index, len(gaeb_positions)):
            position = gaeb_positions[gaeb_index]

            if cls._normalize_compact_unit(group_unit) != cls._normalize_compact_unit(
                position.unit
            ):
                continue

            if group_quantity != Decimal(position.quantity):
                continue

            compatible.append(
                (
                    cls._compact_description_score(
                        description,
                        position.short_text,
                    ),
                    -gaeb_index,
                    position,
                )
            )

        if not compatible:
            return None

        compatible.sort(reverse=True, key=lambda item: (item[0], item[1]))
        best_score, negative_index, position = compatible[0]

        if len(compatible) > 1 and best_score == compatible[1][0]:
            return None

        return -negative_index, position

    @staticmethod
    def _compact_group_measure(group) -> tuple[Decimal, str]:
        selected = tuple(
            component.selected_position
            for component in group.components
        )
        if not selected:
            return Decimal("0"), ""

        return Decimal(selected[0].quantity), str(selected[0].unit)

    @staticmethod
    def _compact_group_description(group) -> str:
        return " ".join(
            component.selected_position.description
            for component in group.components
        )

    @staticmethod
    def _normalize_compact_unit(value: str) -> str:
        normalized = str(value or "").strip().casefold()
        replacements = {
            "st.": "st",
            "stk": "st",
            "m2": "m²",
            "m3": "m³",
        }
        return replacements.get(normalized, normalized)

    @classmethod
    def _compact_description_score(
            cls,
            left: str,
            right: str,
    ) -> int:
        def tokens(value: str) -> set[str]:
            normalized = cls._normalize_match_text(value)
            normalized = (
                normalized.replace("ä", "ae")
                .replace("ö", "oe")
                .replace("ü", "ue")
                .replace("ß", "ss")
            )
            return {
                token
                for token in re.findall(r"[a-z0-9]+", normalized)
                if len(token) >= 3
            }

        left_tokens = tokens(left)
        right_tokens = tokens(right)
        common = left_tokens & right_tokens
        score = len(common) * 4

        left_numbers = set(re.findall(r"\d+", left))
        right_numbers = set(re.findall(r"\d+", right))
        score += len(left_numbers & right_numbers) * 5

        return score


    def _build_bosch_plan(
            self,
            *,
            extracted_text,
            gaeb_positions: list,
            taifun_breakdown_lengths: tuple[int, ...],
    ) -> OfferCalculationPlan:
        extracted_positions = self._bosch_extractor.extract(
            extracted_text
        )

        if not extracted_positions:
            raise ValueError(
                "Im Bösch-Angebot wurden keine LV-Positionen mit Preis erkannt."
            )

        price_by_oz = self._bosch_extractor.build_price_map(
            extracted_positions
        )

        gaeb_position_index_by_key = self._gaeb_position_index_by_key(
            gaeb_positions
        )

        material_rows: list[MaterialPriceRow] = []

        for position in gaeb_positions:
            canonical_oz = self._canonical_gaeb_oz(position)
            material_price = price_by_oz.get(canonical_oz)

            if material_price is None:
                continue

            material_rows.append(
                MaterialPriceRow(
                    position_number=self._build_taifun_position_number(
                        title_number=position.title_number,
                        item_number=position.item_number,
                        breakdown_lengths=taifun_breakdown_lengths,
                    ),
                    material_price=material_price,
                    gaeb_position_index=(
                        gaeb_position_index_by_key[
                            self._gaeb_position_key(position)
                        ]
                    ),
                )
            )

        if not material_rows:
            raise ValueError(
                "Zwischen Bösch-Angebot und GAEB wurden keine "
                "gemeinsamen LV-Positionen gefunden."
            )

        return OfferCalculationPlan(
            material_rows=tuple(material_rows),
            extracted_position_count=len(extracted_positions),
            unique_position_count=len(price_by_oz),
            gaeb_position_count=len(gaeb_positions),
            matched_position_count=len(material_rows),
            missing_material_price_count=0,
            missing_material_positions=(),
        )

    def _build_legacy_plan(
            self,
            *,
            extracted_text,
            gaeb_positions: list,
            taifun_breakdown_lengths: tuple[int, ...],
    ) -> OfferCalculationPlan:
        extracted_positions = self._position_extractor.extract(
            extracted_text
        )
        if not extracted_positions:
            raise ValueError(
                "Im Herstellerangebot wurden keine Positionen gefunden."
            )

        unique_positions = self._keep_highest_price_per_position(
            extracted_positions,
        )

        match_result = self._matcher.match(
            gaeb_positions,
            unique_positions,
        )

        if not match_result.matches:
            raise ValueError(
                "Zwischen Herstellerangebot und GAEB "
                "wurden keine Positionen gefunden."
            )

        price_map = self._build_legacy_price_map(
            match_result.matches,
            taifun_breakdown_lengths,
        )

        covered_titles = {
            str(match.source_position.title_number).strip()
            for match in match_result.matches
        }

        gaeb_position_index_by_key = (
            self._gaeb_position_index_by_key(
                gaeb_positions
            )
        )

        material_rows = tuple(
            MaterialPriceRow(
                position_number=self._build_taifun_position_number(
                    title_number=position.title_number,
                    item_number=position.item_number,
                    breakdown_lengths=taifun_breakdown_lengths,
                ),
                material_price=price_map.get(
                    self._build_taifun_position_number(
                        title_number=position.title_number,
                        item_number=position.item_number,
                        breakdown_lengths=taifun_breakdown_lengths,
                    )
                ),
                gaeb_position_index=(
                    gaeb_position_index_by_key[
                        self._gaeb_position_key(position)
                    ]
                ),
            )
            for position in gaeb_positions
            if str(position.title_number).strip() in covered_titles
        )

        if not material_rows:
            raise ValueError("Der TAIFUN-Materialplan ist leer.")

        planned_position_numbers = {
            row.position_number for row in material_rows
        }
        unexpected_prices = sorted(
            set(price_map) - planned_position_numbers
        )
        if unexpected_prices:
            raise ValueError(
                "Materialpreise liegen außerhalb "
                "des erzeugten TAIFUN-Plans:\n"
                + "\n".join(unexpected_prices)
            )

        return OfferCalculationPlan(
            material_rows=material_rows,
            extracted_position_count=len(extracted_positions),
            unique_position_count=len(unique_positions),
            gaeb_position_count=len(gaeb_positions),
            matched_position_count=len(price_map),
            missing_material_price_count=(
                    len(material_rows) - len(price_map)
            ),
        )

    @classmethod
    def _repair_nested_gaeb_positions(
            cls,
            *,
            raw_positions: list | tuple,
            gaeb_x83: Path,
    ) -> list:
        """Read deeply nested GAEB items directly from the XML structure."""
        xml_positions = cls._read_nested_gaeb_positions(gaeb_x83)

        if not xml_positions:
            return []

        # Keep infrastructure-reader values when its row count is usable.
        if raw_positions:
            normalized_raw = list(raw_positions)

            if len(normalized_raw) == len(xml_positions) * 2:
                normalized_raw = normalized_raw[:len(xml_positions)]

            if len(normalized_raw) == len(xml_positions):
                merged = [
                    _GaebPosition(
                        title_number=xml_position.title_number,
                        item_number=xml_position.item_number,
                        quantity=raw_position.quantity,
                        unit=raw_position.unit,
                        short_text=raw_position.short_text,
                    )
                    for raw_position, xml_position in zip(
                        normalized_raw,
                        xml_positions,
                        strict=True,
                    )
                ]
                return cls._normalize_gaeb_positions(merged)

        # Some reader versions return no rows for nested GAEB files.
        return cls._normalize_gaeb_positions(xml_positions)

    @classmethod
    def _read_nested_gaeb_positions(
            cls,
            gaeb_x83: Path,
    ) -> list[_GaebPosition]:
        root = ET.parse(gaeb_x83).getroot()
        parent_by_child = {
            child: parent
            for parent in root.iter()
            for child in parent
        }

        positions: list[_GaebPosition] = []

        for item in root.iter():
            if cls._local_name(item.tag) != "Item":
                continue

            item_number = item.attrib.get("RNoPart", "").strip()
            if not item_number:
                raise ValueError(
                    "GAEB-Item ohne RNoPart wurde gefunden."
                )

            category_numbers: list[str] = []
            current = parent_by_child.get(item)

            while current is not None:
                if cls._local_name(current.tag) == "BoQCtgy":
                    category_number = current.attrib.get(
                        "RNoPart",
                        "",
                    ).strip()
                    if category_number:
                        category_numbers.append(category_number)

                current = parent_by_child.get(current)

            category_numbers.reverse()

            if not category_numbers:
                raise ValueError(
                    "GAEB-Item ohne übergeordneten BoQCtgy-Pfad: "
                    f"{item_number}"
                )

            quantity_text = cls._first_child_text(item, "Qty") or "0"
            unit = cls._first_child_text(item, "QU")
            short_text = " ".join(
                text_part.strip()
                for element in item.iter()
                if cls._local_name(element.tag) == "OutlineText"
                for text_part in element.itertext()
                if text_part.strip()
            )

            positions.append(
                _GaebPosition(
                    title_number=".".join(category_numbers),
                    item_number=item_number,
                    quantity=Decimal(quantity_text.strip()),
                    unit=unit.strip(),
                    short_text=" ".join(short_text.split()),
                )
            )

        return positions

    @classmethod
    def _first_child_text(
            cls,
            element,
            local_name: str,
    ) -> str:
        for child in element.iter():
            if cls._local_name(child.tag) == local_name:
                return (child.text or "").strip()

        return ""

    @staticmethod
    def _local_name(tag: str) -> str:
        return tag.rsplit("}", maxsplit=1)[-1]

    @staticmethod
    def _keep_highest_price_per_position(positions: list) -> list:
        highest_by_key = {}

        for position in positions:
            key = (
                str(position.title_number).strip(),
                str(position.item_number).strip(),
            )
            current = highest_by_key.get(key)

            if current is None or position.unit_price > current.unit_price:
                highest_by_key[key] = position

        return list(highest_by_key.values())

    @staticmethod
    def _gaeb_position_key(position) -> tuple[str, str]:
        return (
            str(position.title_number).strip(),
            str(position.item_number).strip(),
        )

    @classmethod
    def _gaeb_position_index_by_key(
            cls,
            positions: list | tuple,
    ) -> dict[tuple[str, str], int]:
        indices: dict[tuple[str, str], int] = {}

        for index, position in enumerate(positions):
            key = cls._gaeb_position_key(position)

            if key in indices:
                raise ValueError(
                    "Doppelte vollständige GAEB-Position beim Aufbau "
                    f"der GAEB-Indizes: {key!r}"
                )

            indices[key] = index

        return indices

    @staticmethod
    def _normalize_gaeb_positions(positions: list | tuple) -> list:
        normalized = []
        seen_keys = set()

        for position in positions:
            title_number = str(position.title_number).strip()
            item_number = str(position.item_number).strip()

            if not title_number:
                continue

            if not item_number:
                raise ValueError(
                    "GAEB-Position ohne Positionsnummer: "
                    f"{position!r}"
                )

            key = (title_number, item_number)
            if key in seen_keys:
                raise ValueError(
                    "Doppelte vollständige GAEB-Position: "
                    f"{key!r}"
                )

            seen_keys.add(key)
            normalized.append(position)

        return normalized

    @classmethod
    def _build_legacy_price_map(
            cls,
            matches: list | tuple,
            breakdown_lengths: tuple[int, ...],
    ) -> dict[str, Decimal]:
        price_map: dict[str, Decimal] = {}

        for match in matches:
            position_number = cls._build_taifun_position_number(
                title_number=match.source_position.title_number,
                item_number=match.source_position.item_number,
                breakdown_lengths=breakdown_lengths,
            )
            material_price = Decimal(
                match.target_position.unit_price
            )
            current = price_map.get(position_number)

            if current is None or material_price > current:
                price_map[position_number] = material_price

        return price_map

    @staticmethod
    def _top_group(position_number: str) -> str:
        normalized = str(position_number).strip()
        if len(normalized) < 3:
            return normalized
        return normalized[:3]

    @classmethod
    def _description_key(
            cls,
            *,
            description: str,
            unit: str,
    ) -> tuple[str, str]:
        return (
            cls._normalize_match_text(description),
            cls._normalize_match_text(unit),
        )

    @staticmethod
    def _normalize_match_text(value: str) -> str:
        normalized = unicodedata.normalize(
            "NFKC",
            str(value or ""),
        )
        normalized = normalized.replace("\xa0", " ").casefold()
        normalized = re.sub(r"\s+", " ", normalized)
        return normalized.strip()

    @staticmethod
    def _missing_material_reason(row: MaterialPriceRow) -> str:
        if row.material_price is None:
            return "Nicht im Preisangebot enthalten"

        if row.material_price == Decimal("0"):
            return "Im Preisangebot enthalten, aber Preis ist 0"

        raise ValueError(
            "Für eine nicht bereite Materialposition konnte keine "
            f"Ursache bestimmt werden: {row!r}"
        )

    @staticmethod
    def _component_gaeb_oz(position) -> str:
        title_parts = [
            part.strip()
            for part in str(position.title_number).split(".")
            if part.strip()
        ]

        item_number = str(
            int(str(position.item_number).strip())
        )

        if (
                len(title_parts) == 3
                and title_parts[0] == "1"
        ):
            _, plant_number, group_number = title_parts

            return ".".join(
                (
                    str(int(group_number)),
                    str(int(plant_number)),
                    item_number,
                )
            )

        return ".".join(
            (
                *(
                    str(int(part))
                    for part in title_parts
                ),
                item_number,
            )
        )

    @staticmethod
    def _canonical_gaeb_oz(position) -> str:
        title_number = str(position.title_number).strip()
        item_number = str(position.item_number).strip()

        parts = [
            part
            for part in title_number.split(".")
            if part
        ]
        parts.append(item_number)

        return ".".join(
            str(int(part))
            for part in parts
        )

    @classmethod
    def _read_taifun_breakdown_lengths(
            cls,
            gaeb_x83: Path,
    ) -> tuple[int, ...]:
        root = ET.parse(gaeb_x83).getroot()
        lengths: list[int] = []

        for breakdown in root.iter():
            if cls._local_name(breakdown.tag) != "BoQBkdn":
                continue

            length_text = cls._first_child_text(
                breakdown,
                "Length",
            )
            numeric_text = cls._first_child_text(
                breakdown,
                "Num",
            ).casefold()

            if numeric_text not in {"yes", "true", "1", "ja"}:
                continue

            if not length_text.isdigit():
                raise ValueError(
                    "GAEB BoQBkdn enthält eine ungültige numerische "
                    f"Länge: {length_text!r}."
                )

            length = int(length_text)

            if length <= 0:
                raise ValueError(
                    "GAEB BoQBkdn-Länge muss größer als 0 sein: "
                    f"{length}."
                )

            lengths.append(length)

        if len(lengths) < 2:
            raise ValueError(
                "In der GAEB-Datei wurde keine vollständige numerische "
                "BoQBkdn-Struktur gefunden."
            )

        return tuple(lengths)

    @staticmethod
    def _build_taifun_position_number(
            *,
            title_number: str,
            item_number: str,
            breakdown_lengths: tuple[int, ...],
    ) -> str:
        if len(breakdown_lengths) < 2:
            raise ValueError(
                "TAIFUN breakdown must contain category and item lengths."
            )

        category_parts = [
            part.strip()
            for part in title_number.split(".")
            if part.strip()
        ]

        if not category_parts:
            raise ValueError(
                f"GAEB title number is empty for item {item_number!r}."
            )

        if not all(part.isdigit() for part in category_parts):
            raise ValueError(
                f"Invalid GAEB category number: {title_number!r}."
            )

        normalized_item_number = item_number.strip()

        if not normalized_item_number.isdigit():
            raise ValueError(
                f"Invalid GAEB item number: {item_number!r}."
            )

        category_lengths = breakdown_lengths[:-1]
        item_length = breakdown_lengths[-1]

        if len(category_parts) > len(category_lengths):
            raise ValueError(
                "GAEB title contains more hierarchy levels than BoQBkdn: "
                f"title={title_number!r}, "
                f"breakdown={breakdown_lengths!r}."
            )

        padded_category_parts = [
            *category_parts,
            *(
                "0"
                for _ in range(
                len(category_lengths) - len(category_parts)
            )
            ),
        ]

        numeric_parts = [
            *padded_category_parts,
            normalized_item_number,
        ]
        widths = [
            *category_lengths,
            item_length,
        ]

        formatted_parts: list[str] = []

        for raw_part, width in zip(
                numeric_parts,
                widths,
                strict=True,
        ):
            value = int(raw_part)

            if len(str(value)) > width:
                raise ValueError(
                    "GAEB number does not fit into its BoQBkdn width: "
                    f"value={raw_part!r}, width={width}, "
                    f"title={title_number!r}, item={item_number!r}."
                )

            formatted_parts.append(
                f"{value:0{width}d}"
            )

        position_number = "".join(formatted_parts)
        expected_length = sum(breakdown_lengths)

        if (
                len(position_number) != expected_length
                or not position_number.isdigit()
        ):
            raise ValueError(
                "TAIFUN position number does not match GAEB BoQBkdn: "
                f"position={position_number!r}, "
                f"breakdown={breakdown_lengths!r}."
            )

        return position_number