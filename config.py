from dotenv import load_dotenv
import os

load_dotenv()

TAIFUN_USERNAME = os.getenv("TAIFUN_USERNAME")
TAIFUN_PASSWORD = os.getenv("TAIFUN_PASSWORD")

if not TAIFUN_USERNAME:
    raise RuntimeError("TAIFUN_USERNAME не найден в .env")

if not TAIFUN_PASSWORD:
    raise RuntimeError("TAIFUN_PASSWORD не найден в .env")