from pathlib import Path

from nole_smart_assistant.application.services.gaeb_pricing_service import (
    GaebPricingService,
)


def run() -> None:
    project_root = Path(__file__).parents[3]

    pdf_file = (
        project_root
        / "data"
        / "input"
        / "Penka_preise.pdf"
    )

    x83_file = (
        project_root
        / "data"
        / "input"
        / "Schule_angebot.X83"
    )

    output_file = (
        project_root
        / "data"
        / "output"
        / "Schule_angebot_REAL.X84"
    )

    service = GaebPricingService()

    result = service.create_priced_x84(
        pdf_file=pdf_file,
        x83_file=x83_file,
        output_file=output_file,
        dp_number="220010",
        bidder_name="NOLE Service GmbH",
    )

    print("X84 created successfully")
    print("Output:", result.write_result.output_path)
    print("Priced positions:", result.write_result.priced_item_count)
    print("Net total:", result.write_result.net_total)
    print("Gross total:", result.write_result.gross_total)