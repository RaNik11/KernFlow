import logging
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QDialog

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
from nole_smart_assistant.ui.dialog.taifun_login_dialog import (
    TaifunLoginDialog,
)
from nole_smart_assistant.ui.main_window import MainWindow
from nole_smart_assistant.ui.theme_manager import ThemeManager


def create_ai_extractor() -> AiInvoiceExtractor | None:
    if not settings.openai_api_key:
        return None

    ai_client = OpenAIAiClient(
        api_key=settings.openai_api_key,
    )

    ai_cache = AiResultCache(
        cache_dir=Path("data/cache"),
    )

    return AiInvoiceExtractor(
        client=ai_client,
        cache=ai_cache,
    )


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | "
            "%(levelname)s | "
            "%(name)s | "
            "%(message)s"
        ),
    )

    logging.getLogger(
        "httpx",
    ).setLevel(
        logging.WARNING,
    )


def main() -> None:
    configure_logging()

    app = QApplication(sys.argv)

    logo_path = (
        Path(__file__).resolve().parent
        / "ui"
        / "assets"
        / "Nole_logo.png"
    )

    app.setWindowIcon(
        QIcon(str(logo_path))
    )

    theme_manager = ThemeManager(app)
    theme_manager.load_dark()

    login_dialog = TaifunLoginDialog()

    if login_dialog.exec() != QDialog.DialogCode.Accepted:
        sys.exit(0)

    ai_extractor = create_ai_extractor()

    window = MainWindow(
        theme_manager=theme_manager,
        ai_extractor=ai_extractor,
    )

    window.invoice_page.load_inbox(
        settings.document_inbox_path,
    )

    window.show()

    sys.exit(
        app.exec(),
    )


if __name__ == "__main__":
    main()
