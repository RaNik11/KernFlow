import sys
from pathlib import Path
import logging
from PySide6.QtWidgets import QApplication

from nole_smart_assistant.application.extractors.ai_invoice_extractor import (
    AiInvoiceExtractor,
)
from nole_smart_assistant.config.settings import settings
from nole_smart_assistant.infrastructure.ai.ai_result_cache import (
    AiResultCache,
)
from nole_smart_assistant.infrastructure.ai.openai_ai_client import (
    OpenAIAiClient,
)
from nole_smart_assistant.ui.main_window import MainWindow
from nole_smart_assistant.ui.theme_manager import ThemeManager


def main() -> None:
    logging.basicConfig(level=logging.INFO,
    format = "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    logging.getLogger(
        "httpx",
    ).setLevel(
        logging.WARNING,
    )
    app = QApplication(sys.argv)

    theme_manager = ThemeManager(app)
    theme_manager.load_dark()

    ai_extractor = None

    if settings.openai_api_key:
        ai_client = OpenAIAiClient(
            api_key=settings.openai_api_key,
        )

        ai_cache = AiResultCache(
            cache_dir=Path("data/cache"),
        )

        ai_extractor = AiInvoiceExtractor(
            client=ai_client,
            cache=ai_cache,
        )

    window = MainWindow(
        theme_manager,
        ai_extractor=ai_extractor,
    )

    window.load_inbox(
        settings.document_inbox_path,
    )

    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()