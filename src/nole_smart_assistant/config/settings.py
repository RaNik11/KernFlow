import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()


@dataclass(frozen=True)
class Settings:
    app_name: str
    app_env: str
    log_level: str
    document_inbox_path: Path
    openai_api_key: str | None


def load_settings() -> Settings:
    return Settings(
        app_name=os.getenv(
            "APP_NAME",
            "NOLE Smart Assistant",
        ),
        app_env=os.getenv(
            "APP_ENV",
            "development",
        ),
        log_level=os.getenv(
            "LOG_LEVEL",
            "INFO",
        ),
        document_inbox_path=Path(
            os.getenv(
                "DOCUMENT_INBOX_PATH",
                "data/input",
            )
        ),
        openai_api_key=os.getenv("OPENAI_API_KEY"),
    )


settings = load_settings()