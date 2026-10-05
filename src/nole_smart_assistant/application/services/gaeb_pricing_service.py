from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from nole_smart_assistant.application.extractors.penka_offer_position_extractor import (
    PenkaOfferPositionExtractor,
)
from nole_smart_assistant.application.matchers.gaeb_position_matcher import (
    GaebPositionMatcher,
)
from nole_smart_assistant.infrastructure.gaeb.gaeb_x83_reader import (
    GaebX83Reader,
)
from nole_smart_assistant.infrastructure.gaeb.gaeb_x84_writer import (
    GaebX84Writer,
    WriteResult,
)
from nole_smart_assistant.infrastructure.pdf.pdf_reader import PdfReader


@dataclass(frozen=True, slots=True)
class GaebPricingResult:
    extracted_position_count: int
    unique_position_count: int
    matched_position_count: int
    missing_position_count: int
    write_result: WriteResult


class GaebPricingService:
    def __init__(
        self,
        *,
        pdf_reader: PdfReader | None = None,
        position_extractor: PenkaOfferPositionExtractor | None = None,
        gaeb_reader: GaebX83Reader | None = None,
        matcher: GaebPositionMatcher | None = None,
    ) -> None:
        self._pdf_reader = pdf_reader or PdfReader()
        self._position_extractor = (
            position_extractor
            or PenkaOfferPositionExtractor()
        )
        self._gaeb_reader = gaeb_reader or GaebX83Reader()
        self._matcher = matcher or GaebPositionMatcher()

    def create_priced_x84(
        self,
        *,
        pdf_file: Path,
        x83_file: Path,
        output_file: Path,
        dp_number: str = "",
        bidder_name: str = "",
    ) -> GaebPricingResult:
        self._validate_input_file(pdf_file, "PDF")
        self._validate_input_file(x83_file, "X83")

        extracted_text = self._pdf_reader.read(pdf_file)

        raw_positions = self._position_extractor.extract(
            extracted_text
        )

        unique_positions = self._keep_most_expensive_positions(
            raw_positions
        )

        gaeb_positions = self._gaeb_reader.read_positions(
            x83_file
        )

        match_result = self._matcher.match(
            gaeb_positions,
            unique_positions,
        )

        prices = self._build_price_map(
            match_result.matches
        )

        writer = GaebX84Writer(
            dp_number=dp_number,
            bidder_name=bidder_name,
        )

        write_result = writer.write(
            x83_file,
            output_file,
            prices,
        )

        return GaebPricingResult(
            extracted_position_count=len(raw_positions),
            unique_position_count=len(unique_positions),
            matched_position_count=match_result.matched_count,
            missing_position_count=match_result.missing_count,
            write_result=write_result,
        )

    @staticmethod
    def _keep_most_expensive_positions(
        positions,
    ) -> list:
        most_expensive_positions = {}

        for position in positions:
            key = (
                position.title_number,
                position.item_number,
            )

            current = most_expensive_positions.get(key)

            if (
                current is None
                or position.unit_price > current.unit_price
            ):
                most_expensive_positions[key] = position

        return list(
            most_expensive_positions.values()
        )

    @staticmethod
    def _build_price_map(matches) -> dict:
        prices = {}

        for match in matches:
            source_position = match.source_position
            target_position = match.target_position

            title_number = (
                source_position.title_number.zfill(2)
            )
            item_number = source_position.item_number

            position_key = (
                f"{title_number}.{item_number}"
            )

            prices[position_key] = (
                target_position.unit_price
            )

        return prices

    @staticmethod
    def _validate_input_file(
        file_path: Path,
        file_type: str,
    ) -> None:
        if not file_path.is_file():
            raise FileNotFoundError(
                f"{file_type} file does not exist: "
                f"{file_path}"
            )