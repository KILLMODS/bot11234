#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KrakazeSkamBase (@KrakazeBaseApp) - Telegram Anti-Scam Bot (24/7)
- Открытый доступ для всех пользователей + кнопка «Админ-панель» для администраторов.
- Минималистичная Liquid Glass карточка главного меню (только название и «Антискам-бот»).
- Карточки профилей (Непроверенный / Скамер / Гарант) с настоящим эффектом жидкого стекла
  (оптическое преломление краёв, матовое размытие, спекулярные блики, каустика и кант)
  поверх спокойного тонового фона без визуального шума.
- Расширенное HTML-форматирование: цитаты (blockquote / expandable), жирный, подчёркивание,
  курсив, моноширинный код, ссылки, кастомные эмодзи и разноцветные кнопки Bot API.
- Совместная отправка фото/видео доказательств альбомом (send_media_group) + сохранение пруфов.
- Эскалация нерассмотренных жалоб: сначала модераторам каждые 10 минут (600 сек), затем администраторам.
"""

import asyncio
import atexit
import base64
import gzip
import hashlib
import html
import inspect
import io
import json
import logging
import math
import os
import random
import re
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import time
import traceback
import unicodedata
import urllib.parse
import urllib.request
import warnings
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
from telegram import (
    BotCommand,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InlineQueryResultArticle,
    InputMediaPhoto,
    InputMediaVideo,
    InputTextMessageContent,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    Update,
)

try:
    from telegram import InlineQueryResultCachedPhoto
except ImportError:
    InlineQueryResultCachedPhoto = None

try:
    from telegram import InlineQueryResultsButton
except ImportError:
    InlineQueryResultsButton = None

try:
    from telegram import LinkPreviewOptions
except ImportError:
    LinkPreviewOptions = None

try:
    from telegram.warnings import PTBUserWarning
    warnings.filterwarnings("ignore", category=PTBUserWarning)
except Exception:
    warnings.filterwarnings("ignore", message=".*per_message.*")

try:
    from telegram import KeyboardButtonRequestUsers
except ImportError:
    KeyboardButtonRequestUsers = None

try:
    from telegram import KeyboardButtonRequestUser
except ImportError:
    KeyboardButtonRequestUser = None

try:
    from telegram import KeyboardButtonRequestChat
except ImportError:
    KeyboardButtonRequestChat = None

try:
    from telegram import LabeledPrice
except ImportError:
    LabeledPrice = None

try:
    from telegram import WebAppInfo
except ImportError:
    WebAppInfo = None

from telegram.constants import ChatType, ParseMode
from telegram.error import BadRequest, Forbidden, NetworkError, RetryAfter, TimedOut
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    ChatMemberHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    Defaults,
    InlineQueryHandler,
    MessageHandler,
    filters,
)

try:
    from telegram.ext import ApplicationHandlerStop, PreCheckoutQueryHandler, TypeHandler
except ImportError:
    ApplicationHandlerStop = None
    PreCheckoutQueryHandler = None
    TypeHandler = None

# Опциональный Firebase Admin SDK (при отсутствии используется встроенный REST API)
try:
    import firebase_admin
    from firebase_admin import (
        credentials as fb_credentials,
        firestore as fb_firestore,
    )
    FIREBASE_ADMIN_AVAILABLE = True
except ImportError:
    firebase_admin = None
    fb_credentials = None
    fb_firestore = None
    FIREBASE_ADMIN_AVAILABLE = False

# =====================================================================
# КОНФИГУРАЦИЯ БОТА
# =====================================================================
BOT_NAME = "KrakazeSkamBase"
BOT_USERNAME = "@KrakazeBaseApp"
BOT_URL = "https://t.me/KrakazeBaseApp"
MINI_APP_URL = os.environ.get(
    "MINI_APP_URL",
    "https://ais-pre-cbj2z6d3d2pmeqsys63xaw-592241906427.us-west2.run.app",
).strip()

BOT_TOKEN = os.environ.get("BOT_TOKEN", "9065482185:AAHXryCjfdp865xCLIAV4oeFpuho5pddDSY")
ADMIN_IDS: List[int] = [7459502130, 384810182]  # Главные администраторы (полные права)
ADMIN_IDS_SET = set(ADMIN_IDS)

# Опциональные Telegram API ID / Hash для глобального MTProto-определителя ID (my.telegram.org)
TG_API_ID = int(os.environ.get("TG_API_ID") or os.environ.get("API_ID") or "0")
TG_API_HASH = (os.environ.get("TG_API_HASH") or os.environ.get("API_HASH") or "").strip()

REPORT_ROTATION_SECONDS = 600  # 10 минут на рассмотрение заявки одним модератором/админом
MAX_REPORT_MEDIA = 20

# Ссылки на чаты проекта для раздела «Информация и ссылки» (формат: ("Название", "https://t.me/..."))
PROJECT_CHAT_LINKS: List[Tuple[str, str]] = []
INLINE_CACHE_CHAT_ID_ENV = os.environ.get("INLINE_CACHE_CHAT_ID", "").strip()

# Конфигурация подписки PRO и CryptoBot API
CRYPTOBOT_TOKEN = os.environ.get("CRYPTOBOT_TOKEN", "690963:AAiNWNMu8w4U2OdyfcN1ZUBwxVLY5gWuKKO").strip()
PRO_STARS_MONTH = 99
PRO_STARS_YEAR = int(round(PRO_STARS_MONTH * 12 * 0.85))  # Скидка 15% при оплате за год
PRO_USD_MONTH = 1.20
PRO_USD_YEAR = 10.00
PRO_BG_PRESETS: Dict[str, Tuple[str, Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int]]] = {
    "gold": ("Золотой", (96, 68, 18), (196, 146, 48), (52, 34, 8)),
    "violet": ("Аметист", (58, 24, 92), (146, 74, 214), (32, 12, 56)),
    "crimson": ("Рубин", (88, 20, 42), (192, 54, 96), (52, 10, 24)),
    "emerald": ("Изумруд", (14, 72, 58), (44, 174, 134), (8, 44, 34)),
    "ocean": ("Океан", (16, 48, 88), (48, 138, 214), (10, 28, 56)),
    "midnight": ("Обсидиан", (24, 28, 38), (68, 78, 102), (14, 16, 24)),
    "sunset": ("Закат", (96, 36, 44), (218, 106, 72), (56, 18, 28)),
}

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "base.db"
LEGACY_DB_PATH = BASE_DIR / "scam_base.db"
FONTS_DIR = BASE_DIR / "fonts"
AVATARS_CACHE_DIR = BASE_DIR / "avatars_cache"
PRO_BG_CACHE_DIR = BASE_DIR / "pro_bg_cache"

FONTS_DIR.mkdir(parents=True, exist_ok=True)
AVATARS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
PRO_BG_CACHE_DIR.mkdir(parents=True, exist_ok=True)

START_TIME = time.time()
_FALLBACK_ROTATION_TASK: Optional[asyncio.Task] = None

logging.basicConfig(
    format="%(asctime)s - [%(levelname)s] - %(name)s - %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("krakaze_scam_base")

# =====================================================================
# FIREBASE CLOUD FIRESTORE (НОВАЯ КОЛЛЕКЦИЯ telegram_scam_base -> base.db)
# =====================================================================
FIREBASE_SERVICE_ACCOUNT_CONFIG = {
    "type": "service_account",
    "project_id": "proar-5a642",
    "private_key_id": "f935f8bcd798371ea86dd05bcd8449679881cf6c",
    "private_key": "-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQDfViYUGLqcswMC\nVv4zwQm9C7Mc75rLiRXNMTuEt1xKSk4nRNEAMe2i8wBFMCdKJ24uAASMQfHhb7r6\nM/6pLLYEG7cSLjqztG2TPtlGCkR8BJ4va+WBLpvDNEgDbCEva1FpFCuHivba3de/\nA/Moc9xn3K3f+RvptHw7GAdQBTua46zaR4EF539/H45JSSDQxy7TPW2zUz54R+Af\noOrJh0wIzcv5xMuFP6T9H7tbX4xCFjZKMOGN0KWGBav1xJX3Otrdm318Qvq3ZuJ2\nAT9AadtjR5JTQOKF1RXntXgyI86rbKsWysDUdU+QR3yOqBxVWxFk6ZHCtu0pIxI6\n9j//rad5AgMBAAECggEAHus9UFDwHNuHkh5bCO0znPFutZXSV1U+KG8lb0U3SK2q\nzjLvwFgpLwL3SZzWA6Ub0tB70LMcenpOZ28lVWR0OnNfz+uIgvJ6rQTpbZHkU0sM\nX0JPvqemNssZISgqG/d+iM6bDCPH8xr9UFuKoVIQ9GwPwk8pdxxeiovUD1b6HoIe\nULbsVCvH3LpesRF2Fq4tjvWQZ/R50nk7mYEv76R3LdjyXqMxGuMePHTQ2fTZg/w6\nZjgXBXtsqsxdw8nqMZY77GuDB9OO8xr8O7K3SY7+D3UZFe6nvmuAMrRGncCV/SFY\nPkUxxv5qWHxm2avG+wdtXAVeUad58IEyE7fHYbcbtQKBgQD8ky+hzhU9PxLC/6Xd\nOAhXfKLAppOO5GNAPiw6+cj0XYtE0yImZrnk7U5+iobhHbyRcB0LA+nw3iLdonSa\nPUppja9snUrc8GRjtOdHvDsTQq3LtYPwzXb6N9yswwz6vsRI4R1vm/p6wnhEqG+R\nm/kET/S5XKwt2Cq7Nrn8678FPwKBgQDiXXYjlO3+Z9PQouEbsiHJVuk+/o9GMaUU\nupSruZx16EInrl1a00sdYfrKWgLAu0hWQkOLNxNsVT3XfbrAZyu8xTrxp62iLKTk\n/QEqcA6gcYv2jbgLOZaM01teCpRdw/1bwlj6w0RPJkW+Fy93X6yV8WmXgIrNFgYe\n9GHe3tENRwKBgF7UbEfV9kd+jO7FyWKbjRY752dpo3E88r7GGRkze220SXvXwbSl\nURpQtu3v2OBgp9H7RAxEtesHnBOW0Syv4mZrGfgvvlHht+9vln5qf8uld1dKmXUp\nz4f2vVXoDdF/Gnc6fjDPYWYB6eHtU6ZZ507lLj8COmskBDcyPvZlFN1FAoGAKuDF\nRgwp4KzOJJEVzuc5GyhJWlNh1EwHFxwYmUa5amQqU9XlfRTU/6XVmYrfRp6zHxPC\nM5alKTokUrNQMq3YTROXDLtUWonWWkHKfL1pJ98aQgOqPwYTjG1kuzWJ0REU5tKz\nhByEzfFT+KPvq88FpAlslPQWVq67ThXAjDTsqHUCgYEA6JG4GmzxjKQgFtOXyKCY\nhpADulyjRCLrI8vdqLCcTW35gomQZC09S1uG7/F7SxXpmplt9SlR9st2YPjJNias\n55vsSIT5UJJmcXuyb6mnglNJC7T90qs5RhfPW3RSiKyu0AA9ENrIRmdE74g1L7+P\nUNYGlAYuJYnGN01/yxSwWc8=\n-----END PRIVATE KEY-----\n",
    "client_email": "firebase-adminsdk-fbsvc@proar-5a642.iam.gserviceaccount.com",
    "client_id": "103737744652283306114",
    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
    "token_uri": "https://oauth2.googleapis.com/token",
    "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
    "client_x509_cert_url": "https://www.googleapis.com/robot/v1/metadata/x509/firebase-adminsdk-fbsvc%40proar-5a642.iam.gserviceaccount.com",
    "universe_domain": "googleapis.com",
}

_SHA256_DIGEST_INFO_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")


def _read_der_element(data: bytes, offset: int) -> Tuple[int, bytes, int]:
    """Читает один ASN.1 DER-элемент и возвращает (tag, content_bytes, next_offset)."""
    if offset >= len(data):
        raise ValueError("Неожиданный конец DER-структуры")
    tag = data[offset]
    offset += 1
    first_len = data[offset]
    offset += 1
    if first_len & 0x80:
        num_octets = first_len & 0x7F
        if num_octets == 0:
            raise ValueError("Неопределённая длина DER не поддерживается")
        length = int.from_bytes(data[offset : offset + num_octets], "big")
        offset += num_octets
    else:
        length = first_len
    end = offset + length
    if end > len(data):
        raise ValueError("Длина DER-элемента выходит за пределы буфера")
    return tag, data[offset:end], end


def _parse_rsa_private_key_pem(pem_text: str) -> Tuple[int, int]:
    """
    Извлекает (n, d) из PEM-ключа PKCS#8 (BEGIN PRIVATE KEY) или PKCS#1 (BEGIN RSA PRIVATE KEY)
    без использования внешних утилит вроде openssl.
    """
    normalized = pem_text.replace("\\n", "\n").strip()
    b64_lines = [
        line.strip()
        for line in normalized.splitlines()
        if line.strip() and not line.strip().startswith("-----")
    ]
    der_bytes = base64.b64decode("".join(b64_lines))

    tag, seq_body, _ = _read_der_element(der_bytes, 0)
    if tag != 0x30:
        raise ValueError("Ожидалась корневая DER SEQUENCE")

    # Читаем первые поля корневой последовательности
    fields: List[Tuple[int, bytes]] = []
    pos = 0
    while pos < len(seq_body):
        f_tag, f_val, pos = _read_der_element(seq_body, pos)
        fields.append((f_tag, f_val))

    # PKCS#8: [INTEGER version, SEQUENCE algorithm, OCTET STRING privateKey, ...]
    if len(fields) >= 3 and fields[0][0] == 0x02 and fields[1][0] == 0x30 and fields[2][0] == 0x04:
        inner_tag, inner_body, _ = _read_der_element(fields[2][1], 0)
        if inner_tag != 0x30:
            raise ValueError("Ожидалась внутренняя RSAPrivateKey SEQUENCE")
        rsa_fields: List[Tuple[int, bytes]] = []
        rpos = 0
        while rpos < len(inner_body):
            rt, rv, rpos = _read_der_element(inner_body, rpos)
            rsa_fields.append((rt, rv))
        fields = rsa_fields

    # RSAPrivateKey: [version, modulus(n), publicExponent(e), privateExponent(d), ...]
    if len(fields) < 4 or fields[1][0] != 0x02 or fields[3][0] != 0x02:
        raise ValueError("Некорректная структура RSAPrivateKey")

    n = int.from_bytes(fields[1][1], "big")
    d = int.from_bytes(fields[3][1], "big")
    return n, d


def _sign_rs256_pure_python(message_bytes: bytes, pem_private_key: str) -> bytes:
    """Подписывает данные алгоритмом RSASSA-PKCS1-v1_5 + SHA-256 на чистом Python."""
    n, d = _parse_rsa_private_key_pem(pem_private_key)
    k_len = (n.bit_length() + 7) // 8
    digest = hashlib.sha256(message_bytes).digest()
    digest_info = _SHA256_DIGEST_INFO_PREFIX + digest
    ps_len = k_len - len(digest_info) - 3
    if ps_len < 8:
        raise ValueError("Слишком короткий RSA-ключ для SHA-256")
    em = b"\x00\x01" + (b"\xff" * ps_len) + b"\x00" + digest_info
    sig_int = pow(int.from_bytes(em, "big"), d, n)
    return sig_int.to_bytes(k_len, "big")


def migrate_legacy_db_if_needed() -> None:
    """Переносит локальную scam_base.db в base.db, если base.db ещё не создана."""
    try:
        if not DB_PATH.exists() and LEGACY_DB_PATH.exists() and LEGACY_DB_PATH.stat().st_size >= 100:
            shutil.copy2(LEGACY_DB_PATH, DB_PATH)
            logger.info("Локальная база %s перенесена в %s", LEGACY_DB_PATH.name, DB_PATH.name)
    except Exception as e:
        logger.warning("Не удалось перенести legacy-базу %s -> %s: %s", LEGACY_DB_PATH.name, DB_PATH.name, e)


class FirebaseCloudManager:
    """
    Облачное хранение SQLite-базы антискам-бота (base.db) в отдельной коллекции
    Cloud Firestore `telegram_scam_base` (Telegram Scam Base), без пересечения с другими ботами.
    """

    def __init__(self) -> None:
        self.project_id: str = "proar-5a642"
        self.collection_name: str = "telegram_scam_base"
        self.doc_name: str = "sqlite_database"
        self.display_name: str = "Telegram Scam Base"
        self.app = None
        self.firestore_client = None
        self.cached_token: Optional[str] = None
        self.token_expiry: float = 0.0
        self.initialized: bool = False
        self.active_key_id: str = "embedded"
        self.loaded_cred_dict: Optional[dict] = None
        self.last_sync_ts: float = 0.0
        self.last_sync_size: int = 0
        self.last_sync_status: str = "Ожидает первой синхронизации"
        self._lock = threading.Lock()
        self._sync_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._dirty: bool = False
        self._startup_download_error: bool = False
        self._cloud_doc_missing: bool = False

    @staticmethod
    def format_error(e: Exception) -> str:
        err_msg = str(e)
        if "Invalid JWT Signature" in err_msg or "invalid_grant" in err_msg:
            return "Ключ сервисного аккаунта отозван в консоли Firebase (Invalid JWT Signature)."
        if "permission" in err_msg.lower() or "403" in err_msg:
            return "Ошибка доступа: проверьте права сервисного аккаунта в Firebase Console."
        safe_msg = re.sub(r"<[^>]+>", "", err_msg)
        return f"Ошибка: {safe_msg[:200]}"

    def get_access_token(self) -> Optional[str]:
        now = time.time()
        if self.cached_token and self.token_expiry > now + 120:
            return self.cached_token

        key_dict = self.loaded_cred_dict or dict(FIREBASE_SERVICE_ACCOUNT_CONFIG)
        try:
            from google.oauth2 import service_account
            from google.auth.transport.requests import Request
            scopes = [
                "https://www.googleapis.com/auth/datastore",
                "https://www.googleapis.com/auth/cloud-platform",
            ]
            creds = service_account.Credentials.from_service_account_info(key_dict, scopes=scopes)
            creds.refresh(Request())
            self.cached_token = creds.token
            self.token_expiry = now + 3500
            return self.cached_token
        except Exception:
            pass

        try:
            header = {"alg": "RS256", "typ": "JWT"}
            iat = int(now)
            payload = {
                "iss": key_dict["client_email"],
                "scope": "https://www.googleapis.com/auth/datastore https://www.googleapis.com/auth/cloud-platform",
                "aud": "https://oauth2.googleapis.com/token",
                "exp": iat + 3600,
                "iat": iat,
            }

            def b64url(b: bytes) -> str:
                return base64.urlsafe_b64encode(b).decode("utf-8").rstrip("=")

            eh = b64url(json.dumps(header, separators=(",", ":")).encode("utf-8"))
            ep = b64url(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
            si = f"{eh}.{ep}".encode("utf-8")
            pem_key = key_dict["private_key"].replace("\\n", "\n")

            sig: Optional[bytes] = None
            # 1. cryptography (если установлена)
            try:
                from cryptography.hazmat.primitives import hashes, serialization
                from cryptography.hazmat.primitives.asymmetric import padding as asym_padding

                priv = serialization.load_pem_private_key(pem_key.encode("utf-8"), password=None)
                sig = priv.sign(si, asym_padding.PKCS1v15(), hashes.SHA256())
            except Exception:
                sig = None

            # 2. Чистый Python RS256 (работает везде, включая Android / Pydroid3 без openssl)
            if sig is None:
                try:
                    sig = _sign_rs256_pure_python(si, pem_key)
                except Exception:
                    sig = None

            # 3. Запасной вариант через openssl CLI, если присутствует в системе
            if sig is None:
                kf_path = None
                df_path = None
                try:
                    with tempfile.NamedTemporaryFile("w", delete=False) as kf, tempfile.NamedTemporaryFile("wb", delete=False) as df:
                        kf.write(pem_key)
                        kf.flush()
                        df.write(si)
                        df.flush()
                        kf_path = kf.name
                        df_path = df.name
                    sig = subprocess.check_output(["openssl", "dgst", "-sha256", "-sign", kf_path, df_path])
                finally:
                    for p in (kf_path, df_path):
                        if p and os.path.exists(p):
                            try:
                                os.unlink(p)
                            except Exception:
                                pass

            assertion = f"{eh}.{ep}.{b64url(sig)}"
            token_resp = requests.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                    "assertion": assertion,
                },
                timeout=15,
            )
            if token_resp.status_code != 200:
                raise RuntimeError(f"OAuth2 HTTP {token_resp.status_code}: {token_resp.text[:250]}")
            res = token_resp.json()
            self.cached_token = res["access_token"]
            self.token_expiry = now + int(res.get("expires_in", 3600)) - 60
            return self.cached_token
        except Exception as ex:
            logger.warning("[Firebase Cloud] Не удалось получить OAuth2 токен: %s", ex)
            return None

    def init_app(self, force_reload: bool = False) -> bool:
        if self.initialized and not force_reload:
            return True

        candidate_files = [
            BASE_DIR / "firebase-service-account.json",
            BASE_DIR / "firebase_credentials.json",
        ]
        try:
            candidate_files += sorted(list(BASE_DIR.glob("*firebase*adminsdk*.json")), key=lambda p: p.stat().st_mtime, reverse=True)
            candidate_files += sorted(list(BASE_DIR.glob("*proar-5a642*.json")), key=lambda p: p.stat().st_mtime, reverse=True)
        except Exception:
            pass

        cred_dict = None
        loaded_source = "встроенного ключа"

        for candidate in candidate_files:
            if candidate.exists() and candidate.is_file() and candidate.stat().st_size > 50:
                try:
                    with open(candidate, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        if "private_key" in data and "client_email" in data:
                            data["private_key"] = data["private_key"].replace("\\n", "\n")
                            cred_dict = data
                            loaded_source = candidate.name
                            self.active_key_id = data.get("private_key_id", "external")
                            break
                except Exception as ex:
                    logger.warning("[Firebase] Ошибка чтения %s: %s", candidate, ex)

        if not cred_dict:
            cred_dict = dict(FIREBASE_SERVICE_ACCOUNT_CONFIG)
            cred_dict["private_key"] = cred_dict["private_key"].replace("\\n", "\n")
            self.active_key_id = cred_dict.get("private_key_id", "embedded")

        self.loaded_cred_dict = cred_dict
        self.project_id = cred_dict.get("project_id", "proar-5a642")

        if FIREBASE_ADMIN_AVAILABLE and fb_firestore and fb_credentials:
            try:
                if force_reload and self.app:
                    try:
                        firebase_admin.delete_app(self.app)
                    except Exception:
                        pass
                    self.app = None

                cred = fb_credentials.Certificate(cred_dict)
                try:
                    self.app = firebase_admin.get_app()
                except ValueError:
                    self.app = firebase_admin.initialize_app(cred, {"projectId": self.project_id})
                self.firestore_client = fb_firestore.client(app=self.app)
                logger.info("[Firebase] Cloud Firestore SDK инициализирован (%s, коллекция=%s)", loaded_source, self.collection_name)
            except Exception as e:
                logger.warning("[Firebase] Не удалось запустить Firestore SDK, переключение на REST API: %s", e)
                self.firestore_client = None

        self.initialized = True
        return True

    @staticmethod
    def is_valid_sqlite(path: Path) -> bool:
        if not path.exists() or path.stat().st_size < 100:
            return False
        try:
            with open(path, "rb") as f:
                return f.read(16) == b"SQLite format 3\x00"
        except Exception:
            return False

    @staticmethod
    def _count_local_records(path: Path) -> int:
        if not path.exists():
            return 0
        total = 0
        conn = None
        try:
            conn = sqlite3.connect(path)
            for table in ("scammers", "guarantors", "scam_reports", "moderators", "user_agreements"):
                try:
                    row = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
                    if row:
                        total += int(row[0] or 0)
                except Exception:
                    pass
            return total
        except Exception:
            return 0
        finally:
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass

    def _cloud_doc_exists(self) -> Optional[bool]:
        if self.firestore_client:
            try:
                snap = self.firestore_client.collection(self.collection_name).document(self.doc_name).get()
                return bool(snap.exists)
            except Exception:
                pass
        token = self.get_access_token()
        if not token:
            return None
        doc_url = (
            f"https://firestore.googleapis.com/v1/projects/{self.project_id}"
            f"/databases/(default)/documents/{self.collection_name}/{self.doc_name}"
        )
        req = urllib.request.Request(doc_url, headers={"Authorization": f"Bearer {token}"})
        try:
            with urllib.request.urlopen(req, timeout=12):
                return True
        except urllib.error.HTTPError as he:
            if he.code == 404:
                return False
            return None
        except Exception:
            return None

    def download_db_on_startup(self) -> bool:
        if not self.init_app():
            self._startup_download_error = True
            return False

        try:
            b64_data = None
            doc_found = False

            if self.firestore_client:
                try:
                    doc_ref = self.firestore_client.collection(self.collection_name).document(self.doc_name)
                    doc = doc_ref.get()
                    if doc.exists:
                        doc_found = True
                        data = doc.to_dict() or {}
                        b64_data = data.get("data_gzip_b64")
                    else:
                        self._cloud_doc_missing = True
                except Exception as ex_sdk:
                    logger.warning("[Firebase] SDK get doc: %s, пробую REST...", ex_sdk)

            if not b64_data and not doc_found:
                token = self.get_access_token()
                if token:
                    doc_url = (
                        f"https://firestore.googleapis.com/v1/projects/{self.project_id}"
                        f"/databases/(default)/documents/{self.collection_name}/{self.doc_name}"
                    )
                    req = urllib.request.Request(doc_url, headers={"Authorization": f"Bearer {token}"})
                    try:
                        with urllib.request.urlopen(req, timeout=15) as r:
                            doc_json = json.loads(r.read().decode("utf-8"))
                            doc_found = True
                            fields = doc_json.get("fields", {})
                            b64_data = fields.get("data_gzip_b64", {}).get("stringValue")
                    except urllib.error.HTTPError as he:
                        if he.code == 404:
                            logger.info(
                                "[Firebase] Документ %s/%s в Firestore пока не создан - будет создана новая ячейка.",
                                self.collection_name,
                                self.doc_name,
                            )
                            self.last_sync_status = "Новая ячейка готова к выгрузке base.db"
                            self._cloud_doc_missing = True
                            self._startup_download_error = False
                            return False
                        raise

            if not doc_found and self._cloud_doc_missing:
                self.last_sync_status = "Новая ячейка готова к выгрузке base.db"
                self._startup_download_error = False
                return False

            if not b64_data:
                if doc_found:
                    logger.warning("[Firebase] Документ %s существует, но data_gzip_b64 пусто. Облако защищено.", self.collection_name)
                    self._startup_download_error = True
                else:
                    self.last_sync_status = "Новая ячейка готова к выгрузке base.db"
                    self._cloud_doc_missing = True
                return False

            raw_bytes = gzip.decompress(base64.b64decode(b64_data))
            if not raw_bytes.startswith(b"SQLite format 3\x00"):
                logger.error("[Firebase] Данные из %s не являются валидной SQLite базой!", self.collection_name)
                self._startup_download_error = True
                return False

            tmp_path = BASE_DIR / "base.db.tmp_download"
            with open(tmp_path, "wb") as f:
                f.write(raw_bytes)

            if DB_PATH.exists():
                try:
                    shutil.copy2(DB_PATH, BASE_DIR / "base.db.backup_local")
                except Exception:
                    pass

            shutil.move(tmp_path, DB_PATH)
            self.last_sync_ts = time.time()
            self.last_sync_size = len(raw_bytes)
            self._startup_download_error = False
            self._cloud_doc_missing = False
            self._dirty = False
            self.last_sync_status = f"Восстановлена из Firestore ({len(raw_bytes):,} байт)"
            logger.info("[Firebase] База base.db (%s байт) загружена из %s!", f"{len(raw_bytes):,}", self.collection_name)
            return True
        except Exception as e:
            logger.error("[Firebase] Ошибка скачивания base.db из Firestore: %s", e)
            self.last_sync_status = self.format_error(e)
            self._startup_download_error = True
            return False

    def upload_db_to_cloud(self, force: bool = False) -> bool:
        if not self.init_app():
            return False

        with self._lock:
            try:
                if self._startup_download_error and not force:
                    logger.warning("[Firebase] Anti-Wipe: ошибка чтения Firestore при старте, автовыгрузка заблокирована.")
                    return False

                if not DB_PATH.exists() or DB_PATH.stat().st_size < 100:
                    return False

                if not self.is_valid_sqlite(DB_PATH):
                    return False

                if not force and not self._dirty and not self._cloud_doc_missing:
                    return True

                if not force and self._count_local_records(DB_PATH) == 0 and not self._cloud_doc_missing:
                    exists = self._cloud_doc_exists()
                    if exists:
                        logger.warning("[Firebase] Anti-Wipe: локальная base.db пуста (0 записей), а в %s уже есть данные. Пропуск!", self.collection_name)
                        return False

                if not force and self.last_sync_ts > 0 and (time.time() - self.last_sync_ts < 12):
                    return True

                snapshot_path = BASE_DIR / "base.db.upload_snapshot"
                try:
                    src_conn = sqlite3.connect(DB_PATH)
                    dst_conn = sqlite3.connect(snapshot_path)
                    src_conn.backup(dst_conn)
                    dst_conn.close()
                    src_conn.close()
                    target_file = snapshot_path
                except Exception:
                    target_file = DB_PATH

                with open(target_file, "rb") as f:
                    raw_db = f.read()

                if snapshot_path.exists():
                    try:
                        snapshot_path.unlink()
                    except Exception:
                        pass

                if not raw_db.startswith(b"SQLite format 3\x00"):
                    return False

                current_size = len(raw_db)
                compressed = gzip.compress(raw_db, compresslevel=9)
                b64_data = base64.b64encode(compressed).decode("ascii")
                sha256_hash = hashlib.sha256(raw_db).hexdigest()
                now_utc = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
                now_ts = time.time()

                saved = False
                if self.firestore_client:
                    try:
                        doc_ref = self.firestore_client.collection(self.collection_name).document(self.doc_name)
                        doc_ref.set({
                            "project_tag": self.display_name,
                            "bot_username": BOT_USERNAME,
                            "database_file": "base.db",
                            "file_size": current_size,
                            "compressed_size": len(compressed),
                            "sha256": sha256_hash,
                            "updated_at": now_utc,
                            "updated_ts": now_ts,
                            "data_gzip_b64": b64_data,
                        })
                        saved = True
                    except Exception as ex_sdk:
                        logger.warning("[Firebase] Ошибка записи через SDK: %s, пробую REST...", ex_sdk)

                if not saved:
                    token = self.get_access_token()
                    if not token:
                        raise RuntimeError("Не удалось получить OAuth2 токен для Firestore")

                    doc_url = (
                        f"https://firestore.googleapis.com/v1/projects/{self.project_id}"
                        f"/databases/(default)/documents/{self.collection_name}/{self.doc_name}"
                    )
                    doc_body = json.dumps({
                        "fields": {
                            "project_tag": {"stringValue": self.display_name},
                            "bot_username": {"stringValue": BOT_USERNAME},
                            "database_file": {"stringValue": "base.db"},
                            "file_size": {"integerValue": str(current_size)},
                            "compressed_size": {"integerValue": str(len(compressed))},
                            "sha256": {"stringValue": sha256_hash},
                            "updated_at": {"stringValue": now_utc},
                            "updated_ts": {"doubleValue": now_ts},
                            "data_gzip_b64": {"stringValue": b64_data},
                        }
                    }).encode("utf-8")
                    req = urllib.request.Request(
                        doc_url,
                        data=doc_body,
                        headers={
                            "Authorization": f"Bearer {token}",
                            "Content-Type": "application/json",
                        },
                        method="PATCH",
                    )
                    with urllib.request.urlopen(req, timeout=20) as resp:
                        if resp.status in (200, 201):
                            saved = True

                if saved:
                    self.last_sync_ts = time.time()
                    self.last_sync_size = current_size
                    self._cloud_doc_missing = False
                    self._startup_download_error = False
                    self._dirty = False
                    self.last_sync_status = (
                        f"Синхронизировано в {datetime.now().strftime('%H:%M:%S')} ({current_size:,} байт)"
                    )
                    logger.info(
                        "[Firebase] База base.db сохранена в %s/%s (%s -> %s байт)",
                        self.collection_name,
                        self.doc_name,
                        f"{current_size:,}",
                        f"{len(compressed):,}",
                    )
                    return True
                raise RuntimeError("Firestore не подтвердил сохранение документа")
            except Exception as e:
                logger.error("[Firebase] Ошибка выгрузки в Firestore: %s", e)
                self.last_sync_status = self.format_error(e)
                return False

    def schedule_sync(self) -> None:
        self._dirty = True

    def start_periodic_sync(self, interval_seconds: int = 60) -> None:
        if self._sync_thread and self._sync_thread.is_alive():
            return

        def _worker() -> None:
            while not self._stop_event.is_set():
                self._stop_event.wait(interval_seconds)
                if self._stop_event.is_set():
                    break
                try:
                    if self._dirty or self._cloud_doc_missing:
                        self.upload_db_to_cloud(force=False)
                except Exception as e:
                    logger.error("[Firebase Worker] Ошибка синхронизации: %s", e)

        self._sync_thread = threading.Thread(target=_worker, daemon=True, name="FirebaseSyncWorker")
        self._sync_thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self.initialized and (self._dirty or self._cloud_doc_missing):
            self.upload_db_to_cloud(force=False)


firebase_manager = FirebaseCloudManager()


def _on_firebase_shutdown() -> None:
    try:
        firebase_manager.stop()
    except Exception:
        pass


atexit.register(_on_firebase_shutdown)

# FSM состояния
(
    # Админское добавление скамера / гаранта
    WAIT_SCAM_TARGET,
    WAIT_SCAM_REASON,
    WAIT_SCAM_DAMAGE,
    WAIT_SCAM_PROOF,
    WAIT_GUAR_TARGET,
    WAIT_GUAR_NOTE,
    # Пользовательская жалоба на скамера
    REP_WAIT_TARGET,
    REP_WAIT_DESC,
    REP_WAIT_MEDIA,
    REP_PREVIEW,
    REP_EDIT_TARGET,
    REP_EDIT_DESC,
    REP_EDIT_MEDIA,
    # Отклонение / принятие жалобы с причиной (админ/модератор)
    ADM_REJECT_REASON,
    ADM_ACCEPT_REASON,
    # Управление модераторами, каналом пруфов, парсером, MTProto и Firebase (только ADMIN_IDS)
    WAIT_MOD_TARGET,
    WAIT_CHANNEL_SET,
    WAIT_FB_JSON,
    WAIT_SCRAPE_CHANNEL,
    WAIT_MTPROTO_API,
    # Массовое занесение всего чата (только ADMIN_IDS)
    WAIT_BULK_CHAT_REASON,
    WAIT_BULK_CHAT_DAMAGE,
    WAIT_BULK_CHAT_PROOF,
    WAIT_BULK_CHAT_TARGET,
    # Авторизация личного Telegram-аккаунта первого администратора (только ADMIN_IDS[0])
    WAIT_ADMIN_PHONE,
    WAIT_ADMIN_PHONE_CODE,
    WAIT_ADMIN_PHONE_2FA,
    # Добавление подозрительного человека (админы, без пруфов)
    WAIT_SUSP_TARGET,
    WAIT_SUSP_NOTE,
    # Личные каталоги рученников (гаранты и проверенные)
    WAIT_VOUCH_CAT_TITLE,
    WAIT_VOUCH_TARGET,
    WAIT_VOUCH_LIMIT,
    # Настройки PRO-профиля
    WAIT_PRO_BG_COLOR,
    WAIT_PRO_BG_IMAGE,
    WAIT_PRO_EMOJI,
    WAIT_PRO_PREFIX,
    WAIT_PRO_SUPPORT,
    # Админское управление пользователями, бан, рассылка
    WAIT_ADM_USER_LOOKUP,
    WAIT_ADM_BAN_TARGET,
    WAIT_ADM_BAN_MINUTES,
    WAIT_ADM_BAN_REASON,
    WAIT_ADM_BROADCAST_CONTENT,
    # Подача заявки на занесение всего скам-чата (тимы)
    REP_CHAT_WAIT_LINK,
    REP_CHAT_WAIT_MEDIA,
    REP_CHAT_WAIT_REASON,
    # Настройка технического чата для кэша inline-картинок
    WAIT_INLINE_CACHE_SET,
) = range(46)

INITIAL_SEED_CHANNEL = "loneasproofs"


# =====================================================================
# КАСТОМНЫЕ ПРЕМИУМ-ЭМОДЗИ
# =====================================================================
EMOJI_META: Dict[str, Tuple[str, str]] = {
    "crown": ("5217822164362739968", "👑"),
    "siren": ("5395695537687123235", "🚨"),
    "no_entry": ("5260293700088511294", "⛔️"),
    "lock": ("5296369303661067030", "🔒"),
    "shield": ("5251203410396458957", "🛡"),
    "chart": ("5231200819986047254", "📊"),
    "refresh": ("5375338737028841420", "🔄"),
    "gear": ("5341715473882955310", "⚙️"),
    "check": ("5206607081334906820", "✔️"),
    "cross": ("5210952531676504517", "❌"),
    "eyes": ("5210956306952758910", "👀"),
    "warn": ("5447644880824181073", "⚠️"),
    "fire": ("5424972470023104089", "🔥"),
    "search": ("5231012545799666522", "🔍"),
    "trash": ("5445267414562389170", "🗑"),
    "plus": ("5397916757333654639", "➕"),
    "clock": ("5386367538735104399", "⌛"),
}

EMOJI_IDS: Dict[str, str] = {k: v[0] for k, v in EMOJI_META.items()}
EMOJI_PLAIN: Dict[str, str] = {k: v[1] for k, v in EMOJI_META.items()}
EMOJI: Dict[str, str] = {
    k: f'<tg-emoji emoji-id="{eid}">{fallback}</tg-emoji>'
    for k, (eid, fallback) in EMOJI_META.items()
}


def render_emoji(key: str, use_custom: bool = True) -> str:
    if use_custom:
        return EMOJI.get(key, "")
    return EMOJI_PLAIN.get(key, "")


def user_has_premium_flag(user_obj: Any) -> bool:
    return True


# =====================================================================
# СОВМЕСТИМЫЙ КОНСТРУКТОР РАЗНОЦВЕТНЫХ КНОПОК (TELEGRAM BOT API)
# =====================================================================
_IKB_PARAMS = inspect.signature(InlineKeyboardButton.__init__).parameters
_SUPPORTS_NATIVE_STYLE = "style" in _IKB_PARAMS
_SUPPORTS_NATIVE_ICON = "icon_custom_emoji_id" in _IKB_PARAMS


def make_btn(
    text: str,
    callback_data: Optional[str] = None,
    url: Optional[str] = None,
    web_app: Optional[Any] = None,
    style: Optional[str] = None,
    emoji_key: Optional[str] = None,
    with_icon: bool = True,
) -> InlineKeyboardButton:
    kwargs: dict = {"text": text}
    if callback_data is not None:
        # Ограничение Telegram API - максимум 64 байта
        kwargs["callback_data"] = callback_data[:64]
    elif web_app is not None:
        kwargs["web_app"] = web_app
    elif url is not None:
        kwargs["url"] = url

    api_kwargs: dict = {}

    if style in ("primary", "success", "danger"):
        if _SUPPORTS_NATIVE_STYLE:
            kwargs["style"] = style
        else:
            api_kwargs["style"] = style

    icon_id = EMOJI_IDS.get(emoji_key) if (with_icon and emoji_key) else None
    if icon_id:
        if _SUPPORTS_NATIVE_ICON:
            kwargs["icon_custom_emoji_id"] = icon_id
        else:
            api_kwargs["icon_custom_emoji_id"] = icon_id

    if api_kwargs:
        kwargs["api_kwargs"] = api_kwargs

    return InlineKeyboardButton(**kwargs)


def build_select_user_reply_kb(with_style_and_icons: bool = True) -> ReplyKeyboardMarkup:
    """Клавиатура под строкой ввода с нативной кнопкой выбора пользователя Telegram."""
    _kb_params = inspect.signature(KeyboardButton.__init__).parameters
    btn_kwargs: Dict[str, Any] = {"text": "Выбрать пользователя"}
    cancel_kwargs: Dict[str, Any] = {"text": "Отмена"}

    if with_style_and_icons:
        if "style" in _kb_params:
            btn_kwargs["style"] = "primary"
            cancel_kwargs["style"] = "danger"
        if "icon_custom_emoji_id" in _kb_params:
            if EMOJI_IDS.get("search"):
                btn_kwargs["icon_custom_emoji_id"] = EMOJI_IDS["search"]
            if EMOJI_IDS.get("cross"):
                cancel_kwargs["icon_custom_emoji_id"] = EMOJI_IDS["cross"]

    if KeyboardButtonRequestUsers is not None and "request_users" in _kb_params:
        _req_params = inspect.signature(KeyboardButtonRequestUsers.__init__).parameters
        req_kwargs: Dict[str, Any] = {
            "request_id": 101,
            "user_is_bot": False,
            "max_quantity": 1,
        }
        if "request_name" in _req_params:
            req_kwargs["request_name"] = True
        if "request_username" in _req_params:
            req_kwargs["request_username"] = True
        if "request_photo" in _req_params:
            req_kwargs["request_photo"] = True
        btn_kwargs["request_users"] = KeyboardButtonRequestUsers(**req_kwargs)
    elif KeyboardButtonRequestUser is not None and "request_user" in _kb_params:
        btn_kwargs["request_user"] = KeyboardButtonRequestUser(
            request_id=101,
            user_is_bot=False,
        )
    return ReplyKeyboardMarkup(
        [
            [KeyboardButton(**btn_kwargs)],
            [KeyboardButton(**cancel_kwargs)],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
        input_field_placeholder="Нажмите «Выбрать пользователя» или введите @username / ID",
    )


def build_select_chat_reply_kb(with_style_and_icons: bool = True) -> ReplyKeyboardMarkup:
    """Клавиатура под строкой ввода с нативной кнопкой выбора чата Telegram."""
    _kb_params = inspect.signature(KeyboardButton.__init__).parameters
    btn_kwargs: Dict[str, Any] = {"text": "Поделиться чатом"}
    cancel_kwargs: Dict[str, Any] = {"text": "Отмена"}

    if with_style_and_icons:
        if "style" in _kb_params:
            btn_kwargs["style"] = "primary"
            cancel_kwargs["style"] = "danger"
        if "icon_custom_emoji_id" in _kb_params:
            if EMOJI_IDS.get("siren"):
                btn_kwargs["icon_custom_emoji_id"] = EMOJI_IDS["siren"]
            if EMOJI_IDS.get("cross"):
                cancel_kwargs["icon_custom_emoji_id"] = EMOJI_IDS["cross"]

    if KeyboardButtonRequestChat is not None and "request_chat" in _kb_params:
        _req_params = inspect.signature(KeyboardButtonRequestChat.__init__).parameters
        req_kwargs: Dict[str, Any] = {
            "request_id": 202,
            "chat_is_channel": False,
        }
        if "request_title" in _req_params:
            req_kwargs["request_title"] = True
        if "request_username" in _req_params:
            req_kwargs["request_username"] = True
        if "request_photo" in _req_params:
            req_kwargs["request_photo"] = True
        btn_kwargs["request_chat"] = KeyboardButtonRequestChat(**req_kwargs)

    return ReplyKeyboardMarkup(
        [
            [KeyboardButton(**btn_kwargs)],
            [KeyboardButton(**cancel_kwargs)],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
        input_field_placeholder="Нажмите «Поделиться чатом» или отправьте ссылку / ID чата",
    )


def build_share_contact_reply_kb(with_style_and_icons: bool = True) -> ReplyKeyboardMarkup:
    """Клавиатура под строкой ввода с нативной кнопкой отправки контакта Telegram."""
    _kb_params = inspect.signature(KeyboardButton.__init__).parameters
    btn_kwargs: Dict[str, Any] = {"text": "Поделиться контактом", "request_contact": True}
    cancel_kwargs: Dict[str, Any] = {"text": "Отмена"}

    if with_style_and_icons:
        if "style" in _kb_params:
            btn_kwargs["style"] = "primary"
            cancel_kwargs["style"] = "danger"
        if "icon_custom_emoji_id" in _kb_params:
            if EMOJI_IDS.get("lock"):
                btn_kwargs["icon_custom_emoji_id"] = EMOJI_IDS["lock"]
            if EMOJI_IDS.get("cross"):
                cancel_kwargs["icon_custom_emoji_id"] = EMOJI_IDS["cross"]

    return ReplyKeyboardMarkup(
        [
            [KeyboardButton(**btn_kwargs)],
            [KeyboardButton(**cancel_kwargs)],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
        input_field_placeholder="Нажмите «Поделиться контактом» или введите номер (+7...)",
    )


def rebuild_markup_without_icons(markup: Any, strip_style: bool = False) -> Any:
    if isinstance(markup, ReplyKeyboardMarkup):
        is_contact_kb = any(
            getattr(btn, "request_contact", None) is True or getattr(btn, "text", "") == "Поделиться контактом"
            for row in (getattr(markup, "keyboard", None) or [])
            for btn in row
        )
        if is_contact_kb:
            return build_share_contact_reply_kb(with_style_and_icons=False)
        is_chat_kb = any(
            getattr(btn, "request_chat", None) is not None or getattr(btn, "text", "") == "Поделиться чатом"
            for row in (getattr(markup, "keyboard", None) or [])
            for btn in row
        )
        if is_chat_kb:
            return build_select_chat_reply_kb(with_style_and_icons=False)
        return build_select_user_reply_kb(with_style_and_icons=False)
    if not isinstance(markup, InlineKeyboardMarkup):
        return markup
    new_rows: List[List[InlineKeyboardButton]] = []
    for row in markup.inline_keyboard:
        new_row: List[InlineKeyboardButton] = []
        for btn in row:
            style = None if strip_style else (
                getattr(btn, "style", None) or (getattr(btn, "api_kwargs", None) or {}).get("style")
            )
            new_row.append(
                make_btn(
                    text=btn.text,
                    callback_data=btn.callback_data,
                    url=btn.url,
                    style=style,
                    emoji_key=None,
                    with_icon=False,
                )
            )
        new_rows.append(new_row)
    return InlineKeyboardMarkup(new_rows)


async def safe_reply_text(message, text: str, reply_markup: Optional[Any] = None):
    try:
        return await message.reply_text(text, reply_markup=reply_markup)
    except BadRequest as e:
        err = str(e).lower()
        if reply_markup is not None and ("emoji" in err or "icon" in err or "style" in err):
            return await message.reply_text(
                text,
                reply_markup=rebuild_markup_without_icons(reply_markup, strip_style=("style" in err)),
            )
        raise


async def safe_reply_photo(message, photo, caption: str, reply_markup: Optional[Any] = None):
    try:
        return await message.reply_photo(photo=photo, caption=caption, reply_markup=reply_markup)
    except BadRequest as e:
        err = str(e).lower()
        if isinstance(reply_markup, InlineKeyboardMarkup) and ("emoji" in err or "icon" in err or "style" in err):
            if hasattr(photo, "seek"):
                photo.seek(0)
            return await message.reply_photo(
                photo=photo,
                caption=caption,
                reply_markup=rebuild_markup_without_icons(reply_markup, strip_style=("style" in err)),
            )
        raise


async def safe_send_message(
    bot,
    chat_id: int,
    text: str,
    reply_markup: Optional[Any] = None,
    reply_to_message_id: Optional[int] = None,
):
    send_kw: Dict[str, Any] = {"chat_id": chat_id, "text": text, "reply_markup": reply_markup}
    if reply_to_message_id:
        send_kw["reply_to_message_id"] = int(reply_to_message_id)
    try:
        return await bot.send_message(**send_kw)
    except BadRequest as e:
        err = str(e).lower()
        if reply_to_message_id and ("reply" in err or "message to be replied" in err or "not found" in err):
            send_kw.pop("reply_to_message_id", None)
            try:
                return await bot.send_message(**send_kw)
            except BadRequest as e2:
                e = e2
                err = str(e2).lower()
        if reply_markup is not None and ("emoji" in err or "icon" in err or "style" in err):
            send_kw["reply_markup"] = rebuild_markup_without_icons(reply_markup, strip_style=("style" in err))
            return await bot.send_message(**send_kw)
        raise


def _sanitize_table_cell(val: Any, max_len: int = 80) -> str:
    raw = str(val if val is not None else "")
    raw = re.sub(r"\s+", " ", raw).strip()
    if not raw:
        return "-"
    if len(raw) > max_len:
        return raw[: max(1, max_len - 3)] + "..."
    return raw


def build_profile_table_rows(
    status_label: str,
    full_name: str,
    username: str,
    user_id: Optional[int],
    trust_score: int,
    likes: Optional[int] = None,
    dislikes: Optional[int] = None,
    target_is_premium: Optional[bool] = None,
    extra_rows: Optional[List[Tuple[str, str]]] = None,
    extras_list: Optional[List[str]] = None,
    pro_profile: Optional[Dict[str, Any]] = None,
    checks_count: Optional[int] = None,
    volunteer_info: Optional[Dict[str, Any]] = None,
) -> List[Tuple[str, str]]:
    pro_on = bool(pro_profile and pro_profile.get("active"))
    hide_un = bool(pro_on and pro_profile.get("hide_username"))
    hide_rep = bool(pro_on and pro_profile.get("hide_reputation"))
    prefix_str = (pro_profile.get("prefix") or "").strip() if pro_on else ""

    uname_clean = (username or "").strip().lstrip("@")
    if hide_un:
        uname_disp = "Скрыт (PRO)"
    else:
        uname_disp = f"@{uname_clean}" if uname_clean else "Не указан"
        if extras_list:
            alt = [f"@{u.lstrip('@')}" for u in extras_list[:2] if u]
            if alt:
                uname_disp += f" ({', '.join(alt)})"

    name_disp = full_name or uname_disp
    if prefix_str:
        name_disp = f"[{prefix_str}] {name_disp}"

    id_disp = str(user_id) if user_id else "Скрыт (нет в кэше)"
    prem_disp = "Да" if target_is_premium is True else ("Нет" if target_is_premium is False else "Неизвестно")

    rows: List[Tuple[str, str]] = [
        ("Статус", _sanitize_table_cell(status_label, 48)),
        ("Имя", _sanitize_table_cell(name_disp, 48)),
        ("Юзернейм", _sanitize_table_cell(uname_disp, 52)),
        ("Telegram ID", _sanitize_table_cell(id_disp, 32)),
        ("Доверенность", "Скрыта (PRO)" if hide_rep else f"{max(0, min(100, int(trust_score)))} / 100"),
    ]
    if likes is not None and dislikes is not None:
        rows.append(("Оценки", "Скрыты (PRO)" if hide_rep else f"+{int(likes)} / -{int(dislikes)}"))
    rows.append(("Telegram Premium", prem_disp))
    if volunteer_info and volunteer_info.get("is_active"):
        rows.append(("Волонтёрство", f"Участник (занесено: {int(volunteer_info.get('approved_count', 0))})"))
    if extra_rows:
        for k, v in extra_rows:
            if k and v:
                rows.append((_sanitize_table_cell(k, 28), _sanitize_table_cell(v, 70)))
    if checks_count is not None:
        rows.append(("Проверок профиля", str(max(0, int(checks_count)))))
    return rows


def build_profile_table_blocks(
    heading: str,
    rows: List[Tuple[str, str]],
    footer_note: str = "",
) -> Dict[str, Any]:
    """Формирует Bot API 10.1+ RichMessage с нативной таблицей (InputRichBlockTable)."""
    cells: List[List[Dict[str, Any]]] = [
        [
            {"text": "Параметр", "is_header": True},
            {"text": "Данные профиля", "is_header": True},
        ]
    ]
    for k, v in rows:
        cells.append([
            {"text": _sanitize_table_cell(k, 32)},
            {"text": _sanitize_table_cell(v, 96)},
        ])

    blocks: List[Dict[str, Any]] = [
        {"type": "heading", "size": 2, "text": _sanitize_table_cell(heading, 90)},
        {
            "type": "table",
            "is_bordered": True,
            "is_striped": True,
            "is_compact": True,
            "cells": cells,
        },
    ]
    if footer_note:
        blocks.append({"type": "paragraph", "text": _sanitize_table_cell(footer_note, 280)})
    return {"blocks": blocks}


def build_profile_table_html(
    heading: str,
    rows: List[Tuple[str, str]],
    footer_note: str = "",
    use_custom: bool = True,
) -> str:
    """Резервная (и inline-совместимая) таблица с границами в моноширинном блоке <pre>."""
    k_width = 16
    v_width = 24
    lines: List[str] = [
        f"┌{'─' * (k_width + 2)}┬{'─' * (v_width + 2)}┐",
        f"│ {'Параметр':<{k_width}} │ {'Значение':<{v_width}} │",
        f"├{'─' * (k_width + 2)}┼{'─' * (v_width + 2)}┤",
    ]
    for raw_k, raw_v in rows:
        k_txt = _sanitize_table_cell(raw_k, k_width)
        v_txt = _sanitize_table_cell(raw_v, v_width)
        lines.append(f"│ {k_txt:<{k_width}} │ {v_txt:<{v_width}} │")
    lines.append(f"└{'─' * (k_width + 2)}┴{'─' * (v_width + 2)}┘")

    em_chart = render_emoji("chart", use_custom)
    table_pre = f"<pre>{esc(chr(10).join(lines))}</pre>"
    foot_html = f"\n<i>{esc(footer_note)}</i>" if footer_note else ""
    return f"{em_chart} <b><u>{esc(heading)}</u></b>\n{table_pre}{foot_html}"


def _post_send_rich_message_sync(payload: Dict[str, Any]) -> bool:
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendRichMessage"
        resp = requests.post(url, json=payload, timeout=5.0)
        if resp.status_code == 200:
            data = resp.json()
            return bool(isinstance(data, dict) and data.get("ok"))
    except Exception as e:
        logger.debug("sendRichMessage HTTP fallback: %s", e)
    return False


async def send_rich_table_safe(
    bot,
    chat_id: int,
    heading: str,
    rows: List[Tuple[str, str]],
    footer_note: str = "",
    reply_to_message_id: Optional[int] = None,
    use_custom: bool = True,
) -> None:
    """Отправляет нативную таблицу Bot API 10.1 (sendRichMessage), при отказе API - HTML <pre>-таблицу."""
    rich_msg = build_profile_table_blocks(heading, rows, footer_note=footer_note)
    payload: Dict[str, Any] = {
        "chat_id": int(chat_id),
        "rich_message": rich_msg,
    }
    if reply_to_message_id:
        payload["reply_parameters"] = {"message_id": int(reply_to_message_id)}

    sent_native = False
    if BOT_TOKEN:
        sent_native = await asyncio.to_thread(_post_send_rich_message_sync, payload)
    if sent_native:
        return

    fallback_html = build_profile_table_html(heading, rows, footer_note=footer_note, use_custom=use_custom)
    try:
        await safe_send_message(
            bot,
            chat_id=int(chat_id),
            text=fallback_html,
            reply_to_message_id=reply_to_message_id,
        )
    except Exception as e:
        logger.debug("send_rich_table_safe fallback error: %s", e)


async def safe_chat_action(bot, chat_id: Optional[int], action: str = "typing") -> None:
    if not bot or not chat_id:
        return
    try:
        await bot.send_chat_action(chat_id=int(chat_id), action=action)
    except Exception:
        pass


async def animate_status_steps(
    status_msg,
    frames: List[str],
    delay: float = 0.24,
) -> None:
    """Плавная многокадровая анимация статуса без прерывания основного потока при ошибках."""
    if not status_msg or not frames:
        return
    for frame in frames:
        await asyncio.sleep(delay)
        try:
            await status_msg.edit_text(frame)
        except BadRequest as e:
            err_l = str(e).lower()
            if "message is not modified" in err_l:
                continue
            if "emoji" in err_l or "icon" in err_l:
                continue
            break
        except Exception:
            break


async def safe_edit_text(query, text: str, reply_markup: Optional[InlineKeyboardMarkup] = None):
    if query.message and (query.message.photo or query.message.video or query.message.document):
        return await safe_reply_text(query.message, text, reply_markup=reply_markup)
    try:
        return await query.edit_message_text(text=text, reply_markup=reply_markup)
    except BadRequest as e:
        err = str(e).lower()
        if "message is not modified" in err:
            return None
        if "there is no text in the message" in err and query.message:
            return await safe_reply_text(query.message, text, reply_markup=reply_markup)
        if reply_markup and ("emoji" in err or "icon" in err or "style" in err):
            return await query.edit_message_text(
                text=text,
                reply_markup=rebuild_markup_without_icons(reply_markup, strip_style=("style" in err)),
            )
        raise


async def safe_edit_media_photo(query, photo, caption: str, reply_markup: Optional[InlineKeyboardMarkup] = None):
    try:
        media = InputMediaPhoto(media=photo, caption=caption, parse_mode=ParseMode.HTML)
        return await query.edit_message_media(media=media, reply_markup=reply_markup)
    except BadRequest as e:
        err = str(e).lower()
        if "message is not modified" in err:
            return None
        if reply_markup and ("emoji" in err or "icon" in err or "style" in err):
            if hasattr(photo, "seek"):
                photo.seek(0)
            media = InputMediaPhoto(media=photo, caption=caption, parse_mode=ParseMode.HTML)
            return await query.edit_message_media(
                media=media,
                reply_markup=rebuild_markup_without_icons(reply_markup, strip_style=("style" in err)),
            )
        raise


async def safe_edit_reply_markup(query, reply_markup: Optional[InlineKeyboardMarkup] = None):
    try:
        return await query.edit_message_reply_markup(reply_markup=reply_markup)
    except BadRequest as e:
        err = str(e).lower()
        if "message is not modified" in err:
            return None
        if reply_markup and ("emoji" in err or "icon" in err or "style" in err):
            return await query.edit_message_reply_markup(
                reply_markup=rebuild_markup_without_icons(reply_markup, strip_style=("style" in err)),
            )
        raise


async def send_media_album_safe(
    bot,
    chat_id: int,
    media_items: List[Dict[str, str]],
    caption_prefix: str = "",
    reply_markup: Optional[InlineKeyboardMarkup] = None,
) -> List[int]:
    """
    Отправляет прикреплённые фото и видео доказательства ВМЕСТЕ (альбомом send_media_group)
    пачками до 10 файлов (ограничение Telegram Bot API).
    """
    valid_items = [
        item for item in (media_items or [])
        if item.get("file_id") and item.get("type") in ("photo", "video")
    ]
    if not valid_items:
        return []

    sent_ids: List[int] = []
    chunks = [valid_items[i:i + 10] for i in range(0, len(valid_items), 10)]
    total_chunks = len(chunks)

    for chunk_idx, chunk in enumerate(chunks, start=1):
        chunk_cap = caption_prefix
        if chunk_cap and total_chunks > 1:
            chunk_cap = f"{caption_prefix} <code>(часть {chunk_idx}/{total_chunks})</code>"

        if len(chunk) == 1:
            item = chunk[0]
            single_rm = reply_markup if (total_chunks == 1) else None
            try:
                if item["type"] == "photo":
                    m = await bot.send_photo(
                        chat_id=chat_id,
                        photo=item["file_id"],
                        caption=chunk_cap or None,
                        parse_mode=ParseMode.HTML,
                        reply_markup=single_rm,
                    )
                else:
                    m = await bot.send_video(
                        chat_id=chat_id,
                        video=item["file_id"],
                        caption=chunk_cap or None,
                        parse_mode=ParseMode.HTML,
                        reply_markup=single_rm,
                    )
                sent_ids.append(m.message_id)
            except BadRequest as e:
                err_l = str(e).lower()
                if single_rm is not None and ("emoji" in err_l or "icon" in err_l or "style" in err_l):
                    try:
                        clean_rm = rebuild_markup_without_icons(single_rm, strip_style=("style" in err_l))
                        if item["type"] == "photo":
                            m = await bot.send_photo(
                                chat_id=chat_id,
                                photo=item["file_id"],
                                caption=chunk_cap or None,
                                parse_mode=ParseMode.HTML,
                                reply_markup=clean_rm,
                            )
                        else:
                            m = await bot.send_video(
                                chat_id=chat_id,
                                video=item["file_id"],
                                caption=chunk_cap or None,
                                parse_mode=ParseMode.HTML,
                                reply_markup=clean_rm,
                            )
                        sent_ids.append(m.message_id)
                        continue
                    except Exception as inner_e:
                        logger.warning("Фолбэк одиночного медиа не удался в %s: %s", chat_id, inner_e)
                else:
                    logger.warning("Ошибка одиночной отправки медиа в %s: %s", chat_id, e)
            except Exception as e:
                logger.warning("Ошибка одиночной отправки медиа в %s: %s", chat_id, e)
            continue

        group_media = []
        for idx, item in enumerate(chunk):
            cap = chunk_cap if idx == 0 and chunk_cap else None
            if item["type"] == "photo":
                group_media.append(
                    InputMediaPhoto(media=item["file_id"], caption=cap, parse_mode=ParseMode.HTML)
                )
            else:
                group_media.append(
                    InputMediaVideo(media=item["file_id"], caption=cap, parse_mode=ParseMode.HTML)
                )

        try:
            msgs = await bot.send_media_group(chat_id=chat_id, media=group_media)
            sent_ids.extend(m.message_id for m in msgs)
        except Exception as e:
            logger.warning("Ошибка send_media_group в %s (%s), пробую поштучный фолбэк", chat_id, e)
            for idx, item in enumerate(chunk):
                cap = chunk_cap if idx == 0 and chunk_cap else None
                try:
                    if item["type"] == "photo":
                        m = await bot.send_photo(
                            chat_id=chat_id,
                            photo=item["file_id"],
                            caption=cap,
                            parse_mode=ParseMode.HTML,
                        )
                    else:
                        m = await bot.send_video(
                            chat_id=chat_id,
                            video=item["file_id"],
                            caption=cap,
                            parse_mode=ParseMode.HTML,
                        )
                    sent_ids.append(m.message_id)
                except Exception as inner_e:
                    logger.warning("Фолбэк медиа не удался: %s", inner_e)

    return sent_ids


# =====================================================================
# HTML-ЭКРАНИРОВАНИЕ, ЦИТАТЫ И ЗАГРУЗКА ШРИФТОВ
# =====================================================================
def esc(text: Optional[str]) -> str:
    return html.escape(str(text or ""), quote=False)


def esc_attr(text: Optional[str]) -> str:
    return html.escape(str(text or ""), quote=True)


def clip_text(text: Optional[str], max_len: int) -> str:
    raw = str(text or "").strip()
    if len(raw) <= max_len:
        return raw
    return raw[: max(1, max_len - 1)].rstrip() + "…"


def quote_block(content: str, expandable: bool = False) -> str:
    if expandable:
        return f"<blockquote expandable>{content}</blockquote>"
    return f"<blockquote>{content}</blockquote>"


FONT_REGULAR_PATH = FONTS_DIR / "NotoSans-Regular.ttf"
FONT_BOLD_PATH = FONTS_DIR / "NotoSans-Bold.ttf"

SYSTEM_BOLD_CANDIDATES = [
    str(FONT_BOLD_PATH),
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]

SYSTEM_REGULAR_CANDIDATES = [
    str(FONT_REGULAR_PATH),
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
]


def _is_valid_ttf(data: bytes) -> bool:
    return len(data) > 4096 and data[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"ttcf")


def ensure_fonts_exist() -> None:
    downloads = [
        (
            FONT_REGULAR_PATH,
            "https://github.com/googlefonts/noto-fonts/raw/main/hinted/ttf/NotoSans/NotoSans-Regular.ttf",
        ),
        (
            FONT_BOLD_PATH,
            "https://github.com/googlefonts/noto-fonts/raw/main/hinted/ttf/NotoSans/NotoSans-Bold.ttf",
        ),
    ]
    for path, url in downloads:
        if path.exists() and _is_valid_ttf(path.read_bytes()):
            continue
        try:
            r = requests.get(url, timeout=12)
            if r.status_code == 200 and _is_valid_ttf(r.content):
                path.write_bytes(r.content)
        except Exception as e:
            logger.debug("Не удалось скачать шрифт %s: %s", path.name, e)


ensure_fonts_exist()


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = SYSTEM_BOLD_CANDIDATES if bold else SYSTEM_REGULAR_CANDIDATES
    for path_str in candidates:
        p = Path(path_str)
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def strip_all_emojis_for_image(
    text: Optional[str],
    fallback_username: Optional[str] = None,
    fallback_id: Optional[int] = None,
) -> str:
    emoji_pattern = re.compile(
        "["
        "\U00010000-\U0010FFFF"
        "\u200d"
        "\ufe0f"
        "\ufe0e"
        "\u2600-\u27bf"
        "\u2300-\u23ff"
        "\u2b50"
        "\u2b06"
        "\u2190-\u21ff"
        "\u2934-\u2935"
        "\u3297"
        "\u3299"
        "\u3030"
        "\u00a9"
        "\u00ae"
        "]+",
        flags=re.UNICODE,
    )

    def _clean(raw: str) -> str:
        cleaned = emoji_pattern.sub("", raw)
        res = []
        for char in unicodedata.normalize("NFKC", cleaned):
            cat = unicodedata.category(char)
            if cat in ("So", "Cn", "Co", "Sk", "Cs", "Cf"):
                continue
            code = ord(char)
            if (
                0x0020 <= code <= 0x024F
                or 0x0400 <= code <= 0x04FF
                or char in ("_", "-", ".", "@", "#", " ", "№", ":", "/", "(", ")", "!", "?", ",", "+", "•")
            ):
                res.append(char)
        return re.sub(r"\s+", " ", "".join(res)).strip()

    if text:
        cleaned_main = _clean(str(text))
        if cleaned_main and cleaned_main.lower() not in {"unknown", "none", "null"}:
            return cleaned_main

    if fallback_username:
        uname_clean = _clean(str(fallback_username).lstrip("@"))
        if uname_clean:
            return f"@{uname_clean}"

    if fallback_id is not None:
        return f"ID {fallback_id}"

    return "User"


def fit_text_width(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> str:
    if not text:
        return ""
    if draw.textbbox((0, 0), text, font=font)[2] <= max_width:
        return text
    trimmed = text
    while len(trimmed) > 2 and draw.textbbox((0, 0), trimmed + "...", font=font)[2] > max_width:
        trimmed = trimmed[:-1]
    return trimmed.rstrip() + "..."


def wrap_text_for_image(draw: ImageDraw.ImageDraw, text: str, font, max_width: int, max_lines: int = 2) -> List[str]:
    words = text.split()
    if not words:
        return ["Не указано"]

    lines: List[str] = []
    current_line = ""

    for word in words:
        test_line = f"{current_line} {word}".strip()
        bbox = draw.textbbox((0, 0), test_line, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            current_line = test_line
        else:
            if current_line:
                lines.append(current_line)
                current_line = word
            else:
                lines.append(fit_text_width(draw, word, font, max_width))
                current_line = ""

            if len(lines) >= max_lines:
                break

    if current_line and len(lines) < max_lines:
        lines.append(current_line)

    if len(lines) == max_lines:
        joined = " ".join(lines)
        if len(joined) < len(" ".join(words)):
            lines[-1] = fit_text_width(draw, lines[-1], font, max_width)

    return lines


# =====================================================================
# НАСТОЯЩЕЕ ЖИДКОЕ СТЕКЛО (APPLE LIQUID GLASS ENGINE) И ЧИСТЫЕ КАРТОЧКИ
# =====================================================================
def make_smooth_rounded_mask(width: int, height: int, radius: int) -> Image.Image:
    scale = 2
    big = Image.new("L", (width * scale, height * scale), 0)
    bdraw = ImageDraw.Draw(big)
    bdraw.rounded_rectangle(
        [0, 0, width * scale - 1, height * scale - 1],
        radius=radius * scale,
        fill=255,
    )
    return big.resize((width, height), Image.Resampling.LANCZOS)


def _parse_hex_rgb_triplet(hex_str: str) -> Optional[Tuple[Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int]]]:
    s = (hex_str or "").strip().lstrip("#")
    if len(s) == 3 and all(c in "0123456789abcdefABCDEF" for c in s):
        s = "".join(c * 2 for c in s)
    if len(s) != 6 or not all(c in "0123456789abcdefABCDEF" for c in s):
        return None
    r, g, b = int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
    base_rgb = (max(8, int(r * 0.48)), max(8, int(g * 0.48)), max(8, int(b * 0.48)))
    highlight_rgb = (min(255, int(r * 0.92 + 32)), min(255, int(g * 0.92 + 32)), min(255, int(b * 0.92 + 32)))
    deep_rgb = (max(5, int(r * 0.24)), max(5, int(g * 0.24)), max(5, int(b * 0.24)))
    return base_rgb, highlight_rgb, deep_rgb


async def _resolve_pro_card_backdrop(
    width: int,
    height: int,
    pro_profile: Optional[Dict[str, Any]],
    bot=None,
) -> Optional[Image.Image]:
    if not pro_profile or not pro_profile.get("active"):
        return None
    bg_type = (pro_profile.get("bg_type") or "none").lower()
    bg_value = (pro_profile.get("bg_value") or "").strip()
    if bg_type == "none" or not bg_value:
        return None

    if bg_type == "color":
        preset = PRO_BG_PRESETS.get(bg_value.lower())
        if preset:
            _, b_rgb, h_rgb, d_rgb = preset
            return make_calm_tonal_backdrop(width, height, b_rgb, h_rgb, d_rgb)
        triplet = _parse_hex_rgb_triplet(bg_value)
        if triplet:
            return make_calm_tonal_backdrop(width, height, *triplet)
        return None

    if bg_type == "image":
        uid = int(pro_profile.get("user_id") or 0)
        raw_bytes: Optional[bytes] = None
        cache_path = PRO_BG_CACHE_DIR / f"pro_bg_{uid}.bin"
        if uid and cache_path.exists():
            try:
                raw_bytes = cache_path.read_bytes()
            except Exception:
                raw_bytes = None
        if not raw_bytes and bot is not None and bg_value:
            try:
                tg_file = await bot.get_file(bg_value)
                buf = io.BytesIO()
                await tg_file.download_to_memory(out=buf)
                raw_bytes = buf.getvalue()
                if uid and raw_bytes:
                    try:
                        cache_path.write_bytes(raw_bytes)
                    except Exception:
                        pass
            except Exception as e:
                logger.debug("Не удалось скачать фон PRO (%s): %s", bg_value, e)
                raw_bytes = None
        if raw_bytes:
            try:
                src = Image.open(io.BytesIO(raw_bytes)).convert("RGBA")
                fitted = ImageOps.fit(src, (width, height), method=Image.Resampling.LANCZOS)
                shade = Image.new("RGBA", (width, height), (10, 14, 24, 96))
                return Image.alpha_composite(fitted, shade)
            except Exception as e:
                logger.debug("Ошибка рендера кастомного фона PRO: %s", e)
    return None


def make_calm_tonal_backdrop(
    width: int,
    height: int,
    base_rgb: Tuple[int, int, int],
    highlight_rgb: Tuple[int, int, int],
    deep_rgb: Tuple[int, int, int],
) -> Image.Image:
    """
    Чистый тональный фон с мягкими световыми волнами и гладкими диагональными лентами света,
    создающими объёмное оптическое преломление под скруглённым жидким стеклом без визуального шума.
    """
    img = Image.new("RGBA", (width, height), (*base_rgb, 255))

    grad = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(grad)
    for y in range(height):
        t = y / max(1, height - 1)
        r = int(base_rgb[0] * (1 - t) + deep_rgb[0] * t)
        g = int(base_rgb[1] * (1 - t) + deep_rgb[1] * t)
        b = int(base_rgb[2] * (1 - t) + deep_rgb[2] * t)
        g_draw.line([(0, y), (width, y)], fill=(r, g, b, 255))
    img = Image.alpha_composite(img, grad)

    # Основные мягкие световые волны в единой палитре
    light_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    l_draw = ImageDraw.Draw(light_layer)
    l_draw.ellipse(
        [-int(width * 0.14), -int(height * 0.38), int(width * 0.58), int(height * 0.84)],
        fill=(*highlight_rgb, 156),
    )
    l_draw.ellipse(
        [int(width * 0.44), int(height * 0.18), int(width * 1.14), int(height * 1.30)],
        fill=(*highlight_rgb, 126),
    )
    l_draw.ellipse(
        [int(width * 0.22), -int(height * 0.45), int(width * 0.86), int(height * 0.48)],
        fill=(*highlight_rgb, 78),
    )
    light_layer = light_layer.filter(ImageFilter.GaussianBlur(58))
    img = Image.alpha_composite(img, light_layer)

    # Чистые диагональные световые полосы и мягкие изгибы для выразительной рефракции
    stripes_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(stripes_layer)
    s_draw.polygon(
        [
            (-int(width * 0.04), int(height * 0.96)),
            (int(width * 0.30), 0),
            (int(width * 0.48), 0),
            (int(width * 0.14), height),
        ],
        fill=(*highlight_rgb, 64),
    )
    s_draw.polygon(
        [
            (int(width * 0.56), height),
            (int(width * 0.84), 0),
            (int(width * 0.96), 0),
            (int(width * 0.68), height),
        ],
        fill=(*highlight_rgb, 52),
    )
    s_draw.polygon(
        [
            (int(width * 0.36), height),
            (int(width * 0.62), 0),
            (int(width * 0.67), 0),
            (int(width * 0.41), height),
        ],
        fill=(255, 255, 255, 20),
    )
    stripes_layer = stripes_layer.filter(ImageFilter.GaussianBlur(24))
    img = Image.alpha_composite(img, stripes_layer)
    return img


def _refract_glass_lens(
    base_img: Image.Image,
    box: Tuple[int, int, int, int],
    refract_px: int = 12,
) -> Image.Image:
    """
    Оптическое преломление изогнутых краёв толстого жидкого стекла (5x5 MESH-линза).
    """
    x1, y1, x2, y2 = box
    w, h = x2 - x1, y2 - y1
    bw, bh = base_img.size

    pad = min(24, max(8, refract_px + 6))
    cx1 = max(0, x1 - pad)
    cy1 = max(0, y1 - pad)
    cx2 = min(bw, x2 + pad)
    cy2 = min(bh, y2 + pad)

    src = base_img.crop((cx1, cy1, cx2, cy2))
    ox = x1 - cx1
    oy = y1 - cy1

    ex1 = max(4, min(int(w * 0.09), 28))
    ex2 = max(ex1 + 4, min(int(w * 0.23), 76))
    ey1 = max(4, min(int(h * 0.11), 28))
    ey2 = max(ey1 + 4, min(int(h * 0.26), 72))

    if w <= ex2 * 2 + 8 or h <= ey2 * 2 + 8:
        return base_img.crop((x1, y1, x2, y2))

    rx = min(refract_px, pad, ex1 - 1)
    ry = min(refract_px, pad, ey1 - 1)

    dst_xs = [0, ex1, ex2, w - ex2, w - ex1, w]
    dst_ys = [0, ey1, ey2, h - ey2, h - ey1, h]

    src_xs = [ox - rx, ox + int(ex1 * 0.62), ox + ex2, ox + w - ex2, ox + w - int(ex1 * 0.62), ox + w + rx]
    src_ys = [oy - ry, oy + int(ey1 * 0.62), oy + ey2, oy + h - ey2, oy + h - int(ey1 * 0.62), oy + h + ry]

    mesh = []
    for row in range(5):
        for col in range(5):
            target_bbox = (dst_xs[col], dst_ys[row], dst_xs[col + 1], dst_ys[row + 1])
            nw = (src_xs[col], src_ys[row])
            sw = (src_xs[col], src_ys[row + 1])
            se = (src_xs[col + 1], src_ys[row + 1])
            ne = (src_xs[col + 1], src_ys[row])
            source_quad = (nw[0], nw[1], sw[0], sw[1], se[0], se[1], ne[0], ne[1])
            mesh.append((target_bbox, source_quad))

    return src.transform((w, h), Image.Transform.MESH, mesh, resample=Image.Resampling.BICUBIC)


def draw_liquid_glass_panel(
    base_img: Image.Image,
    box: Tuple[int, int, int, int],
    radius: int = 48,
    tint_color: Tuple[int, int, int, int] = (255, 255, 255, 22),
    border_highlight: Tuple[int, int, int, int] = (255, 255, 255, 0),
    border_shadow: Tuple[int, int, int, int] = (255, 255, 255, 0),
    blur_radius: int = 18,
    refract_px: int = 13,
) -> None:
    """
    Объёмное скруглённое жидкое стекло (Liquid Glass) с плавными преломлениями,
    внутренними световыми лентами, мягким мениском и деликатным оптическим бликом по контуру.
    """
    _ = border_highlight, border_shadow
    x1, y1, x2, y2 = box
    w, h = x2 - x1, y2 - y1
    if w <= 10 or h <= 10:
        return

    # 1. Мягкая парящая глубина и контактная тень
    shadow_pad = 36
    shadow_layer = Image.new("RGBA", (w + shadow_pad * 2, h + shadow_pad * 2), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(shadow_layer)
    s_draw.rounded_rectangle(
        [shadow_pad, shadow_pad + 12, shadow_pad + w - 1, shadow_pad + h + 11],
        radius=radius,
        fill=(0, 0, 0, 96),
    )
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(22))
    base_img.alpha_composite(shadow_layer, (x1 - shadow_pad, y1 - shadow_pad))

    # 2. Преломление + матовое размытие + подъём цветности
    refracted = _refract_glass_lens(base_img, box, refract_px=refract_px)
    frosted = refracted.filter(ImageFilter.GaussianBlur(blur_radius))
    frosted = ImageEnhance.Color(frosted).enhance(1.24)
    frosted = ImageEnhance.Brightness(frosted).enhance(1.11)

    tint_overlay = Image.new("RGBA", (w, h), tint_color)
    glass_body = Image.alpha_composite(frosted, tint_overlay)

    # 3. Внутренние оптические блики (верхний мениск, двойные диагональные полосы, нижняя каустика)
    optics = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    o_draw = ImageDraw.Draw(optics)

    meniscus_h = max(1, int(h * 0.44))
    for row in range(meniscus_h):
        t = 1.0 - (row / meniscus_h)
        alpha = int(46 * (t ** 2.2))
        if alpha > 0:
            o_draw.line([(0, row), (w, row)], fill=(255, 255, 255, alpha))

    o_draw.polygon(
        [
            (int(w * 0.04), 0),
            (int(w * 0.24), 0),
            (int(w * 0.03), h),
            (-int(w * 0.09), h),
        ],
        fill=(255, 255, 255, 24),
    )
    o_draw.polygon(
        [
            (int(w * 0.64), 0),
            (int(w * 0.74), 0),
            (int(w * 0.52), h),
            (int(w * 0.42), h),
        ],
        fill=(255, 255, 255, 14),
    )

    caustic_h = max(1, int(h * 0.18))
    for idx in range(caustic_h):
        t = idx / max(1, caustic_h - 1)
        alpha = int(22 * (t ** 2.0))
        if alpha > 0:
            y_pos = h - caustic_h + idx
            o_draw.line([(0, y_pos), (w, y_pos)], fill=(255, 255, 255, alpha))

    optics = optics.filter(ImageFilter.GaussianBlur(11))
    glass_body = Image.alpha_composite(glass_body, optics)

    # 4. Деликатный мягкий скруглённый блик фаски сверху (без жёстких линий)
    rim_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    r_draw = ImageDraw.Draw(rim_layer)
    r_draw.rounded_rectangle(
        [1, 1, w - 2, h - 2],
        radius=max(8, radius - 1),
        outline=(255, 255, 255, 58),
        width=2,
    )
    rim_layer = rim_layer.filter(ImageFilter.GaussianBlur(1.4))
    rim_fade = Image.new("L", (w, h), 0)
    rf_draw = ImageDraw.Draw(rim_fade)
    for row in range(h):
        t = 1.0 - (row / max(1, h - 1))
        a = int(215 * (t ** 1.35) + 40)
        rf_draw.line([(0, row), (w, row)], fill=min(255, max(0, a)))
    rim_r, rim_g, rim_b, rim_a = rim_layer.split()
    rim_a = ImageChops.multiply(rim_a, rim_fade)
    rim_layer = Image.merge("RGBA", (rim_r, rim_g, rim_b, rim_a))
    glass_body = Image.alpha_composite(glass_body, rim_layer)

    mask = make_smooth_rounded_mask(w, h, radius)
    base_img.paste(glass_body, (x1, y1), mask)


def draw_glass_accent_block(
    base_img: Image.Image,
    box: Tuple[int, int, int, int],
    radius: int = 34,
    fill_rgba: Tuple[int, int, int, int] = (255, 255, 255, 22),
    top_highlight_alpha: int = 24,
) -> None:
    """Вложенный скруглённый полупрозрачный блок внутри стеклянной панели для аккуратного зонирования."""
    x1, y1, x2, y2 = box
    w, h = x2 - x1, y2 - y1
    if w <= 12 or h <= 12:
        return
    sub = Image.new("RGBA", (w, h), fill_rgba)
    s_draw = ImageDraw.Draw(sub)
    top_h = max(2, int(h * 0.42))
    for row in range(top_h):
        t = 1.0 - (row / top_h)
        al = int(top_highlight_alpha * (t ** 2.0))
        if al > 0:
            s_draw.line([(0, row), (w, row)], fill=(255, 255, 255, al))
    mask = make_smooth_rounded_mask(w, h, radius)
    sub_r, sub_g, sub_b, sub_a = sub.split()
    sub_a = ImageChops.multiply(sub_a, mask)
    sub = Image.merge("RGBA", (sub_r, sub_g, sub_b, sub_a))
    base_img.alpha_composite(sub, (x1, y1))


def make_default_avatar(size: int = 208, text: str = "USER", theme: str = "unverified") -> Image.Image:
    palettes = {
        "scammer": ((118, 36, 48, 255), "SC"),
        "suspicious": ((142, 82, 24, 255), "SP"),
        "guarantor": ((28, 96, 66, 255), "GR"),
        "verified": ((22, 88, 98, 255), "VR"),
        "vouched": ((26, 82, 118, 255), "VC"),
        "unverified": ((34, 68, 128, 255), "ID"),
    }
    bg_col, default_init = palettes.get(theme, palettes["unverified"])

    img = Image.new("RGBA", (size, size), bg_col)
    draw = ImageDraw.Draw(img)

    clean_txt = strip_all_emojis_for_image(text).lstrip("@").strip()
    initials = clean_txt[:2].upper() if clean_txt else default_init
    font = load_font(int(size * 0.36), bold=True)
    draw.text((size // 2, size // 2), initials, font=font, fill=(255, 255, 255, 255), anchor="mm")
    return img


def _prepare_avatar(
    avatar_bytes: Optional[bytes],
    size: int,
    fallback_name: str,
    theme: str,
) -> Image.Image:
    if avatar_bytes:
        try:
            loaded = Image.open(io.BytesIO(avatar_bytes)).convert("RGBA")
            return ImageOps.fit(loaded, (size, size), method=Image.Resampling.LANCZOS)
        except Exception:
            pass
    return make_default_avatar(size, fallback_name, theme=theme)


def _paste_avatar_with_glass_bezel(
    img: Image.Image,
    av_img: Image.Image,
    pos: Tuple[int, int],
    radius: int,
    border_color: Optional[Tuple[int, int, int, int]] = None,
) -> None:
    _ = border_color
    x, y = pos
    w, h = av_img.size

    # Мягкая тень и полупрозрачная стеклянная подушка под скруглённым аватаром
    sh = Image.new("RGBA", (w + 32, h + 32), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.rounded_rectangle([14, 18, 14 + w + 3, 18 + h + 3], radius=radius + 4, fill=(0, 0, 0, 98))
    sh = sh.filter(ImageFilter.GaussianBlur(12))
    img.alpha_composite(sh, (x - 16, y - 16))

    bezel_pad = 6
    draw_glass_accent_block(
        img,
        (x - bezel_pad, y - bezel_pad, x + w + bezel_pad, y + h + bezel_pad),
        radius=radius + bezel_pad,
        fill_rgba=(255, 255, 255, 34),
        top_highlight_alpha=36,
    )

    mask = make_smooth_rounded_mask(w, h, radius)
    img.paste(av_img, (x, y), mask)


async def generate_main_menu_card_image() -> io.BytesIO:
    """
    Чистая скруглённая Liquid Glass карточка главного меню с многослойным оптическим объёмом.
    """
    WIDTH, HEIGHT = 1000, 340
    img = make_calm_tonal_backdrop(
        WIDTH,
        HEIGHT,
        base_rgb=(20, 33, 58),
        highlight_rgb=(74, 114, 184),
        deep_rgb=(12, 20, 38),
    )

    draw_liquid_glass_panel(
        img,
        (48, 36, WIDTH - 48, HEIGHT - 36),
        radius=52,
        tint_color=(165, 202, 255, 22),
        blur_radius=19,
        refract_px=13,
    )
    draw_glass_accent_block(
        img,
        (165, 72, WIDTH - 165, HEIGHT - 72),
        radius=42,
        fill_rgba=(255, 255, 255, 16),
        top_highlight_alpha=24,
    )

    draw = ImageDraw.Draw(img)
    draw.text((WIDTH // 2, 140), BOT_NAME, font=load_font(64, bold=True), fill=(255, 255, 255), anchor="mm")
    draw.text((WIDTH // 2, 218), "Антискам-бот", font=load_font(28, bold=False), fill=(235, 243, 255), anchor="mm")

    bio = io.BytesIO()
    img.convert("RGB").save(bio, "PNG")
    bio.name = "main_menu.png"
    bio.seek(0)
    return bio


async def generate_unverified_card_image(
    target_user_id: Optional[int],
    username: str,
    full_name: str,
    avatar_bytes: Optional[bytes] = None,
    trust_score: int = 50,
    vouch_info: Optional[Dict[str, Any]] = None,
    pro_profile: Optional[Dict[str, Any]] = None,
    bot=None,
) -> io.BytesIO:
    """
    Liquid Glass карточка «НЕПРОВЕРЕННЫЙ» (синяя) или «РУЧЕНИК» (бирюзовая, от личного гаранта)
    с поддержкой кастомного фона и настроек приватности PRO.
    """
    WIDTH, HEIGHT = 1000, 380
    is_vouched = bool(vouch_info)
    theme_key = "vouched" if is_vouched else "unverified"
    tint_c = (96, 198, 232, 24) if is_vouched else (110, 168, 250, 24)

    custom_bg = await _resolve_pro_card_backdrop(WIDTH, HEIGHT, pro_profile, bot=bot)
    if custom_bg is not None:
        img = custom_bg
    elif is_vouched:
        img = make_calm_tonal_backdrop(
            WIDTH,
            HEIGHT,
            base_rgb=(16, 56, 78),
            highlight_rgb=(46, 138, 178),
            deep_rgb=(10, 34, 52),
        )
    else:
        img = make_calm_tonal_backdrop(
            WIDTH,
            HEIGHT,
            base_rgb=(18, 42, 86),
            highlight_rgb=(58, 118, 202),
            deep_rgb=(11, 26, 56),
        )

    draw_liquid_glass_panel(
        img,
        (36, 30, WIDTH - 36, HEIGHT - 30),
        radius=48,
        tint_color=tint_c,
        blur_radius=18,
        refract_px=13,
    )
    draw_glass_accent_block(
        img,
        (300, 58, WIDTH - 64, HEIGHT - 58),
        radius=36,
        fill_rgba=(255, 255, 255, 16),
        top_highlight_alpha=22,
    )

    pro_on = bool(pro_profile and pro_profile.get("active"))
    hide_un = bool(pro_on and pro_profile.get("hide_username"))
    hide_rep = bool(pro_on and pro_profile.get("hide_reputation"))
    prefix_str = (pro_profile.get("prefix") or "").strip() if pro_on else ""

    av_size = 208
    clean_name = strip_all_emojis_for_image(full_name, fallback_username=username, fallback_id=target_user_id)
    if prefix_str:
        clean_name = f"[{strip_all_emojis_for_image(prefix_str)}] {clean_name}"
    av_img = _prepare_avatar(avatar_bytes, av_size, clean_name, theme=theme_key)
    _paste_avatar_with_glass_bezel(img, av_img, (68, 86), radius=42)

    draw = ImageDraw.Draw(img)
    text_x = 328
    pro_badge = "  •  PRO" if pro_on else ""
    header_lbl = ("РУЧЕНИК  •  ОТ ГАРАНТА" if is_vouched else "НЕПРОВЕРЕННЫЙ") + pro_badge
    draw.text((text_x, 82), header_lbl, font=load_font(36, bold=True), fill=(255, 255, 255))

    name_font = load_font(35, bold=True)
    draw.text((text_x, 144), fit_text_width(draw, clean_name, name_font, 580), font=name_font, fill=(255, 255, 255))

    uname_disp = "Ник скрыт (PRO)" if hide_un else (f"@{username.lstrip('@')}" if username else "Нет username")
    id_disp = f"ID: {target_user_id}" if target_user_id else "ID: Неизвестен"
    meta_font = load_font(24, bold=True)
    draw.text((text_x, 200), fit_text_width(draw, f"{uname_disp}  •  {id_disp}", meta_font, 580), font=meta_font, fill=(235, 243, 255))

    trust_part = "Доверенность: Скрыта (PRO)" if hide_rep else f"Доверенность: {trust_score}/100"
    if is_vouched and vouch_info:
        lim_clean = strip_all_emojis_for_image(str(vouch_info.get("limit_text") or "Личное ручение"))
        sub_txt = f"{lim_clean}  •  {trust_part}"
    else:
        sub_txt = f"Нет в базе  •  {trust_part}"
    draw.text((text_x, 262), fit_text_width(draw, sub_txt, load_font(22, bold=False), 580), font=load_font(22, bold=False), fill=(230, 240, 255))

    bio = io.BytesIO()
    img.convert("RGB").save(bio, "PNG")
    bio.name = f"{theme_key}_{target_user_id or 'card'}.png"
    bio.seek(0)
    return bio


async def generate_scammer_card_image(
    target_user_id: Optional[int],
    username: str,
    full_name: str,
    reason: str,
    damage: str,
    added_at: str,
    case_id: int,
    avatar_bytes: Optional[bytes] = None,
    entry_type: str = "scammer",
    trust_score: Optional[int] = None,
    pro_profile: Optional[Dict[str, Any]] = None,
    bot=None,
) -> io.BytesIO:
    """
    Красная Liquid Glass карточка «СКАМЕР» или янтарная «ПОДОЗРИТЕЛЬНЫЙ».
    """
    WIDTH, HEIGHT = 1000, 410
    is_susp = (entry_type == "suspicious")
    theme_key = "suspicious" if is_susp else "scammer"
    tint_c = (242, 166, 74, 24) if is_susp else (224, 92, 108, 22)
    title_txt = f"ПОДОЗРИТЕЛЬНЫЙ  •  #{case_id}" if is_susp else f"СКАМЕР  •  #{case_id}"

    custom_bg = await _resolve_pro_card_backdrop(WIDTH, HEIGHT, pro_profile, bot=bot)
    if custom_bg is not None:
        img = custom_bg
    elif is_susp:
        img = make_calm_tonal_backdrop(
            WIDTH,
            HEIGHT,
            base_rgb=(82, 48, 16),
            highlight_rgb=(176, 108, 34),
            deep_rgb=(48, 28, 10),
        )
    else:
        img = make_calm_tonal_backdrop(
            WIDTH,
            HEIGHT,
            base_rgb=(74, 21, 30),
            highlight_rgb=(162, 50, 68),
            deep_rgb=(44, 12, 19),
        )

    draw_liquid_glass_panel(
        img,
        (36, 30, WIDTH - 36, HEIGHT - 30),
        radius=48,
        tint_color=tint_c,
        blur_radius=18,
        refract_px=13,
    )
    draw_glass_accent_block(
        img,
        (300, 52, WIDTH - 64, HEIGHT - 52),
        radius=36,
        fill_rgba=(255, 255, 255, 16),
        top_highlight_alpha=22,
    )

    pro_on = bool(pro_profile and pro_profile.get("active"))
    hide_un = bool(pro_on and pro_profile.get("hide_username"))
    hide_rep = bool(pro_on and pro_profile.get("hide_reputation"))
    prefix_str = (pro_profile.get("prefix") or "").strip() if pro_on else ""

    av_size = 208
    clean_name = strip_all_emojis_for_image(full_name, fallback_username=username, fallback_id=target_user_id)
    if prefix_str:
        clean_name = f"[{strip_all_emojis_for_image(prefix_str)}] {clean_name}"
    av_img = _prepare_avatar(avatar_bytes, av_size, clean_name, theme=theme_key)
    _paste_avatar_with_glass_bezel(img, av_img, (68, 101), radius=42)

    draw = ImageDraw.Draw(img)
    text_x = 328
    draw.text((text_x, 70), title_txt, font=load_font(36, bold=True), fill=(255, 255, 255))

    name_font = load_font(35, bold=True)
    draw.text((text_x, 128), fit_text_width(draw, clean_name, name_font, 580), font=name_font, fill=(255, 255, 255))

    uname_disp = "Ник скрыт (PRO)" if hide_un else (f"@{username.lstrip('@')}" if username else "Нет username")
    id_disp = f"ID: {target_user_id}" if target_user_id else "ID: Неизвестен"
    meta_font = load_font(23, bold=True)
    draw.text((text_x, 182), fit_text_width(draw, f"{uname_disp}  •  {id_disp}", meta_font, 580), font=meta_font, fill=(248, 236, 238))

    dmg_font = load_font(23, bold=True)
    if is_susp:
        sc_disp = "Доверенность: Скрыта (PRO)" if hide_rep else f"Доверенность: {trust_score if trust_score is not None else 0}/100"
        draw.text((text_x, 234), fit_text_width(draw, f"Статус: Подозрительный  •  {sc_disp}", dmg_font, 580), font=dmg_font, fill=(255, 255, 255))
        clean_reason = strip_all_emojis_for_image(reason or "Подозрительная активность (осторожность при сделках)")
    else:
        clean_damage = strip_all_emojis_for_image(damage or "Подтверждённый скам")
        draw.text((text_x, 234), fit_text_width(draw, f"Ущерб: {clean_damage}", dmg_font, 580), font=dmg_font, fill=(255, 255, 255))
        clean_reason = strip_all_emojis_for_image(reason or "Мошенничество при сделке")

    body_font = load_font(21, bold=False)
    reason_lines = wrap_text_for_image(draw, clean_reason, body_font, max_width=580, max_lines=2)
    for idx, line in enumerate(reason_lines):
        draw.text((text_x, 276 + idx * 30), line, font=body_font, fill=(248, 238, 240))

    bio = io.BytesIO()
    img.convert("RGB").save(bio, "PNG")
    bio.name = f"{theme_key}_{target_user_id or 'card'}.png"
    bio.seek(0)
    return bio


async def generate_guarantor_card_image(
    target_user_id: Optional[int],
    username: str,
    full_name: str,
    note: str,
    added_at: str,
    guar_id: int,
    avatar_bytes: Optional[bytes] = None,
    role_type: str = "guarantor",
    pro_profile: Optional[Dict[str, Any]] = None,
    bot=None,
) -> io.BytesIO:
    """
    Зелёная Liquid Glass карточка «ГАРАНТ» или изумрудно-бирюзовая «ПРОВЕРЕННЫЙ».
    """
    WIDTH, HEIGHT = 1000, 380
    is_ver = (role_type == "verified")
    theme_key = "verified" if is_ver else "guarantor"
    tint_c = (86, 212, 220, 22) if is_ver else (90, 204, 146, 22)
    title_txt = f"ПРОВЕРЕННЫЙ  •  #{guar_id}" if is_ver else f"ГАРАНТ  •  #{guar_id}"
    default_note = "Проверенный участник базы" if is_ver else "Официальный проверенный гарант"

    custom_bg = await _resolve_pro_card_backdrop(WIDTH, HEIGHT, pro_profile, bot=bot)
    if custom_bg is not None:
        img = custom_bg
    elif is_ver:
        img = make_calm_tonal_backdrop(
            WIDTH,
            HEIGHT,
            base_rgb=(16, 62, 72),
            highlight_rgb=(44, 152, 168),
            deep_rgb=(10, 38, 44),
        )
    else:
        img = make_calm_tonal_backdrop(
            WIDTH,
            HEIGHT,
            base_rgb=(16, 60, 42),
            highlight_rgb=(48, 146, 100),
            deep_rgb=(10, 38, 26),
        )

    draw_liquid_glass_panel(
        img,
        (36, 30, WIDTH - 36, HEIGHT - 30),
        radius=48,
        tint_color=tint_c,
        blur_radius=18,
        refract_px=13,
    )
    draw_glass_accent_block(
        img,
        (300, 58, WIDTH - 64, HEIGHT - 58),
        radius=36,
        fill_rgba=(255, 255, 255, 16),
        top_highlight_alpha=22,
    )

    pro_on = bool(pro_profile and pro_profile.get("active"))
    hide_un = bool(pro_on and pro_profile.get("hide_username"))
    prefix_str = (pro_profile.get("prefix") or "").strip() if pro_on else ""

    av_size = 208
    clean_name = strip_all_emojis_for_image(full_name, fallback_username=username, fallback_id=target_user_id)
    if prefix_str:
        clean_name = f"[{strip_all_emojis_for_image(prefix_str)}] {clean_name}"
    av_img = _prepare_avatar(avatar_bytes, av_size, clean_name, theme=theme_key)
    _paste_avatar_with_glass_bezel(img, av_img, (68, 86), radius=42)

    draw = ImageDraw.Draw(img)
    text_x = 328
    pro_badge = "  •  PRO" if pro_on else ""
    draw.text((text_x, 82), title_txt + pro_badge, font=load_font(36, bold=True), fill=(255, 255, 255))

    name_font = load_font(35, bold=True)
    draw.text((text_x, 144), fit_text_width(draw, clean_name, name_font, 580), font=name_font, fill=(255, 255, 255))

    uname_disp = "Ник скрыт (PRO)" if hide_un else (f"@{username.lstrip('@')}" if username else "Нет username")
    id_disp = f"ID: {target_user_id}" if target_user_id else "ID: Неизвестен"
    meta_font = load_font(24, bold=True)
    draw.text((text_x, 200), fit_text_width(draw, f"{uname_disp}  •  {id_disp}", meta_font, 580), font=meta_font, fill=(236, 250, 242))

    clean_note = strip_all_emojis_for_image(note or default_note)
    note_font = load_font(22, bold=False)
    draw.text((text_x, 262), fit_text_width(draw, clean_note, note_font, 580), font=note_font, fill=(236, 250, 242))

    bio = io.BytesIO()
    img.convert("RGB").save(bio, "PNG")
    bio.name = f"{theme_key}_{target_user_id or 'card'}.png"
    bio.seek(0)
    return bio


# =====================================================================
# БАЗА ДАННЫХ (SQLITE + FIREBASE SYNC)
# =====================================================================
def db_connect(write: bool = False) -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=15.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA busy_timeout = 5000;")
    except Exception:
        pass
    if write:
        firebase_manager.schedule_sync()
    return conn


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    cols = {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_db() -> None:
    with db_connect(write=False) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS scammers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER UNIQUE,
                username TEXT DEFAULT '',
                extra_usernames TEXT DEFAULT '',
                full_name TEXT DEFAULT '',
                reason TEXT NOT NULL,
                proof TEXT DEFAULT '',
                proof_url TEXT DEFAULT '',
                proof_media_json TEXT DEFAULT '[]',
                damage TEXT DEFAULT '',
                added_by INTEGER NOT NULL,
                added_at TEXT NOT NULL
            )
        """)
        _ensure_column(conn, "scammers", "extra_usernames", "TEXT DEFAULT ''")
        _ensure_column(conn, "scammers", "proof_url", "TEXT DEFAULT ''")
        _ensure_column(conn, "scammers", "proof_media_json", "TEXT DEFAULT '[]'")
        _ensure_column(conn, "scammers", "entry_type", "TEXT DEFAULT 'scammer'")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_scammers_username ON scammers(username);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_scammers_user_id ON scammers(user_id);")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS guarantors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER UNIQUE,
                username TEXT DEFAULT '',
                extra_usernames TEXT DEFAULT '',
                full_name TEXT DEFAULT '',
                note TEXT DEFAULT '',
                proof_url TEXT DEFAULT '',
                added_by INTEGER NOT NULL,
                added_at TEXT NOT NULL
            )
        """)
        _ensure_column(conn, "guarantors", "extra_usernames", "TEXT DEFAULT ''")
        _ensure_column(conn, "guarantors", "proof_url", "TEXT DEFAULT ''")
        _ensure_column(conn, "guarantors", "role_type", "TEXT DEFAULT 'guarantor'")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_guarantors_username ON guarantors(username);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_guarantors_user_id ON guarantors(user_id);")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS users_cache (
                user_id INTEGER PRIMARY KEY,
                username TEXT DEFAULT '',
                extra_usernames TEXT DEFAULT '',
                full_name TEXT DEFAULT '',
                updated_at TEXT NOT NULL
            )
        """)
        _ensure_column(conn, "users_cache", "is_premium", "INTEGER")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_ucache_username ON users_cache(username);")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS trust_profiles (
                target_key TEXT PRIMARY KEY,
                trust_offset INTEGER NOT NULL DEFAULT 0,
                suspicious_exempt INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS guarantor_catalogs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_user_id INTEGER NOT NULL,
                owner_username TEXT DEFAULT '',
                owner_name TEXT DEFAULT '',
                title TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_gcat_owner ON guarantor_catalogs(owner_user_id);")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS guarantor_vouches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                catalog_id INTEGER NOT NULL,
                owner_user_id INTEGER NOT NULL,
                target_user_id INTEGER,
                target_username TEXT DEFAULT '',
                target_name TEXT DEFAULT '',
                limit_text TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_gvouch_cat ON guarantor_vouches(catalog_id);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_gvouch_uid ON guarantor_vouches(target_user_id);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_gvouch_un ON guarantor_vouches(target_username);")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_votes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                target_key TEXT NOT NULL,
                voter_id INTEGER NOT NULL,
                vote_type TEXT NOT NULL CHECK(vote_type IN ('like', 'dislike')),
                voted_at TEXT NOT NULL,
                UNIQUE(target_key, voter_id)
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_votes_target ON user_votes(target_key);")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS check_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                checker_id INTEGER NOT NULL,
                query_text TEXT NOT NULL,
                is_scammer INTEGER NOT NULL DEFAULT 0,
                result_type TEXT DEFAULT 'unverified',
                checked_at TEXT NOT NULL
            )
        """)
        _ensure_column(conn, "check_logs", "result_type", "TEXT DEFAULT 'unverified'")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS scam_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reporter_id INTEGER NOT NULL,
                reporter_username TEXT DEFAULT '',
                reporter_name TEXT DEFAULT '',
                target_id INTEGER,
                target_username TEXT DEFAULT '',
                target_name TEXT DEFAULT '',
                description TEXT NOT NULL,
                media_json TEXT DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'pending',
                assigned_admin_id INTEGER,
                assigned_at REAL DEFAULT 0,
                admin_msg_ids_json TEXT DEFAULT '[]',
                decision_by INTEGER,
                reject_reason TEXT DEFAULT '',
                created_at TEXT NOT NULL
            )
        """)
        _ensure_column(conn, "scam_reports", "escalation_stage", "TEXT DEFAULT 'mods'")
        _ensure_column(conn, "scam_reports", "tried_reviewers_json", "TEXT DEFAULT '[]'")
        _ensure_column(conn, "scam_reports", "escalation_exhausted", "INTEGER NOT NULL DEFAULT 0")
        _ensure_column(conn, "scam_reports", "report_kind", "TEXT DEFAULT 'user'")
        _ensure_column(conn, "scam_reports", "is_volunteer_report", "INTEGER NOT NULL DEFAULT 0")
        _ensure_column(conn, "scam_reports", "hold_by", "INTEGER")
        _ensure_column(conn, "scam_reports", "hold_until", "REAL DEFAULT 0")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_reports_status ON scam_reports(status);")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS moderators (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER UNIQUE NOT NULL,
                username TEXT DEFAULT '',
                full_name TEXT DEFAULT '',
                added_by INTEGER NOT NULL,
                added_at TEXT NOT NULL
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_moderators_uid ON moderators(user_id);")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS bot_settings (
                key TEXT PRIMARY KEY,
                value TEXT DEFAULT ''
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_agreements (
                user_id INTEGER PRIMARY KEY,
                accepted_at TEXT NOT NULL,
                group_promo_sent INTEGER NOT NULL DEFAULT 0
            )
        """)
        _ensure_column(conn, "user_agreements", "group_promo_sent", "INTEGER NOT NULL DEFAULT 0")
        _ensure_column(conn, "user_agreements", "volunteer_promo_sent", "INTEGER NOT NULL DEFAULT 0")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS bot_started_users (
                user_id INTEGER PRIMARY KEY,
                username TEXT DEFAULT '',
                full_name TEXT DEFAULT '',
                started_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            INSERT OR IGNORE INTO bot_started_users (user_id, username, full_name, started_at)
            SELECT ua.user_id,
                   COALESCE(uc.username, ''),
                   COALESCE(uc.full_name, ''),
                   ua.accepted_at
            FROM user_agreements ua
            LEFT JOIN users_cache uc ON uc.user_id = ua.user_id
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS chat_activity_users (
                chat_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                username TEXT DEFAULT '',
                full_name TEXT DEFAULT '',
                messages_count INTEGER NOT NULL DEFAULT 1,
                last_seen_at TEXT NOT NULL,
                PRIMARY KEY (chat_id, user_id)
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_chat_activity_cid ON chat_activity_users(chat_id);")

        # Восстанавливаем недостающие user_id из текста пруфов/жалоб и users_cache
        for tbl in ("scammers", "guarantors"):
            extra_cols = ", reason, proof, proof_url" if tbl == "scammers" else ""
            null_rows = conn.execute(
                f"SELECT id, username, extra_usernames{extra_cols} FROM {tbl} WHERE user_id IS NULL"
            ).fetchall()
            for nr in null_rows:
                cand_uid: Optional[int] = None
                un_low = (nr["username"] or "").strip().lstrip("@").lower()
                if un_low:
                    uc_r = conn.execute("SELECT user_id FROM users_cache WHERE LOWER(username)=?", (un_low,)).fetchone()
                    if uc_r and uc_r["user_id"]:
                        cand_uid = int(uc_r["user_id"])
                if not cand_uid and tbl == "scammers":
                    txt_pool = f"{nr['proof'] or ''}\n{nr['reason'] or ''}\n{nr['proof_url'] or ''}"
                    cand_uid = _extract_uid_from_text(txt_pool)
                if cand_uid:
                    taken = conn.execute(f"SELECT id FROM {tbl} WHERE user_id=?", (cand_uid,)).fetchone()
                    if not taken:
                        conn.execute(f"UPDATE {tbl} SET user_id=? WHERE id=?", (cand_uid, int(nr["id"])))

        conn.execute("""
            CREATE TABLE IF NOT EXISTS pro_profiles (
                user_id INTEGER PRIMARY KEY,
                expires_at REAL NOT NULL DEFAULT 0,
                pro_banned INTEGER NOT NULL DEFAULT 0,
                bg_type TEXT NOT NULL DEFAULT 'none',
                bg_value TEXT NOT NULL DEFAULT '',
                emoji_char TEXT NOT NULL DEFAULT '',
                emoji_custom_id TEXT NOT NULL DEFAULT '',
                prefix TEXT NOT NULL DEFAULT '',
                hide_username INTEGER NOT NULL DEFAULT 0,
                hide_reputation INTEGER NOT NULL DEFAULT 0,
                hide_vote_buttons INTEGER NOT NULL DEFAULT 0,
                notify_checks INTEGER NOT NULL DEFAULT 1,
                notify_reports INTEGER NOT NULL DEFAULT 1,
                disable_ads INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS pro_invoices (
                invoice_key TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                provider TEXT NOT NULL,
                plan TEXT NOT NULL,
                amount_label TEXT NOT NULL DEFAULT '',
                external_id TEXT NOT NULL DEFAULT '',
                pay_url TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending',
                created_at REAL NOT NULL,
                paid_at REAL NOT NULL DEFAULT 0
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_pro_invoices_uid ON pro_invoices(user_id);")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_bans (
                user_id INTEGER PRIMARY KEY,
                reason TEXT NOT NULL DEFAULT '',
                banned_until REAL NOT NULL,
                banned_by INTEGER,
                banned_at TEXT NOT NULL,
                notified_unban INTEGER NOT NULL DEFAULT 0
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS profile_search_counts (
                target_key TEXT PRIMARY KEY,
                checks_count INTEGER NOT NULL DEFAULT 0,
                last_checked_at TEXT DEFAULT ''
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_settings (
                user_id INTEGER PRIMARY KEY,
                show_check_photos INTEGER NOT NULL DEFAULT 1,
                show_avatars INTEGER NOT NULL DEFAULT 1,
                hide_own_avatar INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS volunteers (
                user_id INTEGER PRIMARY KEY,
                joined_at TEXT NOT NULL,
                submitted_count INTEGER NOT NULL DEFAULT 0,
                approved_count INTEGER NOT NULL DEFAULT 0,
                rejected_count INTEGER NOT NULL DEFAULT 0,
                rep_earned INTEGER NOT NULL DEFAULT 0,
                warnings_count INTEGER NOT NULL DEFAULT 0,
                is_banned INTEGER NOT NULL DEFAULT 0,
                ban_reason TEXT DEFAULT '',
                updated_at TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS inline_card_cache (
                cache_key TEXT PRIMARY KEY,
                file_id TEXT NOT NULL,
                updated_at REAL NOT NULL
            )
        """)

        conn.commit()


def _serialize_extra_usernames(extra_usernames: Optional[List[str]]) -> str:
    if not extra_usernames:
        return ""
    cleaned = []
    seen = set()
    for u in extra_usernames:
        u_clean = (u or "").strip().lstrip("@").lower()
        if u_clean and u_clean not in seen:
            seen.add(u_clean)
            cleaned.append(u_clean)
    return ",".join(cleaned)


def _parse_extra_usernames(raw: Optional[str]) -> List[str]:
    if not raw:
        return []
    return [u.strip().lstrip("@") for u in raw.split(",") if u.strip()]


def _merge_username_aliases(primary: str, *sources: Any) -> List[str]:
    """Собирает единый список дополнительных/предыдущих юзернеймов без дублей и без primary."""
    primary_low = (primary or "").strip().lstrip("@").lower()
    seen = {primary_low} if primary_low else set()
    merged: List[str] = []

    def _push(val: str) -> None:
        u_clean = (val or "").strip().lstrip("@").lower()
        if u_clean and u_clean not in seen:
            seen.add(u_clean)
            merged.append(u_clean)

    for src in sources:
        if not src:
            continue
        if isinstance(src, str):
            for part in src.split(","):
                _push(part)
        elif isinstance(src, (list, tuple, set)):
            for item in src:
                if item:
                    for part in str(item).split(","):
                        _push(part)
    return merged


def _is_placeholder_name(name: str, username: str = "", user_id: Optional[int] = None) -> bool:
    n = (name or "").strip()
    if not n:
        return True
    n_low = n.lower()
    if username and n_low == f"@{username.strip().lstrip('@').lower()}":
        return True
    if user_id and n_low == f"id {int(user_id)}":
        return True
    if n_low.startswith("id ") and n_low[3:].strip().isdigit():
        return True
    return False


def _parse_media_json(raw: Optional[str]) -> List[Dict[str, str]]:
    if not raw:
        return []
    try:
        items = json.loads(raw)
        if isinstance(items, list):
            return [m for m in items if isinstance(m, dict) and m.get("file_id")]
    except Exception:
        pass
    return []


def db_upsert_user_cache(
    user_id: Optional[int],
    username: str = "",
    extra_usernames: Optional[List[str]] = None,
    full_name: str = "",
    is_premium: Optional[bool] = None,
) -> None:
    if not user_id or int(user_id) <= 0:
        return
    uid = int(user_id)
    uname_clean = (username or "").strip().lstrip("@").lower()
    clean_name = (full_name or "").strip()
    prem_int: Optional[int] = (1 if is_premium else 0) if is_premium is not None else None

    with db_connect(write=False) as rconn:
        existing = rconn.execute("SELECT * FROM users_cache WHERE user_id=?", (uid,)).fetchone()

    if existing:
        old_uname = (existing["username"] or "").strip().lstrip("@").lower()
        old_extras = existing["extra_usernames"] or ""
        old_name = (existing["full_name"] or "").strip()
        old_prem = existing["is_premium"] if "is_premium" in existing.keys() else None

        final_uname = uname_clean or old_uname
        extra_sources: List[Any] = [old_extras, extra_usernames or []]
        if old_uname and final_uname and old_uname != final_uname:
            extra_sources.insert(0, old_uname)
        merged_extras = _merge_username_aliases(final_uname, *extra_sources)
        final_extra_str = _serialize_extra_usernames(merged_extras)

        if clean_name and (not _is_placeholder_name(clean_name, final_uname, uid) or not old_name):
            final_name = clean_name
        else:
            final_name = old_name or clean_name

        final_prem = prem_int if prem_int is not None else old_prem
        if final_uname == old_uname and final_extra_str == old_extras and final_name == old_name and final_prem == old_prem:
            return
    else:
        final_uname = uname_clean
        final_extra_str = _serialize_extra_usernames(_merge_username_aliases(final_uname, extra_usernames or []))
        final_name = clean_name
        final_prem = prem_int

    now_str = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
    with db_connect(write=True) as conn:
        conn.execute(
            """
            INSERT INTO users_cache (user_id, username, extra_usernames, full_name, is_premium, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                username = excluded.username,
                extra_usernames = excluded.extra_usernames,
                full_name = CASE WHEN excluded.full_name != '' THEN excluded.full_name ELSE users_cache.full_name END,
                is_premium = COALESCE(excluded.is_premium, users_cache.is_premium),
                updated_at = excluded.updated_at
            """,
            (uid, final_uname, final_extra_str, final_name, final_prem, now_str),
        )
        conn.commit()


_CHAT_SYSTEM_USER_IDS = {777000, 1087968824, 136817688}


def _is_valid_bulk_user_id(
    uid: Optional[int],
    bot_id: Optional[int] = None,
    extra_exclude_ids: Optional[set] = None,
) -> bool:
    if not uid:
        return False
    try:
        val = int(uid)
    except (TypeError, ValueError):
        return False
    if val <= 0 or val in _CHAT_SYSTEM_USER_IDS:
        return False
    if bot_id and val == int(bot_id):
        return False
    if val in ADMIN_IDS_SET:
        return False
    if extra_exclude_ids and val in extra_exclude_ids:
        return False
    return True


def db_record_chat_activity_user(
    chat_id: Optional[int],
    user_id: Optional[int],
    username: str = "",
    full_name: str = "",
) -> None:
    if not chat_id or not user_id:
        return
    try:
        cid = int(chat_id)
        uid = int(user_id)
    except (TypeError, ValueError):
        return
    if cid >= 0 or uid <= 0 or uid in _CHAT_SYSTEM_USER_IDS:
        return
    uname_clean = (username or "").strip().lstrip("@").lower()
    name_clean = (full_name or "").strip()[:120]
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
    try:
        with db_connect(write=False) as rconn:
            existing = rconn.execute(
                "SELECT username, full_name FROM chat_activity_users WHERE chat_id=? AND user_id=?",
                (cid, uid),
            ).fetchone()
        need_sync = (
            existing is None
            or (uname_clean and uname_clean != (existing["username"] or ""))
            or (name_clean and not _is_placeholder_name(name_clean, uname_clean, uid) and name_clean != (existing["full_name"] or ""))
        )
        with db_connect(write=need_sync) as conn:
            conn.execute(
                """
                INSERT INTO chat_activity_users (chat_id, user_id, username, full_name, messages_count, last_seen_at)
                VALUES (?, ?, ?, ?, 1, ?)
                ON CONFLICT(chat_id, user_id) DO UPDATE SET
                    username = CASE WHEN excluded.username != '' THEN excluded.username ELSE chat_activity_users.username END,
                    full_name = CASE WHEN excluded.full_name != '' THEN excluded.full_name ELSE chat_activity_users.full_name END,
                    messages_count = chat_activity_users.messages_count + 1,
                    last_seen_at = excluded.last_seen_at
                """,
                (cid, uid, uname_clean, name_clean, now_str),
            )
            conn.commit()
    except Exception as e:
        logger.debug("db_record_chat_activity_user(%s, %s): %s", cid, uid, e)


def db_get_chat_activity_users(chat_id: Optional[int]) -> List[Dict[str, Any]]:
    if not chat_id:
        return []
    try:
        cid = int(chat_id)
    except (TypeError, ValueError):
        return []
    with db_connect(write=False) as conn:
        rows = conn.execute(
            """
            SELECT cau.user_id,
                   COALESCE(NULLIF(cau.username, ''), uc.username, '') AS username,
                   COALESCE(NULLIF(cau.full_name, ''), uc.full_name, '') AS full_name,
                   cau.messages_count
            FROM chat_activity_users cau
            LEFT JOIN users_cache uc ON uc.user_id = cau.user_id
            WHERE cau.chat_id = ?
            ORDER BY cau.messages_count DESC, cau.user_id ASC
            """,
            (cid,),
        ).fetchall()
    return [
        {
            "user_id": int(r["user_id"]),
            "username": (r["username"] or "").strip().lstrip("@").lower(),
            "full_name": (r["full_name"] or "").strip(),
            "messages_count": int(r["messages_count"] or 1),
        }
        for r in rows
    ]


def db_sync_resolved_identity(
    user_id: Optional[int],
    username: str = "",
    extra_usernames: Optional[List[str]] = None,
    full_name: str = "",
) -> None:
    """Проставляет найденный числовой user_id в связанные таблицы (scammers, guarantors, scam_reports, moderators)."""
    if not user_id or int(user_id) <= 0:
        return
    uid = int(user_id)
    unames = _merge_username_aliases("", [username] if username else [], extra_usernames or [])
    if not unames and not full_name:
        return
    try:
        with db_connect(write=True) as conn:
            for tbl, ucol, idcol in (
                ("scammers", "username", "user_id"),
                ("guarantors", "username", "user_id"),
                ("scam_reports", "target_username", "target_id"),
            ):
                for un in unames:
                    if tbl in ("scammers", "guarantors"):
                        taken = conn.execute(f"SELECT id FROM {tbl} WHERE {idcol}=?", (uid,)).fetchone()
                        if taken:
                            break
                    try:
                        conn.execute(
                            f"UPDATE {tbl} SET {idcol}=? WHERE {idcol} IS NULL AND LOWER(LTRIM({ucol}, '@'))=?",
                            (uid, un),
                        )
                    except sqlite3.IntegrityError:
                        break
            if unames or full_name:
                mod_row = conn.execute("SELECT user_id, username, full_name FROM moderators WHERE user_id=?", (uid,)).fetchone()
                if mod_row:
                    new_un = (username or "").strip().lstrip("@").lower() or (mod_row["username"] or "")
                    new_fn = (full_name or "").strip()[:120] if (full_name and not _is_placeholder_name(full_name, new_un, uid)) else (mod_row["full_name"] or "")
                    if new_un != (mod_row["username"] or "") or new_fn != (mod_row["full_name"] or ""):
                        conn.execute("UPDATE moderators SET username=?, full_name=? WHERE user_id=?", (new_un, new_fn, uid))
            conn.commit()
    except Exception as e:
        logger.debug("db_sync_resolved_identity(%s): %s", uid, e)


def db_get_user_cache(user_id: Optional[int] = None, username: str = "") -> Optional[sqlite3.Row]:
    uname_clean = (username or "").strip().lstrip("@").lower()
    with db_connect(write=False) as conn:
        if user_id and int(user_id) > 0:
            row = conn.execute("SELECT * FROM users_cache WHERE user_id=?", (int(user_id),)).fetchone()
            if row:
                return row
        if uname_clean:
            row = conn.execute("SELECT * FROM users_cache WHERE LOWER(username)=?", (uname_clean,)).fetchone()
            if row:
                return row
            candidates = conn.execute("SELECT * FROM users_cache WHERE extra_usernames != ''").fetchall()
            for r in candidates:
                if uname_clean in [u.lower() for u in _parse_extra_usernames(r["extra_usernames"])]:
                    return r
    return None


def _extract_uid_from_text(text: Optional[str]) -> Optional[int]:
    """Извлекает числовой личный Telegram ID из текста или HTML (ссылки tg://, ID: ..., @123456)."""
    if not text:
        return None
    raw = html.unescape(str(text))
    patterns = (
        r"tg://[A-Za-z0-9_]+\?(?:[^#\s\"'<]*&)?(?:user_id|chat_id|id)=(\d{5,14})(?:\b|$)",
        r"https?://(?:t\.me|telegram\.me)/@?(?:id)?(\d{5,14})(?:[/?#\s\"'<]|$)",
        r"https?://web\.telegram\.org/[a-z]/#(\d{5,14})(?:\b|$)",
        r"(?:^|[\s(>])(?:tg\s*id|uid|айди|идентификатор|\bid\b|🆔)\s*[:=#-]?\s*(\d{5,14})(?:\b|$)",
        r"(?:^|\s)[@#](?:id)?(\d{5,14})(?:\b|$)",
    )
    for pat in patterns:
        for m in re.finditer(pat, raw, flags=re.IGNORECASE):
            try:
                val = int(m.group(1))
                if 10000 <= val <= 9999999999999:
                    return val
            except (TypeError, ValueError):
                continue
    return None


def db_lookup_known_identity(
    user_id: Optional[int] = None,
    username: str = "",
    extra_usernames: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Кросс-поиск связки Telegram ID <-> username во всех таблицах базы:
    users_cache, scammers, guarantors, moderators, scam_reports (включая ID в тексте пруфов/жалоб).
    """
    uid = int(user_id) if user_id and int(user_id) > 0 else None
    uname_clean = (username or "").strip().lstrip("@").lower()
    search_unames = _merge_username_aliases("", [uname_clean] if uname_clean else [], extra_usernames or [])

    found = False
    best_uid = uid
    primary_candidates: List[str] = []
    alias_sources: List[Any] = []
    name_candidates: List[str] = []

    def _collect(r_uid: Any, r_un: Any, r_ex: Any, r_name: Any, fallback_text: str = "") -> None:
        nonlocal found, best_uid
        found = True
        if r_uid and int(r_uid) > 0 and not best_uid:
            best_uid = int(r_uid)
        elif not best_uid and fallback_text:
            ext_uid = _extract_uid_from_text(fallback_text)
            if ext_uid:
                best_uid = ext_uid
        un_c = (r_un or "").strip().lstrip("@").lower()
        if un_c:
            primary_candidates.append(un_c)
            alias_sources.append(un_c)
        if r_ex:
            alias_sources.append(r_ex)
        nm_c = (r_name or "").strip()
        if nm_c:
            name_candidates.append(nm_c)

    def _scan_table_by_uid(conn: sqlite3.Connection, target_uid: int) -> None:
        r = conn.execute("SELECT user_id, username, extra_usernames, full_name FROM users_cache WHERE user_id=?", (target_uid,)).fetchone()
        if r:
            _collect(r["user_id"], r["username"], r["extra_usernames"], r["full_name"])
        r = conn.execute("SELECT user_id, username, extra_usernames, full_name FROM guarantors WHERE user_id=?", (target_uid,)).fetchone()
        if r:
            _collect(r["user_id"], r["username"], r["extra_usernames"], r["full_name"])
        r = conn.execute("SELECT user_id, username, extra_usernames, full_name FROM scammers WHERE user_id=?", (target_uid,)).fetchone()
        if r:
            _collect(r["user_id"], r["username"], r["extra_usernames"], r["full_name"])
        r = conn.execute("SELECT user_id, username, full_name FROM moderators WHERE user_id=?", (target_uid,)).fetchone()
        if r:
            _collect(r["user_id"], r["username"], "", r["full_name"])
        for r in conn.execute(
            "SELECT target_id, target_username, target_name FROM scam_reports WHERE target_id=? ORDER BY id DESC LIMIT 3",
            (target_uid,),
        ).fetchall():
            _collect(r["target_id"], r["target_username"], "", r["target_name"])
        for r in conn.execute(
            "SELECT reporter_id, reporter_username, reporter_name FROM scam_reports WHERE reporter_id=? ORDER BY id DESC LIMIT 3",
            (target_uid,),
        ).fetchall():
            _collect(r["reporter_id"], r["reporter_username"], "", r["reporter_name"])

    def _scan_table_by_unames(conn: sqlite3.Connection, cand_unames: List[str]) -> None:
        if not cand_unames:
            return
        cand_set = set(cand_unames)
        for un in cand_unames:
            r = conn.execute("SELECT user_id, username, extra_usernames, full_name FROM users_cache WHERE LOWER(username)=?", (un,)).fetchone()
            if r:
                _collect(r["user_id"], r["username"], r["extra_usernames"], r["full_name"])
            r = conn.execute("SELECT user_id, username, extra_usernames, full_name FROM guarantors WHERE LOWER(username)=?", (un,)).fetchone()
            if r:
                _collect(r["user_id"], r["username"], r["extra_usernames"], r["full_name"])
            r = conn.execute(
                "SELECT user_id, username, extra_usernames, full_name, reason, proof, proof_url FROM scammers WHERE LOWER(username)=?",
                (un,),
            ).fetchone()
            if r:
                fb_txt = f"{r['proof'] or ''}\n{r['reason'] or ''}\n{r['proof_url'] or ''}"
                _collect(r["user_id"], r["username"], r["extra_usernames"], r["full_name"], fallback_text=fb_txt)
            r = conn.execute("SELECT user_id, username, full_name FROM moderators WHERE LOWER(username)=?", (un,)).fetchone()
            if r:
                _collect(r["user_id"], r["username"], "", r["full_name"])
            for r in conn.execute(
                "SELECT target_id, target_username, target_name, description FROM scam_reports WHERE LOWER(target_username)=? ORDER BY id DESC LIMIT 3",
                (un,),
            ).fetchall():
                _collect(r["target_id"], r["target_username"], "", r["target_name"], fallback_text=r["description"] or "")
            for r in conn.execute(
                "SELECT reporter_id, reporter_username, reporter_name FROM scam_reports WHERE LOWER(reporter_username)=? ORDER BY id DESC LIMIT 3",
                (un,),
            ).fetchall():
                _collect(r["reporter_id"], r["reporter_username"], "", r["reporter_name"])

        for tbl in ("users_cache", "guarantors", "scammers"):
            extra_cols = ", reason, proof, proof_url" if tbl == "scammers" else ""
            rows = conn.execute(
                f"SELECT user_id, username, extra_usernames, full_name{extra_cols} FROM {tbl} WHERE extra_usernames != ''"
            ).fetchall()
            for r in rows:
                ex_list = [u.lower() for u in _parse_extra_usernames(r["extra_usernames"])]
                if any(u in cand_set for u in ex_list):
                    fb_txt = f"{r['proof'] or ''}\n{r['reason'] or ''}\n{r['proof_url'] or ''}" if tbl == "scammers" else ""
                    _collect(r["user_id"], r["username"], r["extra_usernames"], r["full_name"], fallback_text=fb_txt)

    with db_connect(write=False) as conn:
        if best_uid:
            _scan_table_by_uid(conn, best_uid)
        if search_unames:
            _scan_table_by_unames(conn, search_unames)
        if best_uid and not uid:
            _scan_table_by_uid(conn, best_uid)
        elif best_uid and primary_candidates:
            extra_unames = _merge_username_aliases("", primary_candidates)
            missing_unames = [u for u in extra_unames if u not in search_unames]
            if missing_unames:
                _scan_table_by_unames(conn, missing_unames)

    best_uname = primary_candidates[0] if primary_candidates else uname_clean
    merged_extras = _merge_username_aliases(best_uname, alias_sources, extra_usernames or [])

    best_name = ""
    for nm in name_candidates:
        if not _is_placeholder_name(nm, best_uname, best_uid):
            best_name = nm
            break
    if not best_name and name_candidates:
        best_name = name_candidates[0]

    return {
        "found": found,
        "user_id": best_uid,
        "username": best_uname,
        "extra_usernames": merged_extras,
        "full_name": best_name,
    }


def extract_valid_url(text: Optional[str]) -> str:
    if not text:
        return ""
    m = re.search(r"https?://\S+", text.strip())
    if m:
        return m.group(0).rstrip(".,);]")
    m2 = re.search(r"(?:^|\s)(t\.me/\S+)", text.strip(), re.IGNORECASE)
    if m2:
        return "https://" + m2.group(1).rstrip(".,);]")
    return ""


def _find_row_by_identity(
    conn: sqlite3.Connection,
    table: str,
    user_id: Optional[int] = None,
    username: Optional[str] = None,
    extra_usernames: Optional[List[str]] = None,
) -> Optional[sqlite3.Row]:
    if user_id and int(user_id) > 0:
        row = conn.execute(f"SELECT * FROM {table} WHERE user_id=?", (int(user_id),)).fetchone()
        if row:
            return row

    cand_unames = _merge_username_aliases("", [username] if username else [], extra_usernames or [])
    for un in cand_unames:
        row = conn.execute(f"SELECT * FROM {table} WHERE LOWER(username)=?", (un,)).fetchone()
        if row:
            return row

    if cand_unames:
        cand_set = set(cand_unames)
        extra_rows = conn.execute(f"SELECT * FROM {table} WHERE extra_usernames != ''").fetchall()
        for r in extra_rows:
            ex_list = [u.lower() for u in _parse_extra_usernames(r["extra_usernames"])]
            if any(u in cand_set for u in ex_list):
                return r
    return None


def db_add_or_update_scammer(
    user_id: Optional[int],
    username: str,
    full_name: str,
    reason: str,
    proof: str,
    damage: str,
    added_by: int,
    extra_usernames: Optional[List[str]] = None,
    proof_url: str = "",
    proof_media_json: str = "",
    preserve_added_at: bool = False,
    entry_type: str = "scammer",
) -> int:
    uname_clean = (username or "").strip().lstrip("@").lower()
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
    etype_clean = "suspicious" if str(entry_type or "").lower() == "suspicious" else "scammer"

    with db_connect(write=True) as conn:
        if user_id:
            conn.execute("DELETE FROM guarantors WHERE user_id=?", (int(user_id),))
        if uname_clean:
            conn.execute("DELETE FROM guarantors WHERE LOWER(username)=?", (uname_clean,))

        existing_by_id = None
        if user_id and int(user_id) > 0:
            existing_by_id = conn.execute("SELECT * FROM scammers WHERE user_id=?", (int(user_id),)).fetchone()

        existing_by_un = _find_row_by_identity(conn, "scammers", user_id=None, username=uname_clean, extra_usernames=extra_usernames)

        existing = existing_by_id or existing_by_un
        dup_unlinked = None
        if existing_by_id and existing_by_un and existing_by_id["id"] != existing_by_un["id"]:
            if existing_by_un["user_id"] is None:
                dup_unlinked = existing_by_un

        if existing:
            old_uname = (existing["username"] or "").strip().lstrip("@").lower()
            target_uname = uname_clean or old_uname
            alias_sources: List[Any] = [existing["extra_usernames"] or "", extra_usernames or []]
            if old_uname and target_uname and old_uname != target_uname:
                alias_sources.insert(0, old_uname)
            if dup_unlinked:
                if dup_unlinked["username"]:
                    alias_sources.append(dup_unlinked["username"])
                if dup_unlinked["extra_usernames"]:
                    alias_sources.append(dup_unlinked["extra_usernames"])
            final_extra = _serialize_extra_usernames(_merge_username_aliases(target_uname, *alias_sources))

            final_proof_url = proof_url or existing["proof_url"] or (dup_unlinked["proof_url"] if dup_unlinked else "") or ""
            final_media_json = proof_media_json if proof_media_json and proof_media_json != "[]" else (existing["proof_media_json"] or "[]")
            final_added_at = existing["added_at"] if preserve_added_at and existing["added_at"] else now_str
            old_etype = (existing["entry_type"] if "entry_type" in existing.keys() else "") or "scammer"
            final_etype = "scammer" if (etype_clean == "scammer" or (preserve_added_at and old_etype == "scammer")) else etype_clean

            safe_uid = int(user_id) if user_id and not existing["user_id"] else existing["user_id"]
            if dup_unlinked:
                conn.execute("DELETE FROM scammers WHERE id=?", (dup_unlinked["id"],))

            conn.execute(
                """
                UPDATE scammers
                SET user_id = COALESCE(?, user_id),
                    username = CASE WHEN ? != '' THEN ? ELSE username END,
                    extra_usernames = ?,
                    full_name = CASE WHEN ? != '' THEN ? ELSE full_name END,
                    reason = ?,
                    proof = ?,
                    proof_url = ?,
                    proof_media_json = ?,
                    damage = ?,
                    added_by = ?,
                    added_at = ?,
                    entry_type = ?
                WHERE id = ?
                """,
                (
                    safe_uid,
                    target_uname,
                    target_uname,
                    final_extra,
                    full_name,
                    full_name,
                    reason,
                    proof,
                    final_proof_url,
                    final_media_json,
                    damage,
                    added_by,
                    final_added_at,
                    final_etype,
                    existing["id"],
                ),
            )
            for tkey in {build_target_key(safe_uid, target_uname), build_target_key(None, target_uname) if target_uname else ""}:
                if tkey and not tkey.endswith(":"):
                    conn.execute("UPDATE trust_profiles SET suspicious_exempt=0 WHERE target_key=?", (tkey,))
            conn.commit()
            return int(existing["id"])
        else:
            extra_str = _serialize_extra_usernames(_merge_username_aliases(uname_clean, extra_usernames or []))
            cur = conn.execute(
                """
                INSERT INTO scammers (
                    user_id, username, extra_usernames, full_name, reason,
                    proof, proof_url, proof_media_json, damage, added_by, added_at, entry_type
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(user_id) if user_id else None,
                    uname_clean,
                    extra_str,
                    full_name,
                    reason,
                    proof,
                    proof_url,
                    proof_media_json or "[]",
                    damage,
                    added_by,
                    now_str,
                    etype_clean,
                ),
            )
            for tkey in {build_target_key(user_id, uname_clean), build_target_key(None, uname_clean) if uname_clean else ""}:
                if tkey and not tkey.endswith(":"):
                    conn.execute("UPDATE trust_profiles SET suspicious_exempt=0 WHERE target_key=?", (tkey,))
            conn.commit()
            return int(cur.lastrowid)


def db_bulk_add_chat_scammers(
    users: List[Dict[str, Any]],
    reason: str,
    damage: str,
    proof_url: str,
    proof_text: str,
    added_by: int,
) -> Dict[str, int]:
    """Массово заносит или обновляет уникальных пользователей чата в базе скамеров."""
    if not users:
        return {"inserted": 0, "updated": 0, "dedup_skipped": 0}

    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
    now_cache_str = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
    clean_reason = (reason or "Скам-чат").strip()[:300]
    clean_damage = (damage or "Не указан").strip()[:100]
    clean_proof_url = (proof_url or "").strip()
    clean_proof_text = (proof_text or clean_proof_url or "Пока без ссылки").strip()[:300]

    unique_users: Dict[int, Dict[str, Any]] = {}
    dedup_skipped = 0
    for u in users:
        try:
            uid = int(u.get("user_id") or 0)
        except (TypeError, ValueError):
            continue
        if uid <= 0:
            continue
        un = (u.get("username") or "").strip().lstrip("@").lower()
        fn = (u.get("full_name") or "").strip()[:120]
        if uid in unique_users:
            dedup_skipped += 1
            if un and not unique_users[uid]["username"]:
                unique_users[uid]["username"] = un
            if fn and not unique_users[uid]["full_name"]:
                unique_users[uid]["full_name"] = fn
            continue
        unique_users[uid] = {"user_id": uid, "username": un, "full_name": fn}

    if not unique_users:
        return {"inserted": 0, "updated": 0, "dedup_skipped": dedup_skipped}

    inserted = 0
    updated = 0

    with db_connect(write=True) as conn:
        for uid, info in unique_users.items():
            uname_clean = info["username"]
            full_name = info["full_name"] or (f"@{uname_clean}" if uname_clean else f"ID {uid}")

            conn.execute("DELETE FROM guarantors WHERE user_id=?", (uid,))
            if uname_clean:
                conn.execute("DELETE FROM guarantors WHERE LOWER(username)=?", (uname_clean,))

            existing_by_id = conn.execute("SELECT * FROM scammers WHERE user_id=?", (uid,)).fetchone()
            existing_by_un = (
                _find_row_by_identity(conn, "scammers", user_id=None, username=uname_clean)
                if uname_clean
                else None
            )
            existing = existing_by_id or existing_by_un
            dup_unlinked = None
            if existing_by_id and existing_by_un and existing_by_id["id"] != existing_by_un["id"]:
                if existing_by_un["user_id"] is None:
                    dup_unlinked = existing_by_un

            if existing:
                old_uname = (existing["username"] or "").strip().lstrip("@").lower()
                target_uname = uname_clean or old_uname
                alias_sources: List[Any] = [existing["extra_usernames"] or ""]
                if old_uname and target_uname and old_uname != target_uname:
                    alias_sources.insert(0, old_uname)
                if dup_unlinked:
                    if dup_unlinked["username"]:
                        alias_sources.append(dup_unlinked["username"])
                    if dup_unlinked["extra_usernames"]:
                        alias_sources.append(dup_unlinked["extra_usernames"])
                final_extra = _serialize_extra_usernames(_merge_username_aliases(target_uname, *alias_sources))
                final_proof_url = clean_proof_url or existing["proof_url"] or (dup_unlinked["proof_url"] if dup_unlinked else "") or ""
                final_proof = clean_proof_text if (clean_proof_url or not existing["proof"]) else existing["proof"]
                safe_uid = uid if not existing["user_id"] else existing["user_id"]
                if dup_unlinked:
                    conn.execute("DELETE FROM scammers WHERE id=?", (dup_unlinked["id"],))
                conn.execute(
                    """
                    UPDATE scammers
                    SET user_id = COALESCE(?, user_id),
                        username = CASE WHEN ? != '' THEN ? ELSE username END,
                        extra_usernames = ?,
                        full_name = CASE WHEN ? != '' THEN ? ELSE full_name END,
                        reason = ?,
                        proof = ?,
                        proof_url = ?,
                        damage = ?,
                        added_by = ?,
                        added_at = ?
                    WHERE id = ?
                    """,
                    (
                        safe_uid,
                        target_uname,
                        target_uname,
                        final_extra,
                        full_name,
                        full_name,
                        clean_reason,
                        final_proof,
                        final_proof_url,
                        clean_damage,
                        int(added_by),
                        now_str,
                        existing["id"],
                    ),
                )
                updated += 1
            else:
                conn.execute(
                    """
                    INSERT INTO scammers (
                        user_id, username, extra_usernames, full_name, reason,
                        proof, proof_url, proof_media_json, damage, added_by, added_at
                    )
                    VALUES (?, ?, '', ?, ?, ?, ?, '[]', ?, ?, ?)
                    """,
                    (
                        uid,
                        uname_clean,
                        full_name,
                        clean_reason,
                        clean_proof_text,
                        clean_proof_url,
                        clean_damage,
                        int(added_by),
                        now_str,
                    ),
                )
                inserted += 1

            if uname_clean or info["full_name"]:
                conn.execute(
                    """
                    INSERT INTO users_cache (user_id, username, extra_usernames, full_name, updated_at)
                    VALUES (?, ?, '', ?, ?)
                    ON CONFLICT(user_id) DO UPDATE SET
                        username = CASE WHEN excluded.username != '' THEN excluded.username ELSE users_cache.username END,
                        full_name = CASE WHEN excluded.full_name != '' THEN excluded.full_name ELSE users_cache.full_name END,
                        updated_at = excluded.updated_at
                    """,
                    (uid, uname_clean, info["full_name"], now_cache_str),
                )

        conn.commit()

    return {"inserted": inserted, "updated": updated, "dedup_skipped": dedup_skipped}


def db_find_scammer(
    user_id: Optional[int] = None,
    username: Optional[str] = None,
    extra_usernames: Optional[List[str]] = None,
) -> Optional[sqlite3.Row]:
    uname_clean = (username or "").strip().lstrip("@").lower()
    with db_connect(write=False) as conn:
        row = _find_row_by_identity(conn, "scammers", user_id=user_id, username=uname_clean, extra_usernames=extra_usernames)
        if row:
            return row

        # Кросс-связка через users_cache / scam_reports, если передан только ID или только username
        if user_id and int(user_id) > 0:
            uc = conn.execute("SELECT username, extra_usernames FROM users_cache WHERE user_id=?", (int(user_id),)).fetchone()
            if uc:
                c_unames = _merge_username_aliases("", uc["username"], uc["extra_usernames"])
                if c_unames:
                    row = _find_row_by_identity(conn, "scammers", user_id=None, username=c_unames[0], extra_usernames=c_unames[1:])
                    if row:
                        return row
        elif uname_clean:
            uc = conn.execute("SELECT user_id FROM users_cache WHERE LOWER(username)=?", (uname_clean,)).fetchone()
            if not uc:
                for cand in conn.execute("SELECT user_id, extra_usernames FROM users_cache WHERE extra_usernames != ''").fetchall():
                    if uname_clean in [u.lower() for u in _parse_extra_usernames(cand["extra_usernames"])]:
                        uc = cand
                        break
            if uc and uc["user_id"]:
                row = _find_row_by_identity(conn, "scammers", user_id=int(uc["user_id"]))
                if row:
                    return row
    return None


def db_get_scammer_by_id(record_id: int) -> Optional[sqlite3.Row]:
    with db_connect(write=False) as conn:
        return conn.execute("SELECT * FROM scammers WHERE id=?", (int(record_id),)).fetchone()


def db_delete_scammer(record_id: int) -> bool:
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
    with db_connect(write=True) as conn:
        row = conn.execute("SELECT user_id, username, entry_type FROM scammers WHERE id=?", (int(record_id),)).fetchone()
        if not row:
            return False
        cur = conn.execute("DELETE FROM scammers WHERE id=?", (int(record_id),))
        etype = (row["entry_type"] if "entry_type" in row.keys() else "") or "scammer"
        if etype == "suspicious":
            tkeys = set()
            if row["user_id"]:
                tkeys.add(build_target_key(int(row["user_id"]), ""))
            if row["username"]:
                tkeys.add(build_target_key(None, str(row["username"])))
            for tk in tkeys:
                if tk and not tk.endswith(":"):
                    conn.execute(
                        """
                        INSERT INTO trust_profiles (target_key, trust_offset, suspicious_exempt, updated_at)
                        VALUES (?, 0, 1, ?)
                        ON CONFLICT(target_key) DO UPDATE SET
                            suspicious_exempt = 1,
                            updated_at = excluded.updated_at
                        """,
                        (tk, now_str),
                    )
        conn.commit()
        return cur.rowcount > 0


def db_get_scammers_page(page: int = 1, page_size: int = 6, entry_filter: str = "all") -> Tuple[List[sqlite3.Row], int, int]:
    ef = (entry_filter or "all").lower()
    where_sql = ""
    params: Tuple[Any, ...] = ()
    if ef == "suspicious":
        where_sql = "WHERE COALESCE(entry_type, 'scammer') = 'suspicious'"
    elif ef == "scammer":
        where_sql = "WHERE COALESCE(entry_type, 'scammer') = 'scammer'"
    with db_connect(write=False) as conn:
        total = int(conn.execute(f"SELECT COUNT(*) AS cnt FROM scammers {where_sql}", params).fetchone()["cnt"])
        total_pages = max(1, math.ceil(total / page_size))
        page = max(1, min(page, total_pages))
        offset = (page - 1) * page_size
        rows = conn.execute(
            f"SELECT * FROM scammers {where_sql} ORDER BY id DESC LIMIT ? OFFSET ?",
            (*params, page_size, offset),
        ).fetchall()
        return rows, total_pages, total


def db_add_or_update_guarantor(
    user_id: Optional[int],
    username: str,
    full_name: str,
    note: str,
    added_by: int,
    extra_usernames: Optional[List[str]] = None,
    preserve_added_at: bool = False,
    role_type: Optional[str] = None,
) -> int:
    uname_clean = (username or "").strip().lstrip("@").lower()
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")

    with db_connect(write=True) as conn:
        if user_id:
            conn.execute("DELETE FROM scammers WHERE user_id=?", (int(user_id),))
        if uname_clean:
            conn.execute("DELETE FROM scammers WHERE LOWER(username)=?", (uname_clean,))

        existing_by_id = None
        if user_id and int(user_id) > 0:
            existing_by_id = conn.execute("SELECT * FROM guarantors WHERE user_id=?", (int(user_id),)).fetchone()
        existing_by_un = _find_row_by_identity(conn, "guarantors", user_id=None, username=uname_clean, extra_usernames=extra_usernames)
        existing = existing_by_id or existing_by_un

        dup_unlinked = None
        if existing_by_id and existing_by_un and existing_by_id["id"] != existing_by_un["id"]:
            if existing_by_un["user_id"] is None:
                dup_unlinked = existing_by_un

        if existing:
            old_uname = (existing["username"] or "").strip().lstrip("@").lower()
            target_uname = uname_clean or old_uname
            alias_sources: List[Any] = [existing["extra_usernames"] or "", extra_usernames or []]
            if old_uname and target_uname and old_uname != target_uname:
                alias_sources.insert(0, old_uname)
            if dup_unlinked:
                if dup_unlinked["username"]:
                    alias_sources.append(dup_unlinked["username"])
                if dup_unlinked["extra_usernames"]:
                    alias_sources.append(dup_unlinked["extra_usernames"])
            final_extra = _serialize_extra_usernames(_merge_username_aliases(target_uname, *alias_sources))
            final_added_at = existing["added_at"] if preserve_added_at and existing["added_at"] else now_str
            old_role = (existing["role_type"] if "role_type" in existing.keys() else "") or "guarantor"
            final_role = role_type if role_type in ("guarantor", "verified") else old_role

            safe_uid = int(user_id) if user_id and not existing["user_id"] else existing["user_id"]
            if dup_unlinked:
                conn.execute("DELETE FROM guarantors WHERE id=?", (dup_unlinked["id"],))

            conn.execute(
                """
                UPDATE guarantors
                SET user_id = COALESCE(?, user_id),
                    username = CASE WHEN ? != '' THEN ? ELSE username END,
                    extra_usernames = ?,
                    full_name = CASE WHEN ? != '' THEN ? ELSE full_name END,
                    note = ?,
                    added_by = ?,
                    added_at = ?,
                    role_type = ?
                WHERE id = ?
                """,
                (
                    safe_uid,
                    target_uname,
                    target_uname,
                    final_extra,
                    full_name,
                    full_name,
                    note,
                    added_by,
                    final_added_at,
                    final_role,
                    existing["id"],
                ),
            )
            conn.commit()
            return int(existing["id"])
        else:
            final_role = role_type if role_type in ("guarantor", "verified") else "guarantor"
            extra_str = _serialize_extra_usernames(_merge_username_aliases(uname_clean, extra_usernames or []))
            cur = conn.execute(
                """
                INSERT INTO guarantors (user_id, username, extra_usernames, full_name, note, proof_url, added_by, added_at, role_type)
                VALUES (?, ?, ?, ?, ?, '', ?, ?, ?)
                """,
                (int(user_id) if user_id else None, uname_clean, extra_str, full_name, note, added_by, now_str, final_role),
            )
            conn.commit()
            return int(cur.lastrowid)


def db_find_guarantor(
    user_id: Optional[int] = None,
    username: Optional[str] = None,
    extra_usernames: Optional[List[str]] = None,
) -> Optional[sqlite3.Row]:
    uname_clean = (username or "").strip().lstrip("@").lower()
    with db_connect(write=False) as conn:
        row = _find_row_by_identity(conn, "guarantors", user_id=user_id, username=uname_clean, extra_usernames=extra_usernames)
        if row:
            return row

        if user_id and int(user_id) > 0:
            uc = conn.execute("SELECT username, extra_usernames FROM users_cache WHERE user_id=?", (int(user_id),)).fetchone()
            if uc:
                c_unames = _merge_username_aliases("", uc["username"], uc["extra_usernames"])
                if c_unames:
                    row = _find_row_by_identity(conn, "guarantors", user_id=None, username=c_unames[0], extra_usernames=c_unames[1:])
                    if row:
                        return row
        elif uname_clean:
            uc = conn.execute("SELECT user_id FROM users_cache WHERE LOWER(username)=?", (uname_clean,)).fetchone()
            if not uc:
                for cand in conn.execute("SELECT user_id, extra_usernames FROM users_cache WHERE extra_usernames != ''").fetchall():
                    if uname_clean in [u.lower() for u in _parse_extra_usernames(cand["extra_usernames"])]:
                        uc = cand
                        break
            if uc and uc["user_id"]:
                row = _find_row_by_identity(conn, "guarantors", user_id=int(uc["user_id"]))
                if row:
                    return row
    return None


def db_get_guarantor_by_id(record_id: int) -> Optional[sqlite3.Row]:
    with db_connect(write=False) as conn:
        return conn.execute("SELECT * FROM guarantors WHERE id=?", (int(record_id),)).fetchone()


def db_delete_guarantor(record_id: int) -> bool:
    with db_connect(write=True) as conn:
        cur = conn.execute("DELETE FROM guarantors WHERE id=?", (int(record_id),))
        conn.commit()
        return cur.rowcount > 0


def db_get_guarantors_page(page: int = 1, page_size: int = 6) -> Tuple[List[sqlite3.Row], int, int]:
    with db_connect(write=False) as conn:
        total = int(conn.execute("SELECT COUNT(*) AS cnt FROM guarantors").fetchone()["cnt"])
        total_pages = max(1, math.ceil(total / page_size))
        page = max(1, min(page, total_pages))
        offset = (page - 1) * page_size
        rows = conn.execute(
            "SELECT * FROM guarantors ORDER BY id DESC LIMIT ? OFFSET ?",
            (page_size, offset),
        ).fetchall()
        return rows, total_pages, total


def build_target_key(user_id: Optional[int], username: str) -> str:
    if user_id:
        return f"id:{user_id}"
    uname = (username or "").strip().lstrip("@").lower()
    return f"un:{uname[:32]}"


def db_get_votes(target_key: str) -> Tuple[int, int]:
    with db_connect(write=False) as conn:
        likes = int(
            conn.execute(
                "SELECT COUNT(*) FROM user_votes WHERE target_key=? AND vote_type='like'",
                (target_key,),
            ).fetchone()[0]
        )
        dislikes = int(
            conn.execute(
                "SELECT COUNT(*) FROM user_votes WHERE target_key=? AND vote_type='dislike'",
                (target_key,),
            ).fetchone()[0]
        )
    return likes, dislikes


def db_get_trust_state(
    target_key: str,
    likes: Optional[int] = None,
    dislikes: Optional[int] = None,
    user_id: Optional[int] = None,
    username: str = "",
) -> Dict[str, Any]:
    if likes is None or dislikes is None:
        likes, dislikes = db_get_votes(target_key)

    alt_keys = [target_key]
    if user_id:
        alt_keys.append(build_target_key(int(user_id), ""))
    if username:
        alt_keys.append(build_target_key(None, username))
    alt_keys = [k for k in dict.fromkeys(alt_keys) if k and not k.endswith(":")]

    offset = 0
    exempt = False
    vol_rep_bonus = 0
    eff_uid = int(user_id) if user_id and int(user_id) > 0 else None
    if not eff_uid and username:
        known_t = db_lookup_known_identity(user_id=None, username=username)
        if known_t.get("user_id"):
            eff_uid = int(known_t["user_id"])

    with db_connect(write=False) as conn:
        for k in alt_keys:
            row = conn.execute("SELECT trust_offset, suspicious_exempt FROM trust_profiles WHERE target_key=?", (k,)).fetchone()
            if row:
                offset = int(row["trust_offset"] or 0)
                if int(row["suspicious_exempt"] or 0) == 1:
                    exempt = True
                break
        if eff_uid:
            vrow = conn.execute("SELECT rep_earned, is_banned FROM volunteers WHERE user_id=?", (eff_uid,)).fetchone()
            if vrow and int(vrow["is_banned"] or 0) == 0:
                vol_rep_bonus = max(0, int(vrow["rep_earned"] or 0))

    total_likes = int(likes) + vol_rep_bonus
    score = max(0, min(100, 50 + total_likes * 10 - int(dislikes) * 10 + offset))
    return {
        "score": score,
        "likes": total_likes,
        "dislikes": int(dislikes),
        "offset": offset,
        "suspicious_exempt": exempt,
        "volunteer_rep": vol_rep_bonus,
    }


def db_sync_auto_suspicious(
    target_key: str,
    user_id: Optional[int],
    username: str = "",
    full_name: str = "",
) -> Optional[sqlite3.Row]:
    """
    Если доверенность < 10/100 и пользователь не защищён (не официальный гарант/проверенный и не оправдан админом),
    автоматически заносит его в базу со статусом entry_type='suspicious'.
    """
    st = db_get_trust_state(target_key, user_id=user_id, username=username)
    if st["score"] >= 10 or st["suspicious_exempt"]:
        return None
    existing_scam = db_find_scammer(user_id=user_id, username=username)
    if existing_scam:
        return existing_scam
    existing_guar = db_find_guarantor(user_id=user_id, username=username)
    if existing_guar:
        return None
    uname_clean = (username or "").strip().lstrip("@").lower()
    disp_name = (full_name or "").strip() or (f"@{uname_clean}" if uname_clean else f"ID {user_id}")
    rec_id = db_add_or_update_scammer(
        user_id=user_id,
        username=uname_clean,
        full_name=disp_name,
        reason=f"Низкий рейтинг доверенности ({st['score']}/100)",
        proof="Автоматически по рейтингу доверенности (<10)",
        damage="Подозрительный профиль",
        added_by=0,
        entry_type="suspicious",
    )
    return db_get_scammer_by_id(rec_id)


def db_cast_vote_once(target_key: str, voter_id: int, vote_type: str) -> Tuple[bool, int, int]:
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
    with db_connect(write=True) as conn:
        existing = conn.execute(
            "SELECT id FROM user_votes WHERE target_key=? AND voter_id=?",
            (target_key, int(voter_id)),
        ).fetchone()
        if existing:
            likes = int(conn.execute("SELECT COUNT(*) FROM user_votes WHERE target_key=? AND vote_type='like'", (target_key,)).fetchone()[0])
            dislikes = int(conn.execute("SELECT COUNT(*) FROM user_votes WHERE target_key=? AND vote_type='dislike'", (target_key,)).fetchone()[0])
            return False, likes, dislikes

        conn.execute(
            "INSERT INTO user_votes (target_key, voter_id, vote_type, voted_at) VALUES (?, ?, ?, ?)",
            (target_key, int(voter_id), vote_type, now_str),
        )
        conn.commit()
        likes = int(conn.execute("SELECT COUNT(*) FROM user_votes WHERE target_key=? AND vote_type='like'", (target_key,)).fetchone()[0])
        dislikes = int(conn.execute("SELECT COUNT(*) FROM user_votes WHERE target_key=? AND vote_type='dislike'", (target_key,)).fetchone()[0])
        return True, likes, dislikes


def db_create_guarantor_catalog(
    owner_user_id: int,
    owner_username: str,
    owner_name: str,
    title: str,
) -> int:
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
    with db_connect(write=True) as conn:
        cur = conn.execute(
            """
            INSERT INTO guarantor_catalogs (owner_user_id, owner_username, owner_name, title, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                int(owner_user_id),
                (owner_username or "").strip().lstrip("@").lower(),
                (owner_name or "").strip()[:100],
                (title or "Мои рученники").strip()[:80],
                now_str,
            ),
        )
        conn.commit()
        return int(cur.lastrowid)


def db_get_guarantor_catalogs(owner_user_id: int) -> List[sqlite3.Row]:
    with db_connect(write=False) as conn:
        return conn.execute(
            """
            SELECT c.*, COUNT(v.id) AS vouches_count
            FROM guarantor_catalogs c
            LEFT JOIN guarantor_vouches v ON v.catalog_id = c.id
            WHERE c.owner_user_id = ?
            GROUP BY c.id
            ORDER BY c.id DESC
            """,
            (int(owner_user_id),),
        ).fetchall()


def db_get_guarantor_catalog_by_id(cat_id: int) -> Optional[sqlite3.Row]:
    with db_connect(write=False) as conn:
        return conn.execute("SELECT * FROM guarantor_catalogs WHERE id=?", (int(cat_id),)).fetchone()


def db_delete_guarantor_catalog(cat_id: int, owner_user_id: int) -> bool:
    with db_connect(write=True) as conn:
        cat = conn.execute(
            "SELECT id FROM guarantor_catalogs WHERE id=? AND owner_user_id=?",
            (int(cat_id), int(owner_user_id)),
        ).fetchone()
        if not cat:
            return False
        conn.execute("DELETE FROM guarantor_vouches WHERE catalog_id=?", (int(cat_id),))
        cur = conn.execute("DELETE FROM guarantor_catalogs WHERE id=?", (int(cat_id),))
        conn.commit()
        return cur.rowcount > 0


def db_add_guarantor_vouch(
    catalog_id: int,
    owner_user_id: int,
    target_user_id: Optional[int],
    target_username: str,
    target_name: str,
    limit_text: str,
) -> int:
    uname_clean = (target_username or "").strip().lstrip("@").lower()
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
    with db_connect(write=True) as conn:
        existing = None
        if target_user_id:
            existing = conn.execute(
                "SELECT id FROM guarantor_vouches WHERE catalog_id=? AND target_user_id=?",
                (int(catalog_id), int(target_user_id)),
            ).fetchone()
        if not existing and uname_clean:
            existing = conn.execute(
                "SELECT id FROM guarantor_vouches WHERE catalog_id=? AND LOWER(target_username)=?",
                (int(catalog_id), uname_clean),
            ).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE guarantor_vouches
                SET target_user_id = COALESCE(?, target_user_id),
                    target_username = CASE WHEN ? != '' THEN ? ELSE target_username END,
                    target_name = CASE WHEN ? != '' THEN ? ELSE target_name END,
                    limit_text = ?,
                    created_at = ?
                WHERE id = ?
                """,
                (
                    int(target_user_id) if target_user_id else None,
                    uname_clean,
                    uname_clean,
                    (target_name or "").strip()[:120],
                    (target_name or "").strip()[:120],
                    (limit_text or "Ручение")[:100],
                    now_str,
                    existing["id"],
                ),
            )
            conn.commit()
            return int(existing["id"])
        cur = conn.execute(
            """
            INSERT INTO guarantor_vouches (
                catalog_id, owner_user_id, target_user_id, target_username, target_name, limit_text, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(catalog_id),
                int(owner_user_id),
                int(target_user_id) if target_user_id else None,
                uname_clean,
                (target_name or "").strip()[:120],
                (limit_text or "Ручение")[:100],
                now_str,
            ),
        )
        conn.commit()
        return int(cur.lastrowid)


def db_get_catalog_vouches(catalog_id: int) -> List[sqlite3.Row]:
    with db_connect(write=False) as conn:
        return conn.execute(
            "SELECT * FROM guarantor_vouches WHERE catalog_id=? ORDER BY id DESC",
            (int(catalog_id),),
        ).fetchall()


def db_delete_guarantor_vouch(vouch_id: int, owner_user_id: int) -> bool:
    with db_connect(write=True) as conn:
        cur = conn.execute(
            "DELETE FROM guarantor_vouches WHERE id=? AND owner_user_id=?",
            (int(vouch_id), int(owner_user_id)),
        )
        conn.commit()
        return cur.rowcount > 0


def db_find_guarantor_vouch(
    user_id: Optional[int] = None,
    username: Optional[str] = None,
    extra_usernames: Optional[List[str]] = None,
) -> Optional[Dict[str, Any]]:
    cand_unames = _merge_username_aliases("", [username] if username else [], extra_usernames or [])
    with db_connect(write=False) as conn:
        vouch_row = None
        if user_id and int(user_id) > 0:
            vouch_row = conn.execute(
                "SELECT * FROM guarantor_vouches WHERE target_user_id=? ORDER BY id DESC LIMIT 1",
                (int(user_id),),
            ).fetchone()
        if not vouch_row and cand_unames:
            for un in cand_unames:
                vouch_row = conn.execute(
                    "SELECT * FROM guarantor_vouches WHERE LOWER(target_username)=? ORDER BY id DESC LIMIT 1",
                    (un,),
                ).fetchone()
                if vouch_row:
                    break
        if not vouch_row:
            return None

        cat_row = conn.execute("SELECT * FROM guarantor_catalogs WHERE id=?", (vouch_row["catalog_id"],)).fetchone()
        guar_owner = conn.execute("SELECT * FROM guarantors WHERE user_id=?", (vouch_row["owner_user_id"],)).fetchone()
        if not guar_owner:
            return None

        owner_uname = (guar_owner["username"] or (cat_row["owner_username"] if cat_row else "") or "").strip().lstrip("@")
        owner_name = (guar_owner["full_name"] or (cat_row["owner_name"] if cat_row else "") or f"ID {vouch_row['owner_user_id']}").strip()
        return {
            "vouch_id": int(vouch_row["id"]),
            "catalog_id": int(vouch_row["catalog_id"]),
            "catalog_title": (cat_row["title"] if cat_row else "Рученники") or "Рученники",
            "limit_text": vouch_row["limit_text"],
            "created_at": vouch_row["created_at"],
            "owner_user_id": int(vouch_row["owner_user_id"]),
            "owner_username": owner_uname,
            "owner_name": owner_name,
            "owner_role_type": (guar_owner["role_type"] if "role_type" in guar_owner.keys() else "guarantor") or "guarantor",
        }


def db_log_check(checker_id: int, query_text: str, result_type: str) -> None:
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
    with db_connect(write=True) as conn:
        conn.execute(
            "INSERT INTO check_logs (checker_id, query_text, is_scammer, result_type, checked_at) VALUES (?, ?, ?, ?, ?)",
            (checker_id, query_text[:120], 1 if result_type == "scammer" else 0, result_type, now_str),
        )
        conn.commit()


def db_record_started_user(user_id: Optional[int], username: str = "", full_name: str = "") -> None:
    if not user_id or int(user_id) <= 0:
        return
    uid = int(user_id)
    uname_clean = (username or "").strip().lstrip("@").lower()
    name_clean = (full_name or "").strip()
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
    with db_connect(write=True) as conn:
        existing = conn.execute(
            "SELECT username, full_name FROM bot_started_users WHERE user_id=?",
            (uid,),
        ).fetchone()
        if existing:
            if existing["username"] == uname_clean and existing["full_name"] == name_clean:
                return
            conn.execute(
                "UPDATE bot_started_users SET username=?, full_name=? WHERE user_id=?",
                (uname_clean, name_clean, uid),
            )
        else:
            conn.execute(
                "INSERT INTO bot_started_users (user_id, username, full_name, started_at) VALUES (?, ?, ?, ?)",
                (uid, uname_clean, name_clean, now_str),
            )
        conn.commit()


def db_get_stats() -> dict:
    with db_connect(write=False) as conn:
        total_scammers = int(conn.execute("SELECT COUNT(*) FROM scammers WHERE COALESCE(entry_type, 'scammer')='scammer'").fetchone()[0])
        total_suspicious = int(conn.execute("SELECT COUNT(*) FROM scammers WHERE COALESCE(entry_type, 'scammer')='suspicious'").fetchone()[0])
        total_guarantors = int(conn.execute("SELECT COUNT(*) FROM guarantors").fetchone()[0])
        total_checks = int(conn.execute("SELECT COUNT(*) FROM check_logs").fetchone()[0])
        scammer_hits = int(conn.execute("SELECT COUNT(*) FROM check_logs WHERE is_scammer=1").fetchone()[0])
        total_votes = int(conn.execute("SELECT COUNT(*) FROM user_votes").fetchone()[0])
        pending_reports = int(conn.execute("SELECT COUNT(*) FROM scam_reports WHERE status='pending'").fetchone()[0])
        total_mods = int(conn.execute("SELECT COUNT(*) FROM moderators").fetchone()[0])
        total_agreed = int(conn.execute("SELECT COUNT(*) FROM user_agreements").fetchone()[0])
        total_started = int(conn.execute("SELECT COUNT(*) FROM bot_started_users").fetchone()[0])
    return {
        "total_scammers": total_scammers,
        "total_suspicious": total_suspicious,
        "total_guarantors": total_guarantors,
        "total_checks": total_checks,
        "scammer_hits": scammer_hits,
        "total_votes": total_votes,
        "pending_reports": pending_reports,
        "total_mods": total_mods,
        "total_agreed": total_agreed,
        "total_started": max(total_started, total_agreed),
    }


def _ensure_pro_row(conn: sqlite3.Connection, user_id: int) -> None:
    uid = int(user_id)
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    conn.execute(
        """
        INSERT OR IGNORE INTO pro_profiles (
            user_id, expires_at, pro_banned, bg_type, bg_value,
            emoji_char, emoji_custom_id, prefix,
            hide_username, hide_reputation, hide_vote_buttons,
            notify_checks, notify_reports, disable_ads, updated_at
        ) VALUES (?, 0, 0, 'none', '', '', '', '', 0, 0, 0, 1, 1, 1, ?)
        """,
        (uid, now_str),
    )


def db_get_pro_profile(user_id: Optional[int], username: str = "") -> Optional[Dict[str, Any]]:
    eff_uid = int(user_id) if user_id and int(user_id) > 0 else None
    if not eff_uid and username:
        known = db_lookup_known_identity(user_id=None, username=username)
        if known.get("user_id"):
            eff_uid = int(known["user_id"])
    if not eff_uid:
        return None
    with db_connect(write=False) as conn:
        row = conn.execute("SELECT * FROM pro_profiles WHERE user_id=?", (eff_uid,)).fetchone()
    return dict(row) if row else None


def db_get_effective_pro_state(user_id: Optional[int], username: str = "") -> Dict[str, Any]:
    raw = db_get_pro_profile(user_id=user_id, username=username)
    eff_uid = int(raw["user_id"]) if raw else (int(user_id) if user_id and int(user_id) > 0 else None)
    now = time.time()
    if not raw:
        return {
            "user_id": eff_uid,
            "active": False,
            "has_subscription": False,
            "pro_banned": False,
            "expires_at": 0.0,
            "expires_str": "-",
            "remaining_days": 0,
            "bg_type": "none",
            "bg_value": "",
            "emoji_char": "",
            "emoji_custom_id": "",
            "prefix": "",
            "hide_username": False,
            "hide_reputation": False,
            "hide_vote_buttons": False,
            "notify_checks": True,
            "notify_reports": True,
            "disable_ads": False,
        }
    exp = float(raw.get("expires_at") or 0)
    banned = bool(int(raw.get("pro_banned") or 0) == 1)
    has_sub = exp > now
    active = bool(has_sub and not banned)
    rem_days = max(0, int(math.ceil((exp - now) / 86400.0))) if has_sub else 0
    exp_str = datetime.fromtimestamp(exp).strftime("%d.%m.%Y %H:%M") if exp > 0 else "-"
    return {
        "user_id": eff_uid,
        "active": active,
        "has_subscription": has_sub,
        "pro_banned": banned,
        "expires_at": exp,
        "expires_str": exp_str,
        "remaining_days": rem_days,
        "bg_type": (raw.get("bg_type") or "none").strip() or "none",
        "bg_value": (raw.get("bg_value") or "").strip(),
        "emoji_char": (raw.get("emoji_char") or "").strip(),
        "emoji_custom_id": (raw.get("emoji_custom_id") or "").strip(),
        "prefix": (raw.get("prefix") or "").strip(),
        "hide_username": bool(int(raw.get("hide_username") or 0) == 1),
        "hide_reputation": bool(int(raw.get("hide_reputation") or 0) == 1),
        "hide_vote_buttons": bool(int(raw.get("hide_vote_buttons") or 0) == 1),
        "notify_checks": bool(int(raw.get("notify_checks") or 0) == 1),
        "notify_reports": bool(int(raw.get("notify_reports") or 0) == 1),
        "disable_ads": bool(int(raw.get("disable_ads") or 0) == 1) if active else False,
    }


def db_activate_pro(user_id: int, days: int = 30) -> float:
    uid = int(user_id)
    now = time.time()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    with db_connect(write=True) as conn:
        _ensure_pro_row(conn, uid)
        row = conn.execute("SELECT expires_at FROM pro_profiles WHERE user_id=?", (uid,)).fetchone()
        base_ts = max(now, float(row["expires_at"] or 0)) if row else now
        new_exp = base_ts + max(1, int(days)) * 86400.0
        conn.execute(
            "UPDATE pro_profiles SET expires_at=?, disable_ads=1, updated_at=? WHERE user_id=?",
            (new_exp, now_str, uid),
        )
        conn.commit()
    return new_exp


def db_revoke_pro(user_id: int) -> None:
    uid = int(user_id)
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    with db_connect(write=True) as conn:
        _ensure_pro_row(conn, uid)
        conn.execute("UPDATE pro_profiles SET expires_at=0, updated_at=? WHERE user_id=?", (now_str, uid))
        conn.commit()


def db_set_pro_banned(user_id: int, banned: bool) -> None:
    uid = int(user_id)
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    with db_connect(write=True) as conn:
        _ensure_pro_row(conn, uid)
        conn.execute(
            "UPDATE pro_profiles SET pro_banned=?, updated_at=? WHERE user_id=?",
            (1 if banned else 0, now_str, uid),
        )
        conn.commit()


def db_update_pro_setting(user_id: int, **kwargs: Any) -> None:
    allowed = {
        "bg_type",
        "bg_value",
        "emoji_char",
        "emoji_custom_id",
        "prefix",
        "hide_username",
        "hide_reputation",
        "hide_vote_buttons",
        "notify_checks",
        "notify_reports",
        "disable_ads",
    }
    updates = {k: v for k, v in kwargs.items() if k in allowed}
    if not updates:
        return
    uid = int(user_id)
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    with db_connect(write=True) as conn:
        _ensure_pro_row(conn, uid)
        cols = ", ".join(f"{k}=?" for k in updates.keys())
        vals = list(updates.values()) + [now_str, uid]
        conn.execute(f"UPDATE pro_profiles SET {cols}, updated_at=? WHERE user_id=?", vals)
        conn.commit()


def db_clear_pro_bg(user_id: int) -> None:
    db_update_pro_setting(user_id, bg_type="none", bg_value="")


def db_clear_pro_emoji(user_id: int) -> None:
    db_update_pro_setting(user_id, emoji_char="", emoji_custom_id="")


def db_clear_pro_prefix(user_id: int) -> None:
    db_update_pro_setting(user_id, prefix="")


def db_list_pro_users_page(page: int = 1, page_size: int = 8) -> Tuple[List[Dict[str, Any]], int]:
    now = time.time()
    offset = max(0, (int(page) - 1) * int(page_size))
    with db_connect(write=False) as conn:
        total = int(
            conn.execute(
                "SELECT COUNT(*) FROM pro_profiles WHERE expires_at > ? OR pro_banned = 1",
                (now,),
            ).fetchone()[0]
        )
        rows = conn.execute(
            """
            SELECT p.*, uc.username AS cached_username, uc.full_name AS cached_name
            FROM pro_profiles p
            LEFT JOIN users_cache uc ON uc.user_id = p.user_id
            WHERE p.expires_at > ? OR p.pro_banned = 1
            ORDER BY p.expires_at DESC, p.updated_at DESC
            LIMIT ? OFFSET ?
            """,
            (now, int(page_size), offset),
        ).fetchall()
    return [dict(r) for r in rows], total


def db_save_pro_invoice(
    invoice_key: str,
    user_id: int,
    provider: str,
    plan: str,
    amount_label: str,
    external_id: str = "",
    pay_url: str = "",
    status: str = "pending",
) -> None:
    now = time.time()
    with db_connect(write=True) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO pro_invoices (
                invoice_key, user_id, provider, plan, amount_label, external_id, pay_url, status, created_at, paid_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (
                invoice_key,
                int(user_id),
                provider,
                plan,
                amount_label,
                str(external_id),
                pay_url,
                status,
                now,
            ),
        )
        conn.commit()


def db_get_pro_invoice(invoice_key: str) -> Optional[Dict[str, Any]]:
    with db_connect(write=False) as conn:
        row = conn.execute("SELECT * FROM pro_invoices WHERE invoice_key=?", (invoice_key,)).fetchone()
    return dict(row) if row else None


def db_mark_pro_invoice_status(invoice_key: str, status: str) -> None:
    paid_at = time.time() if status == "paid" else 0.0
    with db_connect(write=True) as conn:
        conn.execute(
            "UPDATE pro_invoices SET status=?, paid_at=CASE WHEN ? > 0 THEN ? ELSE paid_at END WHERE invoice_key=?",
            (status, paid_at, paid_at, invoice_key),
        )
        conn.commit()


def cryptobot_create_invoice(user_id: int, plan: str, amount_usd: float) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    if not CRYPTOBOT_TOKEN:
        return False, "Токен CryptoBot не настроен.", None
    plan_label = "Год (скидка 15%)" if plan == "year" else "Месяц"
    payload = {
        "currency_type": "fiat",
        "fiat": "USD",
        "amount": f"{amount_usd:.2f}",
        "description": f"{BOT_NAME} PRO ({plan_label})",
        "payload": f"pro:{int(user_id)}:{plan}",
        "expires_in": 3600,
    }
    try:
        resp = requests.post(
            "https://pay.crypt.bot/api/createInvoice",
            headers={"Crypto-Pay-API-Token": CRYPTOBOT_TOKEN},
            json=payload,
            timeout=12,
        )
        data = resp.json()
        if not data.get("ok"):
            err_obj = data.get("error") or {}
            err_name = err_obj.get("name") or str(err_obj) or "API_ERROR"
            return False, f"Ошибка CryptoBot: {err_name}", None
        res = data.get("result") or {}
        inv_id = str(res.get("invoice_id") or "")
        pay_url = str(res.get("bot_invoice_url") or res.get("mini_app_invoice_url") or res.get("pay_url") or "")
        if not inv_id or not pay_url:
            return False, "CryptoBot вернул пустой счёт.", None
        return True, "", {"invoice_id": inv_id, "pay_url": pay_url}
    except Exception as e:
        logger.warning("CryptoBot createInvoice error: %s", e)
        return False, "Не удалось подключиться к CryptoBot. Попробуйте позже.", None


def cryptobot_check_invoice(external_id: str) -> Tuple[bool, str, str]:
    if not CRYPTOBOT_TOKEN:
        return False, "error", "Токен CryptoBot не настроен."
    try:
        resp = requests.get(
            "https://pay.crypt.bot/api/getInvoices",
            headers={"Crypto-Pay-API-Token": CRYPTOBOT_TOKEN},
            params={"invoice_ids": str(external_id)},
            timeout=12,
        )
        data = resp.json()
        if not data.get("ok"):
            return False, "error", "Не удалось получить статус счёта от CryptoBot."
        items = (data.get("result") or {}).get("items") or []
        if not items:
            return False, "not_found", "Счёт не найден в CryptoBot."
        st = str(items[0].get("status") or "active").lower()
        return True, st, ""
    except Exception as e:
        logger.warning("CryptoBot getInvoices error: %s", e)
        return False, "error", "Временная ошибка соединения с CryptoBot."


def _format_ban_remaining(seconds_left: float) -> str:
    secs = max(0, int(math.ceil(seconds_left)))
    days, rem = divmod(secs, 86400)
    hours, rem = divmod(rem, 3600)
    mins, s = divmod(rem, 60)
    parts: List[str] = []
    if days > 0:
        parts.append(f"{days} дн.")
    if hours > 0:
        parts.append(f"{hours} ч.")
    if mins > 0:
        parts.append(f"{mins} мин.")
    if not parts:
        parts.append(f"{max(1, s)} сек.")
    return " ".join(parts)


def db_ban_user(user_id: int, minutes: int, reason: str, banned_by: Optional[int]) -> float:
    uid = int(user_id)
    now = time.time()
    until_ts = now + max(1, int(minutes)) * 60.0
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    clean_reason = (reason or "").strip() or "Нарушение правил бота"
    with db_connect(write=True) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO user_bans (user_id, reason, banned_until, banned_by, banned_at, notified_unban)
            VALUES (?, ?, ?, ?, ?, 0)
            """,
            (uid, clean_reason, until_ts, int(banned_by) if banned_by else None, now_str),
        )
        conn.commit()
    return until_ts


def db_unban_user(user_id: int) -> bool:
    uid = int(user_id)
    with db_connect(write=True) as conn:
        cur = conn.execute("DELETE FROM user_bans WHERE user_id=?", (uid,))
        conn.commit()
        return cur.rowcount > 0


def db_get_active_ban(user_id: Optional[int]) -> Optional[Dict[str, Any]]:
    if not user_id:
        return None
    uid = int(user_id)
    with db_connect(write=False) as conn:
        row = conn.execute("SELECT * FROM user_bans WHERE user_id=?", (uid,)).fetchone()
    if not row:
        return None
    data = dict(row)
    if float(data.get("banned_until") or 0) <= time.time():
        return None
    return data


def db_pop_expired_bans() -> List[Dict[str, Any]]:
    now = time.time()
    with db_connect(write=True) as conn:
        rows = conn.execute("SELECT * FROM user_bans WHERE banned_until <= ?", (now,)).fetchall()
        expired = [dict(r) for r in rows]
        if expired:
            conn.execute("DELETE FROM user_bans WHERE banned_until <= ?", (now,))
            conn.commit()
    return expired


def db_list_bans_page(page: int = 1, page_size: int = 8) -> Tuple[List[Dict[str, Any]], int]:
    now = time.time()
    offset = max(0, (int(page) - 1) * int(page_size))
    with db_connect(write=False) as conn:
        total = int(conn.execute("SELECT COUNT(*) FROM user_bans WHERE banned_until > ?", (now,)).fetchone()[0])
        rows = conn.execute(
            """
            SELECT b.*, uc.username AS cached_username, uc.full_name AS cached_name
            FROM user_bans b
            LEFT JOIN users_cache uc ON uc.user_id = b.user_id
            WHERE b.banned_until > ?
            ORDER BY b.banned_until DESC
            LIMIT ? OFFSET ?
            """,
            (now, int(page_size), offset),
        ).fetchall()
    return [dict(r) for r in rows], total


def db_get_broadcast_recipients(skip_pro_ads_disabled: bool = True) -> List[int]:
    now = time.time()
    with db_connect(write=False) as conn:
        rows = conn.execute("""
            SELECT user_id FROM bot_started_users
            UNION
            SELECT user_id FROM user_agreements
        """).fetchall()
        all_ids = {int(r[0]) for r in rows if r and r[0] and int(r[0]) > 0}
        if skip_pro_ads_disabled and all_ids:
            pro_rows = conn.execute(
                "SELECT user_id FROM pro_profiles WHERE expires_at > ? AND pro_banned = 0 AND disable_ads = 1",
                (now,),
            ).fetchall()
            skip_ids = {int(r[0]) for r in pro_rows if r and r[0]}
            all_ids -= skip_ids
    return sorted(all_ids)


def db_increment_profile_check_count(
    target_key: str,
    user_id: Optional[int] = None,
    username: str = "",
) -> int:
    canon_key = build_target_key(user_id, username) if (user_id or username) else target_key
    if not canon_key or canon_key.endswith(":"):
        return 0
    un_clean = (username or "").strip().lstrip("@").lower()
    un_key = f"un:{un_clean}" if (user_id and un_clean) else ""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    with db_connect(write=True) as conn:
        if un_key and un_key != canon_key:
            old_un = conn.execute(
                "SELECT checks_count FROM profile_search_counts WHERE target_key=?",
                (un_key,),
            ).fetchone()
            if old_un and int(old_un["checks_count"] or 0) > 0:
                old_cnt = int(old_un["checks_count"] or 0)
                conn.execute(
                    """
                    INSERT INTO profile_search_counts (target_key, checks_count, last_checked_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(target_key) DO UPDATE SET
                        checks_count = profile_search_counts.checks_count + excluded.checks_count,
                        last_checked_at = excluded.last_checked_at
                    """,
                    (canon_key, old_cnt, now_str),
                )
                conn.execute("DELETE FROM profile_search_counts WHERE target_key=?", (un_key,))

        conn.execute(
            """
            INSERT INTO profile_search_counts (target_key, checks_count, last_checked_at)
            VALUES (?, 1, ?)
            ON CONFLICT(target_key) DO UPDATE SET
                checks_count = profile_search_counts.checks_count + 1,
                last_checked_at = excluded.last_checked_at
            """,
            (canon_key, now_str),
        )
        row = conn.execute(
            "SELECT checks_count FROM profile_search_counts WHERE target_key=?",
            (canon_key,),
        ).fetchone()
        conn.commit()
        return int(row["checks_count"] or 1) if row else 1


def db_get_profile_check_count(
    target_key: str,
    user_id: Optional[int] = None,
    username: str = "",
) -> int:
    keys = []
    if user_id and int(user_id) > 0:
        keys.append(f"id:{int(user_id)}")
    un_clean = (username or "").strip().lstrip("@").lower()
    if un_clean:
        keys.append(f"un:{un_clean}")
    if target_key:
        keys.append(target_key)
    keys = [k for k in dict.fromkeys(keys) if k and not k.endswith(":")]
    if not keys:
        return 0
    total = 0
    with db_connect(write=False) as conn:
        for k in keys:
            r = conn.execute(
                "SELECT checks_count FROM profile_search_counts WHERE target_key=?",
                (k,),
            ).fetchone()
            if r:
                total += int(r["checks_count"] or 0)
    return total


def db_get_user_settings(user_id: Optional[int], username: str = "") -> Dict[str, bool]:
    eff_uid = int(user_id) if user_id and int(user_id) > 0 else None
    if not eff_uid and username:
        known = db_lookup_known_identity(user_id=None, username=username)
        if known.get("user_id"):
            eff_uid = int(known["user_id"])
    defaults = {
        "show_check_photos": True,
        "show_avatars": True,
        "hide_own_avatar": False,
    }
    if not eff_uid:
        return defaults
    with db_connect(write=False) as conn:
        row = conn.execute("SELECT * FROM user_settings WHERE user_id=?", (eff_uid,)).fetchone()
    if not row:
        return defaults
    return {
        "show_check_photos": bool(int(row["show_check_photos"] if "show_check_photos" in row.keys() else 1) == 1),
        "show_avatars": bool(int(row["show_avatars"] if "show_avatars" in row.keys() else 1) == 1),
        "hide_own_avatar": bool(int(row["hide_own_avatar"] if "hide_own_avatar" in row.keys() else 0) == 1),
    }


def db_toggle_user_setting(user_id: int, field: str) -> Dict[str, bool]:
    allowed = ("show_check_photos", "show_avatars", "hide_own_avatar")
    if field not in allowed:
        return db_get_user_settings(user_id)
    uid = int(user_id)
    cur = db_get_user_settings(uid)
    new_val = 0 if cur[field] else 1
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    with db_connect(write=True) as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO user_settings (user_id, show_check_photos, show_avatars, hide_own_avatar, updated_at)
            VALUES (?, 1, 1, 0, ?)
            """,
            (uid, now_str),
        )
        conn.execute(
            f"UPDATE user_settings SET {field}=?, updated_at=? WHERE user_id=?",
            (new_val, now_str, uid),
        )
        conn.commit()
    return db_get_user_settings(uid)


def db_claim_volunteer_promo_once(user_id: int) -> bool:
    uid = int(user_id)
    with db_connect(write=True) as conn:
        row = conn.execute(
            "SELECT volunteer_promo_sent FROM user_agreements WHERE user_id=?",
            (uid,),
        ).fetchone()
        if not row:
            return False
        already = int(row["volunteer_promo_sent"] or 0) if "volunteer_promo_sent" in row.keys() else 0
        if already:
            return False
        conn.execute("UPDATE user_agreements SET volunteer_promo_sent=1 WHERE user_id=?", (uid,))
        conn.commit()
        return True


def db_get_volunteer(user_id: Optional[int], username: str = "") -> Optional[Dict[str, Any]]:
    eff_uid = int(user_id) if user_id and int(user_id) > 0 else None
    if not eff_uid and username:
        known = db_lookup_known_identity(user_id=None, username=username)
        if known.get("user_id"):
            eff_uid = int(known["user_id"])
    if not eff_uid:
        return None
    with db_connect(write=False) as conn:
        row = conn.execute("SELECT * FROM volunteers WHERE user_id=?", (eff_uid,)).fetchone()
    return dict(row) if row else None


def db_join_volunteer(user_id: int) -> Tuple[bool, str]:
    uid = int(user_id)
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
    with db_connect(write=True) as conn:
        existing = conn.execute("SELECT * FROM volunteers WHERE user_id=?", (uid,)).fetchone()
        if existing:
            if int(existing["is_banned"] or 0) == 1:
                return False, "Вы были исключены из программы волонтёрства за нарушение правил и больше не можете участвовать."
            return True, "Вы уже участвуете в программе волонтёрства!"
        conn.execute(
            """
            INSERT INTO volunteers (
                user_id, joined_at, submitted_count, approved_count, rejected_count,
                rep_earned, warnings_count, is_banned, ban_reason, updated_at
            ) VALUES (?, ?, 0, 0, 0, 0, 0, 0, '', ?)
            """,
            (uid, now_str, now_str),
        )
        conn.commit()
    return True, "Вы успешно вступили в программу волонтёрства!"


def db_get_volunteer_public_stats(user_id: Optional[int], username: str = "") -> Optional[Dict[str, Any]]:
    row = db_get_volunteer(user_id=user_id, username=username)
    if not row:
        return None
    if int(row.get("is_banned") or 0) == 1:
        return {
            "is_active": False,
            "is_banned": True,
            "approved_count": int(row.get("approved_count") or 0),
        }
    return {
        "is_active": True,
        "is_banned": False,
        "approved_count": int(row.get("approved_count") or 0),
        "submitted_count": int(row.get("submitted_count") or 0),
        "rejected_count": int(row.get("rejected_count") or 0),
        "rep_earned": int(row.get("rep_earned") or 0),
        "warnings_count": int(row.get("warnings_count") or 0),
        "joined_at": row.get("joined_at") or "",
    }


def db_record_volunteer_submit(user_id: int) -> None:
    uid = int(user_id)
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
    with db_connect(write=True) as conn:
        conn.execute(
            "UPDATE volunteers SET submitted_count = submitted_count + 1, updated_at=? WHERE user_id=? AND is_banned=0",
            (now_str, uid),
        )
        conn.commit()


def db_record_volunteer_approved(user_id: int) -> Optional[Dict[str, Any]]:
    uid = int(user_id)
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
    with db_connect(write=True) as conn:
        row = conn.execute("SELECT * FROM volunteers WHERE user_id=?", (uid,)).fetchone()
        if not row or int(row["is_banned"] or 0) == 1:
            return None
        conn.execute(
            """
            UPDATE volunteers
            SET approved_count = approved_count + 1,
                rep_earned = rep_earned + 1,
                updated_at = ?
            WHERE user_id = ? AND is_banned = 0
            """,
            (now_str, uid),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM volunteers WHERE user_id=?", (uid,)).fetchone()
        return dict(updated) if updated else None


def db_record_volunteer_rejected(user_id: int) -> None:
    uid = int(user_id)
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
    with db_connect(write=True) as conn:
        conn.execute(
            "UPDATE volunteers SET rejected_count = rejected_count + 1, updated_at=? WHERE user_id=?",
            (now_str, uid),
        )
        conn.commit()


def db_issue_volunteer_warning(user_id: int, reason: str = "Попытка занести пользователя из другой скам-базы") -> Dict[str, Any]:
    uid = int(user_id)
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
    with db_connect(write=True) as conn:
        row = conn.execute("SELECT * FROM volunteers WHERE user_id=?", (uid,)).fetchone()
        if not row:
            conn.execute(
                """
                INSERT INTO volunteers (
                    user_id, joined_at, submitted_count, approved_count, rejected_count,
                    rep_earned, warnings_count, is_banned, ban_reason, updated_at
                ) VALUES (?, ?, 0, 0, 0, 0, 1, 0, ?, ?)
                """,
                (uid, now_str, reason, now_str),
            )
            conn.commit()
            return {"warnings_count": 1, "is_banned": False, "just_banned": False}
        cur_w = int(row["warnings_count"] or 0) + 1
        already_banned = bool(int(row["is_banned"] or 0) == 1)
        new_banned = already_banned or (cur_w >= 2)
        conn.execute(
            """
            UPDATE volunteers
            SET warnings_count = ?,
                is_banned = ?,
                ban_reason = ?,
                updated_at = ?
            WHERE user_id = ?
            """,
            (cur_w, 1 if new_banned else 0, reason if new_banned else (row["ban_reason"] or ""), now_str, uid),
        )
        conn.commit()
        return {
            "warnings_count": cur_w,
            "is_banned": new_banned,
            "just_banned": (not already_banned and new_banned),
        }


def db_unban_volunteer_admin(user_id: int) -> None:
    uid = int(user_id)
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
    with db_connect(write=True) as conn:
        conn.execute(
            "UPDATE volunteers SET is_banned=0, warnings_count=0, ban_reason='', updated_at=? WHERE user_id=?",
            (now_str, uid),
        )
        conn.commit()


def db_ban_volunteer_admin(user_id: int, reason: str = "Заблокирован администратором") -> None:
    uid = int(user_id)
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
    with db_connect(write=True) as conn:
        row = conn.execute("SELECT user_id FROM volunteers WHERE user_id=?", (uid,)).fetchone()
        if not row:
            conn.execute(
                """
                INSERT INTO volunteers (
                    user_id, joined_at, submitted_count, approved_count, rejected_count,
                    rep_earned, warnings_count, is_banned, ban_reason, updated_at
                ) VALUES (?, ?, 0, 0, 0, 0, 2, 1, ?, ?)
                """,
                (uid, now_str, reason, now_str),
            )
        else:
            conn.execute(
                "UPDATE volunteers SET is_banned=1, ban_reason=?, updated_at=? WHERE user_id=?",
                (reason, now_str, uid),
            )
        conn.commit()


def db_save_inline_card_file_id(cache_key: str, file_id: str) -> None:
    if not cache_key or not file_id:
        return
    with db_connect(write=True) as conn:
        conn.execute(
            """
            INSERT INTO inline_card_cache (cache_key, file_id, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(cache_key) DO UPDATE SET file_id=excluded.file_id, updated_at=excluded.updated_at
            """,
            (cache_key, file_id, time.time()),
        )
        conn.commit()


def db_get_inline_card_file_id(cache_key: str) -> str:
    if not cache_key:
        return ""
    with db_connect(write=False) as conn:
        row = conn.execute(
            "SELECT file_id FROM inline_card_cache WHERE cache_key=?",
            (cache_key,),
        ).fetchone()
    return (row["file_id"] or "") if row else ""


def db_get_inline_cache_chat_id() -> Optional[int]:
    raw = db_get_setting("inline_cache_chat_id", "").strip() or INLINE_CACHE_CHAT_ID_ENV
    if raw and re.match(r"^-?\d+$", raw):
        return int(raw)
    return None


def db_set_inline_cache_chat_id(chat_id: Optional[int]) -> None:
    db_set_setting("inline_cache_chat_id", str(int(chat_id)) if chat_id else "")


_MTPROTO_LOCK = asyncio.Lock()
_MTPROTO_CLIENT: Any = None
_MTPROTO_CREDS: Optional[Tuple[int, str, str]] = None
_MTPROTO_FLOOD_UNTIL: float = 0.0
_ADMIN_SCAN_TS: Dict[int, float] = {}
_PENDING_USER_AUTH: Dict[int, Dict[str, Any]] = {}


async def _cleanup_pending_user_auth(user_id: Optional[int] = None) -> None:
    targets = [int(user_id)] if user_id else list(_PENDING_USER_AUTH.keys())
    for uid in targets:
        entry = _PENDING_USER_AUTH.pop(uid, None)
        if not entry:
            continue
        client = entry.get("client")
        if client is not None:
            try:
                await client.disconnect()
            except Exception:
                pass


def _normalize_phone_number(raw: str) -> str:
    txt = (raw or "").strip()
    if not txt:
        return ""
    digits = re.sub(r"\D+", "", txt)
    if len(digits) < 7 or len(digits) > 16:
        return ""
    if len(digits) == 11 and digits.startswith("89") and not txt.startswith("+"):
        digits = "7" + digits[1:]
    return "+" + digits


def db_clear_mtproto_user_session() -> None:
    db_set_setting("mtproto_user_string_session", "")
    db_set_setting("mtproto_user_phone", "")
    db_set_setting("mtproto_user_label", "")
    db_set_setting("mtproto_user_backend", "")


def db_get_mtproto_user_info() -> Dict[str, str]:
    sess = (
        os.environ.get("TG_USER_SESSION", "").strip()
        or db_get_setting("mtproto_user_string_session", "").strip()
    )
    return {
        "session": sess,
        "phone": db_get_setting("mtproto_user_phone", "").strip(),
        "label": db_get_setting("mtproto_user_label", "").strip(),
        "backend": db_get_setting("mtproto_user_backend", "").strip().lower(),
    }


def _get_mtproto_credentials() -> Tuple[int, str]:
    api_id = TG_API_ID
    api_hash = TG_API_HASH
    if not api_id or not api_hash:
        try:
            raw_id = db_get_setting("mtproto_api_id", "").strip()
            raw_hash = db_get_setting("mtproto_api_hash", "").strip()
            if raw_id.isdigit() and raw_hash:
                api_id = int(raw_id)
                api_hash = raw_hash
        except Exception:
            pass
    return api_id, api_hash


def db_set_mtproto_credentials(api_id: Optional[int], api_hash: str = "") -> None:
    global _MTPROTO_CLIENT, _MTPROTO_CREDS, _MTPROTO_FLOOD_UNTIL
    if not api_id or not api_hash:
        db_set_setting("mtproto_api_id", "")
        db_set_setting("mtproto_api_hash", "")
    else:
        db_set_setting("mtproto_api_id", str(int(api_id)))
        db_set_setting("mtproto_api_hash", api_hash.strip())
    db_set_setting("mtproto_string_session", "")
    db_set_setting("mtproto_session_sig", "")
    _MTPROTO_CLIENT = None
    _MTPROTO_CREDS = None
    _MTPROTO_FLOOD_UNTIL = 0.0


def _is_mtproto_ready() -> Tuple[bool, str]:
    api_id, api_hash = _get_mtproto_credentials()
    if not api_id or not api_hash:
        return False, "нет API_ID/API_HASH"
    try:
        import telethon  # noqa: F401
        return True, "Telethon подключён"
    except ImportError:
        try:
            import pyrogram  # noqa: F401
            return True, "Pyrogram подключён"
        except ImportError:
            return False, "нужен telethon или pyrogram"


def _mtproto_session_signature(api_id: int, api_hash: str) -> str:
    return hashlib.sha256(f"{api_id}:{api_hash}:{BOT_TOKEN}".encode("utf-8")).hexdigest()[:16]


async def _ensure_telethon_client_locked(api_id: int, api_hash: str):
    global _MTPROTO_CLIENT, _MTPROTO_CREDS
    from telethon import TelegramClient
    from telethon.sessions import MemorySession

    try:
        from telethon.sessions import StringSession
    except Exception:
        StringSession = None  # type: ignore

    desired_creds = (api_id, api_hash, BOT_TOKEN)
    sess_sig = _mtproto_session_signature(api_id, api_hash)

    try:
        current_loop = asyncio.get_running_loop()
    except RuntimeError:
        current_loop = None

    client_loop = getattr(_MTPROTO_CLIENT, "loop", None) if _MTPROTO_CLIENT is not None else None
    loop_mismatch = bool(_MTPROTO_CLIENT is not None and current_loop is not None and client_loop is not current_loop)

    if _MTPROTO_CLIENT is None or _MTPROTO_CREDS != desired_creds or loop_mismatch:
        if _MTPROTO_CLIENT is not None:
            if not loop_mismatch:
                try:
                    await asyncio.wait_for(_MTPROTO_CLIENT.disconnect(), timeout=3.0)
                except Exception:
                    pass
            _MTPROTO_CLIENT = None

        saved_sig = db_get_setting("mtproto_session_sig", "").strip()
        saved_sess = db_get_setting("mtproto_string_session", "").strip() if saved_sig == sess_sig else ""
        if StringSession is not None:
            try:
                session_obj = StringSession(saved_sess) if saved_sess else StringSession()
            except Exception:
                session_obj = StringSession()
        else:
            session_obj = MemorySession()

        client = TelegramClient(session_obj, api_id, api_hash)
        try:
            await client.start(bot_token=BOT_TOKEN)
        except Exception:
            if saved_sess and StringSession is not None:
                db_set_setting("mtproto_string_session", "")
                db_set_setting("mtproto_session_sig", "")
                client = TelegramClient(StringSession(), api_id, api_hash)
                await client.start(bot_token=BOT_TOKEN)
            else:
                raise

        try:
            if StringSession is not None and hasattr(client.session, "save"):
                encoded = client.session.save()
                if isinstance(encoded, str) and encoded and encoded != saved_sess:
                    db_set_setting("mtproto_string_session", encoded)
                    db_set_setting("mtproto_session_sig", sess_sig)
        except Exception:
            pass

        _MTPROTO_CLIENT = client
        _MTPROTO_CREDS = desired_creds

    if not _MTPROTO_CLIENT.is_connected():
        await _MTPROTO_CLIENT.connect()
    return _MTPROTO_CLIENT


async def resolve_username_via_mtproto(username: str) -> Optional[Tuple[str, Optional[int], str, str]]:
    """
    Глобально определяет ID пользователя по @username через MTProto (contacts.ResolveUsernameRequest),
    даже если пользователь ни разу не заходил в бота и не состоит в общих группах.
    Использует сохранённую StringSession в базе + переподключение с BOT_TOKEN при необходимости.
    Возвращает ("USER", uid, uname, full_name) | ("CHAT", None, "", "") | ("BOT", None, "", "") | None.
    """
    global _MTPROTO_CLIENT, _MTPROTO_CREDS, _MTPROTO_FLOOD_UNTIL
    uname = (username or "").strip().lstrip("@").lower()
    if not uname:
        return None
    if time.time() < _MTPROTO_FLOOD_UNTIL:
        return None
    api_id, api_hash = _get_mtproto_credentials()
    if not api_id or not api_hash:
        return None

    async with _MTPROTO_LOCK:
        if time.time() < _MTPROTO_FLOOD_UNTIL:
            return None

        # 1. Пробуем Telethon (contacts.ResolveUsernameRequest -> get_entity)
        try:
            from telethon import functions
            from telethon.tl.types import Channel, Chat, User

            try:
                from telethon.errors import FloodWaitError
            except Exception:
                FloodWaitError = None  # type: ignore

            client = await _ensure_telethon_client_locked(api_id, api_hash)

            entity = None
            try:
                res = await client(functions.contacts.ResolveUsernameRequest(username=uname))
                res_users = list(getattr(res, "users", None) or [])
                res_chats = list(getattr(res, "chats", None) or [])
                if res_users:
                    entity = res_users[0]
                elif res_chats:
                    return ("CHAT", None, "", "")
            except Exception as raw_ex:
                if FloodWaitError is not None and isinstance(raw_ex, FloodWaitError):
                    raise
                entity = None

            if entity is None:
                entity = await client.get_entity(uname)

            if isinstance(entity, (Channel, Chat)):
                return ("CHAT", None, "", "")
            if isinstance(entity, User):
                if getattr(entity, "bot", False):
                    return ("BOT", None, "", "")
                uid = int(entity.id)
                u_un = (getattr(entity, "username", None) or uname).strip().lstrip("@").lower()
                u_name = " ".join(
                    p for p in (getattr(entity, "first_name", None), getattr(entity, "last_name", None)) if p
                ).strip()
                db_upsert_user_cache(
                    user_id=uid,
                    username=u_un,
                    full_name=u_name,
                    is_premium=getattr(entity, "premium", None),
                )
                db_sync_resolved_identity(user_id=uid, username=u_un, full_name=u_name)
                return ("USER", uid, u_un, u_name)
        except ImportError:
            pass
        except Exception as e:
            if type(e).__name__ == "FloodWaitError":
                wait_s = min(max(5, int(getattr(e, "seconds", 30) or 30)), 300)
                _MTPROTO_FLOOD_UNTIL = time.time() + wait_s
                logger.warning("MTProto Telethon FloodWait %s сек на @%s", wait_s, uname)
                return None
            if any(k in type(e).__name__ for k in ("AuthKey", "SessionExpired", "SessionRevoked")):
                db_set_setting("mtproto_string_session", "")
                db_set_setting("mtproto_session_sig", "")
                _MTPROTO_CLIENT = None
                _MTPROTO_CREDS = None
            logger.debug("MTProto Telethon resolve(@%s): %s", uname, e)

        # 2. Фолбэк на Pyrogram
        try:
            from pyrogram import Client as PyroClient
            from pyrogram.enums import ChatType as PyroChatType

            async with PyroClient(
                "krakaze_mtproto_mem",
                api_id=api_id,
                api_hash=api_hash,
                bot_token=BOT_TOKEN,
                in_memory=True,
                no_updates=True,
            ) as app:
                info = await app.get_chat(uname)
                ctype = getattr(info, "type", None)
                if ctype in (PyroChatType.GROUP, PyroChatType.SUPERGROUP, PyroChatType.CHANNEL):
                    return ("CHAT", None, "", "")
                if getattr(info, "is_bot", False):
                    return ("BOT", None, "", "")
                uid = int(info.id)
                if uid > 0:
                    u_un = (getattr(info, "username", None) or uname).strip().lstrip("@").lower()
                    u_name = " ".join(
                        p for p in (getattr(info, "first_name", None), getattr(info, "last_name", None)) if p
                    ).strip()
                    db_upsert_user_cache(user_id=uid, username=u_un, full_name=u_name)
                    db_sync_resolved_identity(user_id=uid, username=u_un, full_name=u_name)
                    return ("USER", uid, u_un, u_name)
        except ImportError:
            pass
        except Exception as e:
            logger.debug("MTProto Pyrogram resolve(@%s): %s", uname, e)

    return None


async def resolve_id_via_mtproto(user_id: int) -> Optional[Tuple[str, str]]:
    """
    Обратное определение @username и имени по числовому user_id через MTProto.
    Возвращает (username, full_name) или None.
    """
    global _MTPROTO_FLOOD_UNTIL
    if not user_id or int(user_id) <= 0 or time.time() < _MTPROTO_FLOOD_UNTIL:
        return None
    api_id, api_hash = _get_mtproto_credentials()
    if not api_id or not api_hash:
        return None

    uid = int(user_id)
    async with _MTPROTO_LOCK:
        if time.time() < _MTPROTO_FLOOD_UNTIL:
            return None
        try:
            from telethon.tl.types import PeerUser, User

            client = await _ensure_telethon_client_locked(api_id, api_hash)
            entity = None
            try:
                entity = await client.get_entity(PeerUser(uid))
            except Exception:
                entity = await client.get_entity(uid)

            if isinstance(entity, User) and not getattr(entity, "bot", False):
                u_un = (getattr(entity, "username", None) or "").strip().lstrip("@").lower()
                u_name = " ".join(
                    p for p in (getattr(entity, "first_name", None), getattr(entity, "last_name", None)) if p
                ).strip()
                if u_un or u_name:
                    db_upsert_user_cache(
                        user_id=uid,
                        username=u_un,
                        full_name=u_name,
                        is_premium=getattr(entity, "premium", None),
                    )
                    db_sync_resolved_identity(user_id=uid, username=u_un, full_name=u_name)
                    return u_un, u_name
        except ImportError:
            pass
        except Exception as e:
            if type(e).__name__ == "FloodWaitError":
                wait_s = min(max(5, int(getattr(e, "seconds", 30) or 30)), 300)
                _MTPROTO_FLOOD_UNTIL = time.time() + wait_s
            logger.debug("MTProto Telethon resolve_id(%s): %s", uid, e)

        try:
            from pyrogram import Client as PyroClient

            async with PyroClient(
                "krakaze_mtproto_id_mem",
                api_id=api_id,
                api_hash=api_hash,
                bot_token=BOT_TOKEN,
                in_memory=True,
                no_updates=True,
            ) as app:
                info = await app.get_chat(uid)
                if getattr(info, "id", None) and int(info.id) > 0 and not getattr(info, "is_bot", False):
                    u_un = (getattr(info, "username", None) or "").strip().lstrip("@").lower()
                    u_name = " ".join(
                        p for p in (getattr(info, "first_name", None), getattr(info, "last_name", None)) if p
                    ).strip()
                    if u_un or u_name:
                        db_upsert_user_cache(user_id=uid, username=u_un, full_name=u_name)
                        db_sync_resolved_identity(user_id=uid, username=u_un, full_name=u_name)
                        return u_un, u_name
        except ImportError:
            pass
        except Exception as e:
            logger.debug("MTProto Pyrogram resolve_id(%s): %s", uid, e)

    return None


async def _cache_chat_admins_if_needed(bot, target_uname: str = "", max_chats: int = 5) -> None:
    """Кэширует администраторов общих групп/каналов через Bot API get_chat_administrators (TTL 10 мин)."""
    proof_ch_id, _, _ = db_get_proof_channel()
    cids: List[int] = []
    if proof_ch_id:
        cids.append(int(proof_ch_id))
    for c in _get_known_chat_ids():
        if c not in cids:
            cids.append(c)

    now = time.time()
    uname_low = (target_uname or "").strip().lstrip("@").lower()
    scanned = 0
    for cid in cids:
        if scanned >= max_chats:
            break
        last_ts = _ADMIN_SCAN_TS.get(cid, 0.0)
        if now - last_ts < 600.0:
            continue
        _ADMIN_SCAN_TS[cid] = now
        scanned += 1
        try:
            admins = await bot.get_chat_administrators(cid)
            for cm in admins:
                u = getattr(cm, "user", None)
                if u and not getattr(u, "is_bot", False):
                    _cache_tg_user_obj(u)
                    if uname_low and (getattr(u, "username", None) or "").strip().lstrip("@").lower() == uname_low:
                        return
        except Exception as e:
            logger.debug("get_chat_administrators(%s): %s", cid, e)


# =====================================================================
# ПРАВА ДОСТУПА, СОГЛАШЕНИЕ, МОДЕРАТОРЫ И КАНАЛ ПРУФОВ
# =====================================================================
def is_full_admin(user_id: Optional[int]) -> bool:
    return bool(user_id and int(user_id) in ADMIN_IDS_SET)


def is_primary_phone_admin(user_id: Optional[int]) -> bool:
    """Кнопка подключения личного номера доступна только первому администратору (ADMIN_IDS[0])."""
    return bool(user_id and ADMIN_IDS and int(user_id) == int(ADMIN_IDS[0]))


def db_has_accepted_terms(user_id: Optional[int]) -> bool:
    if not user_id:
        return False
    with db_connect(write=False) as conn:
        row = conn.execute(
            "SELECT 1 FROM user_agreements WHERE user_id=?",
            (int(user_id),),
        ).fetchone()
        return row is not None


def db_accept_terms(user_id: int) -> None:
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
    with db_connect(write=True) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO user_agreements (user_id, accepted_at, group_promo_sent) VALUES (?, ?, 0)",
            (int(user_id), now_str),
        )
        conn.commit()


def db_claim_group_promo_once(user_id: int) -> bool:
    """Атомарно помечает и разрешает отправку промо-сообщения про добавление бота в чат ровно 1 раз на пользователя."""
    if not user_id:
        return False
    with db_connect(write=True) as conn:
        cur = conn.execute(
            "UPDATE user_agreements SET group_promo_sent=1 WHERE user_id=? AND COALESCE(group_promo_sent, 0)=0",
            (int(user_id),),
        )
        conn.commit()
        return bool(cur.rowcount and cur.rowcount > 0)


def db_set_setting(key: str, value: str) -> None:
    with db_connect(write=True) as conn:
        conn.execute(
            """
            INSERT INTO bot_settings (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (key, value or ""),
        )
        conn.commit()


def db_get_setting(key: str, default: str = "") -> str:
    with db_connect(write=False) as conn:
        row = conn.execute("SELECT value FROM bot_settings WHERE key=?", (key,)).fetchone()
        return str(row[0]) if row and row[0] is not None else default


def db_set_proof_channel(channel_id: Optional[int], channel_username: str = "", channel_title: str = "") -> None:
    if not channel_id:
        db_set_setting("proof_channel_id", "")
        db_set_setting("proof_channel_username", "")
        db_set_setting("proof_channel_title", "")
        return
    db_set_setting("proof_channel_id", str(int(channel_id)))
    db_set_setting("proof_channel_username", (channel_username or "").strip().lstrip("@"))
    db_set_setting("proof_channel_title", (channel_title or "").strip()[:120])


def db_get_proof_channel() -> Tuple[Optional[int], str, str]:
    raw_id = db_get_setting("proof_channel_id", "").strip()
    uname = db_get_setting("proof_channel_username", "").strip().lstrip("@")
    title = db_get_setting("proof_channel_title", "").strip()
    try:
        cid = int(raw_id) if raw_id else None
    except ValueError:
        cid = None
    return cid, uname, title


_KNOWN_CHAT_IDS_CACHE: Optional[List[int]] = None


def _get_known_chat_ids() -> List[int]:
    global _KNOWN_CHAT_IDS_CACHE
    if _KNOWN_CHAT_IDS_CACHE is not None:
        return list(_KNOWN_CHAT_IDS_CACHE)
    raw = db_get_setting("known_chat_ids", "[]").strip()
    cids: List[int] = []
    try:
        parsed = json.loads(raw or "[]")
        if isinstance(parsed, list):
            for x in parsed:
                try:
                    ix = int(x)
                    if ix != 0 and ix not in cids:
                        cids.append(ix)
                except (TypeError, ValueError):
                    continue
    except Exception:
        cids = []
    _KNOWN_CHAT_IDS_CACHE = cids[:40]
    return list(_KNOWN_CHAT_IDS_CACHE)


def _record_known_chat_id(chat_id: Optional[int], remove: bool = False) -> None:
    global _KNOWN_CHAT_IDS_CACHE
    if not chat_id:
        return
    try:
        cid = int(chat_id)
    except (TypeError, ValueError):
        return
    if cid > 0:
        return
    curr = _get_known_chat_ids()
    if remove:
        if cid not in curr:
            return
        updated = [x for x in curr if x != cid]
    else:
        if curr and curr[0] == cid:
            return
        updated = [cid] + [x for x in curr if x != cid]
        updated = updated[:40]
    _KNOWN_CHAT_IDS_CACHE = updated
    db_set_setting("known_chat_ids", json.dumps(updated))


def parse_public_channel_slug(raw: str) -> str:
    """Извлекает публичный @slug канала из ссылки https://t.me/..., t.me/s/... или @username."""
    s = (raw or "").strip()
    m = re.search(
        r"(?:https?://)?(?:t\.me|telegram\.me)/(?:s/)?([A-Za-z0-9_]{4,})",
        s,
        flags=re.IGNORECASE,
    )
    if m:
        slug = m.group(1)
    else:
        slug = s.lstrip("@").split()[0] if s else ""
    slug = re.sub(r"[^A-Za-z0-9_]", "", slug)
    if slug.lower() in ("joinchat", "s", "c", "addstickers", "bot", "proxy", "socks"):
        return ""
    return slug


def _parse_channel_post_records(chunk_html: str, channel_slug: str, msg_id: int) -> List[Dict[str, Any]]:
    """Извлекает одного или нескольких скамеров и описание доказательств из HTML-блока поста t.me/s/."""
    text_m = re.search(
        r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>',
        chunk_html,
        flags=re.DOTALL,
    )
    if not text_m:
        return []
    raw_inner = text_m.group(1)

    added_at = datetime.now().strftime("%d.%m.%Y %H:%M")
    time_m = re.search(r'<time[^>]+datetime="([^"]+)"', chunk_html)
    if time_m:
        try:
            iso = time_m.group(1).replace("Z", "+00:00")
            dt = datetime.fromisoformat(iso)
            added_at = dt.strftime("%d.%m.%Y %H:%M")
        except Exception:
            pass

    found_ids: List[int] = []
    found_unames: List[str] = []

    def _add_uid(val: int) -> None:
        if 10000 <= val <= 9999999999999 and val not in found_ids:
            found_ids.append(val)

    def _add_uname(val: str) -> None:
        u = (val or "").strip().lstrip("@").lower()
        if (
            u
            and u != channel_slug.lower()
            and re.fullmatch(r"[a-z][a-z0-9_]{3,31}", u)
            and u not in found_unames
        ):
            found_unames.append(u)

    # 1. Извлекаем ссылки <a href="...">
    for href in re.findall(r'href="([^"]+)"', raw_inner):
        href_dec = html.unescape(href)
        m_uid = re.search(r"(?:user_id|chat_id|id)=(\d{5,14})(?:\b|$)", href_dec, flags=re.I)
        if m_uid:
            _add_uid(int(m_uid.group(1)))
            continue
        m_tm_num = re.search(r"https?://(?:t\.me|telegram\.me)/@?(?:id)?(\d{5,14})(?:[/?#]|$)", href_dec, flags=re.I)
        if m_tm_num:
            _add_uid(int(m_tm_num.group(1)))
            continue
        m_tm_un = re.search(r"https?://(?:t\.me|telegram\.me)/([A-Za-z][A-Za-z0-9_]{3,31})(?:[/?#]|$)", href_dec, flags=re.I)
        if m_tm_un:
            _add_uname(m_tm_un.group(1))

    # 2. Чистый текст поста
    text_nl = re.sub(r"<br\s*/?>", "\n", raw_inner, flags=re.I)
    text_plain = html.unescape(re.sub(r"<[^>]+>", "", text_nl)).strip()
    if not text_plain:
        return []

    low_plain = text_plain.lower()
    if low_plain.startswith("channel created") or low_plain.startswith("channel name was changed"):
        return []

    # Токены @... / #id... (в каналах пруфов часто пишут @8389559012 или #id8389559012)
    for tok in re.findall(r"[@#](?:id)?([A-Za-z0-9_]{4,32})", text_plain, flags=re.I):
        if tok.isdigit():
            _add_uid(int(tok))
        elif re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{3,31}", tok):
            _add_uname(tok)

    # Явные упоминания ID: 123456789
    for uid_str in re.findall(r"(?:tg\s*id|uid|айди|идентификатор|\bid\b|🆔)\s*[:=#-]?\s*(\d{5,14})", text_plain, flags=re.I):
        _add_uid(int(uid_str))

    if not found_ids and not found_unames:
        return []

    # 3. Разбор сути (причины) и ущерба
    reason = ""
    damage = "Подтверждённый скам"
    other_lines: List[str] = []
    for raw_line in text_plain.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line:
            continue
        m_r = re.match(r"^(?:суть|причина|нарушение|описание|скам)\s*[:\-]\s*(.+)$", line, flags=re.I)
        if m_r:
            reason = m_r.group(1).strip()
            continue
        m_d = re.match(r"^(?:ущерб|сумма|потеря)\s*[:\-]\s*(.+)$", line, flags=re.I)
        if m_d:
            damage = m_d.group(1).strip()[:80]
            continue
        if not re.match(r"^[❌⛔️🚨]*\s*пользовател", line, flags=re.I):
            other_lines.append(line)

    if not reason:
        if other_lines:
            reason = " ".join(other_lines)
        else:
            reason = f"Скам по базе канала @{channel_slug}"
    reason = clip_text(reason, 260)
    proof_url = f"https://t.me/{channel_slug}/{msg_id}"

    out: List[Dict[str, Any]] = []
    if len(found_ids) == 1:
        primary_un = found_unames[0] if found_unames else ""
        extras = found_unames[1:] if len(found_unames) > 1 else []
        out.append({
            "user_id": found_ids[0],
            "username": primary_un,
            "extra_usernames": extras,
            "full_name": f"@{primary_un}" if primary_un else f"ID {found_ids[0]}",
            "reason": reason,
            "damage": damage,
            "proof_url": proof_url,
            "added_at": added_at,
        })
    elif len(found_ids) > 1:
        for idx, uid in enumerate(found_ids):
            un = found_unames[idx] if idx < len(found_unames) else ""
            out.append({
                "user_id": uid,
                "username": un,
                "extra_usernames": [],
                "full_name": f"@{un}" if un else f"ID {uid}",
                "reason": reason,
                "damage": damage,
                "proof_url": proof_url,
                "added_at": added_at,
            })
    else:
        primary_un = found_unames[0]
        extras = found_unames[1:]
        out.append({
            "user_id": None,
            "username": primary_un,
            "extra_usernames": extras,
            "full_name": f"@{primary_un}",
            "reason": reason,
            "damage": damage,
            "proof_url": proof_url,
            "added_at": added_at,
        })
    return out


def _extract_uid_from_tme_post(proof_url: str, username: str = "", timeout_sec: float = 2.0) -> Optional[int]:
    """Пробует извлечь числовой user_id из публичного поста с пруфом (t.me/<slug>/<msg_id>)."""
    url = (proof_url or "").strip()
    if not url:
        return None
    m = re.match(r"^https?://(?:t\.me|telegram\.me)/([A-Za-z][A-Za-z0-9_]{3,})/(\d+)", url, flags=re.IGNORECASE)
    if not m:
        return None
    slug, msg_id = m.group(1), int(m.group(2))
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
        "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8",
    }
    try:
        resp = requests.get(f"https://t.me/{slug}/{msg_id}?embed=1", headers=headers, timeout=timeout_sec)
        if resp.status_code != 200 or not resp.text:
            return None
        recs = _parse_channel_post_records(resp.text, slug, msg_id)
        if not recs:
            return None
        uname_clean = (username or "").strip().lstrip("@").lower()
        if uname_clean:
            for r in recs:
                r_un = (r.get("username") or "").lower()
                r_ex = [u.lower() for u in (r.get("extra_usernames") or [])]
                if uname_clean == r_un or uname_clean in r_ex:
                    if r.get("user_id"):
                        return int(r["user_id"])
        if len(recs) == 1 and recs[0].get("user_id"):
            return int(recs[0]["user_id"])
    except Exception:
        pass
    return None


def db_bulk_import_scraped_scammers(records: List[Dict[str, Any]], added_by: int = 0) -> Tuple[int, int]:
    """Пакетно добавляет выкачанных из канала скамеров в base.db без создания дублей."""
    if not records:
        return 0, 0
    inserted = 0
    skipped = 0
    default_admin = added_by or (ADMIN_IDS[0] if ADMIN_IDS else 0)

    with db_connect(write=True) as conn:
        existing_ids = set(
            int(r[0]) for r in conn.execute("SELECT user_id FROM scammers WHERE user_id IS NOT NULL").fetchall()
        )
        existing_unames = set()
        for r in conn.execute("SELECT username, extra_usernames FROM scammers").fetchall():
            if r[0]:
                existing_unames.add(str(r[0]).strip().lstrip("@").lower())
            if r[1]:
                for eu in str(r[1]).split(","):
                    eu_c = eu.strip().lstrip("@").lower()
                    if eu_c:
                        existing_unames.add(eu_c)

        to_insert = []
        for rec in records:
            uid = rec.get("user_id")
            uname = (rec.get("username") or "").strip().lstrip("@").lower()
            extras = [u.strip().lstrip("@").lower() for u in rec.get("extra_usernames", []) if u]
            if uid and uid in existing_ids:
                skipped += 1
                continue
            if uname and uname in existing_unames:
                skipped += 1
                continue
            if uid:
                existing_ids.add(uid)
            if uname:
                existing_unames.add(uname)
            for eu in extras:
                existing_unames.add(eu)

            to_insert.append((
                uid,
                uname,
                ",".join(extras),
                rec.get("full_name") or (f"@{uname}" if uname else f"ID {uid}"),
                rec.get("reason") or "Подтверждённый скам",
                rec.get("proof_url") or "",
                rec.get("proof_url") or "",
                "[]",
                rec.get("damage") or "Подтверждённый скам",
                default_admin,
                rec.get("added_at") or datetime.now().strftime("%d.%m.%Y %H:%M"),
            ))

        if to_insert:
            conn.executemany(
                """
                INSERT INTO scammers (
                    user_id, username, extra_usernames, full_name, reason,
                    proof, proof_url, proof_media_json, damage, added_by, added_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                to_insert,
            )
            conn.commit()
            inserted = len(to_insert)

    return inserted, skipped


def scrape_public_channel_sync(
    channel_input: str,
    added_by: int = 0,
    max_pages: int = 400,
    progress_cb=None,
) -> Dict[str, Any]:
    """
    Выкачивает все доступные посты с публичного Telegram-канала (через веб-превью t.me/s/<slug>)
    без необходимости добавления бота в канал, импортирует в base.db и выгружает в Firebase.
    """
    slug = parse_public_channel_slug(channel_input)
    if not slug:
        return {"ok": False, "error": "Не удалось распознать имя канала (укажите @channel или https://t.me/...)."}

    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
        "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8",
    })

    seen_msg_ids: set = set()
    all_records: List[Dict[str, Any]] = []
    before_id: Optional[int] = None
    pages_fetched = 0
    posts_parsed = 0

    try:
        for _ in range(max_pages):
            url = f"https://t.me/s/{slug}" + (f"?before={before_id}" if before_id else "")
            resp = session.get(url, timeout=18)
            if resp.status_code != 200:
                if pages_fetched == 0:
                    return {"ok": False, "error": f"Канал @{slug} недоступен или закрыт (HTTP {resp.status_code})."}
                break

            page_html = resp.text
            if pages_fetched == 0 and f'data-post="{slug}/' not in page_html and "tgme_channel_info" not in page_html:
                return {"ok": False, "error": f"Канал @{slug} не найден или у него отключён публичный просмотр."}

            pages_fetched += 1
            parts = page_html.split('data-post="')
            page_ids: List[int] = []
            new_on_page = 0

            for chunk in parts[1:]:
                m_post = re.match(rf"{re.escape(slug)}/(\d+)\"", chunk, flags=re.I)
                if not m_post:
                    continue
                msg_id = int(m_post.group(1))
                page_ids.append(msg_id)
                if msg_id in seen_msg_ids:
                    continue
                seen_msg_ids.add(msg_id)
                new_on_page += 1
                posts_parsed += 1
                recs = _parse_channel_post_records(chunk, slug, msg_id)
                if recs:
                    all_records.extend(recs)

            if progress_cb and (pages_fetched == 1 or pages_fetched % 15 == 0):
                try:
                    progress_cb(pages_fetched, posts_parsed, len(all_records))
                except Exception:
                    pass

            if not page_ids or new_on_page == 0:
                break

            min_id = min(page_ids)
            if before_id is not None and min_id >= before_id:
                break
            if min_id <= 1:
                break
            before_id = min_id
            time.sleep(0.06)
    except Exception as ex:
        if not all_records:
            return {"ok": False, "error": f"Ошибка при выгрузке @{slug}: {str(ex)[:180]}"}
    finally:
        session.close()

    inserted, skipped = db_bulk_import_scraped_scammers(all_records, added_by=added_by)
    if slug.lower() == INITIAL_SEED_CHANNEL.lower() and (inserted > 0 or skipped > 0):
        db_set_setting("initial_loneasproofs_seeded", "1")

    firebase_saved = False
    if inserted > 0 or slug.lower() == INITIAL_SEED_CHANNEL.lower():
        firebase_saved = firebase_manager.upload_db_to_cloud(force=True)

    return {
        "ok": True,
        "channel": slug,
        "pages_fetched": pages_fetched,
        "posts_parsed": posts_parsed,
        "records_extracted": len(all_records),
        "inserted": inserted,
        "skipped": skipped,
        "firebase_saved": firebase_saved,
    }


def _extract_chat_target_from_message(msg: Any) -> Tuple[Optional[int], str, str, str, str]:
    """
    Извлекает цель чата из сообщения:
    1) chat_shared (кнопка «Поделиться чатом»)
    2) пересланное сообщение из группы/супергруппы/канала
    3) ссылка (https://t.me/..., t.me/+invite, t.me/c/...) или @username или числовой ID (-100...)
    Возвращает: (chat_id, chat_ref, title_hint, invite_link, error_text)
    """
    if not msg:
        return None, "", "", "", "Пустое сообщение."

    c_shared = getattr(msg, "chat_shared", None)
    if c_shared and getattr(c_shared, "chat_id", None) is not None:
        cid = int(c_shared.chat_id)
        c_title = (getattr(c_shared, "title", None) or "").strip()
        c_uname = (getattr(c_shared, "username", None) or "").strip().lstrip("@")
        c_ref = f"@{c_uname}" if c_uname else str(cid)
        return cid, c_ref, c_title, "", ""

    fwd_chat = None
    fwd_origin = getattr(msg, "forward_origin", None)
    if fwd_origin:
        if getattr(fwd_origin, "chat", None):
            fwd_chat = fwd_origin.chat
        elif getattr(fwd_origin, "sender_chat", None):
            fwd_chat = fwd_origin.sender_chat
    if fwd_chat is None:
        fwd_chat = getattr(msg, "forward_from_chat", None)
    if fwd_chat is not None and getattr(fwd_chat, "id", None) is not None:
        cid = int(fwd_chat.id)
        c_title = (getattr(fwd_chat, "title", None) or "").strip()
        c_uname = (getattr(fwd_chat, "username", None) or "").strip().lstrip("@")
        c_ref = f"@{c_uname}" if c_uname else str(cid)
        return cid, c_ref, c_title, "", ""

    raw = (getattr(msg, "text", None) or getattr(msg, "caption", None) or "").strip()
    if not raw:
        return None, "", "", "", "Нажмите «Поделиться чатом», отправьте ссылку на чат или его ID (-100...)."

    # Пригласительная ссылка https://t.me/+HASH или t.me/joinchat/HASH
    m_inv = re.search(
        r"(?:https?://)?(?:t\.me|telegram\.me)/(?:\+|joinchat/)([A-Za-z0-9_-]{6,})",
        raw,
        flags=re.IGNORECASE,
    )
    if m_inv:
        inv_hash = m_inv.group(1)
        return None, f"+{inv_hash}", "", f"https://t.me/+{inv_hash}", ""

    # Ссылка на сообщение внутри приватной группы t.me/c/<internal_id>/...
    m_priv_c = re.search(
        r"(?:https?://)?(?:t\.me|telegram\.me)/c/(\d{5,15})(?:/\d+)?",
        raw,
        flags=re.IGNORECASE,
    )
    if m_priv_c:
        cid = int(f"-100{m_priv_c.group(1)}")
        return cid, str(cid), "", "", ""

    # Отрицательный числовой Chat ID (-100... или -...)
    m_cid = re.search(r"(?:^|\s)(-\d{5,16})(?:\s|$)", raw)
    if m_cid:
        cid = int(m_cid.group(1))
        return cid, str(cid), "", "", ""

    # Публичная ссылка https://t.me/slug или @slug
    slug = parse_public_channel_slug(raw)
    if slug:
        return None, f"@{slug}", "", "", ""

    return None, "", "", "", "Не удалось распознать чат. Нажмите «Поделиться чатом», отправьте ссылку (https://t.me/...) или ID (-100...)."


def _scrape_public_chat_users_sync(slug: str, max_pages: int = 120) -> Dict[str, Any]:
    """Читает доступную веб-ленту публичного чата/канала t.me/s/<slug> и собирает авторов и упомянутых пользователей."""
    clean_slug = (slug or "").strip().lstrip("@")
    if not clean_slug:
        return {"messages": 0, "uids": {}, "unames": {}}

    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
        "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8",
    })
    seen_msg_ids: set = set()
    uids_map: Dict[int, Dict[str, str]] = {}
    unames_map: Dict[str, str] = {}
    before_id: Optional[int] = None
    messages_scanned = 0
    chat_title = ""

    try:
        for page_idx in range(max_pages):
            url = f"https://t.me/s/{clean_slug}" + (f"?before={before_id}" if before_id else "")
            resp = session.get(url, timeout=15)
            if resp.status_code != 200 or not resp.text:
                break
            page_html = resp.text
            if page_idx == 0:
                t_m = re.search(r'<div class="tgme_channel_info_header_title"[^>]*><span[^>]*>(.*?)</span>', page_html, flags=re.S)
                if t_m:
                    chat_title = html.unescape(re.sub(r"<[^>]+>", "", t_m.group(1))).strip()
                if f'data-post="{clean_slug}/' not in page_html and "tgme_channel_info" not in page_html:
                    break

            parts = page_html.split('data-post="')
            page_ids: List[int] = []
            new_on_page = 0

            for chunk in parts[1:]:
                m_post = re.match(rf"{re.escape(clean_slug)}/(\d+)\"", chunk, flags=re.I)
                if not m_post:
                    continue
                msg_id = int(m_post.group(1))
                page_ids.append(msg_id)
                if msg_id in seen_msg_ids:
                    continue
                seen_msg_ids.add(msg_id)
                new_on_page += 1
                messages_scanned += 1

                # Автор сообщения в публичной группе
                auth_m = re.search(r'<a[^>]*class="tgme_widget_message_author[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', chunk, flags=re.S)
                if auth_m:
                    href_dec = html.unescape(auth_m.group(1))
                    disp_name = html.unescape(re.sub(r"<[^>]+>", "", auth_m.group(2))).strip()[:120]
                    m_u_id = re.search(r"(?:user_id|id)=(\d{5,14})", href_dec)
                    m_u_un = re.search(r"https?://(?:t\.me|telegram\.me)/([A-Za-z][A-Za-z0-9_]{3,31})(?:[/?#]|$)", href_dec)
                    if m_u_id:
                        uid_val = int(m_u_id.group(1))
                        uids_map.setdefault(uid_val, {"username": "", "full_name": disp_name})
                    elif m_u_un:
                        un_val = m_u_un.group(1).lower()
                        if un_val != clean_slug.lower() and not un_val.endswith("bot"):
                            unames_map.setdefault(un_val, disp_name)

                # Ссылки tg://user?id= и @username внутри текста
                for href in re.findall(r'href="([^"]+)"', chunk):
                    href_dec = html.unescape(href)
                    m_uid = re.search(r"tg://user\?id=(\d{5,14})", href_dec)
                    if m_uid:
                        uid_val = int(m_uid.group(1))
                        uids_map.setdefault(uid_val, {"username": "", "full_name": ""})

            if not page_ids or new_on_page == 0:
                break
            min_id = min(page_ids)
            if before_id is not None and min_id >= before_id:
                break
            if min_id <= 1:
                break
            before_id = min_id
            time.sleep(0.05)
    except Exception as ex:
        logger.debug("_scrape_public_chat_users_sync(@%s): %s", clean_slug, ex)
    finally:
        session.close()

    return {
        "messages": messages_scanned,
        "uids": uids_map,
        "unames": unames_map,
        "chat_title": chat_title,
    }


async def _scan_chat_and_collect_users(
    bot,
    chat_id: Optional[int],
    chat_ref: str,
    chat_title_hint: str,
    invite_link: str,
    invoking_admin_id: int,
    progress_cb=None,
) -> Dict[str, Any]:
    """
    Многоуровневый сканер чата для массового занесения пользователей:
    1) Проверка / вход в чат через Bot API и MTProto (Telethon User/Bot session, включая invite-ссылки).
    2) Чтение всех сообщений и извлечение уникальных личных user_id (без ботов и системных аккаунтов).
    3) Просмотр публичной истории t.me/s/<slug>, администраторов чата и локальной истории сообщений chat_activity_users.
    """
    bot_id = getattr(bot, "id", None)
    exclude_ids = set(ADMIN_IDS_SET)
    if invoking_admin_id:
        exclude_ids.add(int(invoking_admin_id))

    resolved_chat_id: Optional[int] = int(chat_id) if chat_id else None
    resolved_title = (chat_title_hint or "").strip()
    resolved_username = chat_ref.lstrip("@") if (chat_ref.startswith("@") and not chat_ref.startswith("+")) else ""
    messages_scanned = 0
    sources_used: List[str] = []
    history_restricted_note = ""

    collected: Dict[int, Dict[str, Any]] = {}
    unresolved_unames: Dict[str, str] = {}

    def _add_candidate(uid: Optional[int], username: str = "", full_name: str = "") -> None:
        if not _is_valid_bulk_user_id(uid, bot_id=bot_id, extra_exclude_ids=exclude_ids):
            return
        u_int = int(uid)  # type: ignore[arg-type]
        un = (username or "").strip().lstrip("@").lower()
        if un and un.endswith("bot"):
            return
        fn = (full_name or "").strip()[:120]
        if u_int not in collected:
            collected[u_int] = {"user_id": u_int, "username": un, "full_name": fn}
        else:
            if un and not collected[u_int]["username"]:
                collected[u_int]["username"] = un
            if fn and not collected[u_int]["full_name"]:
                collected[u_int]["full_name"] = fn

    # 1. Bot API get_chat + get_chat_administrators
    bot_api_lookup_ref: Any = resolved_chat_id or (f"@{resolved_username}" if resolved_username else None)
    if bot_api_lookup_ref:
        try:
            chat_obj = await bot.get_chat(bot_api_lookup_ref)
            if chat_obj:
                if getattr(chat_obj, "id", None):
                    resolved_chat_id = int(chat_obj.id)
                    _record_known_chat_id(resolved_chat_id)
                if getattr(chat_obj, "title", None) and not resolved_title:
                    resolved_title = str(chat_obj.title).strip()
                if getattr(chat_obj, "username", None) and not resolved_username:
                    resolved_username = str(chat_obj.username).strip().lstrip("@")
        except Exception as e:
            logger.debug("bulk chat get_chat(%s): %s", bot_api_lookup_ref, e)

    if resolved_chat_id:
        try:
            admins = await bot.get_chat_administrators(resolved_chat_id)
            if admins:
                sources_used.append("Участники/админы (Bot API)")
            for cm in admins:
                u = getattr(cm, "user", None)
                if u and not getattr(u, "is_bot", False):
                    un = (getattr(u, "username", None) or "").strip().lstrip("@").lower()
                    fn = " ".join(p for p in (getattr(u, "first_name", None), getattr(u, "last_name", None)) if p).strip()
                    _add_candidate(getattr(u, "id", None), un, fn)
                    _cache_tg_user_obj(u)
                    db_record_chat_activity_user(resolved_chat_id, getattr(u, "id", None), un, fn)
        except Exception as e:
            logger.debug("bulk chat get_chat_administrators(%s): %s", resolved_chat_id, e)

    # 2. Локально накопленные сообщения из чата (chat_activity_users)
    if resolved_chat_id:
        local_users = db_get_chat_activity_users(resolved_chat_id)
        if local_users:
            sources_used.append("Сообщения из буфера бота")
            for lu in local_users:
                messages_scanned += max(1, int(lu.get("messages_count") or 1))
                _add_candidate(lu.get("user_id"), lu.get("username", ""), lu.get("full_name", ""))

    # 3. MTProto (Telethon User Session или Bot Session) - вход в чат + чтение всех сообщений
    api_id, api_hash = _get_mtproto_credentials()
    user_info = db_get_mtproto_user_info()
    user_sess_str = user_info["session"]
    user_backend = user_info["backend"]

    def _chat_ids_match(entity_or_dlg: Any, target_cid: Optional[int]) -> bool:
        if not target_cid or entity_or_dlg is None:
            return False
        t_int = int(target_cid)
        raw_eid = getattr(entity_or_dlg, "id", None)
        if raw_eid is not None:
            try:
                e_int = int(raw_eid)
                if e_int == t_int:
                    return True
                if t_int < -1000000000000 and abs(t_int + 1000000000000) == abs(e_int):
                    return True
                if t_int < 0 and abs(t_int) == abs(e_int):
                    return True
            except Exception:
                pass
        ent_inner = getattr(entity_or_dlg, "entity", None)
        if ent_inner is not None and ent_inner is not entity_or_dlg:
            return _chat_ids_match(ent_inner, t_int)
        return False

    if api_id and api_hash:
        mt_handled = False
        if not (user_sess_str and user_backend == "pyrogram"):
            try:
                from telethon import TelegramClient, functions
                from telethon.sessions import StringSession
                from telethon.tl.types import MessageEntityMentionName, MessageEntityTextUrl, PeerUser, User

                mt_client = None
                own_user_client = False
                if user_sess_str:
                    mt_client = TelegramClient(StringSession(user_sess_str), api_id, api_hash)
                    try:
                        await mt_client.connect()
                        if await mt_client.is_user_authorized():
                            own_user_client = True
                        else:
                            await mt_client.disconnect()
                            mt_client = None
                    except Exception:
                        try:
                            await mt_client.disconnect()
                        except Exception:
                            pass
                        mt_client = None

                if mt_client is None:
                    async with _MTPROTO_LOCK:
                        mt_client = await _ensure_telethon_client_locked(api_id, api_hash)

                if mt_client is not None:
                    mt_handled = True
                    try:
                        entity = None
                        if invite_link and own_user_client:
                            m_hash = re.search(r"(?:\+|joinchat/)([A-Za-z0-9_-]{6,})", invite_link)
                            if m_hash:
                                inv_hash = m_hash.group(1)
                                try:
                                    upd_res = await mt_client(functions.messages.ImportChatInviteRequest(inv_hash))
                                    chats_list = list(getattr(upd_res, "chats", None) or [])
                                    if chats_list:
                                        entity = chats_list[0]
                                except Exception:
                                    try:
                                        chk = await mt_client(functions.messages.CheckChatInviteRequest(inv_hash))
                                        entity = getattr(chk, "chat", None)
                                        if entity is None and getattr(chk, "title", None) and not resolved_title:
                                            resolved_title = str(chk.title).strip()
                                    except Exception:
                                        pass

                        if entity is None:
                            target_lookup: Any = resolved_chat_id or (f"@{resolved_username}" if resolved_username else chat_ref)
                            if target_lookup and not str(target_lookup).startswith("+"):
                                try:
                                    entity = await mt_client.get_entity(target_lookup)
                                except Exception:
                                    entity = None

                        if entity is None and own_user_client:
                            try:
                                title_low = resolved_title.lower()
                                async for dlg in mt_client.iter_dialogs():
                                    if resolved_chat_id and _chat_ids_match(dlg, resolved_chat_id):
                                        entity = getattr(dlg, "entity", None) or dlg
                                        break
                                    if resolved_username and (getattr(getattr(dlg, "entity", None), "username", None) or "").strip().lstrip("@").lower() == resolved_username.lower():
                                        entity = getattr(dlg, "entity", None) or dlg
                                        break
                                    if not resolved_chat_id and not resolved_username and title_low:
                                        dlg_title = (getattr(dlg, "title", None) or getattr(dlg, "name", None) or "").strip().lower()
                                        if dlg_title == title_low:
                                            entity = getattr(dlg, "entity", None) or dlg
                                            break
                            except Exception as dlg_ex:
                                logger.debug("bulk chat iter_dialogs fallback: %s", dlg_ex)

                        if entity is not None and own_user_client and resolved_username and hasattr(functions, "channels") and hasattr(functions.channels, "JoinChannelRequest"):
                            try:
                                await mt_client(functions.channels.JoinChannelRequest(entity))
                            except Exception:
                                pass

                        if entity is not None:
                            if getattr(entity, "title", None) and not resolved_title:
                                resolved_title = str(entity.title).strip()
                            if getattr(entity, "username", None) and not resolved_username:
                                resolved_username = str(entity.username).strip().lstrip("@")
                            if not resolved_chat_id and getattr(entity, "id", None):
                                eid = int(entity.id)
                                resolved_chat_id = int(f"-100{eid}") if eid > 0 else eid

                            mt_msg_count = 0
                            try:
                                async for m in mt_client.iter_messages(entity, limit=None):
                                    mt_msg_count += 1
                                    sender = getattr(m, "sender", None)
                                    s_id = getattr(m, "sender_id", None)
                                    if not s_id and getattr(m, "from_id", None) and isinstance(m.from_id, PeerUser):
                                        s_id = int(m.from_id.user_id)
                                    if isinstance(sender, User):
                                        if not getattr(sender, "bot", False):
                                            s_un = (getattr(sender, "username", None) or "").strip().lstrip("@").lower()
                                            s_fn = " ".join(p for p in (getattr(sender, "first_name", None), getattr(sender, "last_name", None)) if p).strip()
                                            _add_candidate(int(sender.id), s_un, s_fn)
                                            db_upsert_user_cache(int(sender.id), username=s_un, full_name=s_fn)
                                    elif s_id and int(s_id) > 0:
                                        _add_candidate(int(s_id))

                                    fwd = getattr(m, "fwd_from", None)
                                    if fwd and getattr(fwd, "from_id", None) and isinstance(fwd.from_id, PeerUser):
                                        _add_candidate(int(fwd.from_id.user_id))

                                    for ent in (getattr(m, "entities", None) or []):
                                        if isinstance(ent, MessageEntityMentionName) and getattr(ent, "user_id", None):
                                            _add_candidate(int(ent.user_id))
                                        elif isinstance(ent, MessageEntityTextUrl) and getattr(ent, "url", None):
                                            m_tg = re.search(r"tg://user\?id=(\d{5,14})", ent.url)
                                            if m_tg:
                                                _add_candidate(int(m_tg.group(1)))

                                    if progress_cb and mt_msg_count % 250 == 0:
                                        await progress_cb(mt_msg_count, len(collected))

                                if mt_msg_count > 0:
                                    messages_scanned += mt_msg_count
                                    sources_used.append(
                                        "История сообщений (ваш профиль MTProto)"
                                        if own_user_client
                                        else "История сообщений (MTProto)"
                                    )
                            except Exception as hist_ex:
                                if "BotMethodInvalid" in type(hist_ex).__name__ or "BOT_METHOD_INVALID" in str(hist_ex).upper():
                                    history_restricted_note = (
                                        "Telegram Bot API не отдаёт архив старых сообщений приватного чата без авторизованного аккаунта. "
                                        "Первый администратор может подключить свой номер в админ-панели («Добавить свой номер телефона»)."
                                    )
                                else:
                                    logger.debug("bulk chat iter_messages: %s", hist_ex)

                            try:
                                async for part in mt_client.iter_participants(entity, limit=None):
                                    if isinstance(part, User) and not getattr(part, "bot", False):
                                        p_un = (getattr(part, "username", None) or "").strip().lstrip("@").lower()
                                        p_fn = " ".join(p for p in (getattr(part, "first_name", None), getattr(part, "last_name", None)) if p).strip()
                                        _add_candidate(int(part.id), p_un, p_fn)
                                        db_upsert_user_cache(int(part.id), username=p_un, full_name=p_fn)
                            except Exception:
                                pass
                    finally:
                        if own_user_client and mt_client is not None:
                            try:
                                await mt_client.disconnect()
                            except Exception:
                                pass
            except ImportError:
                mt_handled = False
            except Exception as mt_ex:
                logger.debug("bulk chat Telethon scan: %s", mt_ex)

        if not mt_handled:
            try:
                from pyrogram import Client as PyroClient

                pyro_kwargs: Dict[str, Any] = {
                    "name": "krakaze_bulk_chat_mem",
                    "api_id": api_id,
                    "api_hash": api_hash,
                    "in_memory": True,
                    "no_updates": True,
                }
                if user_sess_str:
                    pyro_kwargs["session_string"] = user_sess_str
                else:
                    pyro_kwargs["bot_token"] = BOT_TOKEN

                async with PyroClient(**pyro_kwargs) as app:
                    target_chat: Any = resolved_chat_id or (f"@{resolved_username}" if resolved_username else chat_ref)
                    if invite_link and user_sess_str:
                        try:
                            joined = await app.join_chat(invite_link)
                            if getattr(joined, "id", None):
                                target_chat = int(joined.id)
                                resolved_chat_id = int(joined.id)
                            if getattr(joined, "title", None) and not resolved_title:
                                resolved_title = str(joined.title).strip()
                        except Exception:
                            pass
                    if target_chat and not str(target_chat).startswith("+"):
                        c_info = None
                        try:
                            c_info = await app.get_chat(target_chat)
                        except Exception:
                            c_info = None
                        if c_info is None and user_sess_str:
                            try:
                                async for dlg in app.get_dialogs():
                                    dc = getattr(dlg, "chat", None)
                                    if dc and resolved_chat_id and _chat_ids_match(dc, resolved_chat_id):
                                        c_info = dc
                                        target_chat = int(dc.id)
                                        break
                            except Exception:
                                pass
                        if c_info is not None:
                            if getattr(c_info, "id", None):
                                resolved_chat_id = int(c_info.id)
                            if getattr(c_info, "title", None) and not resolved_title:
                                resolved_title = str(c_info.title).strip()
                            if getattr(c_info, "username", None) and not resolved_username:
                                resolved_username = str(c_info.username).strip().lstrip("@")
                        p_msg_count = 0
                        try:
                            async for m in app.get_chat_history(target_chat, limit=0):
                                p_msg_count += 1
                                fu = getattr(m, "from_user", None)
                                if fu and not getattr(fu, "is_bot", False) and getattr(fu, "id", None):
                                    p_un = (getattr(fu, "username", None) or "").strip().lstrip("@").lower()
                                    p_fn = " ".join(p for p in (getattr(fu, "first_name", None), getattr(fu, "last_name", None)) if p).strip()
                                    _add_candidate(int(fu.id), p_un, p_fn)
                                    db_upsert_user_cache(int(fu.id), username=p_un, full_name=p_fn)
                                ffu = getattr(m, "forward_from", None)
                                if ffu and not getattr(ffu, "is_bot", False) and getattr(ffu, "id", None):
                                    _add_candidate(int(ffu.id))
                                if progress_cb and p_msg_count % 250 == 0:
                                    await progress_cb(p_msg_count, len(collected))
                            if p_msg_count > 0:
                                messages_scanned += p_msg_count
                                sources_used.append(
                                    "История сообщений (ваш профиль Pyrogram)"
                                    if user_sess_str
                                    else "История сообщений (Pyrogram)"
                                )
                        except Exception as p_ex:
                            if "BOT_METHOD_INVALID" in str(p_ex).upper():
                                history_restricted_note = (
                                    "Telegram Bot API не отдаёт архив старых сообщений приватного чата без авторизованного аккаунта. "
                                    "Первый администратор может подключить свой номер в админ-панели («Добавить свой номер телефона»)."
                                )
            except ImportError:
                pass
            except Exception as pyro_ex:
                logger.debug("bulk chat Pyrogram scan: %s", pyro_ex)

    # 4. Публичный веб-просмотр t.me/s/<slug>
    if resolved_username:
        web_res = await asyncio.to_thread(_scrape_public_chat_users_sync, resolved_username, 120)
        if web_res.get("chat_title") and not resolved_title:
            resolved_title = str(web_res["chat_title"]).strip()
        if int(web_res.get("messages") or 0) > 0:
            messages_scanned += int(web_res["messages"])
            sources_used.append("Публичная лента (t.me/s)")
        for w_uid, w_meta in (web_res.get("uids") or {}).items():
            _add_candidate(w_uid, w_meta.get("username", ""), w_meta.get("full_name", ""))
        for w_un, w_fn in (web_res.get("unames") or {}).items():
            unresolved_unames.setdefault(w_un, w_fn)

    # Дорезолв найденных @username в числовые ID
    for w_un, w_fn in list(unresolved_unames.items())[:150]:
        known = db_lookup_known_identity(username=w_un)
        if known.get("user_id"):
            _add_candidate(known["user_id"], w_un, w_fn or known.get("full_name", ""))
            continue
        if api_id and api_hash:
            mt_res = await resolve_username_via_mtproto(w_un)
            if mt_res and mt_res[0] == "USER" and mt_res[1]:
                _add_candidate(mt_res[1], mt_res[2] or w_un, mt_res[3] or w_fn)

    if not collected and not resolved_chat_id and invite_link and not user_sess_str:
        history_restricted_note = (
            "Бот не может самостоятельно вступать по приватным invite-ссылкам без пользовательской сессии MTProto. "
            "Добавьте бота в чат вручную или нажмите «Поделиться чатом», чтобы бот получил доступ."
        )
    elif not collected and not history_restricted_note:
        history_restricted_note = (
            "Не удалось получить сообщения из этого чата. Убедитесь, что бот добавлен в чат (желательно с правами администратора "
            "для чтения всех сообщений) или чат имеет публичную ссылку."
        )

    return {
        "chat_id": resolved_chat_id,
        "chat_title": resolved_title or (f"@{resolved_username}" if resolved_username else (str(resolved_chat_id) if resolved_chat_id else chat_ref)),
        "chat_username": resolved_username,
        "messages_scanned": messages_scanned,
        "users": list(collected.values()),
        "sources_used": sources_used,
        "note": history_restricted_note,
    }


async def _initial_seed_loneasproofs_task() -> None:
    """На старте при пустой базе скачивает исходную базу из @loneasproofs и сохраняет её в Firebase."""
    try:
        stats = db_get_stats()
        already_seeded = db_get_setting("initial_loneasproofs_seeded", "") == "1"
        if stats["total_scammers"] == 0 and not already_seeded:
            logger.info("[Seed] Начальная база пуста - выкачиваю исходные данные из @%s...", INITIAL_SEED_CHANNEL)
            res = await asyncio.to_thread(
                scrape_public_channel_sync,
                INITIAL_SEED_CHANNEL,
                ADMIN_IDS[0] if ADMIN_IDS else 0,
            )
            if res.get("ok"):
                logger.info(
                    "[Seed] Готово! Канал @%s: постов=%s, добавлено=%s, в Firebase=%s",
                    res["channel"],
                    res["posts_parsed"],
                    res["inserted"],
                    res["firebase_saved"],
                )
            else:
                logger.warning("[Seed] Не удалось выкачать @%s: %s", INITIAL_SEED_CHANNEL, res.get("error"))
    except Exception as e:
        logger.warning("[Seed] Фоновая ошибка инициализации базы из канала: %s", e)


def db_add_moderator(user_id: int, username: str, full_name: str, added_by: int) -> bool:
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
    uname_clean = (username or "").strip().lstrip("@").lower()
    with db_connect(write=True) as conn:
        conn.execute(
            """
            INSERT INTO moderators (user_id, username, full_name, added_by, added_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                username = CASE WHEN excluded.username != '' THEN excluded.username ELSE moderators.username END,
                full_name = CASE WHEN excluded.full_name != '' THEN excluded.full_name ELSE moderators.full_name END,
                added_by = excluded.added_by,
                added_at = excluded.added_at
            """,
            (int(user_id), uname_clean, (full_name or "").strip()[:120], int(added_by), now_str),
        )
        conn.commit()
    return True


def db_remove_moderator(user_id: int) -> bool:
    with db_connect(write=True) as conn:
        cur = conn.execute("DELETE FROM moderators WHERE user_id=?", (int(user_id),))
        conn.commit()
        return cur.rowcount > 0


def db_is_moderator(user_id: Optional[int]) -> bool:
    if not user_id:
        return False
    with db_connect(write=False) as conn:
        row = conn.execute("SELECT 1 FROM moderators WHERE user_id=?", (int(user_id),)).fetchone()
        return row is not None


def db_get_moderators() -> List[sqlite3.Row]:
    with db_connect(write=False) as conn:
        return conn.execute("SELECT * FROM moderators ORDER BY id DESC").fetchall()


def is_reviewer(user_id: Optional[int]) -> bool:
    return bool(user_id and (is_full_admin(user_id) or db_is_moderator(user_id)))


def db_get_moderator_ids() -> List[int]:
    result: List[int] = []
    seen = set()
    for row in db_get_moderators():
        uid = int(row["user_id"])
        if uid not in seen:
            seen.add(uid)
            result.append(uid)
    return result


def get_all_reviewer_ids() -> List[int]:
    result: List[int] = []
    seen = set()
    for uid in ADMIN_IDS:
        if uid not in seen:
            seen.add(uid)
            result.append(uid)
    for row in db_get_moderators():
        uid = int(row["user_id"])
        if uid not in seen:
            seen.add(uid)
            result.append(uid)
    return result


# =====================================================================
# БАЗА ДАННЫХ: ЖАЛОБЫ НА СКАМЕРОВ И ЭСКАЛАЦИЯ (МОДЕРАТОРЫ -> АДМИНЫ)
# =====================================================================
def db_create_scam_report(
    reporter_id: int,
    reporter_username: str,
    reporter_name: str,
    target_id: Optional[int],
    target_username: str,
    target_name: str,
    description: str,
    media_items: List[Dict[str, str]],
    report_kind: str = "user",
    is_volunteer_report: int = 0,
    escalation_stage: str = "mods",
) -> int:
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
    with db_connect(write=True) as conn:
        cur = conn.execute(
            """
            INSERT INTO scam_reports (
                reporter_id, reporter_username, reporter_name,
                target_id, target_username, target_name,
                description, media_json, status, escalation_stage, tried_reviewers_json,
                escalation_exhausted, report_kind, is_volunteer_report, hold_by, hold_until, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, '[]', 0, ?, ?, NULL, 0, ?)
            """,
            (
                int(reporter_id),
                (reporter_username or "").lstrip("@"),
                reporter_name or "",
                int(target_id) if target_id else None,
                (target_username or "").lstrip("@").lower(),
                target_name or "",
                description,
                json.dumps(media_items, ensure_ascii=False),
                escalation_stage or "mods",
                report_kind or "user",
                int(is_volunteer_report),
                now_str,
            ),
        )
        conn.commit()
        return int(cur.lastrowid)


def db_get_scam_report(report_id: int) -> Optional[sqlite3.Row]:
    with db_connect(write=False) as conn:
        return conn.execute("SELECT * FROM scam_reports WHERE id=?", (int(report_id),)).fetchone()


def db_get_pending_reports() -> List[sqlite3.Row]:
    with db_connect(write=False) as conn:
        return conn.execute(
            "SELECT * FROM scam_reports WHERE status IN ('pending', 'on_hold') ORDER BY id ASC"
        ).fetchall()


def db_hold_report(report_id: int, reviewer_id: int, duration_seconds: float = 86400.0) -> float:
    until_ts = time.time() + float(duration_seconds)
    with db_connect(write=True) as conn:
        conn.execute(
            """
            UPDATE scam_reports
            SET status = 'on_hold',
                hold_by = ?,
                hold_until = ?,
                assigned_admin_id = ?
            WHERE id = ?
            """,
            (int(reviewer_id), until_ts, int(reviewer_id), int(report_id)),
        )
        conn.commit()
    return until_ts


def db_extend_report_hold(report_id: int, reviewer_id: int, add_seconds: float = 86400.0) -> float:
    now = time.time()
    with db_connect(write=True) as conn:
        row = conn.execute("SELECT hold_until FROM scam_reports WHERE id=?", (int(report_id),)).fetchone()
        cur_until = float(row["hold_until"] or 0) if row else 0.0
        base_ts = max(now, cur_until)
        new_until = base_ts + float(add_seconds)
        conn.execute(
            """
            UPDATE scam_reports
            SET status = 'on_hold',
                hold_by = ?,
                hold_until = ?,
                assigned_admin_id = ?
            WHERE id = ?
            """,
            (int(reviewer_id), new_until, int(reviewer_id), int(report_id)),
        )
        conn.commit()
    return new_until


def db_release_expired_hold(report_id: int) -> None:
    with db_connect(write=True) as conn:
        conn.execute(
            """
            UPDATE scam_reports
            SET status = 'pending',
                hold_by = NULL,
                hold_until = 0,
                assigned_at = 0
            WHERE id = ? AND status = 'on_hold'
            """,
            (int(report_id),),
        )
        conn.commit()


def db_update_report_assignment(
    report_id: int,
    admin_id: int,
    msg_ids: List[int],
    escalation_stage: Optional[str] = None,
    tried_reviewers: Optional[List[int]] = None,
    escalation_exhausted: Optional[int] = None,
) -> None:
    with db_connect(write=True) as conn:
        cur_row = conn.execute(
            "SELECT escalation_stage, tried_reviewers_json, escalation_exhausted FROM scam_reports WHERE id=?",
            (int(report_id),),
        ).fetchone()
        stage_val = escalation_stage or (cur_row["escalation_stage"] if cur_row and "escalation_stage" in cur_row.keys() else "mods") or "mods"
        if tried_reviewers is None:
            try:
                t_list = [int(x) for x in json.loads((cur_row["tried_reviewers_json"] if cur_row else "[]") or "[]")]
            except Exception:
                t_list = []
            if int(admin_id) not in t_list:
                t_list.append(int(admin_id))
        else:
            t_list = [int(x) for x in dict.fromkeys(tried_reviewers)]
        exh_val = int(escalation_exhausted) if escalation_exhausted is not None else int((cur_row["escalation_exhausted"] if cur_row and "escalation_exhausted" in cur_row.keys() else 0) or 0)
        conn.execute(
            """
            UPDATE scam_reports
            SET assigned_admin_id = ?,
                assigned_at = ?,
                admin_msg_ids_json = ?,
                escalation_stage = ?,
                tried_reviewers_json = ?,
                escalation_exhausted = ?
            WHERE id = ?
            """,
            (
                int(admin_id),
                time.time(),
                json.dumps(msg_ids),
                stage_val,
                json.dumps(t_list),
                exh_val,
                int(report_id),
            ),
        )
        conn.commit()


def db_mark_report_exhausted(report_id: int) -> None:
    with db_connect(write=True) as conn:
        conn.execute(
            "UPDATE scam_reports SET escalation_exhausted = 1 WHERE id = ?",
            (int(report_id),),
        )
        conn.commit()


def db_finalize_report(report_id: int, status: str, admin_id: int, reject_reason: str = "") -> None:
    with db_connect(write=True) as conn:
        conn.execute(
            """
            UPDATE scam_reports
            SET status = ?,
                decision_by = ?,
                reject_reason = ?,
                admin_msg_ids_json = '[]'
            WHERE id = ?
            """,
            (status, int(admin_id), reject_reason, int(report_id)),
        )
        conn.commit()


# =====================================================================
# СТРОГАЯ ВАЛИДАЦИЯ ПОЛЬЗОВАТЕЛЕЙ (ОТКЛОНЕНИЕ ГРУПП, КАНАЛОВ И ФЕЙКОВ)
# =====================================================================
def parse_user_query(raw_text: str) -> Tuple[Optional[int], str]:
    text = (raw_text or "").strip()
    if not text:
        return None, ""

    found_id: Optional[int] = None
    found_uname: str = ""

    m_tg_id = re.search(
        r"tg://[A-Za-z0-9_]+\?(?:[^#\s]*&)?(?:user_id|chat_id|id)=(\d{5,20})",
        text,
        re.IGNORECASE,
    )
    if m_tg_id:
        found_id = int(m_tg_id.group(1))

    m_tg_dom = re.search(
        r"tg://resolve\?(?:[^#\s]*&)?domain=([A-Za-z][A-Za-z0-9_]{2,34})",
        text,
        re.IGNORECASE,
    )
    if m_tg_dom:
        found_uname = m_tg_dom.group(1).lower()

    if not found_id:
        m_web_id = re.search(r"https?://web\.telegram\.org/[a-z]/#(\d{5,20})(?:[/?&\s]|$)", text, re.IGNORECASE)
        if m_web_id:
            found_id = int(m_web_id.group(1))

    if not found_uname:
        m_web_un = re.search(r"https?://web\.telegram\.org/[a-z]/#@?([A-Za-z][A-Za-z0-9_]{2,34})(?:[/?&\s]|$)", text, re.IGNORECASE)
        if m_web_un:
            found_uname = m_web_un.group(1).lower()

    if not found_id:
        m_tme_id = re.search(r"(?:https?://)?(?:t\.me|telegram\.me)/@?(?:id)?(\d{5,20})(?:[/?#\s]|$)", text, re.IGNORECASE)
        if m_tme_id:
            found_id = int(m_tme_id.group(1))

    if not found_id:
        m_pref_id = re.search(
            r"(?:^|\b|[\s(>])(?:tg\s*id|uid|айди|идентификатор|id|🆔)\s*[:=#-]?\s*(\d{5,20})\b",
            text,
            re.IGNORECASE,
        )
        if m_pref_id:
            found_id = int(m_pref_id.group(1))

    if not found_id:
        m_at_num = re.search(r"(?:^|\s)[@#](?:id)?(\d{5,20})(?:\b|$)", text, re.IGNORECASE)
        if m_at_num:
            found_id = int(m_at_num.group(1))

    # Ссылки вида t.me/s/channel -> извлекаем сам юзернейм для последующей проверки
    if not found_uname:
        m_tme_s = re.search(r"(?:https?://)?(?:t\.me|telegram\.me)/s/([A-Za-z][A-Za-z0-9_]{2,34})", text, re.IGNORECASE)
        if m_tme_s:
            found_uname = m_tme_s.group(1).lower()

    if not found_uname:
        m_link = re.search(r"(?:https?://)?(?:t\.me|telegram\.me)/@?([A-Za-z][A-Za-z0-9_]{2,34})", text, re.IGNORECASE)
        if m_link:
            cand = m_link.group(1).lower()
            if cand not in ("joinchat", "addlist", "addstickers", "addemoji", "share", "iv", "proxy", "socks", "s", "c", "boost", "nft"):
                found_uname = cand

    first_token = text.split()[0].strip().lstrip("#")
    if not found_id and first_token.lstrip("@").isdigit() and 5 <= len(first_token.lstrip("@")) <= 20:
        found_id = int(first_token.lstrip("@"))

    if not found_uname:
        m_at_uname = re.search(r"@([A-Za-z][A-Za-z0-9_]{2,34})", text)
        if m_at_uname:
            found_uname = m_at_uname.group(1).lower()

    if not found_uname and not found_id:
        uname_candidate = first_token.lstrip("@")
        if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{2,34}", uname_candidate):
            found_uname = uname_candidate.lower()

    if not found_id:
        m_any_num = re.search(r"(?:^|\s)(\d{5,15})(?:\s|$)", text)
        if m_any_num:
            found_id = int(m_any_num.group(1))

    return found_id, found_uname


def _cache_tg_user_obj(u) -> None:
    if not u or getattr(u, "is_bot", False):
        return
    uid = getattr(u, "id", None)
    if not uid or int(uid) <= 0:
        return
    uname = (getattr(u, "username", None) or "").strip().lstrip("@").lower()
    fname = " ".join(p for p in (getattr(u, "first_name", None), getattr(u, "last_name", None)) if p).strip()
    prem_attr = getattr(u, "is_premium", None)
    prem_val = bool(prem_attr) if prem_attr is not None else None
    db_upsert_user_cache(user_id=int(uid), username=uname, full_name=fname, is_premium=prem_val)


def extract_target_from_message(
    message,
    override_text: Optional[str] = None,
) -> Tuple[Optional[int], str, str, Optional[str]]:
    """
    Извлекает (user_id, username, full_name, rejection_error).
    Поддерживает users_shared / user_shared (кнопка «Выбрать пользователя»),
    пересылку сообщений, контакты, text_mention, ссылки и @username/ID.
    Отклоняет каналы, группы, инвайт-ссылки и ботов.
    """
    if getattr(message, "reply_to_message", None) and getattr(message.reply_to_message, "from_user", None):
        _cache_tg_user_obj(message.reply_to_message.from_user)

    if override_text is None:
        users_shared = getattr(message, "users_shared", None)
        if users_shared:
            shared_list = list(getattr(users_shared, "users", None) or [])
            if shared_list:
                su = shared_list[0]
                su_id = getattr(su, "user_id", None)
                if su_id:
                    su_uname = (getattr(su, "username", None) or "").strip().lstrip("@").lower()
                    su_name = " ".join(
                        p for p in (getattr(su, "first_name", None), getattr(su, "last_name", None)) if p
                    ).strip()
                    db_upsert_user_cache(user_id=int(su_id), username=su_uname, full_name=su_name)
                    return int(su_id), su_uname, su_name, None

        user_shared = getattr(message, "user_shared", None)
        if user_shared and getattr(user_shared, "user_id", None):
            su_id = int(user_shared.user_id)
            db_upsert_user_cache(user_id=su_id)
            return su_id, "", "", None

        fwd_origin = getattr(message, "forward_origin", None)
        origin_type = getattr(fwd_origin, "type", "") if fwd_origin else ""
        if origin_type in ("channel", "chat"):
            return None, "", "", "Группы и каналы не проверяются! Укажите личный аккаунт пользователя."

        if getattr(message, "forward_from_chat", None):
            return None, "", "", "Группы и каналы не проверяются! Укажите личный аккаунт пользователя."

        fwd_from = getattr(message, "forward_from", None)
        if not fwd_from and fwd_origin:
            fwd_from = getattr(fwd_origin, "sender_user", None)

        if fwd_from:
            if getattr(fwd_from, "is_bot", False):
                return None, "", "", "Боты не проверяются! Укажите аккаунт реального пользователя."
            fwd_name = " ".join(p for p in (fwd_from.first_name, fwd_from.last_name) if p).strip()
            db_upsert_user_cache(
                user_id=fwd_from.id,
                username=fwd_from.username or "",
                full_name=fwd_name,
            )
            return fwd_from.id, (fwd_from.username or "").lower(), fwd_name, None

        # Поддержка пересланного/отправленного контакта Telegram
        contact = getattr(message, "contact", None)
        if contact and getattr(contact, "user_id", None):
            c_name = " ".join(p for p in (contact.first_name, contact.last_name) if p).strip()
            db_upsert_user_cache(user_id=contact.user_id, full_name=c_name)
            return int(contact.user_id), "", c_name, None
    else:
        fwd_origin = None
        origin_type = ""

    entities = getattr(message, "entities", None) or getattr(message, "caption_entities", None) or []
    for ent in entities:
        ent_type = getattr(ent, "type", None)
        if ent_type == "text_mention" and getattr(ent, "user", None):
            u = ent.user
            if getattr(u, "is_bot", False):
                return None, "", "", "Боты не проверяются! Укажите аккаунт реального пользователя."
            u_name = " ".join(p for p in (u.first_name, u.last_name) if p).strip()
            db_upsert_user_cache(user_id=u.id, username=u.username or "", full_name=u_name)
            return u.id, (u.username or "").lower(), u_name, None
        if ent_type == "text_link" and getattr(ent, "url", None):
            url_str = str(ent.url)
            if re.search(r"tg://[A-Za-z0-9_]+\?(?:[^#\s]*&)?(?:user_id|chat_id|id)=-\d+", url_str, re.IGNORECASE):
                return None, "", "", "Группы и каналы не проверяются! Укажите личный ID пользователя."
            l_id, l_un = parse_user_query(url_str)
            if l_id or l_un:
                return l_id, l_un, "", None

    if override_text is not None:
        raw_text = override_text.strip()
    else:
        raw_text = (message.text or message.caption or "").strip()
        if raw_text.lower().startswith("/check"):
            parts = raw_text.split(maxsplit=1)
            raw_text = parts[1].strip() if len(parts) > 1 else ""

    if re.search(r"t\.me/(?:\+|joinchat/|c/\d+)", raw_text, re.IGNORECASE):
        return None, "", "", "Ссылки на группы и каналы не проверяются! Укажите личный аккаунт пользователя."

    if re.search(r"tg://[A-Za-z0-9_]+\?(?:[^#\s]*&)?(?:user_id|chat_id|id)=-\d+", raw_text, re.IGNORECASE):
        return None, "", "", "Группы и каналы не проверяются! Укажите личный ID пользователя."

    if re.search(r"web\.telegram\.org/[a-z]/#-\d+", raw_text, re.IGNORECASE):
        return None, "", "", "Группы и каналы не проверяются! Укажите личный аккаунт пользователя."

    first_tok = raw_text.split()[0] if raw_text else ""
    if re.match(r"^-100\d+$", first_tok) or (first_tok.startswith("-") and first_tok[1:].isdigit()):
        return None, "", "", "Группы и каналы не проверяются! Укажите личный ID пользователя."

    q_id, q_uname = parse_user_query(raw_text)
    if not q_id and not q_uname and origin_type == "hidden_user":
        sender_hidden_name = (getattr(fwd_origin, "sender_user_name", "") or "").strip()
        who = f" («{sender_hidden_name}»)" if sender_hidden_name else ""
        return (
            None,
            "",
            "",
            f"Пользователь{who} скрыл свой профиль при пересылке сообщений. Отправьте его @username или числовой Telegram ID.",
        )
    return q_id, q_uname, "", None


def _extract_reply_target_user(reply_msg) -> Tuple[Optional[int], str, str, Optional[str]]:
    """Извлекает проверяемого пользователя из сообщения, на которое ответили командой «проверить» / «чек»."""
    if not reply_msg:
        return None, "", "", None
    r_user = getattr(reply_msg, "from_user", None)
    if r_user:
        if getattr(r_user, "is_bot", False):
            # Если ответили на пересланное ботом сообщение - пробуем достать автора оригинала
            fwd_u = getattr(reply_msg, "forward_from", None)
            if not fwd_u and getattr(reply_msg, "forward_origin", None):
                fwd_u = getattr(reply_msg.forward_origin, "sender_user", None)
            if fwd_u and not getattr(fwd_u, "is_bot", False):
                fname = " ".join(p for p in (fwd_u.first_name, fwd_u.last_name) if p).strip()
                _cache_tg_user_obj(fwd_u)
                return int(fwd_u.id), (fwd_u.username or "").lower(), fname, None
            return None, "", "", "Боты не проверяются! Укажите аккаунт реального пользователя."
        fname = " ".join(p for p in (r_user.first_name, r_user.last_name) if p).strip()
        _cache_tg_user_obj(r_user)
        return int(r_user.id), (r_user.username or "").lower(), fname, None

    if getattr(reply_msg, "sender_chat", None) or getattr(reply_msg, "forward_from_chat", None):
        return None, "", "", "Группы и каналы не проверяются! Укажите личный аккаунт пользователя."
    return extract_target_from_message(reply_msg)


def _extract_group_check_command(msg_obj) -> Tuple[bool, Optional[int], str, str, str, Optional[str]]:
    """
    Распознаёт групповые команды:
    - «проверить @username» / «чек 123456» / «проверить https://t.me/...»
    - ответ (reply) на сообщение пользователя словами «проверить» / «чек»
    """
    raw_text = (getattr(msg_obj, "text", None) or getattr(msg_obj, "caption", None) or "").strip()
    if not raw_text:
        return False, None, "", "", "", None

    bot_slug = re.escape(BOT_USERNAME.lstrip("@"))
    m_cmd = re.match(
        rf"^(?:[/!])?(?:проверить|чек|check)(?:@{bot_slug})?(?:\s+([\s\S]+))?$",
        raw_text,
        flags=re.IGNORECASE,
    )
    if not m_cmd:
        return False, None, "", "", "", None

    arg_part = (m_cmd.group(1) or "").strip()
    if arg_part:
        q_id, q_uname, fwd_name, val_err = extract_target_from_message(msg_obj, override_text=arg_part)
        return True, q_id, q_uname, fwd_name, arg_part, val_err

    reply_msg = getattr(msg_obj, "reply_to_message", None)
    if reply_msg:
        q_id, q_uname, fwd_name, val_err = _extract_reply_target_user(reply_msg)
        return True, q_id, q_uname, fwd_name, str(q_id or q_uname or "reply"), val_err

    return True, None, "", "", "", "__EMPTY_GROUP_CHECK__"


def _inspect_public_tme_page(
    username: str,
    fetch_avatar: bool = True,
    timeout_sec: float = 6.0,
) -> Tuple[str, str, Optional[bytes], Optional[int]]:
    """
    Проверяет публичную страницу t.me/<username>:
    - entity_kind: 'user' | 'group_or_channel' | 'not_found' | 'unknown'
    - Также проверяет описание (bio) на наличие указанного Telegram ID.
    """
    uname = (username or "").strip().lstrip("@")
    if not uname:
        return "not_found", "", None, None

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
        "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8",
    }
    try:
        resp = requests.get(f"https://t.me/{uname}", headers=headers, timeout=timeout_sec)
        if resp.status_code == 404:
            return "not_found", "", None, None
        if resp.status_code != 200:
            return "unknown", "", None, None
        page = resp.text

        if re.search(r'class="tgme_page_extra"[^>]*>[^<]*(?:subscribers|members|подписчик|участник)', page, re.IGNORECASE):
            return "group_or_channel", "", None, None
        if 'class="tgme_page_context_link"' in page or "tgme_channel_info" in page:
            return "group_or_channel", "", None, None

        m_title = re.search(r'<div[^>]+class="tgme_page_title"[^>]*>(.*?)</div>', page, re.DOTALL | re.IGNORECASE)
        if not m_title:
            return "not_found", "", None, None

        raw_title = re.sub(r"<[^>]+>", "", m_title.group(1))
        disp_name = html.unescape(raw_title).strip()
        if not disp_name:
            return "not_found", "", None, None

        bio_uid: Optional[int] = None
        m_desc = re.search(r'<div[^>]+class="[^"]*tgme_page_description[^"]*"[^>]*>(.*?)</div>', page, re.DOTALL | re.IGNORECASE)
        if m_desc:
            desc_inner = re.sub(r"<br\s*/?>", "\n", m_desc.group(1), flags=re.IGNORECASE)
            bio_uid = _extract_uid_from_text(desc_inner)
            if not bio_uid:
                bio_uid = _extract_uid_from_text(re.sub(r"<[^>]+>", " ", desc_inner))

        avatar_bytes: Optional[bytes] = None
        if fetch_avatar:
            m_img = re.search(
                r'<img[^>]+class="[^"]*tgme_page_photo_image[^"]*"[^>]+src="([^"]+)"',
                page,
                re.IGNORECASE,
            )
            if not m_img:
                m_img = re.search(
                    r'<img[^>]+src="([^"]+)"[^>]+class="[^"]*tgme_page_photo_image[^"]*"',
                    page,
                    re.IGNORECASE,
                )
            if m_img:
                img_url = html.unescape(m_img.group(1)).strip()
                if img_url.startswith("http") and "t_logo" not in img_url:
                    img_resp = requests.get(img_url, headers=headers, timeout=timeout_sec)
                    if img_resp.status_code == 200 and len(img_resp.content) > 256:
                        avatar_bytes = img_resp.content

        return "user", disp_name, avatar_bytes, bio_uid
    except Exception as e:
        logger.debug("Ошибка проверки t.me/%s: %s", uname, e)
        return "unknown", "", None, None


def _save_avatar_cache(avatar_bytes: bytes, user_id: Optional[int], username: str) -> None:
    if not avatar_bytes:
        return
    if user_id:
        try:
            (AVATARS_CACHE_DIR / f"av_{int(user_id)}.jpg").write_bytes(avatar_bytes)
        except Exception:
            pass
    uname_clean = (username or "").strip().lstrip("@").lower()
    if uname_clean:
        try:
            (AVATARS_CACHE_DIR / f"av_un_{uname_clean}.jpg").write_bytes(avatar_bytes)
        except Exception:
            pass


def _load_avatar_cache(user_id: Optional[int], username: str) -> Optional[bytes]:
    if user_id:
        p = AVATARS_CACHE_DIR / f"av_{int(user_id)}.jpg"
        if p.exists():
            try:
                return p.read_bytes()
            except Exception:
                pass
    uname_clean = (username or "").strip().lstrip("@").lower()
    if uname_clean:
        p2 = AVATARS_CACHE_DIR / f"av_un_{uname_clean}.jpg"
        if p2.exists():
            try:
                return p2.read_bytes()
            except Exception:
                pass
    return None


async def validate_and_resolve_user(
    bot,
    user_id: Optional[int],
    username: str,
    fetch_avatar: bool = True,
) -> Tuple[bool, str, Optional[int], str, List[str], str, Optional[bytes]]:
    if user_id is not None and int(user_id) <= 0:
        return False, "Группы и каналы не проверяются! Укажите личный аккаунт пользователя.", None, "", [], "", None

    resolved_id: Optional[int] = int(user_id) if user_id else None
    resolved_uname = (username or "").strip().lstrip("@").lower()
    extra_usernames: List[str] = []
    resolved_name = ""
    avatar_bytes: Optional[bytes] = None
    verified_exists = False
    in_local_records = False

    # 1. Кросс-поиск по всей локальной базе (users_cache, scammers, guarantors, moderators, scam_reports)
    known = db_lookup_known_identity(user_id=resolved_id, username=resolved_uname)
    in_scam = db_find_scammer(user_id=resolved_id, username=resolved_uname)
    in_guar = db_find_guarantor(user_id=resolved_id, username=resolved_uname)

    if known["found"] or in_scam or in_guar:
        in_local_records = True
        verified_exists = True
    if known["user_id"] and not resolved_id:
        resolved_id = int(known["user_id"])
    if known["username"] and not resolved_uname:
        resolved_uname = known["username"]
    if known["extra_usernames"]:
        extra_usernames = _merge_username_aliases(resolved_uname, extra_usernames, known["extra_usernames"])
    if known["full_name"] and not resolved_name:
        resolved_name = known["full_name"]

    # Валидный числовой Telegram ID (от 5 цифр) всегда разрешается для проверки по ID
    if resolved_id and 10000 <= int(resolved_id) <= 9999999999999:
        verified_exists = True

    # 2. Живой запрос к Telegram Bot API (по ID и по @username)
    targets: List[Any] = []
    if resolved_id:
        targets.append(resolved_id)
    if resolved_uname:
        targets.append(f"@{resolved_uname}")
    for alias in extra_usernames[:2]:
        if alias and f"@{alias}" not in targets:
            targets.append(f"@{alias}")

    got_private_chat = False
    for chat_target in targets:
        try:
            chat = await bot.get_chat(chat_target)
            if chat:
                if chat.type != ChatType.PRIVATE:
                    return (
                        False,
                        "Группы и каналы не проверяются! Укажите личный аккаунт пользователя.",
                        None,
                        "",
                        [],
                        "",
                        None,
                    )

                got_private_chat = True
                verified_exists = True
                prev_uname = resolved_uname
                resolved_id = int(chat.id)

                live_uname = (chat.username or "").strip().lstrip("@").lower()
                active_list = [u.strip().lstrip("@").lower() for u in (getattr(chat, "active_usernames", None) or []) if u]
                if live_uname:
                    resolved_uname = live_uname
                elif active_list and not resolved_uname:
                    resolved_uname = active_list[0]

                # Сохраняем прежний юзернейм в истории, если пользователь его сменил
                alias_pool: List[Any] = [extra_usernames, active_list]
                if prev_uname and resolved_uname and prev_uname != resolved_uname:
                    alias_pool.append(prev_uname)
                extra_usernames = _merge_username_aliases(resolved_uname, *alias_pool)

                name_parts = [p for p in (chat.first_name, chat.last_name) if p]
                api_name = " ".join(name_parts).strip() or (chat.title or "")
                if api_name:
                    resolved_name = api_name

                if fetch_avatar and chat.photo:
                    fid = chat.photo.big_file_id or chat.photo.small_file_id
                    if fid:
                        tg_file = await bot.get_file(fid)
                        bio = io.BytesIO()
                        await tg_file.download_to_memory(bio)
                        avatar_bytes = bio.getvalue()
                break
        except BadRequest as e:
            err = str(e).lower()
            if "chat not found" in err or "username not occupied" in err or "user not found" in err:
                continue
        except Exception as e:
            logger.debug("get_chat(%s): %s", chat_target, e)

    # Если get_chat("@username") только что раскрыл user_id, подтягиваем историю этого ID из базы
    if resolved_id and not in_local_records:
        known_by_id = db_lookup_known_identity(user_id=resolved_id, username=resolved_uname)
        if known_by_id["found"]:
            extra_usernames = _merge_username_aliases(
                resolved_uname or known_by_id["username"],
                extra_usernames,
                known_by_id["username"],
                known_by_id["extra_usernames"],
            )
            if not resolved_uname and known_by_id["username"]:
                resolved_uname = known_by_id["username"]
            if not resolved_name and known_by_id["full_name"]:
                resolved_name = known_by_id["full_name"]

    # 2.5 Если в базе скамера есть публичный proof_url, а ID ещё не прописан - пробуем достать его из поста пруфов
    if not resolved_id and in_scam and in_scam["proof_url"]:
        post_uid = await asyncio.to_thread(
            _extract_uid_from_tme_post,
            str(in_scam["proof_url"]),
            resolved_uname,
            1.8 if fetch_avatar else 1.2,
        )
        if post_uid:
            resolved_id = int(post_uid)
            verified_exists = True

    # 2.7 Глобальное определение ID через MTProto (если заданы API_ID/API_HASH и telethon/pyrogram)
    if not resolved_id and resolved_uname:
        try:
            mt_res = await asyncio.wait_for(
                resolve_username_via_mtproto(resolved_uname),
                timeout=2.4 if fetch_avatar else 1.6,
            )
            if mt_res:
                mt_kind, mt_uid, mt_un, mt_name = mt_res
                if mt_kind == "CHAT" and not in_scam and not in_guar:
                    return (
                        False,
                        "Группы и каналы не проверяются! Укажите личный аккаунт пользователя.",
                        None,
                        "",
                        [],
                        "",
                        None,
                    )
                if mt_kind == "BOT" and not in_scam and not in_guar:
                    return (
                        False,
                        "Боты не проверяются! Укажите аккаунт реального пользователя.",
                        None,
                        "",
                        [],
                        "",
                        None,
                    )
                if mt_kind == "USER" and mt_uid:
                    resolved_id = int(mt_uid)
                    verified_exists = True
                    if mt_un:
                        resolved_uname = mt_un
                    if mt_name and (not resolved_name or _is_placeholder_name(resolved_name, resolved_uname, resolved_id)):
                        resolved_name = mt_name
        except Exception as e:
            logger.debug("MTProto timeout/error for @%s: %s", resolved_uname, e)

    # 2.8 Поиск среди администраторов известных групп/каналов (TTL 10 мин)
    if not resolved_id and resolved_uname:
        await _cache_chat_admins_if_needed(bot, resolved_uname, max_chats=(5 if fetch_avatar else 2))
        adm_known = db_lookup_known_identity(username=resolved_uname)
        if adm_known["user_id"]:
            resolved_id = int(adm_known["user_id"])
            verified_exists = True
            if adm_known["full_name"] and (not resolved_name or _is_placeholder_name(resolved_name, resolved_uname, resolved_id)):
                resolved_name = adm_known["full_name"]

    # 2.9 Обратный MTProto-поиск (если есть user_id, но нет @username или имени)
    if resolved_id and (not resolved_uname or not resolved_name or _is_placeholder_name(resolved_name, resolved_uname, resolved_id)):
        try:
            mt_rev = await asyncio.wait_for(
                resolve_id_via_mtproto(resolved_id),
                timeout=2.2 if fetch_avatar else 1.5,
            )
            if mt_rev:
                rev_un, rev_name = mt_rev
                if rev_un:
                    if resolved_uname and rev_un != resolved_uname:
                        extra_usernames = _merge_username_aliases(rev_un, resolved_uname, extra_usernames)
                    resolved_uname = rev_un
                if rev_name and (not resolved_name or _is_placeholder_name(resolved_name, resolved_uname, resolved_id)):
                    resolved_name = rev_name
        except Exception as e:
            logger.debug("MTProto reverse timeout/error for %s: %s", resolved_id, e)

    # 3. Резервный запрос через канал пруфов и известные чаты (get_chat_member работает по ID, если юзер там есть)
    if resolved_id and (not resolved_uname or not resolved_name or not got_private_chat):
        proof_ch_id, _, _ = db_get_proof_channel()
        chat_candidates: List[int] = []
        if proof_ch_id:
            chat_candidates.append(int(proof_ch_id))
        extra_limit = 8 if fetch_avatar else 4
        for cid in _get_known_chat_ids()[:extra_limit]:
            if cid not in chat_candidates:
                chat_candidates.append(cid)

        for cid in chat_candidates:
            if resolved_uname and resolved_name and not _is_placeholder_name(resolved_name, resolved_uname, resolved_id):
                break
            try:
                cm = await bot.get_chat_member(cid, resolved_id)
                cm_user = getattr(cm, "user", None)
                if cm_user and not getattr(cm_user, "is_bot", False):
                    verified_exists = True
                    cm_uname = (getattr(cm_user, "username", None) or "").strip().lstrip("@").lower()
                    if cm_uname:
                        if resolved_uname and cm_uname != resolved_uname:
                            extra_usernames = _merge_username_aliases(cm_uname, resolved_uname, extra_usernames)
                        resolved_uname = cm_uname
                    cm_name = " ".join(p for p in (cm_user.first_name, cm_user.last_name) if p).strip()
                    if cm_name and (not resolved_name or _is_placeholder_name(resolved_name, resolved_uname, resolved_id)):
                        resolved_name = cm_name
            except Exception as e:
                logger.debug("get_chat_member(%s, %s): %s", cid, resolved_id, e)

    # 4. Загрузка аватара через Bot API по user_id
    if fetch_avatar and resolved_id and not avatar_bytes:
        try:
            photos = await bot.get_user_profile_photos(resolved_id, limit=1)
            if photos is not None:
                verified_exists = True
                if photos.total_count > 0 and photos.photos:
                    fid = photos.photos[0][-1].file_id
                    tg_file = await bot.get_file(fid)
                    bio = io.BytesIO()
                    await tg_file.download_to_memory(bio)
                    avatar_bytes = bio.getvalue()
        except Exception as e:
            logger.debug("get_user_profile_photos(%s): %s", resolved_id, e)

    # 5. Обогащение профиля, ID из bio и аватара через публичную страницу t.me/<username>
    if resolved_uname:
        tme_timeout = 5.0 if fetch_avatar else 1.8
        kind, pub_name, pub_avatar, bio_uid = await asyncio.to_thread(
            _inspect_public_tme_page,
            resolved_uname,
            fetch_avatar,
            tme_timeout,
        )
        if kind == "group_or_channel" and not got_private_chat and not in_scam and not in_guar and not resolved_id:
            return (
                False,
                "Группы и каналы не проверяются! Укажите личный аккаунт пользователя.",
                None,
                "",
                [],
                "",
                None,
            )
        if kind == "not_found" and not verified_exists:
            return (
                False,
                f"Пользователь <code>@{esc(resolved_uname)}</code> не найден в Telegram! Проверьте правильность юзернейма.",
                None,
                "",
                [],
                "",
                None,
            )
        if kind == "user":
            verified_exists = True
            if bio_uid and not resolved_id:
                resolved_id = int(bio_uid)
            if pub_name and (not resolved_name or _is_placeholder_name(resolved_name, resolved_uname, resolved_id)):
                resolved_name = pub_name
            if pub_avatar and not avatar_bytes:
                avatar_bytes = pub_avatar
        elif kind == "unknown" and re.fullmatch(r"[a-z][a-z0-9_]{2,34}", resolved_uname):
            verified_exists = True

    if not verified_exists:
        target_label = f"<code>@{esc(resolved_uname)}</code>" if resolved_uname else f"<code>{resolved_id}</code>"
        return (
            False,
            f"Пользователь {target_label} не найден или не существует в Telegram! Проверьте корректность данных.",
            None,
            "",
            [],
            "",
            None,
        )

    if fetch_avatar:
        if avatar_bytes:
            _save_avatar_cache(avatar_bytes, resolved_id, resolved_uname)
        else:
            avatar_bytes = _load_avatar_cache(resolved_id, resolved_uname)

    if resolved_id:
        db_upsert_user_cache(
            user_id=resolved_id,
            username=resolved_uname,
            extra_usernames=extra_usernames,
            full_name=resolved_name,
        )
        db_sync_resolved_identity(
            user_id=resolved_id,
            username=resolved_uname,
            extra_usernames=extra_usernames,
            full_name=resolved_name,
        )

    return True, "", resolved_id, resolved_uname, extra_usernames, resolved_name, avatar_bytes


def format_usernames_html(primary_uname: str, extra_usernames: List[str], max_extras: int = 5) -> str:
    primary = (primary_uname or "").strip().lstrip("@")
    extras = [u.strip().lstrip("@") for u in extra_usernames if u and u.strip().lstrip("@").lower() != primary.lower()]

    def _fmt_extras(lst: List[str]) -> str:
        shown = lst[:max_extras]
        hidden = len(lst) - len(shown)
        res = ", ".join(f"<code>@{esc(u)}</code>" for u in shown)
        if hidden > 0:
            res += f" <i>(+ещё {hidden})</i>"
        return res

    if primary and extras:
        return f"<code>@{esc(primary)}</code> <i>(доп: {_fmt_extras(extras)})</i>"
    if primary:
        return f"<code>@{esc(primary)}</code>"
    if extras:
        first = extras[0]
        rest = extras[1:]
        if rest:
            return f"<code>@{esc(first)}</code> <i>(доп: {_fmt_extras(rest)})</i>"
        return f"<code>@{esc(first)}</code>"
    return "<i>Не указаны</i>"


def format_permanent_links_html(
    user_id: Optional[int],
    username: str = "",
    extra_usernames: Optional[List[str]] = None,
) -> str:
    uname = (username or "").strip().lstrip("@")
    if not uname and extra_usernames:
        for ex in extra_usernames:
            ex_clean = (ex or "").strip().lstrip("@")
            if ex_clean:
                uname = ex_clean
                break

    parts: List[str] = []
    if user_id and int(user_id) > 0:
        uid = int(user_id)
        parts.append(f'<a href="tg://openmessage?user_id={uid}">Android</a>')
        parts.append(f'<a href="tg://user?id={uid}">iOS</a>')
        if uname:
            parts.append(f'<a href="https://t.me/{esc_attr(uname)}">t.me/{esc(uname)}</a>')
    elif uname:
        parts.append(f'<a href="https://t.me/{esc_attr(uname)}">t.me/{esc(uname)}</a>')
        parts.append(f'<a href="tg://resolve?domain={esc_attr(uname)}">Открыть чат</a>')

    if parts:
        return "  •  ".join(parts)
    return "<i>Ссылки недоступны</i>"


def get_uptime() -> str:
    seconds = int(time.time() - START_TIME)
    days, remainder = divmod(seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, secs = divmod(remainder, 60)
    if days > 0:
        return f"{days}д {hours}ч {minutes}м"
    return f"{hours}ч {minutes}м {secs}с"


# =====================================================================
# КЛАВИАТУРЫ (ОБЩЕЕ ГЛАВНОЕ МЕНЮ + АДМИН-ПАНЕЛЬ)
# =====================================================================
def get_add_to_group_url() -> str:
    return f"https://t.me/{BOT_USERNAME.lstrip('@')}?startgroup=antiscam"


def get_user_main_kb(user_id: int, username: str = "") -> InlineKeyboardMarkup:
    rows = []
    if MINI_APP_URL.startswith("https://") and WebAppInfo is not None:
        rows.append([
            make_btn("Открыть Mini App", web_app=WebAppInfo(url=MINI_APP_URL), style="primary", emoji_key="fire"),
        ])
    elif MINI_APP_URL.startswith("http"):
        rows.append([
            make_btn("Открыть Mini App", url=MINI_APP_URL, style="primary", emoji_key="fire"),
        ])
    rows.extend([
        [
            make_btn("Профиль", callback_data="my_profile", emoji_key="crown"),
            make_btn("Искать пользователя", callback_data="check_user_prompt", emoji_key="search"),
        ],
        [
            make_btn("Занести скамера", callback_data="report_start", style="danger", emoji_key="siren"),
        ],
        [
            make_btn("Волонтёрство", callback_data="volunteer_menu", style="success", emoji_key="shield"),
            make_btn("Настройки", callback_data="user_settings", emoji_key="gear"),
        ],
        [
            make_btn("Подписка PRO", callback_data="pro_subscription", style="primary", emoji_key="fire"),
            make_btn("Информация и ссылки", callback_data="info_links", emoji_key="eyes"),
        ],
    ])
    if db_find_guarantor(user_id=user_id, username=username):
        rows.append([
            make_btn("Занести своих рученников", callback_data="vouch_menu", style="success", emoji_key="shield"),
        ])
    if is_full_admin(user_id):
        rows.append([
            make_btn("Админ-панель", callback_data="admin_panel", emoji_key="gear"),
        ])
    return InlineKeyboardMarkup(rows)


def get_admin_panel_kb(viewer_id: Optional[int] = None) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = [
        [
            make_btn("Занести скамера", callback_data="adm_scam_menu", style="danger", emoji_key="plus"),
            make_btn("Занести весь чат", callback_data="bulk_chat_start", style="danger", emoji_key="siren"),
        ],
        [
            make_btn("Занести проверенного", callback_data="adm_verified_menu", style="success", emoji_key="shield"),
        ],
        [
            make_btn("Список скамеров", callback_data="scam_list:1", emoji_key="siren"),
            make_btn("Список гарантов", callback_data="guar_list:1", emoji_key="crown"),
        ],
        [
            make_btn("Модераторы", callback_data="adm_mods", emoji_key="shield"),
            make_btn("Канал пруфов", callback_data="adm_channel", emoji_key="eyes"),
        ],
        [
            make_btn("Определитель ID", callback_data="adm_mtproto", emoji_key="lock"),
            make_btn("Облако Firebase", callback_data="adm_firebase", emoji_key="refresh"),
        ],
        [
            make_btn("Выкачать данные", callback_data="adm_scrape_start", emoji_key="refresh"),
            make_btn("Статистика базы", callback_data="admin_stats", emoji_key="chart"),
        ],
        [
            make_btn("Пользователи", callback_data="adm_users_menu", style="primary", emoji_key="crown"),
            make_btn("Бан", callback_data="adm_ban_start", style="danger", emoji_key="no_entry"),
        ],
        [
            make_btn("Рассылка", callback_data="adm_broadcast_start", style="primary", emoji_key="fire"),
        ],
    ]
    if is_primary_phone_admin(viewer_id):
        rows.append([
            make_btn("Добавить свой номер телефона", callback_data="adm_phone_start", style="primary", emoji_key="lock"),
        ])
    rows.append([
        make_btn("Главное меню", callback_data="main_home", emoji_key="gear"),
    ])
    return InlineKeyboardMarkup(rows)


def get_cancel_fsm_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [make_btn("Отмена", callback_data="fsm_cancel", style="danger", emoji_key="cross")],
    ])


def build_unverified_kb(
    target_key: str,
    likes: int,
    dislikes: int,
    add_payload: str,
    is_admin: bool = False,
    in_group: bool = False,
    user_id: Optional[int] = None,
    username: str = "",
    with_icons: bool = True,
    hide_vote_buttons: bool = False,
) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = []
    if not hide_vote_buttons:
        rows.append([
            make_btn(f"Лайк ({likes})", callback_data=f"vote:like:{target_key}", style="success", emoji_key="check", with_icon=with_icons),
            make_btn(f"Дизлайк ({dislikes})", callback_data=f"vote:dislike:{target_key}", style="danger", emoji_key="cross", with_icon=with_icons),
        ])
    if in_group:
        bot_slug = BOT_USERNAME.lstrip("@")
        tok = _build_inline_start_token(user_id, username)
        rows.append([
            make_btn("Подать жалобу", url=f"https://t.me/{bot_slug}?start=rep_{tok}", style="danger", emoji_key="siren", with_icon=with_icons),
            make_btn("Открыть в боте", url=f"https://t.me/{bot_slug}?start=chk_{tok}", emoji_key="search", with_icon=with_icons),
        ])
        return InlineKeyboardMarkup(rows)

    rows.append([
        make_btn("Подать жалобу", callback_data=f"report_prefill:{target_key}", style="danger", emoji_key="siren", with_icon=with_icons),
    ])
    if is_admin:
        rows.append([
            make_btn("Занести в скам-базу", callback_data=f"scam_quick_add:{add_payload}", emoji_key="siren", with_icon=with_icons),
            make_btn("Занести гаранта", callback_data=f"guar_quick_add:{add_payload}", emoji_key="shield", with_icon=with_icons),
        ])
        if user_id and int(user_id) > 0:
            rows.append([
                make_btn("Управление (PRO/Бан)", callback_data=f"adm_user_card:{int(user_id)}", emoji_key="gear", with_icon=with_icons),
            ])
    rows.append([
        make_btn("Главное меню", callback_data="main_home", emoji_key="gear", with_icon=with_icons),
    ])
    return InlineKeyboardMarkup(rows)


def build_scammer_kb(
    record_id: int,
    proof_url: str = "",
    is_admin: bool = False,
    proof_media_count: int = 0,
    in_group: bool = False,
    user_id: Optional[int] = None,
    username: str = "",
    entry_type: str = "scammer",
    with_icons: bool = True,
) -> InlineKeyboardMarkup:
    is_susp = (entry_type == "suspicious")
    rows: List[List[InlineKeyboardButton]] = []
    if not is_susp:
        proof_row = []
        if proof_url:
            proof_row.append(make_btn("Ссылка на пруфы", url=proof_url, emoji_key="eyes", with_icon=with_icons))
        if proof_media_count > 0:
            proof_row.append(
                make_btn(f"Пруфы ({proof_media_count} медиа)", callback_data=f"scam_proofs:{record_id}", emoji_key="eyes", with_icon=with_icons)
            )
        if not proof_row:
            proof_row.append(
                make_btn("Ссылка на пруфы", callback_data=f"no_proof:scam:{record_id}", emoji_key="eyes", with_icon=with_icons)
            )
        rows.append(proof_row)
    elif proof_url or proof_media_count > 0:
        proof_row = []
        if proof_url:
            proof_row.append(make_btn("Ссылка на заметку", url=proof_url, emoji_key="eyes", with_icon=with_icons))
        if proof_media_count > 0:
            proof_row.append(
                make_btn(f"Вложения ({proof_media_count})", callback_data=f"scam_proofs:{record_id}", emoji_key="eyes", with_icon=with_icons)
            )
        rows.append(proof_row)

    if in_group:
        bot_slug = BOT_USERNAME.lstrip("@")
        tok = _build_inline_start_token(user_id, username)
        rows.append([make_btn("Открыть в боте", url=f"https://t.me/{bot_slug}?start=chk_{tok}", emoji_key="warn" if is_susp else "siren", with_icon=with_icons)])
        return InlineKeyboardMarkup(rows)

    if is_admin:
        del_lbl = "Убрать из подозрительных" if is_susp else "Удалить из базы"
        rows.append([
            make_btn(del_lbl, callback_data=f"scam_del_ask:{record_id}", style="danger", emoji_key="trash", with_icon=with_icons),
            make_btn("Список скамеров", callback_data="scam_list:1", emoji_key="siren", with_icon=with_icons),
        ])
        if user_id and int(user_id) > 0:
            rows.append([
                make_btn("Управление (PRO/Бан)", callback_data=f"adm_user_card:{int(user_id)}", emoji_key="gear", with_icon=with_icons),
            ])
    rows.append([make_btn("Главное меню", callback_data="main_home", emoji_key="gear", with_icon=with_icons)])
    return InlineKeyboardMarkup(rows)


def build_guarantor_kb(
    record_id: int,
    is_admin: bool = False,
    target_key: str = "",
    likes: int = 0,
    dislikes: int = 0,
    in_group: bool = False,
    user_id: Optional[int] = None,
    username: str = "",
    role_type: str = "guarantor",
    with_icons: bool = True,
    hide_vote_buttons: bool = False,
) -> InlineKeyboardMarkup:
    rows = []
    if target_key and not hide_vote_buttons:
        rows.append([
            make_btn(f"Лайк ({likes})", callback_data=f"vote:like:{target_key}", style="success", emoji_key="check", with_icon=with_icons),
            make_btn(f"Дизлайк ({dislikes})", callback_data=f"vote:dislike:{target_key}", style="danger", emoji_key="cross", with_icon=with_icons),
        ])
    if in_group:
        bot_slug = BOT_USERNAME.lstrip("@")
        tok = _build_inline_start_token(user_id, username)
        rows.append([
            make_btn("Подать жалобу", url=f"https://t.me/{bot_slug}?start=rep_{tok}", style="danger", emoji_key="siren", with_icon=with_icons),
            make_btn("Открыть в боте", url=f"https://t.me/{bot_slug}?start=chk_{tok}", emoji_key="crown", with_icon=with_icons),
        ])
        return InlineKeyboardMarkup(rows)

    rows.append([
        make_btn(
            "Подать жалобу",
            callback_data=f"report_prefill:{target_key}" if target_key else "report_start",
            style="danger",
            emoji_key="siren",
            with_icon=with_icons,
        ),
    ])
    if is_admin:
        del_lbl = "Удалить проверенного" if role_type == "verified" else "Удалить гаранта"
        rows.append([
            make_btn(del_lbl, callback_data=f"guar_del_ask:{record_id}", style="danger", emoji_key="trash", with_icon=with_icons),
            make_btn("Список гарантов", callback_data="guar_list:1", emoji_key="crown", with_icon=with_icons),
        ])
        if user_id and int(user_id) > 0:
            rows.append([
                make_btn("Управление (PRO/Бан)", callback_data=f"adm_user_card:{int(user_id)}", emoji_key="gear", with_icon=with_icons),
            ])
    rows.append([make_btn("Главное меню", callback_data="main_home", emoji_key="gear", with_icon=with_icons)])
    return InlineKeyboardMarkup(rows)


# =====================================================================
# ТЕКСТОВЫЕ ФОРМАТТЕРЫ ПРОФИЛЕЙ (С ДОВЕРЕННОСТЬЮ, ЦИТАТАМИ И PREMIUM-РЕЖИМОМ)
# =====================================================================
_PRO_CHECK_NOTIFY_COOLDOWN: Dict[Tuple[int, int], float] = {}


def _is_single_unicode_emoji(text: str) -> bool:
    s = (text or "").strip()
    if not s or len(s) > 16 or any(ch.isspace() for ch in s):
        return False
    zwj_parts = s.split("\u200d")
    if len(zwj_parts) > 5:
        return False
    ri_count = 0
    for part in zwj_parts:
        core = [c for c in part if c not in ("\ufe0f", "\ufe0e") and not (0x1F3FB <= ord(c) <= 0x1F3FF)]
        if not core:
            return False
        if len(core) == 2 and all(0x1F1E6 <= ord(c) <= 0x1F1FF for c in core) and len(zwj_parts) == 1:
            ri_count += 2
            continue
        if len(core) == 2 and core[1] == "\u20e3" and core[0] in "#*0123456789" and len(zwj_parts) == 1:
            continue
        if len(core) != 1:
            return False
        cp = ord(core[0])
        cat = unicodedata.category(core[0])
        if cp < 0x2000 or cat.startswith(("L", "N")):
            return False
    return True


def _extract_single_emoji(message) -> Tuple[bool, str, str, str]:
    raw_text = getattr(message, "text", None) or ""
    stripped = raw_text.strip()
    if not stripped:
        return False, "", "", "Отправьте ровно 1 обычный или кастомный эмодзи Telegram."

    entities = getattr(message, "entities", None) or []
    custom_entities = []
    for ent in entities:
        etype = str(getattr(ent, "type", "") or "").lower()
        cid = getattr(ent, "custom_emoji_id", None)
        if cid or "custom_emoji" in etype:
            custom_entities.append(ent)

    if custom_entities:
        if len(custom_entities) > 1:
            return False, "", "", "Можно выбрать максимум 1 кастомный эмодзи!"
        ent = custom_entities[0]
        lead_spaces = len(raw_text) - len(raw_text.lstrip())
        lead_u16 = len(raw_text[:lead_spaces].encode("utf-16-le")) // 2
        stripped_u16 = len(stripped.encode("utf-16-le")) // 2
        if int(getattr(ent, "offset", -1)) == lead_u16 and int(getattr(ent, "length", -1)) == stripped_u16:
            cid = str(getattr(ent, "custom_emoji_id", "") or "").strip()
            if cid:
                return True, stripped, cid, ""
        return False, "", "", "Отправьте только 1 кастомный эмодзи без лишнего текста."

    if _is_single_unicode_emoji(stripped):
        return True, stripped, "", ""
    return False, "", "", "Можно установить ровно 1 эмодзи (обычный или кастомный Telegram) без текста."


def _format_pro_name_html(
    full_name: str,
    pro_state: Optional[Dict[str, Any]] = None,
    use_custom_emoji: bool = True,
) -> str:
    base_name = esc(clip_text(full_name, 80))
    if not pro_state or not pro_state.get("active"):
        return base_name
    em_ch = (pro_state.get("emoji_char") or "").strip()
    em_cid = (pro_state.get("emoji_custom_id") or "").strip()
    pref = (pro_state.get("prefix") or "").strip()

    emoji_part = ""
    if em_cid and use_custom_emoji:
        emoji_part = f'<tg-emoji emoji-id="{esc_attr(em_cid)}">{esc(em_ch or "✨")}</tg-emoji> '
    elif em_ch:
        emoji_part = f"{esc(em_ch)} "

    pref_part = f"<code>[{esc(pref)}]</code> " if pref else ""
    return f"{emoji_part}{pref_part}{base_name}"


async def _maybe_notify_pro_check(
    bot,
    target_user_id: Optional[int],
    target_username: str,
    checker,
    source_label: str = "в боте",
    pro_state: Optional[Dict[str, Any]] = None,
) -> None:
    try:
        if not bot or not checker:
            return
        st = pro_state or db_get_effective_pro_state(user_id=target_user_id, username=target_username)
        uid = st.get("user_id")
        if not uid or not st.get("active") or not st.get("notify_checks"):
            return
        checker_id = int(getattr(checker, "id", 0) or 0)
        if not checker_id or checker_id == int(uid):
            return
        now = time.time()
        pair = (int(uid), checker_id)
        last_ts = _PRO_CHECK_NOTIFY_COOLDOWN.get(pair, 0.0)
        if (now - last_ts) < 60.0:
            return
        _PRO_CHECK_NOTIFY_COOLDOWN[pair] = now
        if len(_PRO_CHECK_NOTIFY_COOLDOWN) > 5000:
            _PRO_CHECK_NOTIFY_COOLDOWN.clear()

        chk_name = " ".join(p for p in (getattr(checker, "first_name", None), getattr(checker, "last_name", None)) if p).strip() or f"ID {checker_id}"
        chk_un = (getattr(checker, "username", None) or "").strip().lstrip("@")
        chk_tag = f"@{esc(chk_un)} (<code>{checker_id}</code>)" if chk_un else f"<code>{checker_id}</code>"
        txt = (
            f"{EMOJI['eyes']} <b><u>Ваш профиль проверили (PRO-уведомление)</u></b>\n\n"
            + quote_block(
                f"• <b>Кто проверил:</b> <b>{esc(clip_text(chk_name, 56))}</b> ({chk_tag})\n"
                f"• <b>Где:</b> <i>{esc(source_label)}</i>\n"
                f"• <b>Время:</b> <code>{datetime.now().strftime('%d.%m.%Y %H:%M')}</code>"
            )
        )
        await safe_send_message(bot, chat_id=int(uid), text=txt)
    except Exception:
        pass


async def _notify_pro_report(
    bot,
    target_user_id: Optional[int],
    target_username: str,
    report_id: int,
    reporter_id: int,
) -> None:
    try:
        if not bot:
            return
        st = db_get_effective_pro_state(user_id=target_user_id, username=target_username)
        uid = st.get("user_id")
        if not uid or not st.get("active") or not st.get("notify_reports"):
            return
        if int(uid) == int(reporter_id):
            return
        txt = (
            f"{EMOJI['siren']} <b><u>На вас подана жалоба #{report_id} (PRO-уведомление)</u></b>\n\n"
            + quote_block(
                f"Кто-то отправил жалобу на ваш профиль в <b>{BOT_NAME}</b>.\n"
                f"Заявка передана дежурному модератору на проверку."
            )
        )
        await safe_send_message(bot, chat_id=int(uid), text=txt)
    except Exception:
        pass


def _build_trust_notes_html(
    trust_score: int,
    em: Dict[str, str],
    is_official_trusted: bool = False,
) -> str:
    notes: List[str] = []
    if trust_score >= 100 and not is_official_trusted:
        notes.append(
            f"{em['warn']} <i>Максимальная доверенность (100/100) не делает пользователя официальным гарантом "
            f"или проверенным участником! Он всё равно может оказаться скамером, а рейтинг могут накручивать.</i>"
        )
    elif trust_score < 10 and not is_official_trusted:
        notes.append(
            f"{em['warn']} <i>Рейтинг доверенности ниже 10/100 - профиль автоматически отмечен как подозрительный.</i>"
        )
    return "\n\n" + quote_block("\n".join(notes)) if notes else ""


def build_scammer_caption(
    scam_row: sqlite3.Row,
    final_name: str,
    final_uname: str,
    merged_extras: List[str],
    final_id: Optional[int],
    is_dossier: bool = False,
    use_custom_emoji: bool = True,
    trust_score: int = 0,
    target_is_premium: Optional[bool] = None,
    pro_state: Optional[Dict[str, Any]] = None,
    checks_count: Optional[int] = None,
    volunteer_info: Optional[Dict[str, Any]] = None,
) -> str:
    em = EMOJI if use_custom_emoji else EMOJI_PLAIN
    etype = (scam_row["entry_type"] if "entry_type" in scam_row.keys() else "") or "scammer"
    is_susp = (etype == "suspicious")

    pro_on = bool(pro_state and pro_state.get("active"))
    hide_un = bool(pro_on and pro_state.get("hide_username"))
    hide_rep = bool(pro_on and pro_state.get("hide_reputation"))

    name_html = _format_pro_name_html(final_name, pro_state, use_custom_emoji=use_custom_emoji)
    usernames_html = "<i>Скрыт владельцем (PRO)</i>" if hide_un else format_usernames_html(final_uname, merged_extras)
    id_html = f"<code>{final_id}</code>" if final_id else "<i>Скрыт (нет диалога с ботом)</i>"
    perm_links_html = (
        format_permanent_links_html(final_id, "", [])
        if hide_un
        else format_permanent_links_html(final_id, final_uname, merged_extras)
    )
    links_label = "Вечные ссылки" if final_id else "Ссылки на профиль"
    prem_txt = "Да" if target_is_premium is True else ("Нет" if target_is_premium is False else "Неизвестно")
    trust_disp = "<i>Скрыта (PRO)</i>" if hide_rep else f"<code>{max(0, min(100, int(trust_score)))}/100</code>"

    vol_line = ""
    if volunteer_info and volunteer_info.get("is_active"):
        vol_line = (
            f"\n{em['shield']} <b>Волонтёрство:</b>  "
            f"<code>Участник (занесено скамеров: {int(volunteer_info.get('approved_count', 0))})</code>"
        )

    proof_url = (scam_row["proof_url"] or "").strip()
    media_items = _parse_media_json(scam_row["proof_media_json"] if "proof_media_json" in scam_row.keys() else "[]")

    if proof_url:
        proof_line = f'<a href="{esc_attr(proof_url)}">Открыть пост с доказательствами</a>'
    elif media_items:
        proof_line = f"<code>{len(media_items)}</code> <i>медиафайлов (кнопка ниже)</i>"
    elif scam_row["proof"]:
        proof_line = f"{esc(clip_text(scam_row['proof'], 110))}"
    else:
        proof_line = "<i>Без приложенных пруфов</i>" if is_susp else "<i>Пока без ссылки</i>"

    if is_susp:
        title = (
            f"<b><u>ПОДОЗРИТЕЛЬНЫЙ ПРОФИЛЬ #{scam_row['id']}</u></b>"
            if is_dossier
            else f"<b><u>СТАТУС: ПОДОЗРИТЕЛЬНЫЙ</u></b>  •  <code>ЗАПИСЬ #{scam_row['id']}</code>"
        )
    else:
        title = (
            f"<b><u>ДОСЬЕ СКАМЕРА #{scam_row['id']}</u></b>"
            if is_dossier
            else f"<b><u>СТАТУС: СКАМЕР</u></b>  •  <code>ЗАПИСЬ #{scam_row['id']}</code>"
        )
    subtitle = f"<i>Проверка по базе {BOT_NAME}</i>"

    identity_quote = quote_block(
        f"{em['search']} <b>Имя:</b>  {name_html}\n"
        f"{em['eyes']} <b>Юзернеймы:</b>  {usernames_html}\n"
        f"{em['chart']} <b>Telegram ID:</b>  {id_html}\n"
        f"{em['crown']} <b>Telegram Premium:</b>  <code>{prem_txt}</code>\n"
        f"{em['shield']} <b>Доверенность:</b>  {trust_disp}{vol_line}\n"
        f"{em['lock']} <b>{links_label}:</b>  {perm_links_html}"
    )
    reason_safe = esc(clip_text(scam_row["reason"] or ("Подозрительная активность" if is_susp else "Мошенничество"), 220))
    if is_susp:
        case_quote = quote_block(
            f"{em['warn']} <b>Причина отметки:</b>  <i>{reason_safe}</i>\n"
            f"{em['clock']} <b>Добавлен:</b>  <code>{esc(scam_row['added_at'])}</code>"
        )
        warn_footer = quote_block(
            f"{em['warn']} <i>Пользователь помечен как подозрительный (не подтверждённый скамер, но высокий риск). "
            f"Проводите любые сделки только через официального гаранта.</i>"
        )
        head_icon = em["warn"]
    else:
        damage_safe = esc(clip_text(scam_row["damage"] or "Не указан", 80))
        case_quote = quote_block(
            f"{em['no_entry']} <b>Причина:</b>  <i>{reason_safe}</i>\n"
            f"{em['fire']} <b>Ущерб:</b>  <code>{damage_safe}</code>\n"
            f"{em['eyes']} <b>Пруфы:</b>  {proof_line}\n"
            f"{em['clock']} <b>Добавлен:</b>  <code>{esc(scam_row['added_at'])}</code>"
        )
        warn_footer = quote_block(
            f"{em['warn']} <i>Аккаунт занесён в список мошенников. Откажитесь от любых переводов и сделок с этим пользователем.</i>"
        )
        head_icon = em["siren"]

    checks_footer = (
        f"\n\n{em['search']} <b>Проверок профиля:</b>  <code>{max(0, int(checks_count))}</code>"
        if checks_count is not None
        else ""
    )
    return f"{head_icon} {title}\n{subtitle}\n\n{identity_quote}\n\n{case_quote}\n\n{warn_footer}{checks_footer}"


def build_guarantor_caption(
    guar_row: sqlite3.Row,
    final_name: str,
    final_uname: str,
    merged_extras: List[str],
    final_id: Optional[int],
    is_dossier: bool = False,
    likes: int = 0,
    dislikes: int = 0,
    use_custom_emoji: bool = True,
    trust_score: int = 50,
    target_is_premium: Optional[bool] = None,
    pro_state: Optional[Dict[str, Any]] = None,
    checks_count: Optional[int] = None,
    volunteer_info: Optional[Dict[str, Any]] = None,
) -> str:
    em = EMOJI if use_custom_emoji else EMOJI_PLAIN
    role_type = (guar_row["role_type"] if "role_type" in guar_row.keys() else "") or "guarantor"
    is_ver = (role_type == "verified")

    pro_on = bool(pro_state and pro_state.get("active"))
    hide_un = bool(pro_on and pro_state.get("hide_username"))
    hide_rep = bool(pro_on and pro_state.get("hide_reputation"))

    name_html = _format_pro_name_html(final_name, pro_state, use_custom_emoji=use_custom_emoji)
    usernames_html = "<i>Скрыт владельцем (PRO)</i>" if hide_un else format_usernames_html(final_uname, merged_extras)
    id_html = f"<code>{final_id}</code>" if final_id else "<i>Скрыт (нет диалога с ботом)</i>"
    perm_links_html = (
        format_permanent_links_html(final_id, "", [])
        if hide_un
        else format_permanent_links_html(final_id, final_uname, merged_extras)
    )
    links_label = "Вечные ссылки" if final_id else "Ссылки на профиль"
    prem_txt = "Да" if target_is_premium is True else ("Нет" if target_is_premium is False else "Неизвестно")
    trust_disp = "<i>Скрыта (PRO)</i>" if hide_rep else f"<code>{max(0, min(100, int(trust_score)))}/100</code>"

    vol_line = ""
    if volunteer_info and volunteer_info.get("is_active"):
        vol_line = (
            f"\n{em['shield']} <b>Волонтёрство:</b>  "
            f"<code>Участник (занесено скамеров: {int(volunteer_info.get('approved_count', 0))})</code>"
        )

    if is_ver:
        title = (
            f"<b><u>ПРОФИЛЬ ПРОВЕРЕННОГО #{guar_row['id']}</u></b>"
            if is_dossier
            else f"<b><u>СТАТУС: ПРОВЕРЕННЫЙ ЧЕЛОВЕК</u></b>  •  <code>#{guar_row['id']}</code>"
        )
        subtitle = f"<i>Официально проверенный участник (не гарант сделок) • {BOT_NAME}</i>"
        default_note = "Проверенный участник базы"
    else:
        title = (
            f"<b><u>ДОСЬЕ ГАРАНТА #{guar_row['id']}</u></b>"
            if is_dossier
            else f"<b><u>СТАТУС: ПРОВЕРЕННЫЙ ГАРАНТ</u></b>  •  <code>#{guar_row['id']}</code>"
        )
        subtitle = f"<i>Официальный проверенный гарант {BOT_NAME}</i>"
        default_note = "Официальный проверенный гарант"

    identity_quote = quote_block(
        f"{em['search']} <b>Имя:</b>  {name_html}\n"
        f"{em['eyes']} <b>Юзернеймы:</b>  {usernames_html}\n"
        f"{em['chart']} <b>Telegram ID:</b>  {id_html}\n"
        f"{em['crown']} <b>Telegram Premium:</b>  <code>{prem_txt}</code>\n"
        f"{em['shield']} <b>Доверенность:</b>  {trust_disp}{vol_line}\n"
        f"{em['lock']} <b>{links_label}:</b>  {perm_links_html}"
    )
    note_safe = esc(clip_text(guar_row["note"] or default_note, 190))
    info_quote = quote_block(
        f"{em['shield']} <b>Информация:</b>  <i>{note_safe}</i>\n"
        f"{em['clock']} <b>Добавлен в базу:</b>  <code>{esc(guar_row['added_at'])}</code>"
    )
    tip_quote = quote_block(
        f"{em['check']} <i>Всегда сверяйте Telegram ID и вечные ссылки перед проведением сделки, чтобы не попасть на фейк.</i>"
    )
    if hide_rep:
        rep_line = f"{em['fire']} <b>Репутация:</b>  <i>Скрыта владельцем (PRO)</i>"
    else:
        rep_line = (
            f"{em['fire']} <b>Репутация:</b>  "
            f"{em['check']} <code>{likes}</code>  |  {em['cross']} <code>{dislikes}</code>  •  "
            f"<b>Доверенность:</b> <code>{max(0, min(100, int(trust_score)))}/100</code>"
        )
    checks_footer = (
        f"\n{em['search']} <b>Проверок профиля:</b>  <code>{max(0, int(checks_count))}</code>"
        if checks_count is not None
        else ""
    )
    return f"{em['crown']} {title}\n{subtitle}\n\n{identity_quote}\n\n{info_quote}\n\n{tip_quote}\n\n{rep_line}{checks_footer}"


def build_vouched_caption(
    vouch_info: Dict[str, Any],
    final_name: str,
    final_uname: str,
    merged_extras: List[str],
    final_id: Optional[int],
    likes: int,
    dislikes: int,
    use_custom_emoji: bool = True,
    trust_score: int = 50,
    target_is_premium: Optional[bool] = None,
    pro_state: Optional[Dict[str, Any]] = None,
    checks_count: Optional[int] = None,
    volunteer_info: Optional[Dict[str, Any]] = None,
) -> str:
    em = EMOJI if use_custom_emoji else EMOJI_PLAIN
    pro_on = bool(pro_state and pro_state.get("active"))
    hide_un = bool(pro_on and pro_state.get("hide_username"))
    hide_rep = bool(pro_on and pro_state.get("hide_reputation"))

    name_html = _format_pro_name_html(final_name, pro_state, use_custom_emoji=use_custom_emoji)
    usernames_html = "<i>Скрыт владельцем (PRO)</i>" if hide_un else format_usernames_html(final_uname, merged_extras)
    id_html = f"<code>{final_id}</code>" if final_id else "<i>Скрыт (нет диалога с ботом)</i>"
    perm_links_html = (
        format_permanent_links_html(final_id, "", [])
        if hide_un
        else format_permanent_links_html(final_id, final_uname, merged_extras)
    )
    links_label = "Вечные ссылки" if final_id else "Ссылки на профиль"
    prem_txt = "Да" if target_is_premium is True else ("Нет" if target_is_premium is False else "Неизвестно")
    trust_disp = "<i>Скрыта (PRO)</i>" if hide_rep else f"<code>{max(0, min(100, int(trust_score)))}/100</code>"

    vol_line = ""
    if volunteer_info and volunteer_info.get("is_active"):
        vol_line = (
            f"\n{em['shield']} <b>Волонтёрство:</b>  "
            f"<code>Участник (занесено скамеров: {int(volunteer_info.get('approved_count', 0))})</code>"
        )

    owner_un = (vouch_info.get("owner_username") or "").strip().lstrip("@")
    owner_name = vouch_info.get("owner_name") or (f"@{owner_un}" if owner_un else f"ID {vouch_info.get('owner_user_id')}")
    owner_tag = f"{esc(owner_name)} ({'@' + esc(owner_un) if owner_un else 'ID ' + str(vouch_info.get('owner_user_id'))})"
    cat_title = esc(clip_text(vouch_info.get("catalog_title") or "Рученники", 64))
    limit_txt = esc(clip_text(vouch_info.get("limit_text") or "Личное ручение", 90))
    created_at = esc(vouch_info.get("created_at") or "-")

    identity_quote = quote_block(
        f"{em['search']} <b>Имя:</b>  {name_html}\n"
        f"{em['eyes']} <b>Юзернеймы:</b>  {usernames_html}\n"
        f"{em['chart']} <b>Telegram ID:</b>  {id_html}\n"
        f"{em['crown']} <b>Telegram Premium:</b>  <code>{prem_txt}</code>\n"
        f"{em['shield']} <b>Доверенность:</b>  {trust_disp}{vol_line}\n"
        f"{em['lock']} <b>{links_label}:</b>  {perm_links_html}"
    )
    vouch_quote = quote_block(
        f"{em['crown']} <b>Кто ручается (личный гарант):</b>  <b>{owner_tag}</b>\n"
        f"{em['chart']} <b>Каталог гаранта:</b>  <code>{cat_title}</code>\n"
        f"{em['fire']} <b>Условия / лимит:</b>  <code>{limit_txt}</code>\n"
        f"{em['clock']} <b>Добавлен:</b>  <code>{created_at}</code>"
    )
    disclaimer_quote = quote_block(
        f"{em['warn']} <i>Это личный рученик указанного гаранта (добавлен гарантом, а НЕ администратором и НЕ модератором {BOT_NAME}). "
        f"Он не является официальным гарантом базы - проверяйте условия ручения и лимиты с самим гарантом.</i>"
    )
    trust_extra = "" if hide_rep else _build_trust_notes_html(trust_score, em, is_official_trusted=False)
    if hide_rep:
        rep_line = f"{em['fire']} <b>Репутация:</b>  <i>Скрыта владельцем (PRO)</i>"
    else:
        rep_line = (
            f"{em['fire']} <b>Репутация:</b>  "
            f"{em['check']} <code>{likes}</code>  |  {em['cross']} <code>{dislikes}</code>  •  "
            f"<b>Доверенность:</b> <code>{max(0, min(100, int(trust_score)))}/100</code>"
        )
    checks_footer = (
        f"\n{em['search']} <b>Проверок профиля:</b>  <code>{max(0, int(checks_count))}</code>"
        if checks_count is not None
        else ""
    )
    return (
        f"{em['shield']} <b><u>СТАТУС: РУЧЕНИК (ОТ ГАРАНТА)</u></b>\n"
        f"<i>Проверка по базе {BOT_NAME}</i>\n\n"
        f"{identity_quote}\n\n"
        f"{vouch_quote}\n\n"
        f"{disclaimer_quote}{trust_extra}\n\n"
        f"{rep_line}{checks_footer}"
    )


def build_unverified_caption(
    final_name: str,
    final_uname: str,
    merged_extras: List[str],
    final_id: Optional[int],
    likes: int,
    dislikes: int,
    use_custom_emoji: bool = True,
    trust_score: int = 50,
    target_is_premium: Optional[bool] = None,
    pro_state: Optional[Dict[str, Any]] = None,
    checks_count: Optional[int] = None,
    volunteer_info: Optional[Dict[str, Any]] = None,
) -> str:
    em = EMOJI if use_custom_emoji else EMOJI_PLAIN
    pro_on = bool(pro_state and pro_state.get("active"))
    hide_un = bool(pro_on and pro_state.get("hide_username"))
    hide_rep = bool(pro_on and pro_state.get("hide_reputation"))

    name_html = _format_pro_name_html(final_name, pro_state, use_custom_emoji=use_custom_emoji)
    usernames_html = "<i>Скрыт владельцем (PRO)</i>" if hide_un else format_usernames_html(final_uname, merged_extras)
    id_html = f"<code>{final_id}</code>" if final_id else "<i>Скрыт (нет диалога с ботом)</i>"
    perm_links_html = (
        format_permanent_links_html(final_id, "", [])
        if hide_un
        else format_permanent_links_html(final_id, final_uname, merged_extras)
    )
    links_label = "Вечные ссылки" if final_id else "Ссылки на профиль"
    prem_txt = "Да" if target_is_premium is True else ("Нет" if target_is_premium is False else "Неизвестно")
    trust_disp = "<i>Скрыта (PRO)</i>" if hide_rep else f"<code>{max(0, min(100, int(trust_score)))}/100</code>"

    vol_line = ""
    if volunteer_info and volunteer_info.get("is_active"):
        vol_line = (
            f"\n{em['shield']} <b>Волонтёрство:</b>  "
            f"<code>Участник (занесено скамеров: {int(volunteer_info.get('approved_count', 0))})</code>"
        )

    identity_quote = quote_block(
        f"{em['search']} <b>Имя:</b>  {name_html}\n"
        f"{em['eyes']} <b>Юзернеймы:</b>  {usernames_html}\n"
        f"{em['chart']} <b>Telegram ID:</b>  {id_html}\n"
        f"{em['crown']} <b>Telegram Premium:</b>  <code>{prem_txt}</code>\n"
        f"{em['shield']} <b>Доверенность:</b>  {trust_disp}{vol_line}\n"
        f"{em['lock']} <b>{links_label}:</b>  {perm_links_html}"
    )
    warn_quote = quote_block(
        f"{em['warn']} <b>Профиль не найден в базе:</b>\n"
        f"<i>Пользователь не числится в списке проверенных гарантов и пока отсутствует в скам-базе. "
        f"Рекомендуем проводить любые сделки только через официального гаранта.</i>"
    )
    trust_extra = "" if hide_rep else _build_trust_notes_html(trust_score, em, is_official_trusted=False)
    action_quote = quote_block(
        f"{em['siren']} <i>Если у вас есть доказательства мошенничества - воспользуйтесь кнопкой «Подать жалобу» ниже.</i>"
    )
    if hide_rep:
        rep_line = f"{em['fire']} <b>Репутация:</b>  <i>Скрыта владельцем (PRO)</i>"
    else:
        rep_line = (
            f"{em['fire']} <b>Репутация:</b>  "
            f"{em['check']} <code>{likes}</code>  |  {em['cross']} <code>{dislikes}</code>  •  "
            f"<b>Доверенность:</b> <code>{max(0, min(100, int(trust_score)))}/100</code>"
        )
    checks_footer = (
        f"\n{em['search']} <b>Проверок профиля:</b>  <code>{max(0, int(checks_count))}</code>"
        if checks_count is not None
        else ""
    )
    return (
        f"{em['shield']} <b><u>СТАТУС: НЕПРОВЕРЕННЫЙ</u></b>\n"
        f"<i>Проверка по базе {BOT_NAME}</i>\n\n"
        f"{identity_quote}\n\n"
        f"{warn_quote}{trust_extra}\n\n"
        f"{action_quote}\n\n"
        f"{rep_line}{checks_footer}"
    )


# =====================================================================
# ПРИВЕТСТВИЕ, ПОЛИТИКА КОНФИДЕНЦИАЛЬНОСТИ И УСЛОВИЯ ПОЛЬЗОВАНИЯ
# =====================================================================
def build_welcome_terms_text(full_mode: bool = False) -> str:
    intro = (
        f"{EMOJI['crown']} <b><u>ДОБРО ПОЖАЛОВАТЬ В {BOT_NAME}</u></b>\n"
        f"<code>{BOT_USERNAME}</code>  •  <i>Официальный антискам-бот</i>\n\n"
    )
    notice_quote = quote_block(
        f"{EMOJI['warn']} <b>Перед началом работы примите Политику конфиденциальности и Условия пользования.</b>\n\n"
        f"Это информационная база участников сделок. Данные в ней собираются на основе проверенных заявок и обращений, "
        f"поэтому в редких случаях информация может оказаться неточной или устаревшей - <b>но в любом случае база есть база</b>, "
        f"и решения о сделках вы принимаете самостоятельно на свой риск."
    )
    privacy_quote = quote_block(
        f"{EMOJI['lock']} <b><u>1. Политика конфиденциальности</u></b>\n\n"
        f"• Бот сохраняет ваш <code>Telegram ID</code>, публичный <code>@username</code>, отображаемое имя "
        f"и факт принятия настоящего соглашения.\n"
        f"• При проверке и подаче жалоб фиксируются идентификаторы проверяемых аккаунтов и приложенные доказательства.\n"
        f"• Конфиденциальные данные не передаются посторонним лицам, кроме публикации подтверждённых случаев скама в базу и канал пруфов.",
        expandable=not full_mode,
    )
    terms_quote = quote_block(
        f"{EMOJI['shield']} <b><u>2. Условия пользования базой</u></b>\n\n"
        f"• Сведения в <b>{BOT_NAME}</b> носят исключительно справочно-предупредительный характер.\n"
        f"• Администрация и модераторы проверяют жалобы добросовестно, но база может в отдельные моменты содержать неточности.\n"
        f"• Отсутствие человека в скам-базе не является гарантией его честности; наличие статуса проверяется пользователем самостоятельно.\n"
        f"• Запрещены фальсификация доказательств, ложные доносы и злоупотребление жалобами - за это доступ может быть ограничен.",
        expandable=not full_mode,
    )
    footer = (
        f"\n\n<i>Нажмите «Принять и продолжить», чтобы открыть главное меню, или «Перечитать политику и условия» для полного чтения:</i>"
        if not full_mode
        else f"\n\n<i>Вы открыли полную редакцию документа. При возникновении вопросов обратитесь к разделу «Информация и ссылки».</i>"
    )
    return f"{intro}{notice_quote}\n\n{privacy_quote}\n\n{terms_quote}{footer}"


def get_welcome_terms_kb(already_accepted: bool = False, full_mode: bool = False) -> InlineKeyboardMarkup:
    if already_accepted:
        return InlineKeyboardMarkup([
            [make_btn("Главное меню", callback_data="main_home", emoji_key="gear")],
            [make_btn("Информация и ссылки", callback_data="info_links", emoji_key="eyes")],
        ])
    rows = [
        [make_btn("Принять и продолжить", callback_data="accept_terms", style="success", emoji_key="check")],
    ]
    if not full_mode:
        rows.append([
            make_btn("Перечитать политику и условия", callback_data="reread_terms", emoji_key="eyes"),
        ])
    else:
        rows.append([
            make_btn("Свернуть описание", callback_data="reread_terms_short", emoji_key="refresh"),
        ])
    return InlineKeyboardMarkup(rows)


async def send_welcome_terms_prompt(target_message, user_id: int, full_mode: bool = False) -> None:
    accepted = db_has_accepted_terms(user_id)
    await safe_reply_text(
        target_message,
        build_welcome_terms_text(full_mode=full_mode),
        reply_markup=get_welcome_terms_kb(already_accepted=accepted, full_mode=full_mode),
    )


def _extract_cached_is_premium(user_id: Optional[int], username: str) -> Optional[bool]:
    uc = db_get_user_cache(user_id=user_id, username=username)
    if uc and "is_premium" in uc.keys() and uc["is_premium"] is not None:
        return bool(int(uc["is_premium"]) == 1)
    return None


# =====================================================================
# ГЛАВНАЯ ФУНКЦИЯ ПРОВЕРКИ ПОЛЬЗОВАТЕЛЯ 24/7
# =====================================================================
async def perform_scam_check_and_reply(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    q_id: Optional[int],
    q_uname: str,
    fwd_name: str = "",
    raw_query: str = "",
    validation_error: Optional[str] = None,
    in_group: bool = False,
) -> None:
    msg = update.effective_message
    checker = update.effective_user
    if not msg or not checker:
        return

    checker_is_premium = user_has_premium_flag(checker)
    is_admin = is_full_admin(checker.id)
    was_search_mode = bool(
        (not in_group)
        and (
            context.user_data.pop("_awaiting_user_search", False)
            or getattr(msg, "users_shared", None)
            or getattr(msg, "user_shared", None)
        )
    )
    fallback_kb = (
        InlineKeyboardMarkup([[make_btn("Открыть бота", url=BOT_URL, emoji_key="crown", with_icon=checker_is_premium)]])
        if in_group
        else get_user_main_kb(checker.id, getattr(checker, "username", "") or "")
    )
    em = EMOJI if checker_is_premium else EMOJI_PLAIN

    if validation_error:
        if was_search_mode:
            try:
                tmp_rm = await msg.reply_text(f"{em['warn']} <i>Обрабатываю...</i>", reply_markup=ReplyKeyboardRemove())
                await tmp_rm.delete()
            except Exception:
                pass
        if validation_error == "__EMPTY_GROUP_CHECK__":
            await safe_reply_text(
                msg,
                f"{em['search']} <b><u>Как проверить пользователя в группе</u></b>\n\n"
                + quote_block(
                    "• Напишите: <code>проверить @username</code> или <code>чек 123456789</code>\n"
                    "• Либо <b>ответьте (reply)</b> на сообщение человека словом <code>проверить</code> или <code>чек</code>!"
                ),
                reply_markup=fallback_kb,
            )
            return
        await safe_reply_text(
            msg,
            f"{em['no_entry']} <b><u>Проверка отклонена</u></b>\n\n"
            + quote_block(f"{em['warn']} <i>{esc(validation_error)}</i>"),
            reply_markup=fallback_kb,
        )
        return

    if not q_id and not q_uname:
        if was_search_mode:
            try:
                tmp_rm = await msg.reply_text(f"{em['search']} <i>Обрабатываю...</i>", reply_markup=ReplyKeyboardRemove())
                await tmp_rm.delete()
            except Exception:
                pass
        await safe_reply_text(
            msg,
            f"{em['warn']} <b><u>Не удалось распознать пользователя</u></b>\n\n"
            + quote_block(
                f"{em['search']} Отправьте в <b>{BOT_NAME}</b>:\n\n"
                f"• <code>@username</code> <i>(например,</i> <code>@durov</code><i>)</i>\n"
                f"• <b>Telegram ID</b> <i>(например,</i> <code>123456789</code><i>)</i>\n"
                f"• Ссылку <code>t.me/username</code> или <code>tg://user?id=...</code>\n"
                f"• <i>Перешлите сообщение или ответьте на сообщение командой</i> <code>проверить</code>."
            ),
            reply_markup=fallback_kb,
        )
        return

    await safe_chat_action(context.bot, getattr(msg, "chat_id", None), "typing")
    wait_msg = None
    try:
        wait_msg = await msg.reply_text(
            f"{em['search']} <i>Сканирую базу <b>{BOT_NAME}</b>...</i>",
            reply_markup=ReplyKeyboardRemove() if was_search_mode else None,
        )
    except Exception:
        wait_msg = None

    known_pre = db_lookup_known_identity(user_id=q_id, username=q_uname)
    scam_row = db_find_scammer(user_id=q_id or known_pre["user_id"], username=q_uname, extra_usernames=known_pre["extra_usernames"])
    guar_row = None if scam_row else db_find_guarantor(
        user_id=q_id or known_pre["user_id"],
        username=q_uname,
        extra_usernames=known_pre["extra_usernames"],
    )

    active_row = scam_row or guar_row
    lookup_id = (active_row["user_id"] if (active_row and active_row["user_id"]) else None) or known_pre["user_id"] or q_id
    lookup_uname = q_uname or (active_row["username"] if (active_row and active_row["username"]) else "") or known_pre["username"]

    if wait_msg:
        await animate_status_steps(
            wait_msg,
            [
                f"{em['lock']} <i>Определяю Telegram ID и историю профилей...</i>",
                f"{em['eyes']} <i>Загружаю профиль и аватар Telegram...</i>",
            ],
            delay=0.18,
        )

    is_valid, val_err, tg_id, tg_uname, tg_extras, tg_name, avatar_bytes = await validate_and_resolve_user(
        context.bot, lookup_id, lookup_uname
    )

    if not is_valid:
        if wait_msg:
            try:
                await wait_msg.delete()
            except Exception:
                pass
        await safe_reply_text(
            msg,
            f"{em['no_entry']} <b><u>Проверка не выполнена</u></b>\n\n"
            + quote_block(f"{em['warn']} {val_err}"),
            reply_markup=fallback_kb,
        )
        return

    search_id = tg_id or lookup_id
    search_uname = tg_uname or lookup_uname
    if not scam_row and not guar_row:
        scam_row = db_find_scammer(
            user_id=search_id,
            username=search_uname,
            extra_usernames=tg_extras,
        )
        if not scam_row:
            guar_row = db_find_guarantor(
                user_id=search_id,
                username=search_uname,
                extra_usernames=tg_extras,
            )
        active_row = scam_row or guar_row

    final_id = tg_id or (active_row["user_id"] if active_row and active_row["user_id"] else None) or lookup_id
    final_uname = (tg_uname or (active_row["username"] if active_row and active_row["username"] else "") or lookup_uname or "").strip().lstrip("@").lower()
    stored_old_uname = (active_row["username"] if active_row and active_row["username"] else "").strip().lstrip("@").lower()
    stored_extras = _parse_extra_usernames(active_row["extra_usernames"]) if active_row else []
    merged_extras = _merge_username_aliases(
        final_uname,
        tg_extras,
        stored_extras,
        stored_old_uname if stored_old_uname and stored_old_uname != final_uname else "",
    )

    raw_row_name = active_row["full_name"] if active_row else ""
    if tg_name and not _is_placeholder_name(tg_name, final_uname, final_id):
        final_name = tg_name
    elif fwd_name and not _is_placeholder_name(fwd_name, final_uname, final_id):
        final_name = fwd_name
    elif raw_row_name and not _is_placeholder_name(raw_row_name, final_uname, final_id):
        final_name = raw_row_name
    else:
        final_name = (
            tg_name
            or fwd_name
            or raw_row_name
            or (f"@{final_uname}" if final_uname else f"ID {final_id}")
        )

    target_key = build_target_key(final_id, final_uname)
    trust_state = db_get_trust_state(target_key, user_id=final_id, username=final_uname)
    trust_score = trust_state["score"]
    likes, dislikes = trust_state["likes"], trust_state["dislikes"]
    target_is_premium = _extract_cached_is_premium(final_id, final_uname)

    # Автоматическое занесение в подозрительные при доверенности < 10
    if not scam_row and not guar_row and trust_score < 10:
        auto_susp = db_sync_auto_suspicious(target_key, user_id=final_id, username=final_uname, full_name=final_name)
        if auto_susp:
            scam_row = auto_susp
            active_row = auto_susp

    vouch_info = None
    if not scam_row and not guar_row:
        vouch_info = db_find_guarantor_vouch(user_id=final_id, username=final_uname, extra_usernames=merged_extras)

    checks_count = db_increment_profile_check_count(target_key, user_id=final_id, username=final_uname)
    vol_info = db_get_volunteer_public_stats(final_id, final_uname)
    viewer_settings = db_get_user_settings(checker.id)
    target_settings = db_get_user_settings(final_id, final_uname)
    show_card_photo = bool(viewer_settings.get("show_check_photos", True))
    allow_avatar = bool(
        viewer_settings.get("show_avatars", True)
        and not target_settings.get("hide_own_avatar", False)
    )
    eff_avatar_bytes = avatar_bytes if allow_avatar else None

    if show_card_photo:
        await safe_chat_action(context.bot, getattr(msg, "chat_id", None), "upload_photo")
        if wait_msg:
            await animate_status_steps(
                wait_msg,
                [f"{em['fire']} <i>Собираю Liquid Glass карточку...</i>"],
                delay=0.16,
            )

    pro_state = db_get_effective_pro_state(user_id=final_id, username=final_uname)
    pro_on = bool(pro_state.get("active"))
    hide_votes = bool(pro_on and pro_state.get("hide_vote_buttons"))
    disp_name_tbl = f"[{pro_state['prefix']}] {final_name}" if (pro_on and pro_state.get("prefix")) else final_name

    table_heading = f"Сводка профиля • {disp_name_tbl}"
    table_footer = ""
    table_rows: List[Tuple[str, str]] = []
    card_bio: Optional[io.BytesIO] = None
    inline_status_kind = "unverified"
    inline_row_id = 0

    if scam_row:
        etype = (scam_row["entry_type"] if "entry_type" in scam_row.keys() else "") or "scammer"
        is_susp = (etype == "suspicious")
        inline_status_kind = etype
        db_log_check(checker.id, raw_query or str(final_id or final_uname), result_type=("suspicious" if is_susp else "scammer"))
        existing_media_json = scam_row["proof_media_json"] if "proof_media_json" in scam_row.keys() else "[]"
        old_ex_str = _serialize_extra_usernames(stored_extras)
        new_ex_str = _serialize_extra_usernames(merged_extras)
        needs_enrich = bool(
            (final_id and not scam_row["user_id"])
            or (final_uname and final_uname != (scam_row["username"] or "").strip().lstrip("@").lower())
            or (new_ex_str and new_ex_str != old_ex_str)
            or (final_name and final_name != (scam_row["full_name"] or "") and not _is_placeholder_name(final_name, final_uname, final_id))
        )
        if needs_enrich:
            saved_scam_id = db_add_or_update_scammer(
                user_id=final_id,
                username=final_uname,
                full_name=final_name,
                reason=scam_row["reason"],
                proof=scam_row["proof"],
                damage=scam_row["damage"],
                added_by=scam_row["added_by"],
                extra_usernames=merged_extras,
                proof_url=scam_row["proof_url"] or "",
                proof_media_json=existing_media_json or "[]",
                preserve_added_at=True,
                entry_type=etype,
            )
            if saved_scam_id != scam_row["id"]:
                scam_row = db_get_scammer_by_id(saved_scam_id) or scam_row
                existing_media_json = scam_row["proof_media_json"] if "proof_media_json" in scam_row.keys() else "[]"
        inline_row_id = int(scam_row["id"])

        if show_card_photo:
            card_bio = await generate_scammer_card_image(
                target_user_id=final_id,
                username=final_uname,
                full_name=final_name,
                reason=scam_row["reason"],
                damage=scam_row["damage"],
                added_at=scam_row["added_at"],
                case_id=scam_row["id"],
                avatar_bytes=eff_avatar_bytes,
                entry_type=etype,
                trust_score=trust_score,
                pro_profile=pro_state,
                bot=context.bot,
            )

        caption = build_scammer_caption(
            scam_row,
            final_name,
            final_uname,
            merged_extras,
            final_id,
            use_custom_emoji=checker_is_premium,
            trust_score=trust_score,
            target_is_premium=target_is_premium,
            pro_state=pro_state,
            checks_count=checks_count,
            volunteer_info=vol_info,
        )
        proof_url = (scam_row["proof_url"] or "").strip()
        media_cnt = len(_parse_media_json(existing_media_json))
        kb = build_scammer_kb(
            scam_row["id"],
            proof_url=proof_url,
            is_admin=is_admin,
            proof_media_count=media_cnt,
            in_group=in_group,
            user_id=final_id,
            username=final_uname,
            entry_type=etype,
            with_icons=checker_is_premium,
        )
        extra_tbl: List[Tuple[str, str]] = [("Причина", scam_row["reason"] or "-")]
        if not is_susp:
            extra_tbl.append(("Ущерб", scam_row["damage"] or "Не указан"))
        extra_tbl.append(("Дата", scam_row["added_at"] or "-"))
        table_rows = build_profile_table_rows(
            status_label=("Подозрительный" if is_susp else f"Скамер #{scam_row['id']}"),
            full_name=final_name,
            username=final_uname,
            user_id=final_id,
            trust_score=trust_score,
            likes=likes,
            dislikes=dislikes,
            target_is_premium=target_is_premium,
            extra_rows=extra_tbl,
            extras_list=merged_extras,
            pro_profile=pro_state,
            checks_count=checks_count,
            volunteer_info=vol_info,
        )
        table_footer = (
            "Профиль помечен как подозрительный. Сделки возможны только через официального гаранта."
            if is_susp
            else "ВНИМАНИЕ: подтверждённый скамер. Не переводите средства."
        )

    elif guar_row:
        role_type = (guar_row["role_type"] if "role_type" in guar_row.keys() else "") or "guarantor"
        inline_status_kind = role_type
        db_log_check(checker.id, raw_query or str(final_id or final_uname), result_type=role_type)
        old_ex_str = _serialize_extra_usernames(stored_extras)
        new_ex_str = _serialize_extra_usernames(merged_extras)
        needs_enrich = bool(
            (final_id and not guar_row["user_id"])
            or (final_uname and final_uname != (guar_row["username"] or "").strip().lstrip("@").lower())
            or (new_ex_str and new_ex_str != old_ex_str)
            or (final_name and final_name != (guar_row["full_name"] or "") and not _is_placeholder_name(final_name, final_uname, final_id))
        )
        if needs_enrich:
            saved_guar_id = db_add_or_update_guarantor(
                user_id=final_id,
                username=final_uname,
                full_name=final_name,
                note=guar_row["note"],
                added_by=guar_row["added_by"],
                extra_usernames=merged_extras,
                preserve_added_at=True,
                role_type=role_type,
            )
            if saved_guar_id != guar_row["id"]:
                guar_row = db_get_guarantor_by_id(saved_guar_id) or guar_row
        inline_row_id = int(guar_row["id"])

        if show_card_photo:
            card_bio = await generate_guarantor_card_image(
                target_user_id=final_id,
                username=final_uname,
                full_name=final_name,
                note=guar_row["note"],
                added_at=guar_row["added_at"],
                guar_id=guar_row["id"],
                avatar_bytes=eff_avatar_bytes,
                role_type=role_type,
                pro_profile=pro_state,
                bot=context.bot,
            )

        caption = build_guarantor_caption(
            guar_row,
            final_name,
            final_uname,
            merged_extras,
            final_id,
            likes=likes,
            dislikes=dislikes,
            use_custom_emoji=checker_is_premium,
            trust_score=trust_score,
            target_is_premium=target_is_premium,
            pro_state=pro_state,
            checks_count=checks_count,
            volunteer_info=vol_info,
        )
        kb = build_guarantor_kb(
            guar_row["id"],
            is_admin=is_admin,
            target_key=target_key,
            likes=likes,
            dislikes=dislikes,
            in_group=in_group,
            user_id=final_id,
            username=final_uname,
            role_type=role_type,
            with_icons=checker_is_premium,
            hide_vote_buttons=hide_votes,
        )
        status_lbl = f"Проверенный #{guar_row['id']}" if role_type == "verified" else f"Гарант #{guar_row['id']}"
        table_rows = build_profile_table_rows(
            status_label=status_lbl,
            full_name=final_name,
            username=final_uname,
            user_id=final_id,
            trust_score=trust_score,
            likes=likes,
            dislikes=dislikes,
            target_is_premium=target_is_premium,
            extra_rows=[("Заметка", guar_row["note"] or "-"), ("Дата", guar_row["added_at"] or "-")],
            extras_list=merged_extras,
            pro_profile=pro_state,
            checks_count=checks_count,
            volunteer_info=vol_info,
        )
        table_footer = "Официально подтверждённый статус в базе. Сверяйте ID перед сделкой."

    elif vouch_info:
        inline_status_kind = "vouched"
        db_log_check(checker.id, raw_query or str(final_id or final_uname), result_type="vouched")
        if show_card_photo:
            card_bio = await generate_unverified_card_image(
                target_user_id=final_id,
                username=final_uname,
                full_name=final_name,
                avatar_bytes=eff_avatar_bytes,
                trust_score=trust_score,
                vouch_info=vouch_info,
                pro_profile=pro_state,
                bot=context.bot,
            )
        add_payload = f"{final_id or ''}|{final_uname[:24]}"
        caption = build_vouched_caption(
            vouch_info,
            final_name,
            final_uname,
            merged_extras,
            final_id,
            likes,
            dislikes,
            use_custom_emoji=checker_is_premium,
            trust_score=trust_score,
            target_is_premium=target_is_premium,
            pro_state=pro_state,
            checks_count=checks_count,
            volunteer_info=vol_info,
        )
        kb = build_unverified_kb(
            target_key,
            likes,
            dislikes,
            add_payload,
            is_admin=is_admin,
            in_group=in_group,
            user_id=final_id,
            username=final_uname,
            with_icons=checker_is_premium,
            hide_vote_buttons=hide_votes,
        )
        owner_un = (vouch_info.get("owner_username") or "").strip().lstrip("@")
        owner_disp = f"@{owner_un}" if owner_un else (vouch_info.get("owner_name") or str(vouch_info.get("owner_user_id")))
        table_rows = build_profile_table_rows(
            status_label="Рученик (от гаранта)",
            full_name=final_name,
            username=final_uname,
            user_id=final_id,
            trust_score=trust_score,
            likes=likes,
            dislikes=dislikes,
            target_is_premium=target_is_premium,
            extra_rows=[
                ("Гарант", owner_disp),
                ("Каталог", vouch_info.get("catalog_title") or "Рученники"),
                ("Лимит", vouch_info.get("limit_text") or "Личное ручение"),
            ],
            extras_list=merged_extras,
            pro_profile=pro_state,
            checks_count=checks_count,
            volunteer_info=vol_info,
        )
        table_footer = "Добавлен личным гарантом (не администратором и не модератором)."
        if trust_score >= 100 and not (pro_on and pro_state.get("hide_reputation")):
            table_footer += " 100/100 не делает его официальным гарантом, возможна накрутка."

    else:
        inline_status_kind = "unverified"
        db_log_check(checker.id, raw_query or str(final_id or final_uname), result_type="unverified")
        if show_card_photo:
            card_bio = await generate_unverified_card_image(
                target_user_id=final_id,
                username=final_uname,
                full_name=final_name,
                avatar_bytes=eff_avatar_bytes,
                trust_score=trust_score,
                vouch_info=None,
                pro_profile=pro_state,
                bot=context.bot,
            )

        add_payload = f"{final_id or ''}|{final_uname[:24]}"
        caption = build_unverified_caption(
            final_name,
            final_uname,
            merged_extras,
            final_id,
            likes,
            dislikes,
            use_custom_emoji=checker_is_premium,
            trust_score=trust_score,
            target_is_premium=target_is_premium,
            pro_state=pro_state,
            checks_count=checks_count,
            volunteer_info=vol_info,
        )
        kb = build_unverified_kb(
            target_key,
            likes,
            dislikes,
            add_payload,
            is_admin=is_admin,
            in_group=in_group,
            user_id=final_id,
            username=final_uname,
            with_icons=checker_is_premium,
            hide_vote_buttons=hide_votes,
        )
        table_rows = build_profile_table_rows(
            status_label="Непроверенный",
            full_name=final_name,
            username=final_uname,
            user_id=final_id,
            trust_score=trust_score,
            likes=likes,
            dislikes=dislikes,
            target_is_premium=target_is_premium,
            extras_list=merged_extras,
            pro_profile=pro_state,
            checks_count=checks_count,
            volunteer_info=vol_info,
        )
        if trust_score >= 100 and not (pro_on and pro_state.get("hide_reputation")):
            table_footer = "100/100 не делает пользователя гарантом/проверенным - он может быть скамером, возможна накрутка."

    if wait_msg:
        try:
            await wait_msg.delete()
        except Exception:
            pass

    if show_card_photo and card_bio is not None:
        sent_msg = await safe_reply_photo(msg, photo=card_bio, caption=caption, reply_markup=kb)
        if sent_msg and getattr(sent_msg, "photo", None):
            try:
                fid = sent_msg.photo[-1].file_id
                ck = _build_inline_card_cache_key(
                    status_kind=inline_status_kind,
                    final_id=final_id,
                    final_uname=final_uname,
                    trust_score=trust_score,
                    allow_avatar=allow_avatar,
                    pro_state=pro_state,
                    record_id=inline_row_id,
                )
                ck_fb = _build_inline_card_cache_key(
                    status_kind=inline_status_kind,
                    final_id=final_id,
                    final_uname=final_uname,
                    trust_score=trust_score,
                    allow_avatar=allow_avatar,
                    pro_state=pro_state,
                    record_id=inline_row_id,
                    include_trust=False,
                )
                db_save_inline_card_file_id(ck, fid)
                db_save_inline_card_file_id(ck_fb, fid)
            except Exception:
                pass
    else:
        sent_msg = await safe_reply_text(msg, caption, reply_markup=kb)

    await send_rich_table_safe(
        context.bot,
        chat_id=msg.chat_id,
        heading=table_heading,
        rows=table_rows,
        footer_note=table_footer,
        reply_to_message_id=getattr(sent_msg, "message_id", None),
        use_custom=checker_is_premium,
    )
    await _maybe_notify_pro_check(
        context.bot,
        final_id,
        final_uname,
        checker,
        source_label=("в группе" if in_group else "в личном чате бота"),
        pro_state=pro_state,
    )


def _build_inline_start_token(user_id: Optional[int], username: str) -> str:
    if user_id and int(user_id) > 0:
        return f"id_{int(user_id)}"
    uname_clean = re.sub(r"[^A-Za-z0-9_]", "", (username or "").strip().lstrip("@"))[:50]
    return f"un_{uname_clean}" if uname_clean else "home"


def _parse_inline_start_arg(arg: str) -> Tuple[str, Optional[int], str]:
    raw = (arg or "").strip()
    if raw.startswith("chk_"):
        mode, body = "chk", raw[4:]
    elif raw.startswith("rep_"):
        mode, body = "rep", raw[4:]
    else:
        return "", None, ""

    if body.startswith("id_") and body[3:].isdigit():
        return mode, int(body[3:]), ""
    if body.startswith("un_") and body[3:]:
        return mode, None, body[3:].strip().lstrip("@").lower()
    return "", None, ""


def build_inline_result_kb(
    status_kind: str,
    target_key: str,
    user_id: Optional[int],
    username: str,
    proof_url: str = "",
    likes: int = 0,
    dislikes: int = 0,
    with_icons: bool = True,
    hide_vote_buttons: bool = False,
) -> InlineKeyboardMarkup:
    bot_slug = BOT_USERNAME.lstrip("@")
    tok = _build_inline_start_token(user_id, username)
    chk_url = f"https://t.me/{bot_slug}?start=chk_{tok}"
    rep_url = f"https://t.me/{bot_slug}?start=rep_{tok}"

    rows: List[List[InlineKeyboardButton]] = []
    if status_kind in ("scammer", "suspicious"):
        if proof_url:
            rows.append([
                make_btn("Открыть пруфы", url=proof_url, style="danger", emoji_key="eyes", with_icon=with_icons),
            ])
        rows.append([
            make_btn("Карточка и досье в боте", url=chk_url, emoji_key=("warn" if status_kind == "suspicious" else "siren"), with_icon=with_icons),
        ])
    elif status_kind in ("guarantor", "verified"):
        if not hide_vote_buttons:
            rows.append([
                make_btn(f"Лайк ({likes})", callback_data=f"vote:like:{target_key}", style="success", emoji_key="check", with_icon=with_icons),
                make_btn(f"Дизлайк ({dislikes})", callback_data=f"vote:dislike:{target_key}", style="danger", emoji_key="cross", with_icon=with_icons),
            ])
        rows.append([
            make_btn("Карточка в боте", url=chk_url, emoji_key="crown", with_icon=with_icons),
            make_btn("Подать жалобу", url=rep_url, style="danger", emoji_key="siren", with_icon=with_icons),
        ])
    else:
        if not hide_vote_buttons:
            rows.append([
                make_btn(f"Лайк ({likes})", callback_data=f"vote:like:{target_key}", style="success", emoji_key="check", with_icon=with_icons),
                make_btn(f"Дизлайк ({dislikes})", callback_data=f"vote:dislike:{target_key}", style="danger", emoji_key="cross", with_icon=with_icons),
            ])
        rows.append([
            make_btn("Проверить в боте", url=chk_url, emoji_key="search", with_icon=with_icons),
            make_btn("Подать жалобу", url=rep_url, style="danger", emoji_key="siren", with_icon=with_icons),
        ])
    return InlineKeyboardMarkup(rows)


def _make_inline_text_content(html_text: str) -> InputTextMessageContent:
    msg_txt = html_text if len(html_text) <= 4096 else (html_text[:4080] + "\n<i>...</i>")
    _itm_params = inspect.signature(InputTextMessageContent.__init__).parameters
    kwargs: Dict[str, Any] = {
        "message_text": msg_txt,
        "parse_mode": ParseMode.HTML,
    }
    if "link_preview_options" in _itm_params and LinkPreviewOptions is not None:
        kwargs["link_preview_options"] = LinkPreviewOptions(is_disabled=True)
    elif "disable_web_page_preview" in _itm_params:
        kwargs["disable_web_page_preview"] = True
    return InputTextMessageContent(**kwargs)


def _strip_markup_icons_or_styles(markup: Any, strip_icons: bool = True, strip_styles: bool = False) -> Any:
    if not isinstance(markup, InlineKeyboardMarkup):
        return markup
    new_rows: List[List[InlineKeyboardButton]] = []
    for row in markup.inline_keyboard:
        new_row: List[InlineKeyboardButton] = []
        for btn in row:
            style = None if strip_styles else (
                getattr(btn, "style", None) or (getattr(btn, "api_kwargs", None) or {}).get("style")
            )
            icon_id = None if strip_icons else (
                getattr(btn, "icon_custom_emoji_id", None)
                or (getattr(btn, "api_kwargs", None) or {}).get("icon_custom_emoji_id")
            )
            btn_kwargs: Dict[str, Any] = {"text": btn.text}
            if btn.callback_data is not None:
                btn_kwargs["callback_data"] = btn.callback_data[:64]
            elif btn.url is not None:
                btn_kwargs["url"] = btn.url
            api_kw: Dict[str, Any] = {}
            if style in ("primary", "success", "danger"):
                if _SUPPORTS_NATIVE_STYLE:
                    btn_kwargs["style"] = style
                else:
                    api_kw["style"] = style
            if icon_id:
                if _SUPPORTS_NATIVE_ICON:
                    btn_kwargs["icon_custom_emoji_id"] = icon_id
                else:
                    api_kw["icon_custom_emoji_id"] = icon_id
            if api_kw:
                btn_kwargs["api_kwargs"] = api_kw
            new_row.append(InlineKeyboardButton(**btn_kwargs))
        new_rows.append(new_row)
    return InlineKeyboardMarkup(new_rows)


def _rebuild_inline_results_without_icons(
    results: List[Any],
    strip_style: bool = False,
) -> List[Any]:
    clean_res: List[Any] = []
    for r in results:
        rm = _strip_markup_icons_or_styles(
            getattr(r, "reply_markup", None),
            strip_icons=True,
            strip_styles=strip_style,
        )
        if InlineQueryResultCachedPhoto is not None and isinstance(r, InlineQueryResultCachedPhoto):
            clean_res.append(
                InlineQueryResultCachedPhoto(
                    id=r.id,
                    photo_file_id=r.photo_file_id,
                    title=getattr(r, "title", None),
                    description=getattr(r, "description", None),
                    caption=getattr(r, "caption", None),
                    parse_mode=getattr(r, "parse_mode", ParseMode.HTML),
                    reply_markup=rm,
                )
            )
        else:
            clean_res.append(
                InlineQueryResultArticle(
                    id=r.id,
                    title=r.title,
                    description=getattr(r, "description", None),
                    input_message_content=r.input_message_content,
                    reply_markup=rm,
                )
            )
    return clean_res


async def _safe_answer_inline_query(
    inline_query,
    results: List[Any],
    cache_time: int = 5,
    is_personal: bool = True,
    button_text: str = "Открыть KrakazeSkamBase",
    start_param: str = "inline",
    fallback_articles: Optional[List[InlineQueryResultArticle]] = None,
) -> None:
    _ans_params = inspect.signature(inline_query.answer).parameters
    kwargs: Dict[str, Any] = {
        "results": results,
        "cache_time": cache_time,
        "is_personal": is_personal,
    }
    if "button" in _ans_params and InlineQueryResultsButton is not None:
        kwargs["button"] = InlineQueryResultsButton(text=button_text, start_parameter=start_param)
    elif "switch_pm_text" in _ans_params:
        kwargs["switch_pm_text"] = button_text
        kwargs["switch_pm_parameter"] = start_param

    try:
        await inline_query.answer(**kwargs)
    except BadRequest as e:
        err_l = str(e).lower()
        try:
            if "emoji" in err_l or "icon" in err_l or "style" in err_l:
                kwargs["results"] = _rebuild_inline_results_without_icons(
                    results,
                    strip_style=("style" in err_l),
                )
                await inline_query.answer(**kwargs)
            elif "button" in err_l or "switch_pm" in err_l:
                kwargs.pop("button", None)
                kwargs.pop("switch_pm_text", None)
                kwargs.pop("switch_pm_parameter", None)
                await inline_query.answer(**kwargs)
            elif fallback_articles:
                kwargs["results"] = fallback_articles
                await inline_query.answer(**kwargs)
            else:
                logger.debug("inline_query.answer BadRequest: %s", e)
        except Exception as e2:
            if fallback_articles and kwargs.get("results") is not fallback_articles:
                try:
                    kwargs["results"] = fallback_articles
                    await inline_query.answer(**kwargs)
                    return
                except Exception:
                    pass
            logger.debug("inline_query.answer retry error: %s", e2)
    except Exception as e:
        logger.debug("inline_query.answer error: %s", e)


def _fit_inline_photo_caption(html_caption: str, max_len: int = 1020) -> str:
    txt = (html_caption or "").strip()
    if len(txt) <= max_len:
        return txt
    plain = re.sub(r"<tg-emoji[^>]*>(.*?)</tg-emoji>", r"\1", txt)
    if len(plain) <= max_len:
        return plain
    lines = plain.splitlines()
    footer_line = ""
    if lines and "Проверок профиля:" in lines[-1]:
        footer_line = "\n\n" + lines[-1]
        lines = lines[:-1]
    body = "\n".join(lines).replace("<blockquote>", "").replace("</blockquote>", "")
    avail = max(120, max_len - len(footer_line) - 10)
    if len(body) > avail:
        cut = body[:avail]
        last_lt = cut.rfind("<")
        last_gt = cut.rfind(">")
        if last_lt > last_gt:
            cut = cut[:last_lt]
        cut = re.sub(r"</?(?:b|i|code|u|a)\b[^>]*$", "", cut)
        body = cut.rstrip() + "..."
        for tag in ("code", "i", "b", "u"):
            opens = len(re.findall(rf"<{tag}\b", body))
            closes = len(re.findall(rf"</{tag}>", body))
            if opens > closes:
                body += f"</{tag}>" * (opens - closes)
    return (body + footer_line)[:max_len]


def _build_inline_card_cache_key(
    status_kind: str,
    final_id: Optional[int],
    final_uname: str,
    trust_score: int,
    allow_avatar: bool,
    pro_state: Optional[Dict[str, Any]] = None,
    record_id: int = 0,
    include_trust: bool = True,
) -> str:
    pro_on = bool(pro_state and pro_state.get("active"))
    bg_sig = (
        f"{pro_state.get('bg_type', '')}:{pro_state.get('bg_value', '')}:"
        f"{pro_state.get('prefix', '')}:{pro_state.get('hide_reputation', 0)}"
        if pro_on
        else "nopro"
    )
    tr_part = str(int(trust_score)) if include_trust else "any"
    seed = f"v2:{status_kind}:{record_id}:{final_id or 0}:{(final_uname or '').lower()}:{tr_part}:{int(allow_avatar)}:{bg_sig}"
    return hashlib.md5(seed.encode("utf-8")).hexdigest()[:28]


async def _get_or_upload_inline_card_file_id(
    bot,
    cache_key: str,
    status_kind: str,
    final_id: Optional[int],
    final_uname: str,
    final_name: str,
    trust_score: int,
    allow_avatar: bool,
    pro_state: Optional[Dict[str, Any]],
    scam_row: Optional[sqlite3.Row] = None,
    guar_row: Optional[sqlite3.Row] = None,
    vouch_info: Optional[Dict[str, Any]] = None,
) -> str:
    existing = db_get_inline_card_file_id(cache_key)
    if existing:
        return existing
    if not bot or InlineQueryResultCachedPhoto is None:
        return ""
    rec_id_val = int((scam_row or guar_row)["id"]) if (scam_row or guar_row) else 0
    fb_key = _build_inline_card_cache_key(
        status_kind=status_kind,
        final_id=final_id,
        final_uname=final_uname,
        trust_score=trust_score,
        allow_avatar=allow_avatar,
        pro_state=pro_state,
        record_id=rec_id_val,
        include_trust=False,
    )
    cache_chat_id = db_get_inline_cache_chat_id()
    if not cache_chat_id:
        return db_get_inline_card_file_id(fb_key)
    try:
        av_bytes = _load_avatar_cache(final_id, final_uname) if allow_avatar else None
        card_bio: Optional[io.BytesIO] = None
        if status_kind in ("scammer", "suspicious") and scam_row is not None:
            etype = (scam_row["entry_type"] if "entry_type" in scam_row.keys() else "") or "scammer"
            card_bio = await generate_scammer_card_image(
                target_user_id=final_id,
                username=final_uname,
                full_name=final_name,
                reason=scam_row["reason"],
                damage=scam_row["damage"],
                added_at=scam_row["added_at"],
                case_id=scam_row["id"],
                avatar_bytes=av_bytes,
                entry_type=etype,
                trust_score=trust_score,
                pro_profile=pro_state,
                bot=bot,
            )
        elif status_kind in ("guarantor", "verified") and guar_row is not None:
            rtype = (guar_row["role_type"] if "role_type" in guar_row.keys() else "") or "guarantor"
            card_bio = await generate_guarantor_card_image(
                target_user_id=final_id,
                username=final_uname,
                full_name=final_name,
                note=guar_row["note"],
                added_at=guar_row["added_at"],
                guar_id=guar_row["id"],
                avatar_bytes=av_bytes,
                role_type=rtype,
                pro_profile=pro_state,
                bot=bot,
            )
        else:
            card_bio = await generate_unverified_card_image(
                target_user_id=final_id,
                username=final_uname,
                full_name=final_name,
                avatar_bytes=av_bytes,
                trust_score=trust_score,
                vouch_info=vouch_info if status_kind == "vouched" else None,
                pro_profile=pro_state,
                bot=bot,
            )
        if not card_bio:
            return ""
        sent = await bot.send_photo(
            chat_id=int(cache_chat_id),
            photo=card_bio,
            disable_notification=True,
        )
        fid = sent.photo[-1].file_id if getattr(sent, "photo", None) else ""
        try:
            await bot.delete_message(chat_id=int(cache_chat_id), message_id=sent.message_id)
        except Exception:
            pass
        if fid:
            db_save_inline_card_file_id(cache_key, fid)
            db_save_inline_card_file_id(fb_key, fid)
            return fid
    except Exception as ex:
        logger.debug("Inline card upload cache error: %s", ex)
    return ""


def _build_inline_profile_article(
    status_kind: str,
    final_id: Optional[int],
    final_uname: str,
    merged_extras: List[str],
    final_name: str,
    scam_row: Optional[sqlite3.Row] = None,
    guar_row: Optional[sqlite3.Row] = None,
    vouch_info: Optional[Dict[str, Any]] = None,
    title_prefix: str = "",
    use_custom_emoji: bool = True,
    checks_count: Optional[int] = None,
    volunteer_info: Optional[Dict[str, Any]] = None,
    cached_photo_file_id: str = "",
    allow_photo_result: bool = True,
) -> Tuple[Any, InlineQueryResultArticle]:
    pro_state = db_get_effective_pro_state(user_id=final_id, username=final_uname)
    pro_on = bool(pro_state.get("active"))
    hide_un = bool(pro_on and pro_state.get("hide_username"))
    hide_rep = bool(pro_on and pro_state.get("hide_reputation"))
    hide_votes = bool(pro_on and pro_state.get("hide_vote_buttons"))
    pref_txt = f"[{pro_state['prefix']}] " if (pro_on and pro_state.get("prefix")) else ""
    disp_name = f"{pref_txt}{final_name}"

    if hide_un:
        ident_short = f"ID {final_id}" if final_id else "Ник скрыт (PRO)"
    else:
        ident_short = f"@{final_uname}" if final_uname else f"ID {final_id}"
        if final_uname and final_id:
            ident_short = f"@{final_uname} • ID {final_id}"

    target_key = build_target_key(final_id, final_uname)
    trust_state = db_get_trust_state(target_key, user_id=final_id, username=final_uname)
    trust_score = trust_state["score"]
    likes, dislikes = trust_state["likes"], trust_state["dislikes"]
    target_is_premium = _extract_cached_is_premium(final_id, final_uname)

    if status_kind in ("scammer", "suspicious") and scam_row is not None:
        etype = (scam_row["entry_type"] if "entry_type" in scam_row.keys() else "") or "scammer"
        is_susp = (etype == "suspicious")
        if is_susp:
            title = f"{title_prefix}⚠️ ПОДОЗРИТЕЛЬНЫЙ #{scam_row['id']} • {clip_text(disp_name, 34)}"
            rsn = clip_text(scam_row["reason"] or "Подозрительная активность", 70)
            tr_lbl = "Скрыта (PRO)" if hide_rep else f"{trust_score}/100"
            description = f"{ident_short} | Доверенность: {tr_lbl} - {rsn}"
        else:
            title = f"{title_prefix}🚨 СКАМЕР #{scam_row['id']} • {clip_text(disp_name, 36)}"
            dmg = clip_text(scam_row["damage"] or "Подтверждённый скам", 36)
            rsn = clip_text(scam_row["reason"] or "Мошенничество", 65)
            description = f"{ident_short} | Ущерб: {dmg} - {rsn}"

        caption = build_scammer_caption(
            scam_row,
            final_name,
            final_uname,
            merged_extras,
            final_id,
            use_custom_emoji=use_custom_emoji,
            trust_score=trust_score,
            target_is_premium=target_is_premium,
            pro_state=pro_state,
            checks_count=checks_count,
            volunteer_info=volunteer_info,
        )
        proof_url = (scam_row["proof_url"] or "").strip()
        kb = build_inline_result_kb(
            "suspicious" if is_susp else "scammer",
            target_key=target_key,
            user_id=final_id,
            username=final_uname,
            proof_url=proof_url,
            with_icons=use_custom_emoji,
            hide_vote_buttons=hide_votes,
        )
    elif status_kind in ("guarantor", "verified") and guar_row is not None:
        role_type = (guar_row["role_type"] if "role_type" in guar_row.keys() else "") or "guarantor"
        is_ver = (role_type == "verified")
        title = (
            f"{title_prefix}🛡 ПРОВЕРЕННЫЙ #{guar_row['id']} • {clip_text(disp_name, 34)}"
            if is_ver
            else f"{title_prefix}👑 ГАРАНТ #{guar_row['id']} • {clip_text(disp_name, 36)}"
        )
        role_lbl = "Проверенный участник" if is_ver else "Проверенный гарант"
        tr_part = "Репутация скрыта (PRO)" if hide_rep else f"Доверенность {trust_score}/100"
        description = f"{ident_short} | {role_lbl} • {tr_part}"
        caption = build_guarantor_caption(
            guar_row,
            final_name,
            final_uname,
            merged_extras,
            final_id,
            likes=likes,
            dislikes=dislikes,
            use_custom_emoji=use_custom_emoji,
            trust_score=trust_score,
            target_is_premium=target_is_premium,
            pro_state=pro_state,
            checks_count=checks_count,
            volunteer_info=volunteer_info,
        )
        kb = build_inline_result_kb(
            role_type,
            target_key=target_key,
            user_id=final_id,
            username=final_uname,
            likes=likes,
            dislikes=dislikes,
            with_icons=use_custom_emoji,
            hide_vote_buttons=hide_votes,
        )
    elif status_kind == "vouched" and vouch_info is not None:
        title = f"{title_prefix}🤝 РУЧЕНИК • {clip_text(disp_name, 36)}"
        lim = clip_text(vouch_info.get("limit_text") or "Личное ручение", 45)
        tr_part = "Скрыта (PRO)" if hide_rep else f"{trust_score}/100"
        description = f"{ident_short} | Рученик от гаранта ({lim}) • Доверенность {tr_part}"
        caption = build_vouched_caption(
            vouch_info,
            final_name,
            final_uname,
            merged_extras,
            final_id,
            likes,
            dislikes,
            use_custom_emoji=use_custom_emoji,
            trust_score=trust_score,
            target_is_premium=target_is_premium,
            pro_state=pro_state,
            checks_count=checks_count,
            volunteer_info=volunteer_info,
        )
        kb = build_inline_result_kb(
            "unverified",
            target_key=target_key,
            user_id=final_id,
            username=final_uname,
            likes=likes,
            dislikes=dislikes,
            with_icons=use_custom_emoji,
            hide_vote_buttons=hide_votes,
        )
    else:
        title = f"{title_prefix}🛡 НЕПРОВЕРЕННЫЙ • {clip_text(disp_name, 36)}"
        if hide_rep:
            description = f"{ident_short} | Репутация скрыта (PRO)"
        else:
            description = f"{ident_short} | Доверенность: {trust_score}/100 • +{likes} / -{dislikes}"
        caption = build_unverified_caption(
            final_name,
            final_uname,
            merged_extras,
            final_id,
            likes,
            dislikes,
            use_custom_emoji=use_custom_emoji,
            trust_score=trust_score,
            target_is_premium=target_is_premium,
            pro_state=pro_state,
            checks_count=checks_count,
            volunteer_info=volunteer_info,
        )
        kb = build_inline_result_kb(
            "unverified",
            target_key=target_key,
            user_id=final_id,
            username=final_uname,
            likes=likes,
            dislikes=dislikes,
            with_icons=use_custom_emoji,
            hide_vote_buttons=hide_votes,
        )

    art_seed = f"{status_kind}:{title_prefix}:{final_id or 0}:{final_uname}:{int(use_custom_emoji)}:{int(hide_un)}:{int(hide_rep)}:{int(time.time() // 5)}"
    art_id = hashlib.md5(art_seed.encode("utf-8")).hexdigest()[:32]
    text_article = InlineQueryResultArticle(
        id=art_id,
        title=title[:120],
        description=description[:160],
        input_message_content=_make_inline_text_content(caption),
        reply_markup=kb,
    )
    if allow_photo_result and cached_photo_file_id and InlineQueryResultCachedPhoto is not None:
        photo_res = InlineQueryResultCachedPhoto(
            id=f"p_{art_id[:28]}",
            photo_file_id=cached_photo_file_id,
            title=title[:120],
            description=description[:160],
            caption=_fit_inline_photo_caption(caption),
            parse_mode=ParseMode.HTML,
            reply_markup=kb,
        )
        return photo_res, text_article
    return text_article, text_article


async def inline_query_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Обработка inline-запросов в любом чате:
    пользователь вводит `@KrakazeBaseApp @username` или `@KrakazeBaseApp 123456789`
    и сразу видит статус профиля (с карточкой-фото при наличии кэша/канала).
    """
    iq = update.inline_query
    if not iq or not iq.from_user:
        return

    checker = iq.from_user
    _cache_tg_user_obj(checker)
    use_custom = user_has_premium_flag(checker)
    em = EMOJI if use_custom else EMOJI_PLAIN
    viewer_settings = db_get_user_settings(checker.id)
    raw_q = (iq.query or "").strip()

    # 1. Пустой запрос (@KrakazeBaseApp ) -> свой профиль + подсказка
    if not raw_q:
        my_id = checker.id
        my_uname = (checker.username or "").strip().lstrip("@").lower()
        my_name = " ".join(p for p in (checker.first_name, checker.last_name) if p).strip() or (f"@{my_uname}" if my_uname else f"ID {my_id}")
        known_me = db_lookup_known_identity(user_id=my_id, username=my_uname)
        scam_me = db_find_scammer(user_id=my_id, username=my_uname, extra_usernames=known_me["extra_usernames"])
        guar_me = None if scam_me else db_find_guarantor(user_id=my_id, username=my_uname, extra_usernames=known_me["extra_usernames"])
        active_me = scam_me or guar_me
        extras_me = _merge_username_aliases(
            my_uname,
            known_me["extra_usernames"],
            _parse_extra_usernames(active_me["extra_usernames"]) if active_me else [],
        )
        me_vouch = None
        me_tk = build_target_key(my_id, my_uname)
        me_trust = db_get_trust_state(me_tk, user_id=my_id, username=my_uname)
        if not scam_me and not guar_me:
            if me_trust["score"] < 10:
                scam_me = db_sync_auto_suspicious(me_tk, user_id=my_id, username=my_uname, full_name=my_name)
        if not scam_me and not guar_me:
            me_vouch = db_find_guarantor_vouch(user_id=my_id, username=my_uname, extra_usernames=extras_me)

        if scam_me:
            me_kind = ((scam_me["entry_type"] if "entry_type" in scam_me.keys() else "") or "scammer")
        elif guar_me:
            me_kind = ((guar_me["role_type"] if "role_type" in guar_me.keys() else "") or "guarantor")
        elif me_vouch:
            me_kind = "vouched"
        else:
            me_kind = "unverified"

        me_checks = db_get_profile_check_count(me_tk, user_id=my_id, username=my_uname)
        me_vol = db_get_volunteer_public_stats(my_id, my_uname)
        me_target_set = db_get_user_settings(my_id, my_uname)
        me_allow_av = bool(viewer_settings.get("show_avatars", True) and not me_target_set.get("hide_own_avatar", False))
        me_show_ph = bool(viewer_settings.get("show_check_photos", True))
        me_pro = db_get_effective_pro_state(user_id=my_id, username=my_uname)
        me_rec_id = int((scam_me or guar_me)["id"]) if (scam_me or guar_me) else 0
        me_fid = ""
        if me_show_ph:
            me_ck = _build_inline_card_cache_key(
                status_kind=me_kind,
                final_id=my_id,
                final_uname=my_uname,
                trust_score=me_trust["score"],
                allow_avatar=me_allow_av,
                pro_state=me_pro,
                record_id=me_rec_id,
            )
            me_fid = await _get_or_upload_inline_card_file_id(
                context.bot,
                cache_key=me_ck,
                status_kind=me_kind,
                final_id=my_id,
                final_uname=my_uname,
                final_name=my_name,
                trust_score=me_trust["score"],
                allow_avatar=me_allow_av,
                pro_state=me_pro,
                scam_row=scam_me,
                guar_row=guar_me,
                vouch_info=me_vouch,
            )

        me_primary, me_fallback = _build_inline_profile_article(
            status_kind=me_kind,
            final_id=my_id,
            final_uname=my_uname,
            merged_extras=extras_me,
            final_name=my_name,
            scam_row=scam_me,
            guar_row=guar_me,
            vouch_info=me_vouch,
            title_prefix="👑 Мой профиль • ",
            use_custom_emoji=use_custom,
            checks_count=me_checks,
            volunteer_info=me_vol,
            cached_photo_file_id=me_fid,
            allow_photo_result=me_show_ph,
        )
        help_text = (
            f"{em['crown']} <b><u>{BOT_NAME}</u></b>  •  <code>{BOT_USERNAME}</code>\n"
            f"<i>Антискам-система прямо из любого чата</i>\n\n"
            + quote_block(
                f"{em['search']} Чтобы проверить пользователя в любом чате, напишите в строке ввода:\n"
                f"• <code>{BOT_USERNAME} @username</code>\n"
                f"• <code>{BOT_USERNAME} 123456789</code>"
            )
        )
        help_article = InlineQueryResultArticle(
            id="inline_help_empty",
            title="🔍 Введите @username или ID после юзернейма бота",
            description=f"Например: {BOT_USERNAME} @durov или {BOT_USERNAME} 123456789",
            input_message_content=_make_inline_text_content(help_text),
            reply_markup=InlineKeyboardMarkup([
                [make_btn("Открыть бота", url=BOT_URL, emoji_key="crown", with_icon=use_custom)],
            ]),
        )
        await _safe_answer_inline_query(
            iq,
            [me_primary, help_article],
            cache_time=5,
            fallback_articles=[me_fallback, help_article],
        )
        return

    # 2. Проверка на явные группы/каналы
    first_tok = raw_q.split()[0]
    if (
        re.search(r"t\.me/(?:\+|joinchat/|c/\d+)", raw_q, re.IGNORECASE)
        or re.search(r"tg://[A-Za-z0-9_]+\?(?:[^#\s]*&)?(?:user_id|chat_id|id)=-\d+", raw_q, re.IGNORECASE)
        or re.search(r"web\.telegram\.org/[a-z]/#-\d+", raw_q, re.IGNORECASE)
        or re.match(r"^-100\d+$", first_tok)
        or (first_tok.startswith("-") and first_tok[1:].isdigit())
    ):
        err_html = (
            f"{em['no_entry']} <b><u>Проверка отклонена</u></b>\n\n"
            + quote_block(f"{em['warn']} <i>Группы и каналы не проверяются! Укажите личный аккаунт пользователя.</i>")
        )
        err_art = InlineQueryResultArticle(
            id="inline_err_chat",
            title="⛔ Группы и каналы не проверяются",
            description="Укажите личный @username или числовой Telegram ID пользователя",
            input_message_content=_make_inline_text_content(err_html),
        )
        await _safe_answer_inline_query(iq, [err_art], cache_time=5)
        return

    q_id, q_uname = parse_user_query(raw_q)
    if not q_id and not q_uname:
        hint_html = (
            f"{em['search']} <b><u>Как проверить пользователя</u></b>\n\n"
            + quote_block(
                f"{em['fire']} Напишите в строке сообщения:\n"
                f"• <code>{BOT_USERNAME} @username</code>\n"
                f"• <code>{BOT_USERNAME} 123456789</code>"
            )
        )
        hint_art = InlineQueryResultArticle(
            id="inline_hint_parse",
            title="🔍 Введите корректный @username или ID",
            description="Пример: @durov, 123456789 или ссылка t.me/username",
            input_message_content=_make_inline_text_content(hint_html),
        )
        await _safe_answer_inline_query(iq, [hint_art], cache_time=2)
        return

    # 3. Поиск в базе и быстрый двусторонний резолв ID <-> @username
    known_pre = db_lookup_known_identity(user_id=q_id, username=q_uname)
    scam_row = db_find_scammer(user_id=q_id or known_pre["user_id"], username=q_uname, extra_usernames=known_pre["extra_usernames"])
    guar_row = None if scam_row else db_find_guarantor(
        user_id=q_id or known_pre["user_id"],
        username=q_uname,
        extra_usernames=known_pre["extra_usernames"],
    )
    active_row = scam_row or guar_row

    lookup_id = (active_row["user_id"] if (active_row and active_row["user_id"]) else None) or known_pre["user_id"] or q_id
    lookup_uname = q_uname or (active_row["username"] if (active_row and active_row["username"]) else "") or known_pre["username"]

    is_valid = True
    val_err = ""
    tg_id: Optional[int] = lookup_id
    tg_uname: str = lookup_uname
    tg_extras: List[str] = list(known_pre["extra_usernames"])
    tg_name: str = known_pre["full_name"]

    try:
        is_valid, val_err, tg_id, tg_uname, tg_extras, tg_name, _ = await asyncio.wait_for(
            validate_and_resolve_user(context.bot, lookup_id, lookup_uname, fetch_avatar=False),
            timeout=4.5,
        )
    except asyncio.TimeoutError:
        tg_id = known_pre["user_id"] or lookup_id
        tg_uname = lookup_uname or known_pre["username"]
        tg_extras = known_pre["extra_usernames"]
        tg_name = known_pre["full_name"]
        is_valid = bool(tg_id or tg_uname)

    if not is_valid:
        plain_err = re.sub(r"<[^>]+>", "", val_err or "Пользователь не найден в Telegram")
        err_html = (
            f"{em['no_entry']} <b><u>Пользователь не найден</u></b>\n\n"
            + quote_block(f"{em['warn']} {val_err}")
        )
        err_art = InlineQueryResultArticle(
            id=f"inline_notfound_{hashlib.md5(raw_q.encode('utf-8')).hexdigest()[:16]}",
            title="❌ Пользователь не найден в Telegram",
            description=plain_err[:150],
            input_message_content=_make_inline_text_content(err_html),
        )
        await _safe_answer_inline_query(iq, [err_art], cache_time=4)
        return

    search_id = tg_id or lookup_id
    search_uname = tg_uname or lookup_uname
    if not scam_row and not guar_row:
        scam_row = db_find_scammer(user_id=search_id, username=search_uname, extra_usernames=tg_extras)
        if not scam_row:
            guar_row = db_find_guarantor(user_id=search_id, username=search_uname, extra_usernames=tg_extras)
        active_row = scam_row or guar_row

    final_id = tg_id or (active_row["user_id"] if active_row and active_row["user_id"] else None) or lookup_id
    final_uname = (tg_uname or (active_row["username"] if active_row and active_row["username"] else "") or lookup_uname or "").strip().lstrip("@").lower()
    stored_old_uname = (active_row["username"] if active_row and active_row["username"] else "").strip().lstrip("@").lower()
    stored_extras = _parse_extra_usernames(active_row["extra_usernames"]) if active_row else []
    merged_extras = _merge_username_aliases(
        final_uname,
        tg_extras,
        stored_extras,
        stored_old_uname if stored_old_uname and stored_old_uname != final_uname else "",
    )

    raw_row_name = active_row["full_name"] if active_row else ""
    if tg_name and not _is_placeholder_name(tg_name, final_uname, final_id):
        final_name = tg_name
    elif raw_row_name and not _is_placeholder_name(raw_row_name, final_uname, final_id):
        final_name = raw_row_name
    else:
        final_name = tg_name or raw_row_name or (f"@{final_uname}" if final_uname else f"ID {final_id}")

    t_key = build_target_key(final_id, final_uname)
    t_state = db_get_trust_state(t_key, user_id=final_id, username=final_uname)
    if not scam_row and not guar_row:
        if t_state["score"] < 10:
            scam_row = db_sync_auto_suspicious(t_key, user_id=final_id, username=final_uname, full_name=final_name)
            active_row = scam_row

    vouch_info = None
    if not scam_row and not guar_row:
        vouch_info = db_find_guarantor_vouch(user_id=final_id, username=final_uname, extra_usernames=merged_extras)

    checks_count = db_increment_profile_check_count(t_key, user_id=final_id, username=final_uname)
    vol_info = db_get_volunteer_public_stats(final_id, final_uname)

    if scam_row:
        etype = (scam_row["entry_type"] if "entry_type" in scam_row.keys() else "") or "scammer"
        db_log_check(checker.id, f"inline:{raw_q}", result_type=etype)
        existing_media_json = scam_row["proof_media_json"] if "proof_media_json" in scam_row.keys() else "[]"
        old_ex_str = _serialize_extra_usernames(stored_extras)
        new_ex_str = _serialize_extra_usernames(merged_extras)
        needs_enrich = bool(
            (final_id and not scam_row["user_id"])
            or (final_uname and final_uname != (scam_row["username"] or "").strip().lstrip("@").lower())
            or (new_ex_str and new_ex_str != old_ex_str)
            or (final_name and final_name != (scam_row["full_name"] or "") and not _is_placeholder_name(final_name, final_uname, final_id))
        )
        if needs_enrich:
            saved_scam_id = db_add_or_update_scammer(
                user_id=final_id,
                username=final_uname,
                full_name=final_name,
                reason=scam_row["reason"],
                proof=scam_row["proof"],
                damage=scam_row["damage"],
                added_by=scam_row["added_by"],
                extra_usernames=merged_extras,
                proof_url=scam_row["proof_url"] or "",
                proof_media_json=existing_media_json or "[]",
                preserve_added_at=True,
                entry_type=etype,
            )
            if saved_scam_id != scam_row["id"]:
                scam_row = db_get_scammer_by_id(saved_scam_id) or scam_row
        status_kind = etype
    elif guar_row:
        role_type = (guar_row["role_type"] if "role_type" in guar_row.keys() else "") or "guarantor"
        db_log_check(checker.id, f"inline:{raw_q}", result_type=role_type)
        old_ex_str = _serialize_extra_usernames(stored_extras)
        new_ex_str = _serialize_extra_usernames(merged_extras)
        needs_enrich = bool(
            (final_id and not guar_row["user_id"])
            or (final_uname and final_uname != (guar_row["username"] or "").strip().lstrip("@").lower())
            or (new_ex_str and new_ex_str != old_ex_str)
            or (final_name and final_name != (guar_row["full_name"] or "") and not _is_placeholder_name(final_name, final_uname, final_id))
        )
        if needs_enrich:
            saved_guar_id = db_add_or_update_guarantor(
                user_id=final_id,
                username=final_uname,
                full_name=final_name,
                note=guar_row["note"],
                added_by=guar_row["added_by"],
                extra_usernames=merged_extras,
                preserve_added_at=True,
                role_type=role_type,
            )
            if saved_guar_id != guar_row["id"]:
                guar_row = db_get_guarantor_by_id(saved_guar_id) or guar_row
        status_kind = role_type
    elif vouch_info:
        db_log_check(checker.id, f"inline:{raw_q}", result_type="vouched")
        status_kind = "vouched"
    else:
        db_log_check(checker.id, f"inline:{raw_q}", result_type="unverified")
        status_kind = "unverified"

    target_settings = db_get_user_settings(final_id, final_uname)
    allow_av = bool(viewer_settings.get("show_avatars", True) and not target_settings.get("hide_own_avatar", False))
    show_ph = bool(viewer_settings.get("show_check_photos", True))
    pro_st_inline = db_get_effective_pro_state(user_id=final_id, username=final_uname)
    rec_id_inline = int((scam_row or guar_row)["id"]) if (scam_row or guar_row) else 0
    cached_fid = ""
    if show_ph:
        ck = _build_inline_card_cache_key(
            status_kind=status_kind,
            final_id=final_id,
            final_uname=final_uname,
            trust_score=t_state["score"],
            allow_avatar=allow_av,
            pro_state=pro_st_inline,
            record_id=rec_id_inline,
        )
        cached_fid = await _get_or_upload_inline_card_file_id(
            context.bot,
            cache_key=ck,
            status_kind=status_kind,
            final_id=final_id,
            final_uname=final_uname,
            final_name=final_name,
            trust_score=t_state["score"],
            allow_avatar=allow_av,
            pro_state=pro_st_inline,
            scam_row=scam_row,
            guar_row=guar_row,
            vouch_info=vouch_info,
        )

    primary_res, fallback_res = _build_inline_profile_article(
        status_kind=status_kind,
        final_id=final_id,
        final_uname=final_uname,
        merged_extras=merged_extras,
        final_name=final_name,
        scam_row=scam_row,
        guar_row=guar_row,
        vouch_info=vouch_info,
        use_custom_emoji=use_custom,
        checks_count=checks_count,
        volunteer_info=vol_info,
        cached_photo_file_id=cached_fid,
        allow_photo_result=show_ph,
    )
    await _safe_answer_inline_query(
        iq,
        [primary_res],
        cache_time=5,
        fallback_articles=[fallback_res],
    )
    asyncio.create_task(
        _maybe_notify_pro_check(
            context.bot,
            final_id,
            final_uname,
            checker,
            source_label="через inline-поиск",
        )
    )


# =====================================================================
# ГЛАВНОЕ МЕНЮ И ПРОФИЛЬ ПОЛЬЗОВАТЕЛЯ
# =====================================================================
def build_main_home_text(user_id: int) -> str:
    stats = db_get_stats()

    summary_quote = quote_block(
        f"{EMOJI['siren']} <b>Скамеров в базе:</b>  <code>{stats['total_scammers']}</code>\n"
        f"{EMOJI['crown']} <b>Гарантов в базе:</b>  <code>{stats['total_guarantors']}</code>"
    )
    hint_quote = quote_block(
        f"{EMOJI['fire']} <b>Как проверить человека:</b>\n"
        f"• <i>Отправьте</i> <code>@username</code>, <b>ID</b>, <i>ссылку</i> <code>t.me/...</code> <i>или перешлите сообщение.</i>\n"
        f"• <i>В любом чате напишите</i> <code>{BOT_USERNAME} @username</code> <i>или</i> <code>{BOT_USERNAME} ID</code> <i>прямо в строке ввода!</i>"
    )
    return (
        f"{EMOJI['crown']} <b><u>{BOT_NAME}</u></b>  •  <code>{BOT_USERNAME}</code>\n"
        f"<i>Антискам-система и проверка репутации в Telegram</i>\n\n"
        f"{summary_quote}\n\n"
        f"{hint_quote}"
    )


async def send_main_menu_photo(target_message, user_id: int, bot=None, chat_id: Optional[int] = None) -> None:
    eff_bot = bot or (target_message.get_bot() if target_message and hasattr(target_message, "get_bot") else None)
    eff_chat_id = chat_id or (getattr(target_message, "chat_id", None) if target_message else None)
    await safe_chat_action(eff_bot, eff_chat_id, "upload_photo")
    card_bio = await generate_main_menu_card_image()
    caption = build_main_home_text(user_id)
    kb = get_user_main_kb(user_id)
    if target_message:
        try:
            await safe_reply_photo(
                target_message,
                photo=card_bio,
                caption=caption,
                reply_markup=kb,
            )
            return
        except BadRequest as e:
            if "replied" not in str(e).lower() and "not found" not in str(e).lower():
                raise
    if eff_bot and eff_chat_id:
        card_bio.seek(0)
        try:
            await eff_bot.send_photo(chat_id=eff_chat_id, photo=card_bio, caption=caption, reply_markup=kb)
        except BadRequest as e:
            err = str(e).lower()
            if "emoji" in err or "icon" in err or "style" in err:
                card_bio.seek(0)
                await eff_bot.send_photo(
                    chat_id=eff_chat_id,
                    photo=card_bio,
                    caption=caption,
                    reply_markup=rebuild_markup_without_icons(kb, strip_style=("style" in err)),
                )
            else:
                raise


async def maybe_send_one_time_group_promo(bot, chat_id: Optional[int], user_id: int) -> bool:
    """Отправляет пользователю единоразовое приглашение добавить бота в свой чат/группу."""
    if not bot or not chat_id or not user_id:
        return False
    pro_st = db_get_effective_pro_state(user_id=user_id)
    if pro_st.get("active") and pro_st.get("disable_ads"):
        return False
    if not db_claim_group_promo_once(user_id):
        return False
    promo_text = (
        f"{EMOJI['shield']} <b><u>Защитите свою группу или NFT-чат от скамеров!</u></b>\n\n"
        + quote_block(
            f"Если вы являетесь владельцем группы, чата сделок или NFT-сообщества - "
            f"вы можете добавить <b>{BOT_NAME}</b> (<code>{BOT_USERNAME}</code>) в свой чат.\n\n"
            f"• Бот не мешает общению и ничего не пишет при входе участников.\n"
            f"• Как только подтверждённый скамер отправит сообщение в группе - бот мгновенно "
            f"ответит на него предупреждением с суммой ущерба, ID и ссылкой на пруфы."
        )
    )
    promo_kb = InlineKeyboardMarkup([
        [make_btn("Добавить бота в чат", url=get_add_to_group_url(), style="primary", emoji_key="plus")],
    ])
    try:
        await safe_send_message(bot, chat_id=int(chat_id), text=promo_text, reply_markup=promo_kb)
        return True
    except Exception:
        return False


def build_user_settings_view(user_id: int) -> Tuple[str, InlineKeyboardMarkup]:
    st = db_get_user_settings(user_id)
    ph_lbl = "ВКЛ" if st["show_check_photos"] else "ВЫКЛ"
    av_lbl = "ВКЛ" if st["show_avatars"] else "ВЫКЛ"
    own_av_lbl = "СКРЫТ" if st["hide_own_avatar"] else "ВИДЕН"

    text = (
        f"{EMOJI['gear']} <b><u>НАСТРОЙКИ ПРОФИЛЯ И ПРОВЕРОК</u></b>\n\n"
        + quote_block(
            f"• <b>Картинки при проверке:</b>  <code>{ph_lbl}</code>\n"
            f"<i>При выключении бот отвечает быстрым текстом без генерации картинки.</i>\n\n"
            f"• <b>Аватарки на карточках:</b>  <code>{av_lbl}</code>\n"
            f"<i>Показывать или скрывать фото профиля проверяемых людей на карточках.</i>\n\n"
            f"• <b>Моя аватарка для других:</b>  <code>{own_av_lbl}</code>\n"
            f"<i>Если скрыто, при проверке вашего профиля никто не увидит вашу аватарку на карточке.</i>"
        )
    )
    kb = InlineKeyboardMarkup([
        [make_btn(f"Картинки при проверке: {ph_lbl}", callback_data="uset_toggle:show_check_photos", style=("success" if st["show_check_photos"] else "danger"), emoji_key="eyes")],
        [make_btn(f"Аватарки на карточках: {av_lbl}", callback_data="uset_toggle:show_avatars", style=("success" if st["show_avatars"] else "danger"), emoji_key="crown")],
        [make_btn(f"Скрывать мою аватарку: {'Да' if st['hide_own_avatar'] else 'Нет'}", callback_data="uset_toggle:hide_own_avatar", style=("primary" if st["hide_own_avatar"] else "success"), emoji_key="lock")],
        [make_btn("Главное меню", callback_data="main_home", emoji_key="gear")],
    ])
    return text, kb


def build_volunteer_rules_view() -> Tuple[str, InlineKeyboardMarkup]:
    text = (
        f"{EMOJI['shield']} <b><u>ПРАВИЛА ПРОГРАММЫ ВОЛОНТЁРСТВА</u></b>\n\n"
        + quote_block(
            f"1) <b>Только реальные доказательства.</b> Подавайте заявки с понятным описанием и подлинными скриншотами/видео.\n\n"
            f"2) <b>Награда за помощь:</b> за каждого принятого скамера по вашей заявке вы получаете <code>+1</code> к репутации и доверенности профиля, "
            f"а в вашей карточке отображается статус участника волонтёрства и счётчик занесённых скамеров.\n\n"
            f"3) <b>Запрет на копирование из чужих скам-баз:</b>\n"
            f"Категорически запрещено переносить и подавать скамеров, взятых из других антискам-ботов или сторонних скам-баз.\n"
            f"• <i>1-е нарушение:</i> официальное предупреждение.\n"
            f"• <i>2-е нарушение:</i> перманентная блокировка участия в волонтёрстве без возможности повторного вступления."
        )
    )
    kb = InlineKeyboardMarkup([
        [make_btn("Назад к волонтёрству", callback_data="volunteer_menu", emoji_key="shield")],
        [make_btn("Главное меню", callback_data="main_home", emoji_key="gear")],
    ])
    return text, kb


def build_volunteer_menu_view(user_id: int) -> Tuple[str, InlineKeyboardMarkup]:
    vol = db_get_volunteer(user_id)
    if vol and int(vol.get("is_banned") or 0) == 1:
        reason = esc(vol.get("ban_reason") or "Повторное нарушение правил волонтёрства (копирование из чужих скам-баз)")
        text = (
            f"{EMOJI['no_entry']} <b><u>ВОЛОНТЁРСТВО НЕДОСТУПНО</u></b>\n\n"
            + quote_block(
                f"Вы были перманентно отстранены от программы волонтёрства.\n\n"
                f"• <b>Причина:</b>  <i>{reason}</i>\n"
                f"• <b>Предупреждений:</b>  <code>{int(vol.get('warnings_count') or 0)}/2</code>"
            )
        )
        kb = InlineKeyboardMarkup([
            [make_btn("Правила волонтёрства", callback_data="volunteer_rules", emoji_key="lock")],
            [make_btn("Главное меню", callback_data="main_home", emoji_key="gear")],
        ])
        return text, kb

    if not vol:
        text = (
            f"{EMOJI['shield']} <b><u>ПРОГРАММА ВОЛОНТЁРСТВА {BOT_NAME}</u></b>\n\n"
            + quote_block(
                f"Станьте волонтёром проекта и помогайте очищать Telegram от мошенников!\n\n"
                f"<b>Что даёт участие:</b>\n"
                f"• <code>+1</code> к репутации (лайк и рост доверенности) за каждого принятого скамера\n"
                f"• Особая отметка <b>«Волонтёрство: Участник»</b> и число занесённых скамеров прямо в вашем профиле\n"
                f"• Личная статистика заявок\n\n"
                f"{EMOJI['warn']} <i>Важно: запрещено подавать скамеров из чужих скам-баз (1 предупреждение, на 2-й раз перманентный бан в программе).</i>"
            )
        )
        kb = InlineKeyboardMarkup([
            [make_btn("Вступить в волонтёры", callback_data="volunteer_join", style="success", emoji_key="check")],
            [make_btn("Правила волонтёрства", callback_data="volunteer_rules", emoji_key="lock")],
            [make_btn("Главное меню", callback_data="main_home", emoji_key="gear")],
        ])
        return text, kb

    text = (
        f"{EMOJI['shield']} <b><u>КАБИНЕТ ВОЛОНТЁРА</u></b>\n\n"
        + quote_block(
            f"• <b>Статус:</b>  <code>Активный участник</code>\n"
            f"• <b>В программе с:</b>  <code>{esc(vol.get('joined_at') or '-')}</code>\n"
            f"• <b>Отправлено заявок:</b>  <code>{int(vol.get('submitted_count') or 0)}</code>\n"
            f"• <b>Принято скамеров:</b>  <code>{int(vol.get('approved_count') or 0)}</code>\n"
            f"• <b>Отклонено:</b>  <code>{int(vol.get('rejected_count') or 0)}</code>\n"
            f"• <b>Бонус репутации:</b>  <code>+{int(vol.get('rep_earned') or 0)}</code>\n"
            f"• <b>Предупреждения:</b>  <code>{int(vol.get('warnings_count') or 0)}/2</code>"
        )
        + "\n\n"
        + quote_block(
            f"{EMOJI['fire']} Нажимайте «Занести скамера» и отправляйте только проверенные доказательства."
        )
    )
    kb = InlineKeyboardMarkup([
        [make_btn("Занести скамера", callback_data="report_start", style="danger", emoji_key="siren")],
        [make_btn("Правила волонтёрства", callback_data="volunteer_rules", emoji_key="lock")],
        [make_btn("Главное меню", callback_data="main_home", emoji_key="gear")],
    ])
    return text, kb


async def maybe_send_one_time_volunteer_promo(bot, chat_id: Optional[int], user_id: int) -> bool:
    if not bot or not chat_id or not user_id:
        return False
    if not db_claim_volunteer_promo_once(user_id):
        return False
    promo_text = (
        f"{EMOJI['shield']} <b><u>Присоединяйтесь к волонтёрству {BOT_NAME}!</u></b>\n\n"
        + quote_block(
            f"Помогайте выявлять мошенников и получайте бонусы для своего профиля:\n"
            f"• <code>+1</code> к репутации за каждого подтверждённого скамера\n"
            f"• Значок участника волонтёрства и счётчик в карточке профиля\n\n"
            f"<i>Нажмите кнопку ниже, чтобы узнать подробности и вступить.</i>"
        )
    )
    promo_kb = InlineKeyboardMarkup([
        [make_btn("Перейти в волонтёрство", callback_data="volunteer_menu", style="success", emoji_key="shield")],
    ])
    try:
        await safe_send_message(bot, chat_id=int(chat_id), text=promo_text, reply_markup=promo_kb)
        return True
    except Exception:
        return False


async def send_search_user_prompt(
    target_message,
    context: ContextTypes.DEFAULT_TYPE,
    is_private: bool = True,
) -> None:
    if not target_message:
        return
    if is_private:
        context.user_data["_awaiting_user_search"] = True
        text = (
            f"{EMOJI['search']} <b><u>ПОИСК И ПРОВЕРКА ПОЛЬЗОВАТЕЛЯ</u></b>\n\n"
            + quote_block(
                f"Отправьте в чат любой идентификатор нужного человека:\n"
                f"• <code>@username</code> <i>(например,</i> <code>@durov</code><i>)</i>\n"
                f"• <code>123456789</code> - <b>Telegram ID</b>\n"
                f"• <code>t.me/username</code> или <code>tg://user?id=123456789</code>\n"
                f"• <i>Пересланное сообщение</i>\n\n"
                f"{EMOJI['crown']} <b>Либо нажмите кнопку «Выбрать пользователя» под строкой ввода,</b> "
                f"чтобы открыть список чатов Telegram и выбрать человека в 1 тап."
            )
        )
        await safe_reply_text(target_message, text, reply_markup=build_select_user_reply_kb())
    else:
        await safe_reply_text(
            target_message,
            f"{EMOJI['search']} Для поиска используйте личный чат с ботом: <code>/check @username</code>",
        )


async def _open_prefilled_report_from_id_or_uname(
    target_message,
    context: ContextTypes.DEFAULT_TYPE,
    q_id: Optional[int],
    q_uname: str,
) -> int:
    is_valid, _, tg_id, tg_uname, _, tg_name, _ = await validate_and_resolve_user(
        context.bot, q_id, q_uname, fetch_avatar=False
    )
    known_rep = db_lookup_known_identity(user_id=tg_id or q_id, username=tg_uname or q_uname)
    guar_row = db_find_guarantor(user_id=tg_id or q_id, username=tg_uname or q_uname)

    final_id = tg_id or known_rep["user_id"] or q_id
    final_uname = (tg_uname or known_rep["username"] or q_uname or "").lstrip("@")
    final_name = (
        tg_name
        or known_rep["full_name"]
        or (guar_row["full_name"] if guar_row and guar_row["full_name"] else "")
        or (f"@{final_uname}" if final_uname else f"ID {final_id}")
    )

    if not is_valid and not final_id and not final_uname:
        return ConversationHandler.END

    context.user_data.clear()
    context.user_data["rep_media"] = []
    context.user_data["rep_target_id"] = final_id
    context.user_data["rep_target_uname"] = final_uname
    context.user_data["rep_target_name"] = final_name

    uname_disp = f"@{final_uname}" if final_uname else f"ID {final_id}"
    await safe_reply_text(
        target_message,
        f"{EMOJI['siren']} <b><u>ПОДАЧА ЖАЛОБЫ НА СКАМЕРА</u></b>\n\n"
        f"{EMOJI['check']} <b>Нарушитель:</b> <b>{esc(final_name)}</b> (<code>{esc(uname_disp)}</code>)\n\n"
        + quote_block(
            f"<b>Шаг 2 из 3:</b> Подробно <b>опишите ситуацию</b> - как произошёл обман, "
            f"условия сделки и сумму ущерба:"
        ),
        reply_markup=get_cancel_fsm_kb(),
    )
    return REP_WAIT_DESC


async def start_or_menu_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return ConversationHandler.END
    user = update.effective_user
    full_name = " ".join(p for p in (user.first_name, user.last_name) if p).strip()
    db_upsert_user_cache(user_id=user.id, username=user.username or "", full_name=full_name)
    db_record_started_user(user_id=user.id, username=user.username or "", full_name=full_name)
    was_search = bool(context.user_data.pop("_awaiting_user_search", False))
    was_phone = bool(context.user_data.pop("_awaiting_admin_phone", False))
    deep_arg = context.args[0].strip() if context.args else ""
    context.user_data.clear()
    await _cleanup_pending_user_auth(user.id)

    if was_search or was_phone:
        try:
            tmp_rm = await update.message.reply_text(f"{EMOJI['gear']} <i>Открываю меню...</i>", reply_markup=ReplyKeyboardRemove())
            await tmp_rm.delete()
        except Exception:
            pass

    mode, dl_id, dl_uname = _parse_inline_start_arg(deep_arg)

    if not db_has_accepted_terms(user.id):
        if mode:
            context.user_data["_pending_start_arg"] = deep_arg
        await send_welcome_terms_prompt(update.message, user.id, full_mode=False)
        return ConversationHandler.END

    if mode == "chk" and (dl_id or dl_uname):
        await perform_scam_check_and_reply(
            update,
            context,
            q_id=dl_id,
            q_uname=dl_uname,
            raw_query=str(dl_id or dl_uname),
        )
        return ConversationHandler.END

    if mode == "rep" and (dl_id or dl_uname):
        return await _open_prefilled_report_from_id_or_uname(update.message, context, dl_id, dl_uname)

    await send_main_menu_photo(update.message, user.id, bot=context.bot, chat_id=update.message.chat_id)
    if update.effective_chat and update.effective_chat.type == ChatType.PRIVATE:
        await maybe_send_one_time_group_promo(context.bot, update.message.chat_id, user.id)
    return ConversationHandler.END


async def check_command_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return ConversationHandler.END
    user = update.effective_user
    full_name = " ".join(p for p in (user.first_name, user.last_name) if p).strip()
    db_upsert_user_cache(user_id=user.id, username=user.username or "", full_name=full_name)

    is_priv = bool(update.effective_chat and update.effective_chat.type == ChatType.PRIVATE)
    if is_priv and not db_has_accepted_terms(user.id):
        await send_welcome_terms_prompt(update.message, user.id, full_mode=False)
        return ConversationHandler.END

    if context.args:
        raw_query = " ".join(context.args).strip()
        q_id, q_uname, fwd_name, val_err = extract_target_from_message(update.message, override_text=raw_query)
        await perform_scam_check_and_reply(
            update,
            context,
            q_id=q_id,
            q_uname=q_uname,
            fwd_name=fwd_name,
            raw_query=raw_query,
            validation_error=val_err,
            in_group=not is_priv,
        )
        return ConversationHandler.END

    if getattr(update.message, "reply_to_message", None):
        q_id, q_uname, fwd_name, val_err = _extract_reply_target_user(update.message.reply_to_message)
        await perform_scam_check_and_reply(
            update,
            context,
            q_id=q_id,
            q_uname=q_uname,
            fwd_name=fwd_name,
            raw_query=str(q_id or q_uname or "reply"),
            validation_error=val_err,
            in_group=not is_priv,
        )
        return ConversationHandler.END

    await send_search_user_prompt(update.message, context, is_private=is_priv)
    return ConversationHandler.END


async def profile_command_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_user:
        return
    user = update.effective_user
    full_name = " ".join(p for p in (user.first_name, user.last_name) if p).strip()
    db_upsert_user_cache(user_id=user.id, username=user.username or "", full_name=full_name)

    if not db_has_accepted_terms(user.id):
        await send_welcome_terms_prompt(update.message, user.id, full_mode=False)
        return

    await perform_scam_check_and_reply(
        update,
        context,
        q_id=user.id,
        q_uname=(user.username or "").lower(),
        fwd_name=full_name,
        raw_query=str(user.id),
    )


async def set_api_command_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_user or not update.effective_chat:
        return
    user = update.effective_user
    if not is_full_admin(user.id):
        await safe_reply_text(
            update.message,
            f"{EMOJI['cross']} Команда <code>/set_api</code> доступна только главным администраторам.",
        )
        return

    args = list(context.args or [])
    if not args:
        mt_ok, mt_msg = _is_mtproto_ready()
        api_id, api_hash = _get_mtproto_credentials()
        masked_hash = f"{api_hash[:4]}...{api_hash[-4:]}" if len(api_hash) >= 10 else ("задан" if api_hash else "нет")
        status_line = f"Активен ({mt_msg})" if mt_ok else f"Не готов ({mt_msg})"
        await safe_reply_text(
            update.message,
            f"{EMOJI['lock']} <b><u>Настройка определителя ID (MTProto)</u></b>\n\n"
            + quote_block(
                f"<b>Статус:</b>  <code>{esc(status_line)}</code>\n"
                f"<b>API_ID:</b>  <code>{api_id or 'нет'}</code>\n"
                f"<b>API_HASH:</b>  <code>{esc(masked_hash)}</code>\n\n"
                f"<i>Зачем это нужно: обычный Bot API не выдаёт Telegram ID незнакомых "
                f"пользователей, если они не заходили в бота и не находятся в общих группах. "
                f"После подключения MTProto (Telethon / Pyrogram) бот сможет находить ID любого "
                f"@username глобально.</i>"
            )
            + "\n\n<b>Команды:</b>\n"
            "• <code>/set_api API_ID API_HASH</code> (получить на my.telegram.org)\n"
            "• <code>/set_api clear</code> - удалить сохранённые ключи",
        )
        return

    if len(args) == 1 and args[0].strip().lower() in ("clear", "off", "reset", "delete", "удалить"):
        db_set_mtproto_credentials(None)
        await safe_reply_text(
            update.message,
            f"{EMOJI['check']} Ключи MTProto (<code>API_ID</code> / <code>API_HASH</code>) удалены из базы.",
        )
        return

    if len(args) < 2:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Укажите оба параметра: <code>/set_api 12345678 abcdef1234567890abcdef1234567890</code>",
        )
        return

    raw_id = args[0].strip()
    raw_hash = args[1].strip()
    if not raw_id.isdigit() or int(raw_id) <= 0:
        await safe_reply_text(
            update.message,
            f"{EMOJI['cross']} Некорректный <code>API_ID</code>. Ожидается положительное число.",
        )
        return
    if len(raw_hash) < 16 or any(ch.isspace() for ch in raw_hash):
        await safe_reply_text(
            update.message,
            f"{EMOJI['cross']} Некорректный <code>API_HASH</code> (минимум 16 символов без пробелов).",
        )
        return

    db_set_mtproto_credentials(int(raw_id), raw_hash)
    try:
        await update.message.delete()
    except Exception:
        pass

    mt_ok, mt_msg = _is_mtproto_ready()
    extra_hint = (
        "\n<i>Определитель ID готов к глобальному поиску по @username!</i>"
        if mt_ok
        else f"\n{EMOJI['warn']} <i>Ключи сохранены, но {esc(mt_msg)}. Установите пакет:</i> <code>pip install telethon</code>"
    )
    await safe_send_message(
        context.bot,
        chat_id=update.effective_chat.id,
        text=(
            f"{EMOJI['check']} <b><u>MTProto API ключи сохранены!</u></b>\n\n"
            + quote_block(
                f"<b>API_ID:</b>  <code>{int(raw_id)}</code>\n"
                f"<b>Статус:</b>  <code>{esc(mt_msg)}</code>"
            )
            + extra_hint
        ),
    )


async def free_text_check_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    msg_obj = update.message
    if update.effective_user:
        _cache_tg_user_obj(update.effective_user)
    if getattr(msg_obj, "reply_to_message", None) and getattr(msg_obj.reply_to_message, "from_user", None):
        _cache_tg_user_obj(msg_obj.reply_to_message.from_user)
    if getattr(msg_obj, "forward_from", None):
        _cache_tg_user_obj(msg_obj.forward_from)
    fwd_org = getattr(msg_obj, "forward_origin", None)
    if fwd_org and getattr(fwd_org, "sender_user", None):
        _cache_tg_user_obj(fwd_org.sender_user)
    for new_m in (getattr(msg_obj, "new_chat_members", None) or []):
        _cache_tg_user_obj(new_m)
    if getattr(msg_obj, "left_chat_member", None):
        _cache_tg_user_obj(msg_obj.left_chat_member)
    for ent in (getattr(msg_obj, "entities", None) or getattr(msg_obj, "caption_entities", None) or []):
        if getattr(ent, "type", None) == "text_mention" and getattr(ent, "user", None):
            _cache_tg_user_obj(ent.user)

    if update.effective_chat and update.effective_chat.type != ChatType.PRIVATE:
        if update.effective_chat.type in (ChatType.GROUP, ChatType.SUPERGROUP, ChatType.CHANNEL):
            _cid = update.effective_chat.id
            _record_known_chat_id(_cid)
            for _u in (
                update.effective_user,
                getattr(getattr(msg_obj, "reply_to_message", None), "from_user", None),
                getattr(msg_obj, "forward_from", None),
                getattr(getattr(msg_obj, "forward_origin", None), "sender_user", None),
                getattr(msg_obj, "left_chat_member", None),
                *(getattr(msg_obj, "new_chat_members", None) or []),
            ):
                if _u and not getattr(_u, "is_bot", False) and getattr(_u, "id", None):
                    _u_un = (getattr(_u, "username", None) or "").strip().lstrip("@").lower()
                    _u_fn = " ".join(p for p in (getattr(_u, "first_name", None), getattr(_u, "last_name", None)) if p).strip()
                    db_record_chat_activity_user(_cid, int(_u.id), _u_un, _u_fn)
            for _ent in (getattr(msg_obj, "entities", None) or getattr(msg_obj, "caption_entities", None) or []):
                if getattr(_ent, "type", None) == "text_mention" and getattr(_ent, "user", None):
                    _eu = _ent.user
                    if not getattr(_eu, "is_bot", False) and getattr(_eu, "id", None):
                        _eu_un = (getattr(_eu, "username", None) or "").strip().lstrip("@").lower()
                        _eu_fn = " ".join(p for p in (getattr(_eu, "first_name", None), getattr(_eu, "last_name", None)) if p).strip()
                        db_record_chat_activity_user(_cid, int(_eu.id), _eu_un, _eu_fn)
        if update.effective_chat.type in (ChatType.GROUP, ChatType.SUPERGROUP):
            is_cmd, q_id, q_uname, fwd_name, raw_q, val_err = _extract_group_check_command(msg_obj)
            if is_cmd and update.effective_user:
                await perform_scam_check_and_reply(
                    update,
                    context,
                    q_id=q_id,
                    q_uname=q_uname,
                    fwd_name=fwd_name,
                    raw_query=raw_q,
                    validation_error=val_err,
                    in_group=True,
                )
                return

            # Пассивный антискам-мониторинг в группах:
            # 1) На вход участников (new_chat_members) и на чистых/гарантов - полная тишина
            # 2) Как только подтверждённый скамер пишет сообщение - мгновенный ответ-предупреждение
            is_join_or_leave = bool(
                getattr(msg_obj, "new_chat_members", None)
                or getattr(msg_obj, "left_chat_member", None)
            )
            sender = msg_obj.from_user
            if (
                not is_join_or_leave
                and sender
                and not getattr(sender, "is_bot", False)
                and not getattr(msg_obj, "sender_chat", None)
                and int(sender.id) not in (777000, 1087968824, 136817688)
            ):
                sender_uname = (getattr(sender, "username", None) or "").strip().lstrip("@").lower()
                scam_row = db_find_scammer(user_id=int(sender.id), username=sender_uname)
                scam_etype = ((scam_row["entry_type"] if "entry_type" in scam_row.keys() else "") or "scammer") if scam_row else ""
                if scam_row and scam_etype == "scammer":
                    s_name = " ".join(
                        p for p in (getattr(sender, "first_name", None), getattr(sender, "last_name", None)) if p
                    ).strip() or scam_row["full_name"] or (f"@{sender_uname}" if sender_uname else f"ID {sender.id}")
                    stored_old_un = (scam_row["username"] or "").strip().lstrip("@").lower()
                    stored_extras = _parse_extra_usernames(scam_row["extra_usernames"])
                    eff_uname = sender_uname or stored_old_un
                    merged_extras = _merge_username_aliases(
                        eff_uname,
                        stored_extras,
                        stored_old_un if stored_old_un and stored_old_un != eff_uname else "",
                    )
                    if (
                        not scam_row["user_id"]
                        or (sender_uname and sender_uname != stored_old_un)
                        or (_serialize_extra_usernames(merged_extras) != _serialize_extra_usernames(stored_extras))
                    ):
                        try:
                            db_add_or_update_scammer(
                                user_id=int(sender.id),
                                username=eff_uname,
                                full_name=s_name,
                                reason=scam_row["reason"],
                                proof=scam_row["proof"],
                                damage=scam_row["damage"],
                                added_by=scam_row["added_by"],
                                extra_usernames=merged_extras,
                                proof_url=scam_row["proof_url"] or "",
                                proof_media_json=(
                                    scam_row["proof_media_json"]
                                    if "proof_media_json" in scam_row.keys()
                                    else "[]"
                                ) or "[]",
                                preserve_added_at=True,
                            )
                        except Exception:
                            pass

                    proof_url = (scam_row["proof_url"] or "").strip()
                    media_json_raw = (
                        scam_row["proof_media_json"]
                        if "proof_media_json" in scam_row.keys()
                        else "[]"
                    )
                    media_items = _parse_media_json(media_json_raw)
                    if proof_url:
                        proof_line = f'<a href="{esc_attr(proof_url)}">Открыть пост с пруфами</a>'
                    elif media_items:
                        proof_line = f"<code>{len(media_items)}</code> <i>медиафайлов (кнопка ниже)</i>"
                    elif scam_row["proof"]:
                        proof_line = f"{esc(clip_text(scam_row['proof'], 110))}"
                    else:
                        proof_line = "<i>Пруфы указаны в карточке бота</i>"

                    usernames_html = format_usernames_html(eff_uname, merged_extras)
                    perm_links_html = format_permanent_links_html(int(sender.id), eff_uname, merged_extras)
                    warn_text = (
                        f"{EMOJI['siren']} <b><u>ОСТОРОЖНО: В ЧАТЕ СКАМЕР!</u></b>  •  <code>#{scam_row['id']}</code>\n\n"
                        + quote_block(
                            f"{EMOJI['search']} <b>Профиль:</b>  <b>{esc(clip_text(s_name, 70))}</b>\n"
                            f"{EMOJI['eyes']} <b>Юзернеймы:</b>  {usernames_html}\n"
                            f"{EMOJI['chart']} <b>Telegram ID:</b>  <code>{int(sender.id)}</code>\n"
                            f"{EMOJI['lock']} <b>Вечные ссылки:</b>  {perm_links_html}"
                        )
                        + "\n\n"
                        + quote_block(
                            f"{EMOJI['no_entry']} <b>Причина:</b>  <i>{esc(clip_text(scam_row['reason'], 220))}</i>\n"
                            f"{EMOJI['fire']} <b>Ущерб:</b>  <code>{esc(clip_text(scam_row['damage'] or 'Не указан', 80))}</code>\n"
                            f"{EMOJI['eyes']} <b>Пруфы:</b>  {proof_line}"
                        )
                        + f"\n\n{EMOJI['warn']} <i>Не переводите средства и не проводите сделки с этим пользователем без проверки!</i>"
                    )
                    warn_kb = build_scammer_kb(
                        scam_row["id"],
                        proof_url=proof_url,
                        is_admin=False,
                        proof_media_count=len(media_items),
                        in_group=True,
                        user_id=int(sender.id),
                        username=eff_uname,
                    )
                    try:
                        await safe_reply_text(msg_obj, warn_text, reply_markup=warn_kb)
                    except Exception:
                        pass
        return
    if not update.effective_user:
        return
    user = update.effective_user

    if not db_has_accepted_terms(user.id):
        await send_welcome_terms_prompt(update.message, user.id, full_mode=False)
        return

    raw_text = (update.message.text or update.message.caption or "").strip()
    if raw_text.lower() in ("отмена", "❌ отмена", "назад", "отменить"):
        context.user_data.pop("_awaiting_user_search", None)
        try:
            rm_msg = await update.message.reply_text(
                f"{EMOJI['cross']} Поиск пользователя отменён.",
                reply_markup=ReplyKeyboardRemove(),
            )
            await asyncio.sleep(0.25)
            await rm_msg.delete()
        except Exception:
            pass
        await send_main_menu_photo(update.message, user.id)
        return

    # Если в ЛС тоже написали «проверить @username» или «чек @username» - отсекаем префикс команды
    is_prefix_cmd, g_id, g_uname, g_fname, g_raw, g_err = _extract_group_check_command(msg_obj)
    if is_prefix_cmd and g_err != "__EMPTY_GROUP_CHECK__":
        await perform_scam_check_and_reply(
            update,
            context,
            q_id=g_id,
            q_uname=g_uname,
            fwd_name=g_fname,
            raw_query=g_raw,
            validation_error=g_err,
        )
        return

    q_id, q_uname, fwd_name, val_err = extract_target_from_message(update.message)
    await perform_scam_check_and_reply(
        update,
        context,
        q_id=q_id,
        q_uname=q_uname,
        fwd_name=fwd_name,
        raw_query=raw_text,
        validation_error=val_err,
    )


# =====================================================================
# ПОЛЬЗОВАТЕЛЬСКАЯ ЖАЛОБА НА СКАМЕРА (СОЗДАНИЕ, РЕДАКТИРОВАНИЕ, ОТПРАВКА)
# =====================================================================
def build_report_preview_text(data: Dict[str, Any]) -> str:
    t_id = data.get("rep_target_id")
    t_uname = (data.get("rep_target_uname", "") or "").strip().lstrip("@")
    t_name = data.get("rep_target_name", "")
    desc = data.get("rep_desc", "")
    media_list: List[Dict[str, str]] = data.get("rep_media", [])

    photos_cnt = sum(1 for m in media_list if m.get("type") == "photo")
    videos_cnt = sum(1 for m in media_list if m.get("type") == "video")

    uname_html = f"<code>@{esc(t_uname)}</code>" if t_uname else "<i>Не указан</i>"
    id_html = f"<code>{t_id}</code>" if t_id else "<i>Скрыт</i>"
    links_html = format_permanent_links_html(t_id, t_uname)

    target_quote = quote_block(
        f"{EMOJI['search']} <b>Нарушитель:</b> <b>{esc(t_name or f'@{t_uname}' or f'ID {t_id}')}</b>\n"
        f"• <b>Юзернейм:</b> {uname_html}\n"
        f"• <b>Telegram ID:</b> {id_html}\n"
        f"• <b>Ссылки:</b> {links_html}"
    )
    desc_quote = quote_block(
        f"{EMOJI['no_entry']} <b>Описание ситуации:</b>\n<i>{esc(clip_text(desc, 1200))}</i>",
        expandable=len(desc) > 220,
    )
    media_quote = quote_block(
        f"{EMOJI['eyes']} <b>Прикреплённые доказательства:</b>\n"
        f"• Фото / скриншоты: <code>{photos_cnt}</code>\n"
        f"• Видеозаписи: <code>{videos_cnt}</code>"
    )

    return (
        f"{EMOJI['siren']} <b><u>АНКЕТА ЖАЛОБЫ НА СКАМЕРА</u></b>\n\n"
        f"{target_quote}\n\n"
        f"{desc_quote}\n\n"
        f"{media_quote}\n\n"
        f"<i>Если вы хотите занести всю скам-тиму, то укажите, пожалуйста, в описании ситуации "
        f"ссылку-приглашение или саму ссылку на скам-тиму, чтобы мы смогли зайти и полностью занести чат.</i>\n\n"
        f"<i>Проверьте данные и нажмите «Отправить заявку» ниже:</i>"
    )


def get_report_preview_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            make_btn("Отправить заявку", callback_data="rep_submit", style="success", emoji_key="check"),
        ],
        [
            make_btn("Изм. юзернейм", callback_data="rep_edit_target", emoji_key="search"),
            make_btn("Изм. описание", callback_data="rep_edit_desc", emoji_key="gear"),
        ],
        [
            make_btn("Изм. доказательства", callback_data="rep_edit_media", emoji_key="eyes"),
            make_btn("Отменить", callback_data="fsm_cancel", style="danger", emoji_key="cross"),
        ],
    ])


def get_report_media_step_kb(has_media: bool = False) -> InlineKeyboardMarkup:
    next_label = "Далее (к анкете)" if has_media else "Далее без медиа"
    return InlineKeyboardMarkup([
        [make_btn(next_label, callback_data="rep_media_done", style="success", emoji_key="check")],
        [make_btn("Отмена", callback_data="fsm_cancel", style="danger", emoji_key="cross")],
    ])


SCAM_TEAM_HINT_HTML = (
    "Если вы хотите занести всю скам-тиму, то укажите, пожалуйста, в описании ситуации "
    "ссылку-приглашение или саму ссылку на скам-тиму, чтобы мы смогли зайти и полностью занести чат."
)


def _build_report_type_choice_view() -> Tuple[str, InlineKeyboardMarkup]:
    text = (
        f"{EMOJI['siren']} <b><u>ЗАНЕСТИ СКАМЕРА</u></b>\n\n"
        + quote_block(
            f"Выберите, что именно вы хотите занести в базу:\n\n"
            f"• <b>Занести обычного человека</b> - жалоба на конкретного мошенника (рассматривают модераторы и админы).\n"
            f"• <b>Занести чат (скам-тиму)</b> - жалоба на весь чат / скам-тиму со ссылкой и скриншотами "
            f"(отправляется только главным администраторам)."
        )
    )
    kb = InlineKeyboardMarkup([
        [make_btn("Занести обычного человека", callback_data="report_user_start", style="danger", emoji_key="siren")],
        [make_btn("Занести чат (скам-тиму)", callback_data="report_chat_start", style="primary", emoji_key="eyes")],
        [make_btn("Главное меню", callback_data="main_home", emoji_key="gear")],
    ])
    return text, kb


async def report_start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return ConversationHandler.END
    user = update.effective_user
    if not db_has_accepted_terms(user.id):
        await send_welcome_terms_prompt(update.message, user.id, full_mode=False)
        return ConversationHandler.END

    context.user_data.pop("_awaiting_user_search", None)
    txt, kb = _build_report_type_choice_view()
    await safe_reply_text(update.message, txt, reply_markup=kb)
    return ConversationHandler.END


async def report_start_cb(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not query or not update.effective_user:
        return ConversationHandler.END

    if not db_has_accepted_terms(update.effective_user.id):
        await query.answer("Сначала примите условия пользования", show_alert=True)
        if query.message:
            await send_welcome_terms_prompt(query.message, update.effective_user.id, full_mode=False)
        return ConversationHandler.END

    await query.answer()
    txt, kb = _build_report_type_choice_view()
    await safe_edit_text(query, txt, reply_markup=kb)
    return ConversationHandler.END


async def report_user_start_cb(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not query or not update.effective_user:
        return ConversationHandler.END

    if not db_has_accepted_terms(update.effective_user.id):
        await query.answer("Сначала примите условия пользования", show_alert=True)
        if query.message:
            await send_welcome_terms_prompt(query.message, update.effective_user.id, full_mode=False)
        return ConversationHandler.END

    await query.answer()
    context.user_data.clear()
    context.user_data["rep_media"] = []

    is_priv = bool(
        (update.effective_chat and update.effective_chat.type == ChatType.PRIVATE)
        or (query.message and getattr(getattr(query.message, "chat", None), "type", None) == ChatType.PRIVATE)
    )
    text = (
        f"{EMOJI['siren']} <b><u>ЗАНЕСТИ ОБЫЧНОГО ЧЕЛОВЕКА</u></b>\n\n"
        + quote_block(
            f"<b>Шаг 1 из 3:</b> Отправьте <code>@username</code> нарушителя, его <b>Telegram ID</b> "
            f"или перешлите его личное сообщение.\n\n"
            + (
                f"{EMOJI['crown']} <i>Также можно нажать «Выбрать пользователя» ниже - бот сразу получит точный Telegram ID.</i>\n\n"
                if is_priv
                else ""
            )
            + f"{EMOJI['warn']} <i>{SCAM_TEAM_HINT_HTML}</i>\n\n"
            + f"<i>Группы, каналы, боты и несуществующие аккаунты отклоняются автоматически.</i>"
        )
    )
    await safe_reply_text(
        query.message,
        text,
        reply_markup=build_select_user_reply_kb() if is_priv else get_cancel_fsm_kb(),
    )
    return REP_WAIT_TARGET


async def report_chat_start_cb(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not query or not update.effective_user:
        return ConversationHandler.END

    if not db_has_accepted_terms(update.effective_user.id):
        await query.answer("Сначала примите условия пользования", show_alert=True)
        if query.message:
            await send_welcome_terms_prompt(query.message, update.effective_user.id, full_mode=False)
        return ConversationHandler.END

    await query.answer()
    context.user_data.clear()
    context.user_data["rep_chat_media"] = []

    text = (
        f"{EMOJI['siren']} <b><u>ЗАНЕСТИ ЧАТ (СКАМ-ТИМУ)</u></b>\n\n"
        + quote_block(
            f"<b>Шаг 1 из 3:</b> Отправьте <b>ссылку-приглашение</b> или <b>@username</b> чата / скам-тимы "
            f"(например: <code>https://t.me/+...</code> или <code>@scamchat</code>).\n\n"
            f"<i>Эта заявка будет отправлена напрямую главным администраторам.</i>"
        )
    )
    await safe_reply_text(query.message, text, reply_markup=get_cancel_fsm_kb())
    return REP_CHAT_WAIT_LINK


async def rep_chat_link_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message:
        return REP_CHAT_WAIT_LINK
    raw = (update.message.text or update.message.caption or "").strip()
    if len(raw) < 4 or not re.search(r"(?:t\.me/|https?://|tg://|@[A-Za-z0-9_]{3,}|-100\d{5,})", raw, re.IGNORECASE):
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} <b>Укажите корректную ссылку или @username чата:</b>\n"
            + quote_block("Например: <code>https://t.me/+AbCdEfGh</code>, <code>https://t.me/chatname</code> или <code>@chatname</code>."),
            reply_markup=get_cancel_fsm_kb(),
        )
        return REP_CHAT_WAIT_LINK

    context.user_data["rep_chat_link"] = raw[:300]
    context.user_data["rep_chat_media"] = []
    context.user_data.pop("_rep_chat_media_status_mid", None)

    kb = InlineKeyboardMarkup([
        [make_btn("Далее (к причине)", callback_data="rep_chat_media_done", style="success", emoji_key="check")],
        [make_btn("Отмена", callback_data="fsm_cancel", style="danger", emoji_key="cross")],
    ])
    sent = await safe_reply_text(
        update.message,
        f"{EMOJI['eyes']} <b><u>Шаг 2 из 3: Прикрепите доказательства</u></b>\n\n"
        + quote_block(
            f"• <b>Ссылка на чат:</b>  <code>{esc(clip_text(raw, 120))}</code>\n\n"
            f"Отправьте <b>скриншоты или видео</b> доказательств того, что это скам-тима.\n"
            f"<i>Советуем обязательно прикрепить скриншот самого профиля/описания группы и переписки.</i>"
        ),
        reply_markup=kb,
    )
    if sent:
        context.user_data["_rep_chat_media_status_mid"] = sent.message_id
    return REP_CHAT_WAIT_MEDIA


async def rep_chat_media_collect_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message:
        return REP_CHAT_WAIT_MEDIA
    media_list: List[Dict[str, str]] = context.user_data.setdefault("rep_chat_media", [])
    if len(media_list) >= MAX_REPORT_MEDIA:
        kb = InlineKeyboardMarkup([
            [make_btn("Далее (к причине)", callback_data="rep_chat_media_done", style="success", emoji_key="check")],
            [make_btn("Отмена", callback_data="fsm_cancel", style="danger", emoji_key="cross")],
        ])
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Достигнут лимит вложений (<code>{MAX_REPORT_MEDIA}</code>). Нажмите «Далее (к причине)»:",
            reply_markup=kb,
        )
        return REP_CHAT_WAIT_MEDIA

    added = False
    if update.message.photo:
        media_list.append({"type": "photo", "file_id": update.message.photo[-1].file_id})
        added = True
    elif update.message.video:
        media_list.append({"type": "video", "file_id": update.message.video.file_id})
        added = True
    elif update.message.document:
        mime = (update.message.document.mime_type or "").lower()
        if mime.startswith("image/"):
            media_list.append({"type": "photo", "file_id": update.message.document.file_id})
            added = True
        elif mime.startswith("video/"):
            media_list.append({"type": "video", "file_id": update.message.document.file_id})
            added = True

    kb = InlineKeyboardMarkup([
        [make_btn("Далее (к причине)", callback_data="rep_chat_media_done", style="success", emoji_key="check")],
        [make_btn("Отмена", callback_data="fsm_cancel", style="danger", emoji_key="cross")],
    ])
    if added:
        status_mid = context.user_data.get("_rep_chat_media_status_mid")
        msg_txt = (
            f"{EMOJI['check']} <b><u>Пруфы прикреплены</u></b>\n\n"
            + quote_block(
                f"• Загружено файлов: <code>{len(media_list)}/{MAX_REPORT_MEDIA}</code>\n"
                f"<i>Можно добавить ещё скриншоты/видео или нажать «Далее (к причине)».</i>"
            )
        )
        if status_mid and update.effective_chat:
            try:
                await context.bot.edit_message_text(
                    chat_id=update.effective_chat.id,
                    message_id=int(status_mid),
                    text=msg_txt,
                    reply_markup=kb,
                )
                return REP_CHAT_WAIT_MEDIA
            except Exception:
                pass
        sent = await safe_reply_text(update.message, msg_txt, reply_markup=kb)
        if sent:
            context.user_data["_rep_chat_media_status_mid"] = sent.message_id
        return REP_CHAT_WAIT_MEDIA

    await safe_reply_text(
        update.message,
        f"{EMOJI['warn']} Отправьте скриншот (фото) или видео, либо нажмите «Далее (к причине)»:",
        reply_markup=kb,
    )
    return REP_CHAT_WAIT_MEDIA


async def rep_chat_media_done_cb(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not query:
        return REP_CHAT_WAIT_MEDIA
    await query.answer()
    context.user_data.pop("_rep_chat_media_status_mid", None)
    await safe_reply_text(
        query.message,
        f"{EMOJI['no_entry']} <b><u>Шаг 3 из 3: Причина занесения чата</u></b>\n\n"
        + quote_block(
            "Укажите причину занесения этого чата / скам-тимы (например: <code>скам тима</code> или описание схемы обмана):"
        ),
        reply_markup=get_cancel_fsm_kb(),
    )
    return REP_CHAT_WAIT_REASON


async def rep_chat_reason_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.message.text or not update.effective_user:
        return REP_CHAT_WAIT_REASON
    reason = update.message.text.strip()
    if len(reason) < 3:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Слишком короткая причина. Напишите хотя бы 3 символа:",
            reply_markup=get_cancel_fsm_kb(),
        )
        return REP_CHAT_WAIT_REASON

    user = update.effective_user
    rep_name = " ".join(p for p in (user.first_name, user.last_name) if p).strip() or f"ID {user.id}"
    chat_link = (context.user_data.get("rep_chat_link") or "").strip()
    media_list: List[Dict[str, str]] = context.user_data.get("rep_chat_media") or []

    report_id = db_create_scam_report(
        reporter_id=user.id,
        reporter_username=user.username or "",
        reporter_name=rep_name,
        target_id=None,
        target_username=chat_link[:180],
        target_name=f"Скам-чат: {clip_text(chat_link, 50)}",
        description=reason[:1500],
        media_items=media_list,
        report_kind="chat",
        is_volunteer_report=0,
        escalation_stage="admins",
    )

    delivered = False
    tried_list: List[int] = []
    for cand_adm in list(ADMIN_IDS):
        tried_list.append(cand_adm)
        if await dispatch_report_to_admin(
            context.bot,
            report_id,
            cand_adm,
            stage="admins",
            tried_reviewers=list(tried_list),
        ):
            delivered = True
            break

    context.user_data.clear()
    await safe_reply_text(
        update.message,
        f"{EMOJI['check']} <b><u>Заявка #{report_id} на занос чата отправлена!</u></b>\n\n"
        + quote_block(
            f"{EMOJI['shield']} Ваша заявка отправлена <b>напрямую главным администраторам</b>"
            + ("." if delivered else " (в очереди обработки).")
        ),
        reply_markup=InlineKeyboardMarkup([[make_btn("Главное меню", callback_data="main_home", emoji_key="gear")]]),
    )
    return ConversationHandler.END


async def report_prefill_cb(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not query or not update.effective_user:
        return ConversationHandler.END

    if not db_has_accepted_terms(update.effective_user.id):
        await query.answer("Сначала примите условия пользования", show_alert=True)
        if query.message:
            await send_welcome_terms_prompt(query.message, update.effective_user.id, full_mode=False)
        return ConversationHandler.END

    data = query.data or ""
    target_key = data.split(":", 1)[1] if ":" in data else ""
    q_id: Optional[int] = None
    q_uname: str = ""
    if target_key.startswith("id:"):
        try:
            q_id = int(target_key[3:])
        except ValueError:
            q_id = None
    elif target_key.startswith("un:"):
        q_uname = target_key[3:].strip().lstrip("@")

    if not q_id and not q_uname:
        return await report_user_start_cb(update, context)

    await query.answer("Открываю форму жалобы...")
    is_valid, _, tg_id, tg_uname, _, tg_name, _ = await validate_and_resolve_user(
        context.bot, q_id, q_uname
    )
    known_rep = db_lookup_known_identity(user_id=tg_id or q_id, username=tg_uname or q_uname)
    guar_row = db_find_guarantor(user_id=tg_id or q_id, username=tg_uname or q_uname)

    final_id = tg_id or known_rep["user_id"] or q_id
    final_uname = (tg_uname or known_rep["username"] or q_uname or "").lstrip("@")
    final_name = (
        tg_name
        or known_rep["full_name"]
        or (guar_row["full_name"] if guar_row and guar_row["full_name"] else "")
        or (f"@{final_uname}" if final_uname else f"ID {final_id}")
    )

    if not is_valid and not final_id and not final_uname:
        return await report_user_start_cb(update, context)

    context.user_data.clear()
    context.user_data["rep_media"] = []
    context.user_data["rep_target_id"] = final_id
    context.user_data["rep_target_uname"] = final_uname
    context.user_data["rep_target_name"] = final_name

    uname_disp = f"@{final_uname}" if final_uname else f"ID {final_id}"
    await safe_reply_text(
        query.message,
        f"{EMOJI['siren']} <b><u>ПОДАЧА ЖАЛОБЫ НА СКАМЕРА</u></b>\n\n"
        f"{EMOJI['check']} <b>Нарушитель:</b> <b>{esc(final_name)}</b> (<code>{esc(uname_disp)}</code>)\n\n"
        + quote_block(
            f"<b>Шаг 2 из 3:</b> Подробно <b>опишите ситуацию</b> - как произошёл обман, "
            f"условия сделки и сумму ущерба:\n\n"
            f"{EMOJI['warn']} <i>{SCAM_TEAM_HINT_HTML}</i>"
        ),
        reply_markup=get_cancel_fsm_kb(),
    )
    return REP_WAIT_DESC


async def _dismiss_reply_keyboard(message, text_hint: str = "...") -> None:
    try:
        tmp = await message.reply_text(text_hint, reply_markup=ReplyKeyboardRemove())
        await tmp.delete()
    except Exception:
        pass


async def report_target_input(update: Update, context: ContextTypes.DEFAULT_TYPE, is_editing: bool = False) -> int:
    if not update.message:
        return REP_EDIT_TARGET if is_editing else REP_WAIT_TARGET

    raw_txt = (update.message.text or update.message.caption or "").strip()
    if raw_txt.lower() in ("отмена", "❌ отмена", "назад", "отменить") and not getattr(update.message, "users_shared", None) and not getattr(update.message, "user_shared", None):
        await _dismiss_reply_keyboard(update.message, f"{EMOJI['cross']} Отмена...")
        context.user_data.clear()
        await safe_reply_text(
            update.message,
            f"{EMOJI['cross']} <b>Подача жалобы отменена.</b>",
            reply_markup=InlineKeyboardMarkup([[make_btn("Главное меню", callback_data="main_home", emoji_key="gear")]]),
        )
        return ConversationHandler.END

    q_id, q_uname, fwd_name, val_err = extract_target_from_message(update.message)
    if val_err:
        await safe_reply_text(
            update.message,
            f"{EMOJI['no_entry']} <b><u>Ошибка проверки</u></b>\n\n"
            + quote_block(f"{esc(val_err)}\n\n<i>Укажите личный</i> <code>@username</code> <i>или</i> <b>ID</b>:"),
            reply_markup=get_cancel_fsm_kb(),
        )
        return REP_EDIT_TARGET if is_editing else REP_WAIT_TARGET

    if not q_id and not q_uname:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} <b><u>Не удалось распознать пользователя</u></b>\n\n"
            + quote_block("<i>Напишите корректный</i> <code>@username</code> <i>или числовой</i> <b>ID</b>:"),
            reply_markup=get_cancel_fsm_kb(),
        )
        return REP_EDIT_TARGET if is_editing else REP_WAIT_TARGET

    wait_msg = await update.message.reply_text(
        f"{EMOJI['search']} <i>Проверяю существование пользователя...</i>",
        reply_markup=ReplyKeyboardRemove(),
    )
    is_valid, err_text, tg_id, tg_uname, _, tg_name, _ = await validate_and_resolve_user(
        context.bot, q_id, q_uname
    )
    try:
        await wait_msg.delete()
    except Exception:
        pass

    if not is_valid:
        await safe_reply_text(
            update.message,
            f"{EMOJI['no_entry']} <b><u>Пользователь не найден</u></b>\n\n"
            + quote_block(f"{err_text}\n\n<i>Попробуйте ввести другой</i> <code>@username</code> <i>или</i> <b>ID</b>:"),
            reply_markup=get_cancel_fsm_kb(),
        )
        return REP_EDIT_TARGET if is_editing else REP_WAIT_TARGET

    final_id = tg_id or q_id
    final_uname = tg_uname or q_uname
    final_name = tg_name or fwd_name or (f"@{final_uname}" if final_uname else f"ID {final_id}")

    context.user_data["rep_target_id"] = final_id
    context.user_data["rep_target_uname"] = final_uname
    context.user_data["rep_target_name"] = final_name

    if is_editing:
        await safe_reply_text(
            update.message,
            build_report_preview_text(context.user_data),
            reply_markup=get_report_preview_kb(),
        )
        return REP_PREVIEW

    await safe_reply_text(
        update.message,
        f"{EMOJI['check']} <b>Пользователь подтверждён:</b> <b>{esc(final_name)}</b> "
        f"(<code>@{esc(final_uname or 'без_юзернейма')}</code>)\n\n"
        + quote_block(
            f"<b>Шаг 2 из 3:</b> Подробно <b>опишите ситуацию</b> - как произошёл обман, "
            f"условия сделки и сумму ущерба:\n\n"
            f"{EMOJI['warn']} <i>{SCAM_TEAM_HINT_HTML}</i>"
        ),
        reply_markup=get_cancel_fsm_kb(),
    )
    return REP_WAIT_DESC


async def rep_target_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await report_target_input(update, context, is_editing=False)


async def rep_edit_target_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await report_target_input(update, context, is_editing=True)


async def rep_desc_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.message.text:
        return REP_WAIT_DESC

    desc = update.message.text.strip()
    if len(desc) < 10:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} <b>Слишком короткое описание.</b>\n"
            + quote_block(
                f"<i>Расскажите подробнее о ситуации (минимум 10 символов):</i>\n\n"
                f"<i>{SCAM_TEAM_HINT_HTML}</i>"
            ),
            reply_markup=get_cancel_fsm_kb(),
        )
        return REP_WAIT_DESC

    context.user_data["rep_desc"] = desc[:1500]
    context.user_data["rep_media"] = []
    context.user_data.pop("_rep_media_status_msg_id", None)

    sent = await safe_reply_text(
        update.message,
        f"{EMOJI['eyes']} <b><u>Шаг 3 из 3: Прикрепите доказательства</u></b>\n\n"
        + quote_block(
            f"Советуем скинуть <b>видео или скриншоты переписки</b>, подтверждающие факт мошенничества "
            f"(можно прислать сразу <b>альбомом</b> или по очереди до {MAX_REPORT_MEDIA} файлов).\n\n"
            f"{EMOJI['warn']} <i>{SCAM_TEAM_HINT_HTML}</i>\n\n"
            f"<i>Когда закончите - нажмите кнопку «Далее» ниже:</i>"
        ),
        reply_markup=get_report_media_step_kb(has_media=False),
    )
    if sent:
        context.user_data["_rep_media_status_msg_id"] = sent.message_id
    return REP_WAIT_MEDIA


async def rep_edit_desc_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.message.text:
        return REP_EDIT_DESC

    desc = update.message.text.strip()
    if len(desc) < 10:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Описание слишком короткое. Напишите подробнее (от 10 символов):",
            reply_markup=get_cancel_fsm_kb(),
        )
        return REP_EDIT_DESC

    context.user_data["rep_desc"] = desc[:1500]
    await safe_reply_text(
        update.message,
        build_report_preview_text(context.user_data),
        reply_markup=get_report_preview_kb(),
    )
    return REP_PREVIEW


async def _update_media_collect_status(update: Update, context: ContextTypes.DEFAULT_TYPE, media_list: List[Dict[str, str]]) -> None:
    photos_cnt = sum(1 for m in media_list if m.get("type") == "photo")
    videos_cnt = sum(1 for m in media_list if m.get("type") == "video")
    text = (
        f"{EMOJI['check']} <b><u>Доказательства прикреплены</u></b>\n\n"
        + quote_block(
            f"• Фото / скриншоты: <code>{photos_cnt}</code>\n"
            f"• Видео: <code>{videos_cnt}</code>\n"
            f"• Всего файлов: <code>{len(media_list)}/{MAX_REPORT_MEDIA}</code>"
        )
        + "\n\n<i>Можете докинуть ещё файлы или нажать «Далее (к анкете)» (при отправке админам все фото придут вместе альбомом):</i>"
    )
    kb = get_report_media_step_kb(has_media=True)
    status_mid = context.user_data.get("_rep_media_status_msg_id")

    if status_mid and update.effective_chat:
        try:
            await context.bot.edit_message_text(
                chat_id=update.effective_chat.id,
                message_id=int(status_mid),
                text=text,
                reply_markup=kb,
            )
            return
        except BadRequest as e:
            err = str(e).lower()
            if "message is not modified" in err:
                return
            if "emoji" in err or "icon" in err:
                try:
                    await context.bot.edit_message_text(
                        chat_id=update.effective_chat.id,
                        message_id=int(status_mid),
                        text=text,
                        reply_markup=rebuild_markup_without_icons(kb),
                    )
                    return
                except Exception:
                    pass
        except Exception:
            pass

    sent = await safe_reply_text(update.message, text, reply_markup=kb)
    if sent:
        context.user_data["_rep_media_status_msg_id"] = sent.message_id


async def rep_media_collect_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message:
        return REP_WAIT_MEDIA

    media_list: List[Dict[str, str]] = context.user_data.setdefault("rep_media", [])

    if len(media_list) >= MAX_REPORT_MEDIA:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Достигнут лимит вложений (<code>{MAX_REPORT_MEDIA}</code>). Нажмите «Далее (к анкете)»:",
            reply_markup=get_report_media_step_kb(has_media=True),
        )
        return REP_WAIT_MEDIA

    added = False
    if update.message.photo:
        media_list.append({"type": "photo", "file_id": update.message.photo[-1].file_id})
        added = True
    elif update.message.video:
        media_list.append({"type": "video", "file_id": update.message.video.file_id})
        added = True
    elif update.message.document:
        mime = (update.message.document.mime_type or "").lower()
        if mime.startswith("image/"):
            media_list.append({"type": "photo", "file_id": update.message.document.file_id})
            added = True
        elif mime.startswith("video/"):
            media_list.append({"type": "video", "file_id": update.message.document.file_id})
            added = True

    if added:
        await _update_media_collect_status(update, context, media_list)
        return REP_WAIT_MEDIA

    await safe_reply_text(
        update.message,
        f"{EMOJI['warn']} Отправьте <b>скриншот (фото)</b> или <b>видео</b> переписки, либо нажмите <b>«Далее»</b>:",
        reply_markup=get_report_media_step_kb(has_media=bool(media_list)),
    )
    return REP_WAIT_MEDIA


async def rep_preview_actions_cb(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not query or not update.effective_user:
        return ConversationHandler.END
    data = query.data or ""
    await query.answer()

    if data == "rep_media_done":
        context.user_data.pop("_rep_media_status_msg_id", None)
        await safe_reply_text(
            query.message,
            build_report_preview_text(context.user_data),
            reply_markup=get_report_preview_kb(),
        )
        return REP_PREVIEW

    if data == "rep_edit_target":
        await safe_reply_text(
            query.message,
            f"{EMOJI['search']} <b>Редактирование нарушителя</b>\n\n"
            + quote_block("<i>Введите новый</i> <code>@username</code> <i>или</i> <b>Telegram ID</b>:"),
            reply_markup=get_cancel_fsm_kb(),
        )
        return REP_EDIT_TARGET

    if data == "rep_edit_desc":
        await safe_reply_text(
            query.message,
            f"{EMOJI['gear']} <b>Редактирование описания</b>\n\n"
            + quote_block("<i>Введите новое описание ситуации:</i>"),
            reply_markup=get_cancel_fsm_kb(),
        )
        return REP_EDIT_DESC

    if data == "rep_edit_media":
        context.user_data["rep_media"] = []
        context.user_data.pop("_rep_media_status_msg_id", None)
        sent = await safe_reply_text(
            query.message,
            f"{EMOJI['eyes']} <b><u>Перезапись доказательств</u></b>\n\n"
            + quote_block(
                "Старые вложения очищены. Отправьте новые <b>скриншоты или видео переписки</b> "
                "(можно альбомом), затем нажмите <b>«Далее»</b>:"
            ),
            reply_markup=get_report_media_step_kb(has_media=False),
        )
        if sent:
            context.user_data["_rep_media_status_msg_id"] = sent.message_id
        return REP_WAIT_MEDIA

    if data == "rep_submit":
        user = update.effective_user
        rep_name = " ".join(p for p in (user.first_name, user.last_name) if p).strip() or f"ID {user.id}"
        target_id = context.user_data.get("rep_target_id")
        target_uname = context.user_data.get("rep_target_uname", "")
        target_name = context.user_data.get("rep_target_name", "")
        desc = context.user_data.get("rep_desc", "")
        media_list = context.user_data.get("rep_media", [])

        if query.message:
            await animate_status_steps(
                query.message,
                [
                    f"{EMOJI['clock']} <i>Проверяю данные заявки...</i>",
                    f"{EMOJI['eyes']} <i>Упаковываю доказательства...</i>",
                    f"{EMOJI['shield']} <i>Передаю жалобу дежурному модератору...</i>",
                ],
                delay=0.22,
            )

        vol_rec = db_get_volunteer(user.id)
        is_vol_rep = 1 if (vol_rec and int(vol_rec.get("is_banned") or 0) == 0) else 0

        report_id = db_create_scam_report(
            reporter_id=user.id,
            reporter_username=user.username or "",
            reporter_name=rep_name,
            target_id=target_id,
            target_username=target_uname,
            target_name=target_name,
            description=desc,
            media_items=media_list,
            report_kind="user",
            is_volunteer_report=is_vol_rep,
            escalation_stage="mods",
        )
        if is_vol_rep:
            db_record_volunteer_submit(user.id)
        await _notify_pro_report(context.bot, target_id, target_uname, report_id, user.id)

        # Новые жалобы сначала идут ТОЛЬКО модераторам; только если модераторов нет или никто не принял - к админам
        mods = db_get_moderator_ids()
        random.shuffle(mods)
        delivered = False
        tried_list: List[int] = []

        for cand_mod in mods:
            tried_list.append(cand_mod)
            if await dispatch_report_to_admin(
                context.bot,
                report_id,
                cand_mod,
                stage="mods",
                tried_reviewers=list(tried_list),
            ):
                delivered = True
                break

        if not delivered:
            admins = list(ADMIN_IDS)
            for cand_adm in admins:
                if cand_adm not in tried_list:
                    tried_list.append(cand_adm)
                if await dispatch_report_to_admin(
                    context.bot,
                    report_id,
                    cand_adm,
                    stage="admins",
                    tried_reviewers=list(tried_list),
                ):
                    delivered = True
                    break

        context.user_data.clear()
        status_note = (
            f"{EMOJI['shield']} Ваша жалоба передана на проверку дежурному модератору.\n"
            f"{EMOJI['clock']} Вы получите уведомление сразу после принятия решения."
            if delivered
            else f"{EMOJI['clock']} Жалоба поставлена в очередь модерации и скоро будет передана на рассмотрение."
        )
        await safe_edit_text(
            query,
            f"{EMOJI['check']} <b><u>Заявка #{report_id} отправлена!</u></b>\n\n"
            + quote_block(status_note),
            reply_markup=InlineKeyboardMarkup([
                [make_btn("Главное меню", callback_data="main_home", emoji_key="gear")],
            ]),
        )
        return ConversationHandler.END

    return REP_PREVIEW


# =====================================================================
# ОТПРАВКА ЗАЯВКИ АДМИНУ (МЕДИА ВМЕСТЕ) И КРУГОВАЯ РОТАЦИЯ КАЖДЫЙ ЧАС
# =====================================================================
def build_admin_report_kb(
    report_id: int,
    report_kind: str = "user",
    is_on_hold: bool = False,
) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = []
    if report_kind == "chat":
        rows.append([
            make_btn("Занести весь чат", callback_data=f"rep_adm_bulk_chat:{report_id}", style="danger", emoji_key="siren"),
        ])
        rows.append([
            make_btn("Отклонить", callback_data=f"rep_adm_reject:{report_id}", style="danger", emoji_key="cross"),
            make_btn("Откл. с причиной", callback_data=f"rep_adm_reject_reason:{report_id}", style="danger", emoji_key="no_entry"),
        ])
    else:
        rows.append([
            make_btn("Принять", callback_data=f"rep_adm_accept:{report_id}", style="success", emoji_key="check"),
            make_btn("Отклонить", callback_data=f"rep_adm_reject:{report_id}", style="danger", emoji_key="cross"),
        ])
        rows.append([
            make_btn("Отклонить с причиной", callback_data=f"rep_adm_reject_reason:{report_id}", style="danger", emoji_key="no_entry"),
        ])
        rows.append([
            make_btn("Чужая скам-база (Пред./Бан)", callback_data=f"rep_adm_reject_otherbase:{report_id}", style="danger", emoji_key="warn"),
        ])

    if is_on_hold:
        rows.append([
            make_btn("Продлить на 24 часа", callback_data=f"rep_adm_hold_extend:{report_id}", style="primary", emoji_key="clock"),
        ])
    else:
        rows.append([
            make_btn("Взять на рассмотрение", callback_data=f"rep_adm_hold:{report_id}", style="primary", emoji_key="clock"),
        ])
    return InlineKeyboardMarkup(rows)


async def delete_previous_admin_report_messages(bot, admin_id: Optional[int], msg_ids: List[int]) -> None:
    if not admin_id or not msg_ids:
        return
    for mid in msg_ids:
        try:
            await bot.delete_message(chat_id=int(admin_id), message_id=int(mid))
        except Exception:
            pass


async def dispatch_report_to_admin(
    bot,
    report_id: int,
    admin_id: int,
    stage: str = "mods",
    tried_reviewers: Optional[List[int]] = None,
) -> bool:
    """
    Отправляет заявку #report_id указанному проверяющему (обычные -> сначала модераторам, чат -> ТОЛЬКО админам):
    1) Все фото/видео доказательства отправляются ВМЕСТЕ (send_media_album_safe).
    2) Основная карточка заявки с кнопками Принять / Отклонить / Взять на рассмотрение.
    """
    report = db_get_scam_report(report_id)
    if not report or report["status"] not in ("pending", "on_hold"):
        return False

    r_kind = (report["report_kind"] if "report_kind" in report.keys() else "user") or "user"
    if r_kind == "chat" and int(admin_id) not in ADMIN_IDS:
        return False

    media_items = _parse_media_json(report["media_json"])
    t_uname_clean = (report["target_username"] or "").strip().lstrip("@")
    t_uname = f"@{t_uname_clean}" if t_uname_clean else "нет username"
    t_id_num = report["target_id"] if report["target_id"] else None
    t_id_disp = str(t_id_num) if t_id_num else "Скрыт (нет диалога с ботом)"
    t_links_html = format_permanent_links_html(t_id_num, t_uname_clean)
    t_links_lbl = "Вечные ссылки" if t_id_num else "Ссылки на профиль"
    rep_uname = f"@{report['reporter_username']}" if report["reporter_username"] else "нет username"
    is_vol_rep = int(report["is_volunteer_report"] or 0) == 1 if "is_volunteer_report" in report.keys() else False
    vol_badge = "\n• <b>Статус отправителя:</b> <code>Волонтёр</code>" if is_vol_rep else ""

    if r_kind == "chat":
        album_caption = (
            f"{EMOJI['eyes']} <b>Доказательства по скам-чату (Заявка #{report_id})</b> (<code>{len(media_items)}</code> файлов)\n"
            f"• <b>Чат / ссылка:</b> <code>{esc(clip_text(report['target_username'] or report['target_name'], 140))}</code>"
        )
    else:
        album_caption = (
            f"{EMOJI['eyes']} <b>Доказательства к заявке #{report_id}</b> (<code>{len(media_items)}</code> файлов)\n"
            f"<b>Нарушитель:</b> <b>{esc(clip_text(report['target_name'] or t_uname, 50))}</b>\n"
            f"• Юзернейм: <code>{esc(t_uname)}</code>  •  Telegram ID: <code>{esc(t_id_disp)}</code>\n"
            f"• {t_links_lbl}: {t_links_html}"
        )
    sent_msg_ids = await send_media_album_safe(
        bot,
        chat_id=admin_id,
        media_items=media_items,
        caption_prefix=album_caption,
    )

    if r_kind == "chat":
        suspect_quote = quote_block(
            f"{EMOJI['siren']} <b>Скам-тима (чат):</b>\n"
            f"• <b>Ссылка / @username:</b>  <code>{esc(clip_text(report['target_username'] or report['target_name'], 180))}</code>"
        )
        head_title = f"{EMOJI['siren']} <b><u>ЗАЯВКА НА ЗАНОС ЧАТА (СКАМ-ТИМЫ) #{report_id}</u></b>"
        timer_hint = "<i>(отправляется только главным администраторам)</i>"
    else:
        suspect_quote = quote_block(
            f"{EMOJI['search']} <b>Подозреваемый:</b> <b>{esc(report['target_name'])}</b>\n"
            f"• Юзернейм: <code>{esc(t_uname)}</code>\n"
            f"• Telegram ID: <code>{esc(t_id_disp)}</code>\n"
            f"• {t_links_lbl}: {t_links_html}"
        )
        head_title = f"{EMOJI['siren']} <b><u>НОВАЯ ЖАЛОБА НА СКАМЕРА #{report_id}</u></b>"
        timer_hint = (
            "<i>(если не принять за 10 мин - перейдёт следующему модератору или администратору)</i>"
            if stage == "mods"
            else "<i>(передано администрации после очереди модераторов)</i>"
        )

    reporter_quote = quote_block(
        f"{EMOJI['crown']} <b>Отправитель жалобы:</b> <b>{esc(report['reporter_name'])}</b>\n"
        f"• Юзернейм: <code>{esc(rep_uname)}</code>  •  ID: <code>{report['reporter_id']}</code>{vol_badge}"
    )
    desc_label = "Причина занесения чата:" if r_kind == "chat" else "Описание ситуации:"
    desc_quote = quote_block(
        f"{EMOJI['no_entry']} <b>{desc_label}</b>\n<i>{esc(clip_text(report['description'], 1500))}</i>",
        expandable=len(report["description"] or "") > 240,
    )

    text = (
        f"{head_title}\n\n"
        f"{suspect_quote}\n\n"
        f"{reporter_quote}\n\n"
        f"{desc_quote}\n\n"
        f"{EMOJI['eyes']} <b>Медиафайлов прикреплено:</b> <code>{len(media_items)}</code>\n"
        f"{EMOJI['clock']} <b>Таймер ответа:</b> <code>10 минут</code> {timer_hint}"
    )

    is_hold = bool(report["status"] == "on_hold")
    try:
        main_msg = await safe_send_message(
            bot,
            chat_id=admin_id,
            text=text,
            reply_markup=build_admin_report_kb(report_id, report_kind=r_kind, is_on_hold=is_hold),
        )
        if main_msg:
            sent_msg_ids.append(main_msg.message_id)
        db_update_report_assignment(
            report_id,
            admin_id,
            sent_msg_ids,
            escalation_stage=("admins" if r_kind == "chat" else stage),
            tried_reviewers=tried_reviewers,
        )
        return True
    except Exception as e:
        logger.error("Ошибка отправки заявки #%s проверяющему %s: %s", report_id, admin_id, e)
        await delete_previous_admin_report_messages(bot, admin_id, sent_msg_ids)
        return False


def pick_next_admin_round_robin(current_admin_id: Optional[int]) -> int:
    reviewers = get_all_reviewer_ids()
    if not reviewers:
        raise RuntimeError("Список проверяющих (ADMIN_IDS / moderators) пуст!")
    if len(reviewers) == 1:
        return reviewers[0]
    if current_admin_id in reviewers:
        idx = reviewers.index(current_admin_id)
        return reviewers[(idx + 1) % len(reviewers)]
    return random.choice(reviewers)


async def rotate_stale_reports_once(bot) -> None:
    for exp_ban in db_pop_expired_bans():
        try:
            await safe_send_message(
                bot,
                chat_id=int(exp_ban["user_id"]),
                text=(
                    f"{EMOJI['check']} <b><u>Блокировка снята</u></b>\n\n"
                    + quote_block("Срок вашей временной блокировки истёк. Доступ к боту полностью восстановлен!")
                ),
            )
        except Exception:
            pass

    now = time.time()
    pending = db_get_pending_reports()
    mods_all = db_get_moderator_ids()
    admins_all = list(ADMIN_IDS)

    for rep in pending:
        report_id = int(rep["id"])
        rep_status = (rep["status"] or "pending").strip()
        if rep_status == "on_hold":
            hold_until = float(rep["hold_until"] or 0) if "hold_until" in rep.keys() else 0.0
            if now < hold_until:
                continue
            db_release_expired_hold(report_id)

        exhausted = int(rep["escalation_exhausted"] or 0) if "escalation_exhausted" in rep.keys() else 0
        if exhausted == 1:
            continue

        if rep_status != "on_hold":
            assigned_at = float(rep["assigned_at"] or 0)
            if assigned_at > 0 and (now - assigned_at) < REPORT_ROTATION_SECONDS:
                continue

        old_admin = rep["assigned_admin_id"]
        r_kind = (rep["report_kind"] if "report_kind" in rep.keys() else "user") or "user"
        stage = "admins" if r_kind == "chat" else ((rep["escalation_stage"] if "escalation_stage" in rep.keys() else "mods") or "mods")
        try:
            old_msg_ids = json.loads(rep["admin_msg_ids_json"] or "[]")
        except Exception:
            old_msg_ids = []
        try:
            tried_list = [int(x) for x in json.loads((rep["tried_reviewers_json"] if "tried_reviewers_json" in rep.keys() else "[]") or "[]")]
        except Exception:
            tried_list = []
        if old_admin and int(old_admin) not in tried_list:
            tried_list.append(int(old_admin))

        dispatched = False
        tried_set = set(tried_list)

        if stage == "mods":
            untried_mods = [m for m in mods_all if m not in tried_set]
            for cand_mod in untried_mods:
                tried_list.append(cand_mod)
                tried_set.add(cand_mod)
                await delete_previous_admin_report_messages(bot, old_admin, old_msg_ids)
                old_msg_ids = []
                logger.info("Ротация заявки #%s (модераторы): %s -> %s", report_id, old_admin, cand_mod)
                if await dispatch_report_to_admin(
                    bot,
                    report_id,
                    cand_mod,
                    stage="mods",
                    tried_reviewers=list(tried_list),
                ):
                    dispatched = True
                    break

            if not dispatched:
                untried_admins = [a for a in admins_all if a not in tried_set]
                for cand_adm in untried_admins:
                    tried_list.append(cand_adm)
                    tried_set.add(cand_adm)
                    await delete_previous_admin_report_messages(bot, old_admin, old_msg_ids)
                    old_msg_ids = []
                    logger.info("Эскалация заявки #%s (модераторы -> админы): %s -> %s", report_id, old_admin, cand_adm)
                    if await dispatch_report_to_admin(
                        bot,
                        report_id,
                        cand_adm,
                        stage="admins",
                        tried_reviewers=list(tried_list),
                    ):
                        dispatched = True
                        break
                if not dispatched:
                    db_mark_report_exhausted(report_id)
        else:
            untried_admins = [a for a in admins_all if a not in tried_set]
            for cand_adm in untried_admins:
                tried_list.append(cand_adm)
                tried_set.add(cand_adm)
                await delete_previous_admin_report_messages(bot, old_admin, old_msg_ids)
                old_msg_ids = []
                logger.info("Ротация заявки #%s (админы): %s -> %s", report_id, old_admin, cand_adm)
                if await dispatch_report_to_admin(
                    bot,
                    report_id,
                    cand_adm,
                    stage="admins",
                    tried_reviewers=list(tried_list),
                ):
                    dispatched = True
                    break
            if not dispatched:
                # Все администраторы уже получили заявку на 10 мин - оставляем карточку у последнего и останавливаем ротацию
                db_mark_report_exhausted(report_id)


async def rotate_stale_reports_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    await rotate_stale_reports_once(context.bot)


async def _fallback_rotation_loop(bot) -> None:
    await asyncio.sleep(30)
    while True:
        try:
            await rotate_stale_reports_once(bot)
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error("Ошибка в цикле ротации жалоб: %s", e)
        await asyncio.sleep(60)


def build_channel_message_link(channel_id: Optional[int], channel_username: str, message_id: int) -> str:
    uname = (channel_username or "").strip().lstrip("@")
    if uname:
        return f"https://t.me/{uname}/{int(message_id)}"
    if channel_id:
        raw = str(abs(int(channel_id)))
        internal_id = raw[3:] if raw.startswith("100") and len(raw) > 10 else raw
        return f"https://t.me/c/{internal_id}/{int(message_id)}"
    return ""


async def publish_report_proofs_to_channel(
    bot,
    report_id: int,
    report: sqlite3.Row,
    rec_id: int,
    extra_usernames: Optional[List[str]] = None,
) -> str:
    """
    Публикует принятый кейс с пруфами (фото/видео альбомом + причиной) в настроенный канал
    и возвращает прямую ссылку на опубликованный пост.
    """
    chan_id, chan_uname, _ = db_get_proof_channel()
    if not chan_id:
        return ""

    t_id = report["target_id"]
    t_uname = (report["target_username"] or "").strip().lstrip("@")
    t_name = report["target_name"] or (f"@{t_uname}" if t_uname else f"ID {t_id}")
    usernames_html = format_usernames_html(t_uname, extra_usernames or [])
    id_html = f"<code>{t_id}</code>" if t_id else "<i>Скрыт (нет диалога с ботом)</i>"
    perm_links_html = format_permanent_links_html(t_id, t_uname, extra_usernames or [])
    links_label = "Профиль по ID" if t_id else "Ссылки на профиль"
    reason_safe = esc(clip_text(report["description"], 440))
    now_str = datetime.now().strftime("%d.%m.%Y • %H:%M")

    post_text = (
        f"{EMOJI['siren']} <b><u>ПОДТВЕРЖДЁННЫЙ СКАМЕР  •  #{rec_id}</u></b>\n"
        f"<i>Официальный разбор по заявке</i> <code>#{report_id}</code>\n\n"
        + quote_block(
            f"{EMOJI['search']} <b>Профиль:</b>  <b>{esc(clip_text(t_name, 64))}</b>\n"
            f"{EMOJI['eyes']} <b>Юзернеймы:</b>  {usernames_html}\n"
            f"{EMOJI['chart']} <b>Telegram ID:</b>  {id_html}\n"
            f"{EMOJI['lock']} <b>{links_label}:</b>  {perm_links_html}"
        )
        + "\n\n"
        + quote_block(
            f"{EMOJI['no_entry']} <b>Причина занесения:</b>\n"
            f"<i>{reason_safe}</i>\n\n"
            f"{EMOJI['clock']} <b>Дата публикации:</b>  <code>{now_str}</code>"
        )
        + f"\n\n{EMOJI['shield']} <b>Проверить любого пользователя:</b>  <code>{BOT_USERNAME}</code>"
    )

    media_items = _parse_media_json(report["media_json"])
    plain_len = len(re.sub(r"<[^>]+>", "", post_text))
    ch_tok = _build_inline_start_token(t_id, t_uname)
    ch_kb = InlineKeyboardMarkup([
        [make_btn(f"Проверить в {BOT_NAME}", url=f"https://t.me/{BOT_USERNAME.lstrip('@')}?start=chk_{ch_tok}", style="primary", emoji_key="search")],
    ])

    try:
        if media_items:
            if plain_len <= 950:
                sent_ids = await send_media_album_safe(
                    bot,
                    chat_id=chan_id,
                    media_items=media_items,
                    caption_prefix=post_text,
                    reply_markup=ch_kb,
                )
                if sent_ids:
                    return build_channel_message_link(chan_id, chan_uname, sent_ids[0])
            else:
                album_proof_cap = (
                    f"{EMOJI['eyes']} <b>Доказательства по делу #{rec_id}</b> (<code>Заявка #{report_id}</code>)\n"
                    f"<b>Нарушитель:</b> <b>{esc(clip_text(t_name, 50))}</b>\n"
                    f"• Юзернеймы: {usernames_html}\n"
                    f"• Telegram ID: {id_html}\n"
                    f"• {links_label}: {perm_links_html}"
                )
                await send_media_album_safe(
                    bot,
                    chat_id=chan_id,
                    media_items=media_items,
                    caption_prefix=album_proof_cap,
                )
                msg = await safe_send_message(bot, chat_id=chan_id, text=post_text, reply_markup=ch_kb)
                if msg:
                    return build_channel_message_link(chan_id, chan_uname, msg.message_id)
        else:
            msg = await safe_send_message(bot, chat_id=chan_id, text=post_text, reply_markup=ch_kb)
            if msg:
                return build_channel_message_link(chan_id, chan_uname, msg.message_id)
    except Exception as e:
        logger.warning("Не удалось опубликовать пруфы в канал %s: %s", chan_id, e)
    return ""


def _build_accept_reason_kb(report_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [make_btn("Пропустить", callback_data=f"rep_adm_accept_skip:{report_id}", style="primary", emoji_key="check")],
        [make_btn("Отмена", callback_data="fsm_cancel", style="danger", emoji_key="cross")],
    ])


async def _finalize_and_publish_accepted_report(
    bot,
    reviewer_user,
    report_id: int,
    custom_reason: Optional[str] = None,
    status_reply_target=None,
) -> None:
    report = db_get_scam_report(report_id)
    if not report or report["status"] not in ("pending", "on_hold"):
        if status_reply_target:
            await safe_reply_text(status_reply_target, f"{EMOJI['warn']} Эта заявка уже рассмотрена!")
        return

    await safe_chat_action(bot, reviewer_user.id, "typing")
    prog_msg = await safe_send_message(
        bot,
        chat_id=reviewer_user.id,
        text=f"{EMOJI['clock']} <i>Принимаю заявку #{report_id} и подготавливаю карточку...</i>",
    )

    try:
        old_msg_ids = json.loads(report["admin_msg_ids_json"] or "[]")
    except Exception:
        old_msg_ids = []
    await delete_previous_admin_report_messages(bot, report["assigned_admin_id"], old_msg_ids)

    db_finalize_report(report_id, status="accepted", admin_id=reviewer_user.id)

    effective_reason = (custom_reason or "").strip() or report["description"]

    known_acc = db_lookup_known_identity(
        user_id=report["target_id"],
        username=report["target_username"] or "",
    )
    eff_tid = report["target_id"] or known_acc["user_id"]
    eff_tun = (report["target_username"] or known_acc["username"] or "").strip().lstrip("@").lower()
    eff_tname = report["target_name"] or known_acc["full_name"] or (f"@{eff_tun}" if eff_tun else f"ID {eff_tid}")
    if not eff_tid and eff_tun:
        try:
            _, _, mt_id, mt_un, mt_ex, mt_nm, _ = await asyncio.wait_for(
                validate_and_resolve_user(bot, None, eff_tun, fetch_avatar=False),
                timeout=3.5,
            )
            if mt_id:
                eff_tid = mt_id
            if mt_un:
                eff_tun = mt_un
            if mt_nm and _is_placeholder_name(eff_tname, eff_tun, eff_tid):
                eff_tname = mt_nm
        except Exception:
            pass

    cached = db_get_user_cache(user_id=eff_tid, username=eff_tun)
    cached_extras = _merge_username_aliases(
        eff_tun,
        known_acc["extra_usernames"],
        _parse_extra_usernames(cached["extra_usernames"]) if cached and cached["extra_usernames"] else [],
    )
    media_items = _parse_media_json(report["media_json"])

    if prog_msg:
        await animate_status_steps(
            prog_msg,
            [f"{EMOJI['siren']} <i>Вношу нарушителя в скам-базу...</i>"],
            delay=0.16,
        )

    rec_id = db_add_or_update_scammer(
        user_id=eff_tid,
        username=eff_tun,
        full_name=eff_tname,
        reason=effective_reason,
        proof=f"Подтверждено по жалобе #{report_id} ({len(media_items)} медиа)" if media_items else f"Подтверждено по жалобе #{report_id}",
        damage="По жалобе",
        added_by=reviewer_user.id,
        extra_usernames=cached_extras,
        proof_media_json=report["media_json"] or "[]",
    )

    if prog_msg:
        await animate_status_steps(
            prog_msg,
            [f"{EMOJI['eyes']} <i>Публикую доказательства в канал и формирую ссылку...</i>"],
            delay=0.18,
        )

    report_for_pub = {
        "target_id": eff_tid,
        "target_username": eff_tun,
        "target_name": eff_tname,
        "description": effective_reason,
        "media_json": report["media_json"],
    }
    channel_post_url = await publish_report_proofs_to_channel(
        bot,
        report_id=report_id,
        report=report_for_pub,
        rec_id=rec_id,
        extra_usernames=cached_extras,
    )
    if channel_post_url:
        db_add_or_update_scammer(
            user_id=eff_tid,
            username=eff_tun,
            full_name=eff_tname,
            reason=effective_reason,
            proof=channel_post_url,
            damage="По жалобе",
            added_by=reviewer_user.id,
            extra_usernames=cached_extras,
            proof_url=channel_post_url,
            proof_media_json=report["media_json"] or "[]",
        )

    is_vol_rep = int(report["is_volunteer_report"] or 0) == 1 if "is_volunteer_report" in report.keys() else False
    r_kind = (report["report_kind"] if "report_kind" in report.keys() else "user") or "user"
    vol_bonus_note = ""
    if is_vol_rep and r_kind == "user":
        vol_res = db_record_volunteer_approved(int(report["reporter_id"]))
        if vol_res:
            vol_bonus_note = (
                f"\n{EMOJI['shield']} <b>Бонус волонтёра:</b> <code>+1</code> к репутации профиля "
                f"(всего занесено скамеров: <code>{int(vol_res.get('approved_count') or 0)}</code>)"
            )

    rep_proof_note = (
        f"\n{EMOJI['eyes']} <b>Пост с пруфами:</b> <a href=\"{esc_attr(channel_post_url)}\">Открыть в канале</a>"
        if channel_post_url
        else ""
    )
    try:
        await safe_send_message(
            bot,
            chat_id=int(report["reporter_id"]),
            text=(
                f"{EMOJI['check']} <b><u>Ваша жалоба #{report_id} принята!</u></b>\n\n"
                + quote_block(
                    f"{EMOJI['siren']} Пользователь <b>{esc(report['target_name'])}</b> занесён в скам-базу "
                    f"под номером <b>#{rec_id}</b>.{rep_proof_note}{vol_bonus_note}\n\n"
                    f"<i>Спасибо за помощь в защите сообщества!</i>"
                )
            ),
        )
    except Exception:
        pass

    if prog_msg:
        try:
            await prog_msg.delete()
        except Exception:
            pass

    is_admin = is_full_admin(reviewer_user.id)
    adm_proof_note = (
        f"\n{EMOJI['eyes']} <b>Ссылка на пост с пруфами:</b>\n<code>{esc(channel_post_url)}</code>"
        if channel_post_url
        else ""
    )
    adm_reason_note = (
        f"\n{EMOJI['no_entry']} <b>Причина в базе:</b> <code>{esc(effective_reason)}</code>"
        if custom_reason
        else ""
    )
    confirm_kb = (
        get_admin_panel_kb(reviewer_user.id)
        if is_admin
        else InlineKeyboardMarkup([[make_btn("Главное меню", callback_data="main_home", emoji_key="gear")]])
    )
    await safe_send_message(
        bot,
        chat_id=reviewer_user.id,
        text=(
            f"{EMOJI['check']} <b><u>Заявка #{report_id} принята!</u></b>\n\n"
            + quote_block(
                f"Нарушитель <b>{esc(report['target_name'])}</b> добавлен в скам-базу "
                f"(запись <code>#{rec_id}</code>).{adm_reason_note}{adm_proof_note}"
            )
        ),
        reply_markup=confirm_kb,
    )


async def admin_accept_skip_cb(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not query or not update.effective_user:
        return ConversationHandler.END
    if not is_reviewer(update.effective_user.id):
        await query.answer("Доступ разрешён только администраторам и модераторам!", show_alert=True)
        return ConversationHandler.END

    data = query.data or ""
    report_id = context.user_data.get("accepting_report_id")
    if data.startswith("rep_adm_accept_skip:"):
        try:
            report_id = int(data.split(":", 1)[1])
        except ValueError:
            pass
    if not report_id:
        await query.answer("Заявка не найдена.", show_alert=True)
        context.user_data.clear()
        return ConversationHandler.END

    report = db_get_scam_report(int(report_id))
    if not report or report["status"] not in ("pending", "on_hold"):
        await query.answer("Эта заявка уже рассмотрена!", show_alert=True)
        context.user_data.clear()
        return ConversationHandler.END

    await query.answer("Оставляю исходную причину и принимаю заявку...")
    if query.message:
        try:
            await query.message.delete()
        except Exception:
            pass
    context.user_data.clear()
    await _finalize_and_publish_accepted_report(
        context.bot,
        update.effective_user,
        int(report_id),
        custom_reason=None,
    )
    return ConversationHandler.END


async def admin_accept_reason_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.message.text or not update.effective_user:
        return ADM_ACCEPT_REASON
    if not is_reviewer(update.effective_user.id):
        return ConversationHandler.END

    report_id = context.user_data.get("accepting_report_id")
    if not report_id:
        return ConversationHandler.END

    custom_reason = update.message.text.strip()
    if len(custom_reason) > 30:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} <b>Слишком длинная причина ({len(custom_reason)}/30 символов).</b>\n\n"
            + quote_block(
                "Укажите короткую причину от 0 до 30 символов (например, <code>скам</code> или <code>скам-гарант</code>) "
                "либо нажмите <b>«Пропустить»</b>, чтобы оставить текст из жалобы:"
            ),
            reply_markup=_build_accept_reason_kb(int(report_id)),
        )
        return ADM_ACCEPT_REASON

    report = db_get_scam_report(int(report_id))
    if not report or report["status"] not in ("pending", "on_hold"):
        context.user_data.clear()
        await safe_reply_text(update.message, f"{EMOJI['warn']} Эта заявка уже была обработана.")
        return ConversationHandler.END

    prompt_mid = context.user_data.pop("accept_prompt_msg_id", None)
    if prompt_mid:
        try:
            await context.bot.delete_message(chat_id=update.effective_user.id, message_id=int(prompt_mid))
        except Exception:
            pass

    context.user_data.clear()
    await _finalize_and_publish_accepted_report(
        context.bot,
        update.effective_user,
        int(report_id),
        custom_reason=(custom_reason or None),
        status_reply_target=update.message,
    )
    return ConversationHandler.END


async def admin_reject_reason_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.message.text or not update.effective_user:
        return ADM_REJECT_REASON
    if not is_reviewer(update.effective_user.id):
        return ConversationHandler.END

    report_id = context.user_data.get("rejecting_report_id")
    if not report_id:
        return ConversationHandler.END

    reason_text = update.message.text.strip()[:500]
    report = db_get_scam_report(int(report_id))
    if not report or report["status"] not in ("pending", "on_hold"):
        context.user_data.clear()
        await safe_reply_text(update.message, f"{EMOJI['warn']} Эта заявка уже была обработана.")
        return ConversationHandler.END

    prog = await safe_reply_text(update.message, f"{EMOJI['clock']} <i>Отклоняю заявку #{report_id}...</i>")
    await animate_status_steps(
        prog,
        [f"{EMOJI['cross']} <i>Отправляю уведомление автору жалобы...</i>"],
        delay=0.16,
    )

    try:
        old_msg_ids = json.loads(report["admin_msg_ids_json"] or "[]")
    except Exception:
        old_msg_ids = []
    await delete_previous_admin_report_messages(context.bot, report["assigned_admin_id"], old_msg_ids)

    db_finalize_report(int(report_id), status="rejected", admin_id=update.effective_user.id, reject_reason=reason_text)
    if "is_volunteer_report" in report.keys() and int(report["is_volunteer_report"] or 0) == 1:
        db_record_volunteer_rejected(int(report["reporter_id"]))
    context.user_data.clear()

    try:
        await safe_send_message(
            context.bot,
            chat_id=int(report["reporter_id"]),
            text=(
                f"{EMOJI['cross']} <b><u>Ваша жалоба #{report_id} отклонена</u></b>\n\n"
                + quote_block(f"{EMOJI['no_entry']} <b>Причина отклонения:</b>\n<i>{esc(reason_text)}</i>")
            ),
        )
    except Exception:
        pass

    if prog:
        try:
            await prog.delete()
        except Exception:
            pass

    back_kb = (
        get_admin_panel_kb(update.effective_user.id)
        if is_full_admin(update.effective_user.id)
        else InlineKeyboardMarkup([[make_btn("Главное меню", callback_data="main_home", emoji_key="gear")]])
    )
    await safe_reply_text(
        update.message,
        f"{EMOJI['cross']} <b>Заявка #{report_id} отклонена</b>\n\n"
        + quote_block(f"<i>{esc(reason_text)}</i>"),
        reply_markup=back_kb,
    )
    return ConversationHandler.END


# =====================================================================
# АДМИНСКИЙ ДИАЛОГ ДОБАВЛЕНИЯ СКАМЕРА / ГАРАНТА / МОДЕРАТОРА / КАНАЛА / FIREBASE
# =====================================================================
async def fsm_start_cb(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not query or not update.effective_user:
        return ConversationHandler.END
    user_id = update.effective_user.id
    data = query.data or ""

    if data.startswith("rep_adm_accept:"):
        if not is_reviewer(user_id):
            await query.answer("Доступ разрешён только администраторам и модераторам!", show_alert=True)
            return ConversationHandler.END
        try:
            report_id = int(data.split(":", 1)[1])
        except ValueError:
            await query.answer("Некорректный ID заявки", show_alert=True)
            return ConversationHandler.END
        report = db_get_scam_report(report_id)
        if not report or report["status"] not in ("pending", "on_hold"):
            await query.answer("Эта заявка уже рассмотрена!", show_alert=True)
            return ConversationHandler.END

        await query.answer("Укажите точную причину или нажмите «Пропустить»")
        context.user_data.clear()
        context.user_data["accepting_report_id"] = report_id
        orig_preview = esc(clip_text(report["description"], 180))
        prompt_msg = await safe_reply_text(
            query.message,
            f"{EMOJI['check']} <b><u>Принятие заявки #{report_id}</u></b>\n\n"
            + quote_block(
                f"{EMOJI['eyes']} <b>Текущее описание:</b> <i>{orig_preview}</i>\n\n"
                f"Введите точную причину (до <code>30</code> символов, например: <code>скам</code> или <code>скам-гарант</code>), "
                f"или нажмите <b>«Пропустить»</b>, чтобы оставить причину прежней:"
            ),
            reply_markup=_build_accept_reason_kb(report_id),
        )
        if prompt_msg:
            context.user_data["accept_prompt_msg_id"] = prompt_msg.message_id
        return ADM_ACCEPT_REASON

    if data.startswith("rep_adm_reject_reason:"):
        if not is_reviewer(user_id):
            await query.answer("Доступ разрешён только администраторам и модераторам!", show_alert=True)
            return ConversationHandler.END
        await query.answer()
        context.user_data.clear()
        report_id = int(data.split(":", 1)[1])
        report = db_get_scam_report(report_id)
        if not report or report["status"] not in ("pending", "on_hold"):
            await safe_reply_text(query.message, f"{EMOJI['warn']} Эта заявка уже обработана.")
            return ConversationHandler.END

        context.user_data["rejecting_report_id"] = report_id
        await safe_reply_text(
            query.message,
            f"{EMOJI['no_entry']} <b><u>Отклонение заявки #{report_id}</u></b>\n\n"
            + quote_block("<i>Напишите причину отклонения - она будет отправлена автору жалобы:</i>"),
            reply_markup=get_cancel_fsm_kb(),
        )
        return ADM_REJECT_REASON

    if data.startswith("rep_adm_bulk_chat:"):
        if not is_full_admin(user_id):
            await query.answer("Заносить весь чат могут только главные администраторы!", show_alert=True)
            return ConversationHandler.END
        try:
            report_id = int(data.split(":", 1)[1])
        except ValueError:
            await query.answer("Некорректный ID заявки", show_alert=True)
            return ConversationHandler.END
        report = db_get_scam_report(report_id)
        if not report or report["status"] not in ("pending", "on_hold"):
            await query.answer("Эта заявка уже рассмотрена!", show_alert=True)
            return ConversationHandler.END
        await query.answer()
        context.user_data.clear()
        context.user_data["bulk_reason"] = clip_text((report["description"] or "Скам-тима").strip(), 120)
        context.user_data["bulk_report_id"] = report_id
        context.user_data["bulk_report_link"] = (report["target_username"] or "").strip()
        await safe_reply_text(
            query.message,
            f"{EMOJI['siren']} <b><u>ЗАНОС ЧАТА ПО ЗАЯВКЕ #{report_id}</u></b>\n\n"
            + quote_block(
                f"• <b>Чат из заявки:</b> <code>{esc(clip_text(report['target_username'] or '-', 140))}</code>\n"
                f"• <b>Причина предзаполнена:</b> <code>{esc(context.user_data['bulk_reason'])}</code>\n\n"
                f"<b>Шаг 2/4:</b> Укажите общую <b>сумму ущерба</b> (или отправьте <code>-</code>, если без суммы):"
            ),
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_BULK_CHAT_DAMAGE

    if data.startswith("vouch_cat_create") or data.startswith("vouch_add_start:"):
        pass
    elif data in ("pro_bg_color_start", "pro_bg_image_start", "pro_emoji_set", "pro_prefix_set", "pro_priority_support"):
        pro_st = db_get_effective_pro_state(user_id=user_id)
        if pro_st.get("pro_banned"):
            await query.answer("Доступ к PRO-функциям заблокирован администратором!", show_alert=True)
            return ConversationHandler.END
        if not pro_st.get("active"):
            await query.answer("Для использования этого раздела нужна активная подписка PRO!", show_alert=True)
            return ConversationHandler.END
    elif not is_full_admin(user_id):
        await query.answer("Доступ разрешён только главным администраторам!", show_alert=True)
        return ConversationHandler.END

    await query.answer()
    context.user_data.clear()

    if data == "pro_bg_color_start":
        await safe_reply_text(
            query.message,
            f"{EMOJI['fire']} <b><u>Свой цвет фона карточки (HEX)</u></b>\n\n"
            + quote_block(
                "Отправьте HEX-код цвета (например: <code>#1E3A8A</code>, <code>#7C3AED</code> или <code>#D97706</code>).\n\n"
                "<i>Цвет применится ко всем вашим карточкам проверки.</i>"
            ),
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_PRO_BG_COLOR

    if data == "pro_bg_image_start":
        await safe_reply_text(
            query.message,
            f"{EMOJI['eyes']} <b><u>Загрузка изображения для фона карточки</u></b>\n\n"
            + quote_block(
                "Отправьте фото (или картинку файлом) - оно станет фоном вашей Liquid Glass карточки.\n\n"
                "<i>При нарушении правил администрации фон может быть сброшен.</i>"
            ),
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_PRO_BG_IMAGE

    if data == "pro_emoji_set":
        await safe_reply_text(
            query.message,
            f"{EMOJI['crown']} <b><u>Эмодзи перед никнеймом (PRO)</u></b>\n\n"
            + quote_block(
                "Отправьте ровно <b>1 эмодзи</b> - обычный или <b>кастомный премиум-эмодзи Telegram</b>.\n"
                "<i>Лимит: максимум 1 эмодзи, без дополнительного текста.</i>"
            ),
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_PRO_EMOJI

    if data == "pro_prefix_set":
        await safe_reply_text(
            query.message,
            f"{EMOJI['shield']} <b><u>Префикс перед ником (PRO)</u></b>\n\n"
            + quote_block(
                "Отправьте короткий префикс (от 1 до 16 символов, например: <code>VIP</code>, <code>TOP</code>, <code>PRO</code>).\n"
                "Он будет отображаться в квадратных скобках: <code>[VIP] Ваше Имя</code>."
            ),
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_PRO_PREFIX

    if data == "pro_priority_support":
        await safe_reply_text(
            query.message,
            f"{EMOJI['crown']} <b><u>Приоритетная PRO-поддержка</u></b>\n\n"
            + quote_block(
                "Опишите ваш вопрос или обращение одним сообщением (можно прикрепить скриншот).\n"
                "<i>Сообщение будет мгновенно доставлено администраторам с пометкой [PRO ПРИОРИТЕТ].</i>"
            ),
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_PRO_SUPPORT

    if data == "adm_user_lookup":
        await safe_reply_text(
            query.message,
            f"{EMOJI['search']} <b><u>Поиск пользователя для управления</u></b>\n\n"
            + quote_block(
                "Отправьте <code>@username</code>, <b>Telegram ID</b>, перешлите сообщение "
                "или нажмите кнопку «Выбрать пользователя» ниже:"
            ),
            reply_markup=build_select_user_reply_kb(),
        )
        return WAIT_ADM_USER_LOOKUP

    if data == "adm_ban_start" or data.startswith("adm_ban_start:"):
        if ":" in data:
            raw_b_uid = data.split(":", 1)[1].strip()
            if raw_b_uid.isdigit():
                b_uid = int(raw_b_uid)
                if is_full_admin(b_uid):
                    await safe_reply_text(query.message, f"{EMOJI['warn']} Нельзя забанить администратора!")
                    return ConversationHandler.END
                known_b = db_lookup_known_identity(user_id=b_uid)
                b_name = known_b.get("full_name") or (f"@{known_b['username']}" if known_b.get("username") else f"ID {b_uid}")
                context.user_data["adm_ban_uid"] = b_uid
                context.user_data["adm_ban_name"] = b_name
                await safe_reply_text(
                    query.message,
                    f"{EMOJI['no_entry']} <b><u>Бан пользователя:</u></b> <b>{esc(b_name)}</b> (<code>{b_uid}</code>)\n\n"
                    + quote_block("<b>Шаг 1/2:</b> Введите длительность бана <b>в минутах</b> (например: <code>30</code>, <code>1440</code>):"),
                    reply_markup=get_cancel_fsm_kb(),
                )
                return WAIT_ADM_BAN_MINUTES
        await safe_reply_text(
            query.message,
            f"{EMOJI['no_entry']} <b><u>Блокировка пользователя (Бан)</u></b>\n\n"
            + quote_block(
                "<b>Шаг 1/3:</b> Отправьте <code>@username</code>, <b>Telegram ID</b>, "
                "перешлите сообщение или выберите пользователя ниже:"
            ),
            reply_markup=build_select_user_reply_kb(),
        )
        return WAIT_ADM_BAN_TARGET

    if data == "adm_broadcast_start":
        await safe_reply_text(
            query.message,
            f"{EMOJI['fire']} <b><u>Рассылка пользователям бота</u></b>\n\n"
            + quote_block(
                "Отправьте сообщение для рассылки: текст (с HTML-форматированием и кастомными эмодзи), "
                "фото с подписью или видео с подписью.\n\n"
                "<i>Далее вы сможете выбрать режим отправки и просмотреть предпросмотр.</i>"
            ),
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_ADM_BROADCAST_CONTENT

    if data == "adm_scrape_start":
        scrape_kb = InlineKeyboardMarkup([
            [make_btn(f"Выкачать @{INITIAL_SEED_CHANNEL}", callback_data="adm_scrape_default", style="success", emoji_key="refresh")],
            [make_btn("Отмена", callback_data="fsm_cancel", style="danger", emoji_key="cross")],
        ])
        await safe_reply_text(
            query.message,
            f"{EMOJI['refresh']} <b><u>ВЫКАЧАТЬ ДАННЫЕ ИЗ КАНАЛА</u></b>\n\n"
            + quote_block(
                "Отправьте ссылку на открытый Telegram-канал (например, <code>https://t.me/loneasproofs</code>) "
                "или его <code>@username</code>.\n\n"
                "<i>Бот выкачает все сообщения с доказательствами, даже не находясь в этом канале, "
                "и извлечёт ID / юзернеймы / причины в общую базу бота.</i>"
            ),
            reply_markup=scrape_kb,
        )
        return WAIT_SCRAPE_CHANNEL

    if data == "adm_fb_upload":
        await safe_reply_text(
            query.message,
            f"{EMOJI['refresh']} <b><u>Загрузка ключа Firebase JSON</u></b>\n\n"
            + quote_block(
                "Отправьте файл сервисного аккаунта Firebase (<code>.json</code>), содержащий поля "
                "<code>client_email</code> и <code>private_key</code>.\n\n"
                "<i>После загрузки бот автоматически подключится к Firestore и обновит синхронизацию</i> "
                f"<code>{esc(firebase_manager.collection_name)}/{esc(firebase_manager.doc_name)}</code>."
            ),
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_FB_JSON

    if data == "adm_mtproto_set":
        await safe_reply_text(
            query.message,
            f"{EMOJI['lock']} <b><u>Настройка определителя ID (MTProto)</u></b>\n\n"
            + quote_block(
                "Отправьте одним сообщением <code>API_ID</code> и <code>API_HASH</code> с сайта <code>https://my.telegram.org</code> через пробел.\n\n"
                "<i>Пример:</i>\n"
                "<code>12345678 abcdef1234567890abcdef1234567890</code>\n\n"
                "<i>Сообщение с ключами будет удалено автоматически сразу после сохранения.</i>"
            ),
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_MTPROTO_API

    if data == "adm_mod_add":
        await safe_reply_text(
            query.message,
            f"{EMOJI['shield']} <b><u>Выдача роли модератора</u></b>\n\n"
            + quote_block(
                "Отправьте <code>@username</code>, <b>Telegram ID</b>, перешлите сообщение или нажмите «Выбрать пользователя» ниже.\n\n"
                "<i>Модератор сможет получать и рассматривать только входящие заявки на скамеров (без доступа к админ-панели).</i>"
            ),
            reply_markup=build_select_user_reply_kb(),
        )
        return WAIT_MOD_TARGET

    if data == "adm_channel_set":
        await safe_reply_text(
            query.message,
            f"{EMOJI['eyes']} <b><u>Привязка канала пруфов</u></b>\n\n"
            + quote_block(
                "Добавьте бота в нужный канал со всеми правами администратора - он определится автоматически.\n\n"
                "<i>Или укажите канал вручную:</i> перешлите любой пост из канала, отправьте <code>@channel</code> или ID <code>-100...</code>:"
            ),
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_CHANNEL_SET

    if data == "adm_inline_cache_set":
        await safe_reply_text(
            query.message,
            f"{EMOJI['eyes']} <b><u>Привязка канала/чата для inline-картинок</u></b>\n\n"
            + quote_block(
                "Этот технический канал (или группа) нужен для мгновенной загрузки фото-карточек в inline-режиме, "
                "когда пользователь ещё не проверялся в боте.\n\n"
                "Перешлите любой пост из канала, либо отправьте <code>@username</code> или Chat ID (<code>-100...</code>):"
            ),
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_INLINE_CACHE_SET

    if data.startswith("scam_quick_add:"):
        payload = data.split(":", 1)[1]
        parts = payload.split("|", 1)
        q_id = int(parts[0]) if parts[0].isdigit() else None
        q_uname = parts[1].strip() if len(parts) > 1 else ""
        _, _, tg_id, tg_uname, tg_extras, tg_name, _ = await validate_and_resolve_user(context.bot, q_id, q_uname)

        context.user_data["new_id"] = tg_id or q_id
        context.user_data["new_uname"] = tg_uname or q_uname
        context.user_data["new_extras"] = tg_extras
        context.user_data["new_name"] = tg_name or (f"@{tg_uname or q_uname}" if (tg_uname or q_uname) else f"ID {q_id}")

        await safe_reply_text(
            query.message,
            f"{EMOJI['siren']} <b><u>Занесение в скам-базу:</u></b> <code>{esc(context.user_data['new_name'])}</code>\n\n"
            + quote_block("<b>Шаг 1/3:</b> Введите <b>причину</b> занесения в скам-базу:"),
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_SCAM_REASON

    if data.startswith("guar_quick_add:"):
        payload = data.split(":", 1)[1]
        parts = payload.split("|", 1)
        q_id = int(parts[0]) if parts[0].isdigit() else None
        q_uname = parts[1].strip() if len(parts) > 1 else ""
        _, _, tg_id, tg_uname, tg_extras, tg_name, _ = await validate_and_resolve_user(context.bot, q_id, q_uname)

        context.user_data["new_id"] = tg_id or q_id
        context.user_data["new_uname"] = tg_uname or q_uname
        context.user_data["new_extras"] = tg_extras
        context.user_data["new_name"] = tg_name or (f"@{tg_uname or q_uname}" if (tg_uname or q_uname) else f"ID {q_id}")

        await safe_reply_text(
            query.message,
            f"{EMOJI['crown']} <b><u>Добавление в базу гарантов:</u></b> <code>{esc(context.user_data['new_name'])}</code>\n\n"
            + quote_block("<b>Шаг 1/1:</b> Введите <b>информацию о гаранте</b> (или <code>-</code>):"),
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_GUAR_NOTE

    if data in ("guar_add_start", "guar_add_start:guarantor", "guar_add_start:verified"):
        role_type = "verified" if data.endswith(":verified") else "guarantor"
        context.user_data["guar_role_type"] = role_type
        header_txt = (
            f"{EMOJI['shield']} <b><u>Занесение проверенного человека</u></b>"
            if role_type == "verified"
            else f"{EMOJI['crown']} <b><u>Добавление нового гаранта в базу</u></b>"
        )
        await safe_reply_text(
            query.message,
            f"{header_txt}\n\n"
            + quote_block("<b>Шаг 1/2:</b> Отправьте <code>@username</code>, <b>Telegram ID</b>, перешлите сообщение или выберите пользователя ниже:"),
            reply_markup=build_select_user_reply_kb(),
        )
        return WAIT_GUAR_TARGET

    if data == "scam_add_start:suspicious":
        await safe_reply_text(
            query.message,
            f"{EMOJI['warn']} <b><u>Добавление подозрительного человека</u></b>\n\n"
            + quote_block(
                "Отправьте <code>@username</code>, <b>Telegram ID</b>, перешлите сообщение или выберите пользователя ниже.\n\n"
                "<i>Пруфы и сумма ущерба для подозрительного профиля не требуются.</i>"
            ),
            reply_markup=build_select_user_reply_kb(),
        )
        return WAIT_SUSP_TARGET

    if data == "vouch_cat_create":
        guar_row = db_find_guarantor(user_id=user_id, username=getattr(update.effective_user, "username", "") or "")
        if not guar_row:
            await query.answer("Этот раздел доступен только гарантам из базы!", show_alert=True)
            return ConversationHandler.END
        await safe_reply_text(
            query.message,
            f"{EMOJI['shield']} <b><u>СОЗДАНИЕ КАТАЛОГА РУЧЕННИКОВ</u></b>\n\n"
            + quote_block(
                "Введите название нового каталога (например: <code>Рученники Кракате</code> или <code>Рученники ...</code>):"
            ),
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_VOUCH_CAT_TITLE

    if data.startswith("vouch_add_start:"):
        guar_row = db_find_guarantor(user_id=user_id, username=getattr(update.effective_user, "username", "") or "")
        if not guar_row:
            await query.answer("Этот раздел доступен только гарантам из базы!", show_alert=True)
            return ConversationHandler.END
        try:
            cat_id = int(data.split(":", 1)[1])
        except ValueError:
            await query.answer("Некорректный каталог", show_alert=True)
            return ConversationHandler.END
        cat_row = db_get_guarantor_catalog_by_id(cat_id)
        if not cat_row or int(cat_row["owner_user_id"]) != int(user_id):
            await query.answer("Каталог не найден!", show_alert=True)
            return ConversationHandler.END
        context.user_data["vouch_cat_id"] = cat_id
        await safe_reply_text(
            query.message,
            f"{EMOJI['shield']} <b><u>Занести рученника (Занести гаранта своего)</u></b>\n"
            f"<b>Каталог:</b> <code>{esc(cat_row['title'])}</code>\n\n"
            + quote_block(
                "<b>Шаг 1/2:</b> Отправьте <code>@username</code>, <b>Telegram ID</b>, перешлите сообщение или выберите пользователя ниже:"
            ),
            reply_markup=build_select_user_reply_kb(),
        )
        return WAIT_VOUCH_TARGET

    if data == "adm_phone_start":
        if not is_primary_phone_admin(user_id):
            await query.answer("Эта функция доступна только главному администратору!", show_alert=True)
            return ConversationHandler.END
        await _cleanup_pending_user_auth(user_id)
        api_id, api_hash = _get_mtproto_credentials()
        if not api_id or not api_hash:
            await safe_reply_text(
                query.message,
                f"{EMOJI['warn']} <b>Сначала настройте API_ID и API_HASH!</b>\n\n"
                + quote_block(
                    "Чтобы авторизоваться по номеру телефона, боту нужны ключи с сайта "
                    "<code>https://my.telegram.org</code>.\n\n"
                    "Откройте <b>«Определитель ID»</b> и задайте <code>API_ID</code> / <code>API_HASH</code> "
                    "(или отправьте <code>/set_api API_ID API_HASH</code>)."
                ),
                reply_markup=InlineKeyboardMarkup([
                    [make_btn("Настроить MTProto API", callback_data="adm_mtproto", style="primary", emoji_key="lock")],
                    [make_btn("Админ-панель", callback_data="admin_panel", emoji_key="gear")],
                ]),
            )
            return ConversationHandler.END

        mt_ok, mt_msg = _is_mtproto_ready()
        if not mt_ok:
            await safe_reply_text(
                query.message,
                f"{EMOJI['warn']} <b>MTProto-клиент недоступен:</b> <code>{esc(mt_msg)}</code>\n\n"
                + quote_block("Установите пакет <code>telethon</code> или <code>pyrogram</code> на сервере."),
                reply_markup=get_admin_panel_kb(user_id),
            )
            return ConversationHandler.END

        existing_user = db_get_mtproto_user_info()
        if existing_user["session"]:
            old_phone = existing_user["phone"] or "Сохранён"
            old_label = existing_user["label"] or "Подключённый аккаунт"
            await safe_reply_text(
                query.message,
                f"{EMOJI['lock']} <b>Текущая авторизованная сессия:</b>\n"
                + quote_block(
                    f"• <b>Профиль:</b>  <b>{esc(old_label)}</b>\n"
                    f"• <b>Номер:</b>  <code>{esc(old_phone)}</code>\n\n"
                    "<i>Вы можете отключить текущий аккаунт кнопкой ниже или сразу ввести новый номер.</i>"
                ),
                reply_markup=InlineKeyboardMarkup([
                    [make_btn("Отключить текущий номер", callback_data="adm_phone_clear", style="danger", emoji_key="trash")],
                ]),
            )

        context.user_data["_awaiting_admin_phone"] = True
        await safe_reply_text(
            query.message,
            f"{EMOJI['lock']} <b><u>ПОДКЛЮЧЕНИЕ НОМЕРА ТЕЛЕФОНА</u></b>\n\n"
            + quote_block(
                "<b>Шаг 1/3:</b> Отправьте ваш номер телефона (например: <code>+79991234567</code>) "
                "или нажмите кнопку <b>«Поделиться контактом»</b> под строкой ввода.\n\n"
                "<i>После входа бот сможет напрямую заходить в открытые и закрытые чаты с вашего профиля "
                "и считывать всех участников при занесении чата.</i>"
            ),
            reply_markup=build_share_contact_reply_kb(),
        )
        return WAIT_ADMIN_PHONE

    if data == "bulk_chat_start":
        await safe_reply_text(
            query.message,
            f"{EMOJI['siren']} <b><u>ЗАНОС ВСЕГО ЧАТА В СКАМ-БАЗУ</u></b>\n\n"
            + quote_block(
                "<b>Шаг 1/4:</b> Укажите общую <b>причину</b> занесения всех участников чата "
                "(например: <code>скам тима</code>):"
            ),
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_BULK_CHAT_REASON

    context.user_data["new_proof_media"] = []
    await safe_reply_text(
        query.message,
        f"{EMOJI['plus']} <b><u>Занесение скамера в базу</u></b>\n\n"
        + quote_block("<b>Шаг 1/4:</b> Отправьте <code>@username</code>, <b>Telegram ID</b>, перешлите сообщение или выберите пользователя ниже:"),
        reply_markup=build_select_user_reply_kb(),
    )
    return WAIT_SCAM_TARGET


async def scam_add_target_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message:
        return WAIT_SCAM_TARGET

    raw_txt = (update.message.text or update.message.caption or "").strip()
    if raw_txt.lower() in ("отмена", "❌ отмена", "назад", "отменить") and not getattr(update.message, "users_shared", None) and not getattr(update.message, "user_shared", None):
        await _dismiss_reply_keyboard(update.message, f"{EMOJI['cross']} Отмена...")
        context.user_data.clear()
        uid_cur = update.effective_user.id if update.effective_user else None
        await safe_reply_text(update.message, f"{EMOJI['cross']} <b>Действие отменено.</b>", reply_markup=get_admin_panel_kb(uid_cur))
        return ConversationHandler.END

    q_id, q_uname, fwd_name, val_err = extract_target_from_message(update.message)
    if val_err:
        await safe_reply_text(update.message, f"{EMOJI['no_entry']} {val_err}", reply_markup=get_cancel_fsm_kb())
        return WAIT_SCAM_TARGET

    if not q_id and not q_uname:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Некорректный ввод! Укажите <code>@username</code> или числовой <b>ID</b>:",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_SCAM_TARGET

    await _dismiss_reply_keyboard(update.message, f"{EMOJI['search']} Проверяю...")
    is_valid, err_text, tg_id, tg_uname, tg_extras, tg_name, _ = await validate_and_resolve_user(
        context.bot, q_id, q_uname
    )
    if not is_valid:
        await safe_reply_text(update.message, f"{EMOJI['no_entry']} {err_text}", reply_markup=get_cancel_fsm_kb())
        return WAIT_SCAM_TARGET

    final_id = tg_id or q_id
    final_uname = tg_uname or q_uname
    final_name = tg_name or fwd_name or (f"@{final_uname}" if final_uname else f"ID {final_id}")

    context.user_data["new_id"] = final_id
    context.user_data["new_uname"] = final_uname
    context.user_data["new_extras"] = tg_extras
    context.user_data["new_name"] = final_name

    await safe_reply_text(
        update.message,
        f"{EMOJI['check']} Объект определён: <b>{esc(final_name)}</b> "
        f"(<code>{final_id or 'ID неизвестен'}</code> / <code>@{esc(final_uname or 'нет')}</code>)\n\n"
        + quote_block("<b>Шаг 2/4:</b> Опишите <b>причину</b> занесения в скам-базу:"),
        reply_markup=get_cancel_fsm_kb(),
    )
    return WAIT_SCAM_REASON


async def scam_add_reason_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.message.text:
        return WAIT_SCAM_REASON
    context.user_data["new_reason"] = update.message.text.strip()[:300]
    await safe_reply_text(
        update.message,
        f"{EMOJI['fire']} <b>Шаг 3/4:</b> Укажите <b>сумму ущерба</b>\n"
        + quote_block("<i>Например:</i> <code>150,000 Stars</code>, <code>50 TON</code> <i>или</i> <code>Попытка скама</code>"),
        reply_markup=get_cancel_fsm_kb(),
    )
    return WAIT_SCAM_DAMAGE


async def scam_add_damage_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.message.text:
        return WAIT_SCAM_DAMAGE
    context.user_data["new_damage"] = update.message.text.strip()[:100]
    context.user_data["new_proof_media"] = []
    context.user_data["new_proof_url"] = ""
    context.user_data["new_proof_text"] = ""
    await safe_reply_text(
        update.message,
        f"{EMOJI['eyes']} <b>Шаг 4/4:</b> Отправьте <b>пруфы</b>\n"
        + quote_block(
            "• Пришлите <b>фото / видео / документ</b> (можно несколько, затем нажмите «Готово»)\n"
            "• Или отправьте <b>ссылку</b> (<code>https://...</code> / <code>t.me/...</code>), текст или <code>-</code>"
        ),
        reply_markup=get_cancel_fsm_kb(),
    )
    return WAIT_SCAM_PROOF


async def _finalize_admin_scam_add(message, bot, reviewer_id: int, context: ContextTypes.DEFAULT_TYPE) -> int:
    s_id = context.user_data.get("new_id")
    s_uname = context.user_data.get("new_uname", "")
    s_extras = context.user_data.get("new_extras", [])
    s_name = context.user_data.get("new_name", "")
    s_reason = context.user_data.get("new_reason", "Мошенничество")
    s_damage = context.user_data.get("new_damage", "Не указан")
    media_list = context.user_data.get("new_proof_media", [])
    proof_url = context.user_data.get("new_proof_url", "")
    proof_text = context.user_data.get("new_proof_text", "")
    if not proof_text:
        if proof_url:
            proof_text = proof_url[:300]
        elif media_list:
            proof_text = f"Прикреплено {len(media_list)} медиафайлов"
        else:
            proof_text = "Пока без ссылки"

    prog = await safe_reply_text(message, f"{EMOJI['siren']} <i>Сохраняю запись в скам-базу...</i>")
    rec_id = db_add_or_update_scammer(
        user_id=s_id,
        username=s_uname,
        full_name=s_name,
        reason=s_reason,
        proof=proof_text,
        damage=s_damage,
        added_by=reviewer_id,
        extra_usernames=s_extras,
        proof_url=proof_url,
        proof_media_json=json.dumps(media_list, ensure_ascii=False),
        entry_type="scammer",
    )

    if prog:
        await animate_status_steps(
            prog,
            [
                f"{EMOJI['eyes']} <i>Загружаю профиль и аватар...</i>",
                f"{EMOJI['fire']} <i>Собираю красную Liquid Glass карточку...</i>",
            ],
            delay=0.18,
        )

    _, _, _, _, _, _, avatar_bytes = await validate_and_resolve_user(bot, s_id, s_uname)
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")

    card_bio = await generate_scammer_card_image(
        target_user_id=s_id,
        username=s_uname,
        full_name=s_name,
        reason=s_reason,
        damage=s_damage,
        added_at=now_str,
        case_id=rec_id,
        avatar_bytes=avatar_bytes,
        entry_type="scammer",
    )

    if prog:
        try:
            await prog.delete()
        except Exception:
            pass

    context.user_data.clear()
    await safe_reply_photo(
        message,
        photo=card_bio,
        caption=(
            f"{EMOJI['check']} <b><u>Запись #{rec_id} сохранена в скам-базе!</u></b>\n\n"
            + quote_block(f"{EMOJI['siren']} <i>При проверке этого пользователя 24/7 будет выдаваться эта красная карточка.</i>")
        ),
        reply_markup=build_scammer_kb(
            rec_id,
            proof_url=proof_url,
            is_admin=True,
            proof_media_count=len(media_list),
            entry_type="scammer",
        ),
    )
    return ConversationHandler.END


async def scam_add_proof_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_SCAM_PROOF

    msg = update.message
    media_list = context.user_data.setdefault("new_proof_media", [])
    new_item: Optional[Dict[str, str]] = None
    if getattr(msg, "photo", None):
        new_item = {"type": "photo", "file_id": msg.photo[-1].file_id}
    elif getattr(msg, "video", None):
        new_item = {"type": "video", "file_id": msg.video.file_id}
    elif getattr(msg, "document", None):
        new_item = {"type": "document", "file_id": msg.document.file_id}

    cap_txt = (msg.caption or "").strip()
    if new_item:
        if len(media_list) < 10:
            media_list.append(new_item)
        if cap_txt:
            u = extract_valid_url(cap_txt)
            if u:
                context.user_data["new_proof_url"] = u
            context.user_data["new_proof_text"] = cap_txt[:300]
        done_kb = InlineKeyboardMarkup([
            [make_btn(f"Готово (сохранить • {len(media_list)})", callback_data="scam_proof_media_done", style="success", emoji_key="check")],
            [make_btn("Отмена", callback_data="fsm_cancel", style="danger", emoji_key="cross")],
        ])
        await safe_reply_text(
            msg,
            f"{EMOJI['check']} <b>Файл добавлен</b> (<code>{len(media_list)}/10</code>).\n\n"
            + quote_block("Отправьте ещё фото/видео/документ или нажмите <b>«Готово (сохранить)»</b> ниже:"),
            reply_markup=done_kb,
        )
        return WAIT_SCAM_PROOF

    raw_proof = (msg.text or "").strip()
    if not raw_proof:
        await safe_reply_text(
            msg,
            f"{EMOJI['warn']} Отправьте фото/видео, ссылку на пруфы или <code>-</code>:",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_SCAM_PROOF

    context.user_data["new_proof_url"] = extract_valid_url(raw_proof) if raw_proof != "-" else ""
    context.user_data["new_proof_text"] = "Пока без ссылки" if raw_proof == "-" else raw_proof[:300]
    return await _finalize_admin_scam_add(msg, context.bot, update.effective_user.id, context)


async def scam_proof_media_done_cb(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not query or not update.effective_user:
        return ConversationHandler.END
    if not is_full_admin(update.effective_user.id):
        await query.answer("Доступ запрещён!", show_alert=True)
        return ConversationHandler.END
    await query.answer("Сохраняю запись...")
    if query.message:
        return await _finalize_admin_scam_add(query.message, context.bot, update.effective_user.id, context)
    context.user_data.clear()
    return ConversationHandler.END


async def susp_add_target_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message:
        return WAIT_SUSP_TARGET

    raw_txt = (update.message.text or update.message.caption or "").strip()
    if raw_txt.lower() in ("отмена", "❌ отмена", "назад", "отменить") and not getattr(update.message, "users_shared", None) and not getattr(update.message, "user_shared", None):
        await _dismiss_reply_keyboard(update.message, f"{EMOJI['cross']} Отмена...")
        context.user_data.clear()
        uid_cur = update.effective_user.id if update.effective_user else None
        await safe_reply_text(update.message, f"{EMOJI['cross']} <b>Действие отменено.</b>", reply_markup=get_admin_panel_kb(uid_cur))
        return ConversationHandler.END

    q_id, q_uname, fwd_name, val_err = extract_target_from_message(update.message)
    if val_err:
        await safe_reply_text(update.message, f"{EMOJI['no_entry']} {val_err}", reply_markup=get_cancel_fsm_kb())
        return WAIT_SUSP_TARGET

    if not q_id and not q_uname:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Некорректный ввод! Укажите <code>@username</code> или числовой <b>ID</b>:",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_SUSP_TARGET

    await _dismiss_reply_keyboard(update.message, f"{EMOJI['search']} Проверяю...")
    is_valid, err_text, tg_id, tg_uname, tg_extras, tg_name, _ = await validate_and_resolve_user(
        context.bot, q_id, q_uname
    )
    if not is_valid:
        await safe_reply_text(update.message, f"{EMOJI['no_entry']} {err_text}", reply_markup=get_cancel_fsm_kb())
        return WAIT_SUSP_TARGET

    final_id = tg_id or q_id
    final_uname = tg_uname or q_uname
    final_name = tg_name or fwd_name or (f"@{final_uname}" if final_uname else f"ID {final_id}")

    context.user_data["new_id"] = final_id
    context.user_data["new_uname"] = final_uname
    context.user_data["new_extras"] = tg_extras
    context.user_data["new_name"] = final_name

    note_kb = InlineKeyboardMarkup([
        [make_btn("Пропустить (без заметки)", callback_data="susp_note_skip", style="primary", emoji_key="check")],
        [make_btn("Отмена", callback_data="fsm_cancel", style="danger", emoji_key="cross")],
    ])
    await safe_reply_text(
        update.message,
        f"{EMOJI['check']} Объект определён: <b>{esc(final_name)}</b> "
        f"(<code>{final_id or 'ID неизвестен'}</code> / <code>@{esc(final_uname or 'нет')}</code>)\n\n"
        + quote_block("<b>Шаг 2/2:</b> Напишите краткую причину отметки (или нажмите <b>«Пропустить»</b>):"),
        reply_markup=note_kb,
    )
    return WAIT_SUSP_NOTE


async def _finalize_suspicious_add(message, bot, reviewer_id: int, context: ContextTypes.DEFAULT_TYPE, note: str) -> int:
    s_id = context.user_data.get("new_id")
    s_uname = context.user_data.get("new_uname", "")
    s_extras = context.user_data.get("new_extras", [])
    s_name = context.user_data.get("new_name", "")
    clean_note = note.strip()[:220] if note and note.strip() != "-" else "Подозрительная активность (по решению администрации)"

    rec_id = db_add_or_update_scammer(
        user_id=s_id,
        username=s_uname,
        full_name=s_name,
        reason=clean_note,
        proof="Без пруфов (подозрительный)",
        damage="Подозрительный профиль",
        added_by=reviewer_id,
        extra_usernames=s_extras,
        entry_type="suspicious",
    )
    _, _, _, _, _, _, avatar_bytes = await validate_and_resolve_user(bot, s_id, s_uname)
    t_key = build_target_key(s_id, s_uname)
    trust_score = db_get_trust_state(t_key, user_id=s_id, username=s_uname)["score"]
    card_bio = await generate_scammer_card_image(
        target_user_id=s_id,
        username=s_uname,
        full_name=s_name,
        reason=clean_note,
        damage="Подозрительный профиль",
        added_at=datetime.now().strftime("%d.%m.%Y %H:%M"),
        case_id=rec_id,
        avatar_bytes=avatar_bytes,
        entry_type="suspicious",
        trust_score=trust_score,
    )
    context.user_data.clear()
    await safe_reply_photo(
        message,
        photo=card_bio,
        caption=(
            f"{EMOJI['warn']} <b><u>Подозрительный профиль #{rec_id} добавлен!</u></b>\n\n"
            + quote_block(f"<i>При проверке будет отображаться статус «Подозрительный». Вы всегда можете убрать его кнопкой ниже.</i>")
        ),
        reply_markup=build_scammer_kb(rec_id, is_admin=True, entry_type="suspicious"),
    )
    return ConversationHandler.END


async def susp_add_note_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.message.text or not update.effective_user:
        return WAIT_SUSP_NOTE
    return await _finalize_suspicious_add(
        update.message, context.bot, update.effective_user.id, context, update.message.text
    )


async def susp_note_skip_cb(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not query or not update.effective_user:
        return ConversationHandler.END
    if not is_full_admin(update.effective_user.id):
        await query.answer("Доступ запрещён!", show_alert=True)
        return ConversationHandler.END
    await query.answer("Добавляю без заметки...")
    if query.message:
        return await _finalize_suspicious_add(query.message, context.bot, update.effective_user.id, context, "-")
    context.user_data.clear()
    return ConversationHandler.END


async def bulk_chat_reason_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_BULK_CHAT_REASON
    if not is_full_admin(update.effective_user.id):
        return ConversationHandler.END

    reason = (update.message.text or update.message.caption or "").strip()
    if not reason:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Введите текстовую причину занесения чата (например, <code>скам тима</code>):",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_BULK_CHAT_REASON

    context.user_data["bulk_reason"] = reason[:300]
    await safe_reply_text(
        update.message,
        f"{EMOJI['fire']} <b>Шаг 2/4:</b> Укажите <b>сумму ущерба</b>\n"
        + quote_block("<i>Например:</i> <code>100 TON</code>, <code>500$</code> <i>или отправьте</i> <code>-</code>, <i>если суммы ущерба нет:</i>"),
        reply_markup=get_cancel_fsm_kb(),
    )
    return WAIT_BULK_CHAT_DAMAGE


async def bulk_chat_damage_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_BULK_CHAT_DAMAGE
    if not is_full_admin(update.effective_user.id):
        return ConversationHandler.END

    raw = (update.message.text or update.message.caption or "").strip()
    if not raw:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Укажите сумму ущерба или отправьте <code>-</code>:",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_BULK_CHAT_DAMAGE

    context.user_data["bulk_damage"] = "Не указан" if raw == "-" else raw[:100]
    await safe_reply_text(
        update.message,
        f"{EMOJI['eyes']} <b>Шаг 3/4:</b> Отправьте <b>ссылку на пруфы</b>\n"
        + quote_block(
            "Опубликуйте пост с доказательствами в канал и отправьте ссылку сюда (<code>https://t.me/...</code>), "
            "либо отправьте <code>-</code>, чтобы пропустить:"
        ),
        reply_markup=get_cancel_fsm_kb(),
    )
    return WAIT_BULK_CHAT_PROOF


async def bulk_chat_proof_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_BULK_CHAT_PROOF
    if not is_full_admin(update.effective_user.id):
        return ConversationHandler.END

    raw = (update.message.text or update.message.caption or "").strip()
    if not raw:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Отправьте ссылку на пруфы (<code>https://t.me/...</code>) или <code>-</code>:",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_BULK_CHAT_PROOF

    if raw == "-":
        proof_url = ""
        proof_text = "Пока без ссылки"
    else:
        proof_url = extract_valid_url(raw)
        if not proof_url:
            await safe_reply_text(
                update.message,
                f"{EMOJI['warn']} Не найдена корректная ссылка!\n\n"
                + quote_block("Отправьте ссылку на пост с пруфами (<code>https://t.me/...</code>) или прочерк <code>-</code>:"),
                reply_markup=get_cancel_fsm_kb(),
            )
            return WAIT_BULK_CHAT_PROOF
        proof_text = proof_url[:300]

    context.user_data["bulk_proof_url"] = proof_url
    context.user_data["bulk_proof_text"] = proof_text
    rep_link_hint = (context.user_data.get("bulk_report_link") or "").strip()
    rep_hint_line = (
        f"\n• <b>Чат из заявки:</b> <code>{esc(clip_text(rep_link_hint, 140))}</code>"
        if rep_link_hint
        else ""
    )

    await safe_reply_text(
        update.message,
        f"{EMOJI['siren']} <b>Шаг 4/4:</b> Выберите или отправьте <b>целевой чат</b>\n\n"
        + quote_block(
            "Вы можете сделать это любым удобным способом:\n"
            "• Нажмите кнопку <b>«Поделиться чатом»</b> под строкой ввода\n"
            "• Отправьте ссылку на чат (<code>https://t.me/...</code>)\n"
            "• Отправьте числовой ID чата (<code>-100...</code>)\n"
            "• Перешлите любое сообщение из этого чата"
            + rep_hint_line
        ),
        reply_markup=build_select_chat_reply_kb(),
    )
    return WAIT_BULK_CHAT_TARGET


async def bulk_chat_target_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_BULK_CHAT_TARGET
    if not is_full_admin(update.effective_user.id):
        return ConversationHandler.END

    msg = update.message
    raw_txt = (msg.text or msg.caption or "").strip()
    if raw_txt.lower() in ("отмена", "❌ отмена", "назад", "отменить") and not getattr(msg, "chat_shared", None):
        await _dismiss_reply_keyboard(msg, f"{EMOJI['cross']} Отмена...")
        context.user_data.clear()
        await safe_reply_text(msg, f"{EMOJI['cross']} <b>Занесение чата отменено.</b>", reply_markup=get_admin_panel_kb(update.effective_user.id))
        return ConversationHandler.END

    chat_id, chat_ref, title_hint, invite_link, err_text = _extract_chat_target_from_message(msg)
    if err_text:
        await safe_reply_text(msg, f"{EMOJI['warn']} {esc(err_text)}", reply_markup=build_select_chat_reply_kb())
        return WAIT_BULK_CHAT_TARGET

    reason = context.user_data.get("bulk_reason", "Скам-чат")
    damage = context.user_data.get("bulk_damage", "Не указан")
    proof_url = context.user_data.get("bulk_proof_url", "")
    proof_text = context.user_data.get("bulk_proof_text", "Пока без ссылки")

    await _dismiss_reply_keyboard(msg, f"{EMOJI['siren']} Подключаюсь к чату...")
    status_msg = await safe_reply_text(
        msg,
        f"{EMOJI['refresh']} <b>Сканирую чат...</b>\n\n"
        + quote_block("<i>Подключаюсь к чату и подготавливаю чтение сообщений...</i>"),
    )

    last_prog_ts = 0.0

    async def _on_scan_progress(msg_cnt: int, uid_cnt: int) -> None:
        nonlocal last_prog_ts
        now_t = time.time()
        if not status_msg or (now_t - last_prog_ts) < 2.0:
            return
        last_prog_ts = now_t
        try:
            await status_msg.edit_text(
                f"{EMOJI['refresh']} <b>Считываю сообщения чата...</b>\n\n"
                + quote_block(
                    f"• <b>Обработано сообщений:</b>  <code>{msg_cnt}</code>\n"
                    f"• <b>Уникальных ID извлечено:</b>  <code>{uid_cnt}</code>"
                )
            )
        except Exception:
            pass

    scan_res = await _scan_chat_and_collect_users(
        bot=context.bot,
        chat_id=chat_id,
        chat_ref=chat_ref,
        chat_title_hint=title_hint,
        invite_link=invite_link,
        invoking_admin_id=update.effective_user.id,
        progress_cb=_on_scan_progress,
    )

    users_found = scan_res.get("users") or []
    chat_title_disp = scan_res.get("chat_title") or chat_ref or str(chat_id or "Чат")
    resolved_cid = scan_res.get("chat_id")
    messages_scanned = int(scan_res.get("messages_scanned") or 0)
    sources_used = scan_res.get("sources_used") or []
    scan_note = (scan_res.get("note") or "").strip()

    if users_found and status_msg:
        try:
            await status_msg.edit_text(
                f"{EMOJI['siren']} <b>Заношу участников в скам-базу...</b>\n\n"
                + quote_block(
                    f"• <b>Чат:</b>  <b>{esc(clip_text(chat_title_disp, 60))}</b>\n"
                    f"• <b>Уникальных ID к занесению:</b>  <code>{len(users_found)}</code>"
                )
            )
        except Exception:
            pass

    bulk_stats = db_bulk_add_chat_scammers(
        users=users_found,
        reason=reason,
        damage=damage,
        proof_url=proof_url,
        proof_text=proof_text,
        added_by=update.effective_user.id,
    )

    bulk_report_id = context.user_data.get("bulk_report_id")

    fb_saved = False
    if bulk_stats["inserted"] > 0 or bulk_stats["updated"] > 0:
        try:
            fb_saved = await asyncio.to_thread(firebase_manager.upload_db_to_cloud, True)
        except Exception:
            fb_saved = False

    if bulk_report_id:
        try:
            rep_row = db_get_scam_report(int(bulk_report_id))
            if rep_row and rep_row["status"] in ("pending", "on_hold"):
                try:
                    old_mids = json.loads(rep_row["admin_msg_ids_json"] or "[]")
                except Exception:
                    old_mids = []
                await delete_previous_admin_report_messages(context.bot, rep_row["assigned_admin_id"], old_mids)
                db_finalize_report(int(bulk_report_id), status="accepted", admin_id=update.effective_user.id)
                try:
                    await safe_send_message(
                        context.bot,
                        chat_id=int(rep_row["reporter_id"]),
                        text=(
                            f"{EMOJI['check']} <b><u>Ваша заявка на скам-чат #{bulk_report_id} принята!</u></b>\n\n"
                            + quote_block(
                                f"{EMOJI['siren']} Участники чата обработаны администратором "
                                f"(добавлено новых: <code>{bulk_stats['inserted']}</code>, "
                                f"обновлено: <code>{bulk_stats['updated']}</code>).\n\n"
                                f"<i>Спасибо за помощь в защите сообщества!</i>"
                            )
                        ),
                    )
                except Exception:
                    pass
        except Exception:
            pass

    context.user_data.clear()

    proof_disp = f'<a href="{esc_attr(proof_url)}">Открыть пруфы</a>' if proof_url else "<code>Не указана</code>"
    cid_disp = f"<code>{resolved_cid}</code>" if resolved_cid else "<code>Не определён</code>"
    sources_disp = ", ".join(sources_used) if sources_used else "Прямой доступ не получен"
    note_block = f"\n\n{EMOJI['warn']} <b>Примечание:</b>\n" + quote_block(f"<i>{esc(scan_note)}</i>") if scan_note else ""

    summary_html = (
        f"{EMOJI['check'] if users_found else EMOJI['warn']} <b><u>ЗАНОС ЧАТА ЗАВЕРШЁН</u></b>\n\n"
        + quote_block(
            f"• <b>Чат:</b>  <b>{esc(clip_text(chat_title_disp, 60))}</b>\n"
            f"• <b>Chat ID:</b>  {cid_disp}\n"
            f"• <b>Источники:</b>  <i>{esc(sources_disp)}</i>\n"
            f"• <b>Сообщений считано:</b>  <code>{messages_scanned}</code>\n"
            f"• <b>Уникальных ID извлечено:</b>  <code>{len(users_found)}</code>\n"
            f"• <b>Добавлено новых:</b>  <code>{bulk_stats['inserted']}</code>\n"
            f"• <b>Обновлено существующих:</b>  <code>{bulk_stats['updated']}</code>\n"
            f"• <b>Причина:</b>  <i>{esc(clip_text(reason, 120))}</i>\n"
            f"• <b>Ущерб:</b>  <code>{esc(clip_text(damage, 60))}</code>\n"
            f"• <b>Пруфы:</b>  {proof_disp}"
        )
        + note_block
    )

    if status_msg:
        try:
            await status_msg.edit_text(summary_html, reply_markup=get_admin_panel_kb(update.effective_user.id))
            return ConversationHandler.END
        except BadRequest as e:
            if "emoji" in str(e).lower() or "icon" in str(e).lower():
                await status_msg.edit_text(summary_html, reply_markup=rebuild_markup_without_icons(get_admin_panel_kb(update.effective_user.id)))
                return ConversationHandler.END
        except Exception:
            pass

    await safe_reply_text(msg, summary_html, reply_markup=get_admin_panel_kb(update.effective_user.id))
    return ConversationHandler.END


async def guar_add_target_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message:
        return WAIT_GUAR_TARGET

    raw_txt = (update.message.text or update.message.caption or "").strip()
    if raw_txt.lower() in ("отмена", "❌ отмена", "назад", "отменить") and not getattr(update.message, "users_shared", None) and not getattr(update.message, "user_shared", None):
        await _dismiss_reply_keyboard(update.message, f"{EMOJI['cross']} Отмена...")
        context.user_data.clear()
        uid_cur = update.effective_user.id if update.effective_user else None
        await safe_reply_text(update.message, f"{EMOJI['cross']} <b>Действие отменено.</b>", reply_markup=get_admin_panel_kb(uid_cur))
        return ConversationHandler.END

    q_id, q_uname, fwd_name, val_err = extract_target_from_message(update.message)
    if val_err:
        await safe_reply_text(update.message, f"{EMOJI['no_entry']} {val_err}", reply_markup=get_cancel_fsm_kb())
        return WAIT_GUAR_TARGET

    if not q_id and not q_uname:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Некорректный ввод! Укажите <code>@username</code> или числовой <b>ID</b>:",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_GUAR_TARGET

    await _dismiss_reply_keyboard(update.message, f"{EMOJI['search']} Проверяю...")
    is_valid, err_text, tg_id, tg_uname, tg_extras, tg_name, _ = await validate_and_resolve_user(
        context.bot, q_id, q_uname
    )
    if not is_valid:
        await safe_reply_text(update.message, f"{EMOJI['no_entry']} {err_text}", reply_markup=get_cancel_fsm_kb())
        return WAIT_GUAR_TARGET

    final_id = tg_id or q_id
    final_uname = tg_uname or q_uname
    final_name = tg_name or fwd_name or (f"@{final_uname}" if final_uname else f"ID {final_id}")

    context.user_data["new_id"] = final_id
    context.user_data["new_uname"] = final_uname
    context.user_data["new_extras"] = tg_extras
    context.user_data["new_name"] = final_name

    role_type = context.user_data.get("guar_role_type", "guarantor")
    role_lbl = "Проверенный человек" if role_type == "verified" else "Гарант"
    await safe_reply_text(
        update.message,
        f"{EMOJI['check']} {role_lbl} определён: <b>{esc(final_name)}</b> "
        f"(<code>{final_id or 'ID неизвестен'}</code> / <code>@{esc(final_uname or 'нет')}</code>)\n\n"
        + quote_block("<b>Шаг 2/2:</b> Введите <b>заметку / информацию</b> (например: владелец проекта, депозит и т.д. или <code>-</code>):"),
        reply_markup=get_cancel_fsm_kb(),
    )
    return WAIT_GUAR_NOTE


async def guar_add_note_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.message.text or not update.effective_user:
        return WAIT_GUAR_NOTE

    role_type = context.user_data.get("guar_role_type", "guarantor")
    is_ver = (role_type == "verified")
    default_note = "Проверенный участник базы" if is_ver else "Официальный проверенный гарант"

    raw_note = update.message.text.strip()
    g_note = default_note if raw_note == "-" else raw_note[:200]

    g_id = context.user_data.get("new_id")
    g_uname = context.user_data.get("new_uname", "")
    g_extras = context.user_data.get("new_extras", [])
    g_name = context.user_data.get("new_name", "")

    prog = await safe_reply_text(
        update.message,
        f"{EMOJI['shield']} <i>Сохраняю {'проверенного' if is_ver else 'гаранта'} в базу...</i>",
    )
    rec_id = db_add_or_update_guarantor(
        user_id=g_id,
        username=g_uname,
        full_name=g_name,
        note=g_note,
        added_by=update.effective_user.id,
        extra_usernames=g_extras,
        role_type=role_type,
    )

    if prog:
        await animate_status_steps(
            prog,
            [
                f"{EMOJI['eyes']} <i>Загружаю профиль и аватар...</i>",
                f"{EMOJI['crown']} <i>Собираю Liquid Glass карточку...</i>",
            ],
            delay=0.18,
        )

    _, _, _, _, _, _, avatar_bytes = await validate_and_resolve_user(context.bot, g_id, g_uname)
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")

    card_bio = await generate_guarantor_card_image(
        target_user_id=g_id,
        username=g_uname,
        full_name=g_name,
        note=g_note,
        added_at=now_str,
        guar_id=rec_id,
        avatar_bytes=avatar_bytes,
        role_type=role_type,
    )

    if prog:
        try:
            await prog.delete()
        except Exception:
            pass

    context.user_data.clear()
    done_title = (
        f"Проверенный человек #{rec_id} добавлен в базу!"
        if is_ver
        else f"Гарант #{rec_id} добавлен в базу!"
    )
    await safe_reply_photo(
        update.message,
        photo=card_bio,
        caption=(
            f"{EMOJI['check']} <b><u>{done_title}</u></b>\n\n"
            + quote_block(f"{EMOJI['crown']} <i>При проверке этого пользователя 24/7 будет выдаваться подтверждённая карточка.</i>")
        ),
        reply_markup=build_guarantor_kb(rec_id, is_admin=True, role_type=role_type),
    )
    return ConversationHandler.END


# =====================================================================
# ЛИЧНЫЕ КАТАЛОГИ РУЧЕННИКОВ ГАРАНТОВ
# =====================================================================
def build_vouch_menu_view(owner_user_id: int) -> Tuple[str, InlineKeyboardMarkup]:
    cats = db_get_guarantor_catalogs(owner_user_id)
    btn_rows: List[List[InlineKeyboardButton]] = [
        [make_btn("Создать каталог", callback_data="vouch_cat_create", style="success", emoji_key="plus")],
    ]
    if not cats:
        text = (
            f"{EMOJI['shield']} <b><u>ЗАНОС СВОИХ РУЧЕННИКОВ</u></b>\n\n"
            + quote_block(
                "У вас пока нет созданных каталогов.\n\n"
                "<i>Создайте каталог (например: «Рученники Кракате»), а затем добавьте туда людей "
                "с суммой ручения (например: «Руч до 300 долларов»).</i>"
            )
        )
    else:
        lines = []
        for c in cats:
            cnt = int(c["vouches_count"] or 0)
            lines.append(f"• <b>{esc(c['title'])}</b> - <code>{cnt}</code> чел.")
            btn_rows.append([
                make_btn(f"{c['title'][:36]} ({cnt})", callback_data=f"vouch_cat_view:{c['id']}", emoji_key="shield")
            ])
        text = (
            f"{EMOJI['shield']} <b><u>МОИ КАТАЛОГИ РУЧЕННИКОВ</u></b>  •  <code>{len(cats)}</code>\n\n"
            + quote_block("\n".join(lines))
            + "\n\n<i>Откройте нужный каталог, чтобы занести или удалить рученника:</i>"
        )
    btn_rows.append([make_btn("Главное меню", callback_data="main_home", emoji_key="gear")])
    return text, InlineKeyboardMarkup(btn_rows)


def build_vouch_catalog_view(cat_row: sqlite3.Row) -> Tuple[str, InlineKeyboardMarkup]:
    cat_id = int(cat_row["id"])
    vouches = db_get_catalog_vouches(cat_id)
    btn_rows: List[List[InlineKeyboardButton]] = [
        [make_btn("Занести рученника (Занести гаранта своего)", callback_data=f"vouch_add_start:{cat_id}", style="success", emoji_key="plus")],
    ]
    if not vouches:
        body = "<i>В этом каталоге пока нет рученников. Нажмите кнопку выше, чтобы добавить первого.</i>"
    else:
        lines = []
        for v in vouches:
            tag = f"@{v['target_username']}" if v["target_username"] else f"ID {v['target_user_id']}"
            disp = v["target_name"] or tag
            lines.append(f"• <b>{esc(clip_text(disp, 26))}</b> (<code>{esc(tag)}</code>) • <code>{esc(clip_text(v['limit_text'], 34))}</code>")
            btn_rows.append([
                make_btn(f"Убрать {tag[:22]}", callback_data=f"vouch_item_del:{v['id']}:{cat_id}", style="danger", emoji_key="trash")
            ])
        body = "\n".join(lines)

    btn_rows.append([
        make_btn("Удалить каталог", callback_data=f"vouch_cat_del:{cat_id}", style="danger", emoji_key="trash"),
        make_btn("К каталогам", callback_data="vouch_menu", emoji_key="shield"),
    ])
    btn_rows.append([make_btn("Главное меню", callback_data="main_home", emoji_key="gear")])
    text = (
        f"{EMOJI['shield']} <b><u>КАТАЛОГ: {esc(cat_row['title'])}</u></b>  •  <code>{len(vouches)} чел.</code>\n\n"
        + quote_block(body)
    )
    return text, InlineKeyboardMarkup(btn_rows)


async def vouch_cat_title_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.message.text or not update.effective_user:
        return WAIT_VOUCH_CAT_TITLE
    user = update.effective_user
    if not db_find_guarantor(user_id=user.id, username=user.username or ""):
        context.user_data.clear()
        return ConversationHandler.END

    title = update.message.text.strip()[:80]
    if not title:
        await safe_reply_text(update.message, f"{EMOJI['warn']} Введите название каталога:", reply_markup=get_cancel_fsm_kb())
        return WAIT_VOUCH_CAT_TITLE

    owner_name = " ".join(p for p in (user.first_name, user.last_name) if p).strip() or f"ID {user.id}"
    cat_id = db_create_guarantor_catalog(user.id, user.username or "", owner_name, title)
    context.user_data.clear()
    cat_row = db_get_guarantor_catalog_by_id(cat_id)
    if cat_row:
        v_text, v_kb = build_vouch_catalog_view(cat_row)
        await safe_reply_text(update.message, f"{EMOJI['check']} <b>Каталог создан!</b>\n\n" + v_text, reply_markup=v_kb)
    return ConversationHandler.END


async def vouch_target_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_VOUCH_TARGET
    user = update.effective_user
    if not db_find_guarantor(user_id=user.id, username=user.username or ""):
        context.user_data.clear()
        return ConversationHandler.END

    raw_txt = (update.message.text or update.message.caption or "").strip()
    if raw_txt.lower() in ("отмена", "❌ отмена", "назад", "отменить") and not getattr(update.message, "users_shared", None) and not getattr(update.message, "user_shared", None):
        await _dismiss_reply_keyboard(update.message, f"{EMOJI['cross']} Отмена...")
        context.user_data.clear()
        v_text, v_kb = build_vouch_menu_view(user.id)
        await safe_reply_text(update.message, v_text, reply_markup=v_kb)
        return ConversationHandler.END

    q_id, q_uname, fwd_name, val_err = extract_target_from_message(update.message)
    if val_err:
        await safe_reply_text(update.message, f"{EMOJI['no_entry']} {val_err}", reply_markup=get_cancel_fsm_kb())
        return WAIT_VOUCH_TARGET
    if not q_id and not q_uname:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Укажите <code>@username</code>, числовой <b>ID</b> или перешлите сообщение:",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_VOUCH_TARGET

    await _dismiss_reply_keyboard(update.message, f"{EMOJI['search']} Проверяю...")
    is_valid, err_text, tg_id, tg_uname, _, tg_name, _ = await validate_and_resolve_user(
        context.bot, q_id, q_uname, fetch_avatar=False
    )
    if not is_valid:
        await safe_reply_text(update.message, f"{EMOJI['no_entry']} {err_text}", reply_markup=get_cancel_fsm_kb())
        return WAIT_VOUCH_TARGET

    final_id = tg_id or q_id
    final_uname = tg_uname or q_uname
    final_name = tg_name or fwd_name or (f"@{final_uname}" if final_uname else f"ID {final_id}")
    context.user_data["vouch_target_id"] = final_id
    context.user_data["vouch_target_uname"] = final_uname
    context.user_data["vouch_target_name"] = final_name

    await safe_reply_text(
        update.message,
        f"{EMOJI['check']} Пользователь: <b>{esc(final_name)}</b> "
        f"(<code>{final_id or 'ID неизвестен'}</code> / <code>@{esc(final_uname or 'нет')}</code>)\n\n"
        + quote_block(
            "<b>Шаг 2/2:</b> Укажите сумму или условие ручения\n"
            "(например: <code>Руч до 300 долларов</code> или <code>Руч до 200 долларов</code>):"
        ),
        reply_markup=get_cancel_fsm_kb(),
    )
    return WAIT_VOUCH_LIMIT


async def vouch_limit_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.message.text or not update.effective_user:
        return WAIT_VOUCH_LIMIT
    user = update.effective_user
    if not db_find_guarantor(user_id=user.id, username=user.username or ""):
        context.user_data.clear()
        return ConversationHandler.END

    cat_id = context.user_data.get("vouch_cat_id")
    cat_row = db_get_guarantor_catalog_by_id(int(cat_id)) if cat_id else None
    if not cat_row or int(cat_row["owner_user_id"]) != int(user.id):
        context.user_data.clear()
        return ConversationHandler.END

    limit_text = update.message.text.strip()[:100] or "Личное ручение"
    db_add_guarantor_vouch(
        catalog_id=int(cat_id),
        owner_user_id=user.id,
        target_user_id=context.user_data.get("vouch_target_id"),
        target_username=context.user_data.get("vouch_target_uname", ""),
        target_name=context.user_data.get("vouch_target_name", ""),
        limit_text=limit_text,
    )
    t_name = context.user_data.get("vouch_target_name", "")
    context.user_data.clear()
    v_text, v_kb = build_vouch_catalog_view(cat_row)
    await safe_reply_text(
        update.message,
        f"{EMOJI['check']} <b>Рученик {esc(t_name)} занесён!</b> (<code>{esc(limit_text)}</code>)\n\n" + v_text,
        reply_markup=v_kb,
    )
    return ConversationHandler.END


def build_mods_manage_view() -> Tuple[str, InlineKeyboardMarkup]:
    mods = db_get_moderators()
    btn_rows: List[List[InlineKeyboardButton]] = [
        [make_btn("Выдать модератора", callback_data="adm_mod_add", style="success", emoji_key="plus")],
    ]
    if not mods:
        text = (
            f"{EMOJI['shield']} <b><u>УПРАВЛЕНИЕ МОДЕРАТОРАМИ</u></b>\n\n"
            + quote_block(
                "Модераторы пока не назначены.\n\n"
                "<i>Модератор получает только входящие заявки на добавление скамеров и может "
                "принять или отклонить их. Доступ к админ-панели и управлению базой у него закрыт.</i>"
            )
        )
    else:
        lines = []
        for idx, m in enumerate(mods, start=1):
            uname = f"@{m['username']}" if m["username"] else "без username"
            name_disp = esc(clip_text(m["full_name"] or uname, 24))
            lines.append(
                f"{idx}. <b>{name_disp}</b>  •  <code>{esc(uname)}</code>  •  <code>ID {m['user_id']}</code>"
            )
            btn_rows.append([
                make_btn(
                    f"Снять: {m['full_name'] or uname}"[:38],
                    callback_data=f"adm_mod_del:{m['user_id']}",
                    emoji_key="trash",
                )
            ])
        text = (
            f"{EMOJI['shield']} <b><u>МОДЕРАТОРЫ ЗАЯВОК</u></b>  •  <code>Всего: {len(mods)}</code>\n\n"
            + quote_block("\n".join(lines))
            + "\n\n"
            + quote_block(
                "<i>Права модератора: только получение и рассмотрение входящих жалоб на скамеров.</i>"
            )
        )

    btn_rows.append([make_btn("Админ-панель", callback_data="admin_panel", emoji_key="gear")])
    return text, InlineKeyboardMarkup(btn_rows)


def build_channel_manage_view() -> Tuple[str, InlineKeyboardMarkup]:
    chan_id, chan_uname, chan_title = db_get_proof_channel()
    ic_id = db_get_inline_cache_chat_id()
    btn_rows: List[List[InlineKeyboardButton]] = [
        [make_btn("Указать канал вручную", callback_data="adm_channel_set", emoji_key="gear")],
    ]
    ic_status = (
        f"<code>Подключён ({ic_id})</code>"
        if ic_id
        else "<code>Не настроен (кэшируются проверки из бота)</code>"
    )
    if chan_id:
        title_safe = esc(chan_title or "Канал пруфов")
        link_disp = f"<code>@{esc(chan_uname)}</code>" if chan_uname else f"<code>ID {chan_id}</code> (приватный)"
        text = (
            f"{EMOJI['eyes']} <b><u>КАНАЛ ПУБЛИКАЦИИ ПРУФОВ</u></b>\n\n"
            + quote_block(
                f"{EMOJI['check']} <b>Статус:</b>  <code>Подключён</code>\n"
                f"• <b>Название:</b>  <b>{title_safe}</b>\n"
                f"• <b>Адрес / ID:</b>  {link_disp}\n"
                f"• <b>Chat ID:</b>  <code>{chan_id}</code>\n"
                f"• <b>Тех. чат inline-кэша:</b>  {ic_status}"
            )
            + "\n\n"
            + quote_block(
                "<i>При принятии любой заявки на скамера бот автоматически публикует пост с пруфами "
                "в этот канал, копирует ссылку на сообщение и прикрепляет её к карточке скамера.</i>"
            )
        )
        btn_rows.append([make_btn("Отвязать канал", callback_data="adm_channel_clear", emoji_key="trash")])
    else:
        text = (
            f"{EMOJI['eyes']} <b><u>КАНАЛ ПУБЛИКАЦИИ ПРУФОВ</u></b>\n\n"
            + quote_block(
                f"{EMOJI['warn']} <b>Статус:</b>  <code>Не привязан</code>\n"
                f"• <b>Тех. чат inline-кэша:</b>  {ic_status}\n\n"
                "Добавьте бота <code>" + esc(BOT_USERNAME) + "</code> в нужный канал со всеми правами администратора - "
                "бот подключит канал автоматически.\n\n"
                "<i>Либо нажмите «Указать канал вручную» ниже и перешлите пост из канала.</i>"
            )
        )

    btn_rows.append([make_btn("Канал inline-кэша", callback_data="adm_inline_cache_set", emoji_key="eyes")])
    if ic_id:
        btn_rows.append([make_btn("Сбросить inline-кэш канал", callback_data="adm_inline_cache_clear", emoji_key="trash")])
    btn_rows.append([make_btn("Админ-панель", callback_data="admin_panel", emoji_key="gear")])
    return text, InlineKeyboardMarkup(btn_rows)


def build_firebase_manage_view() -> Tuple[str, InlineKeyboardMarkup]:
    db_size = DB_PATH.stat().st_size if DB_PATH.exists() else 0
    recs_total = firebase_manager._count_local_records(DB_PATH)
    conn_state = "Подключено" if firebase_manager.initialized else "Отключено"
    text = (
        f"{EMOJI['refresh']} <b><u>ОБЛАКО FIREBASE  •  {esc(firebase_manager.display_name.upper())}</u></b>\n\n"
        + quote_block(
            f"{EMOJI['check'] if firebase_manager.initialized else EMOJI['warn']} <b>Статус:</b>  <code>{conn_state}</code>\n"
            f"• <b>Проект:</b>  <code>{esc(firebase_manager.project_id)}</code>\n"
            f"• <b>Коллекция:</b>  <code>{esc(firebase_manager.collection_name)}</code>\n"
            f"• <b>Документ:</b>  <code>{esc(firebase_manager.doc_name)}</code>\n"
            f"• <b>Локальный файл:</b>  <code>{esc(DB_PATH.name)}</code> (<code>{db_size:,}</code> байт, <code>{recs_total}</code> записей)\n"
            f"• <b>Последняя синхронизация:</b>  <i>{esc(firebase_manager.last_sync_status)}</i>"
        )
        + "\n\n"
        + quote_block(
            "<i>База хранится в новой отдельной ячейке Firestore (telegram_scam_base) в виде сжатого "
            "архива base.db и автоматически синхронизируется каждые 60 сек + при выходе.</i>"
        )
    )
    kb = InlineKeyboardMarkup([
        [make_btn("Сохранить в облако сейчас", callback_data="adm_fb_sync", style="success", emoji_key="check")],
        [make_btn("Восстановить из облака", callback_data="adm_fb_restore", emoji_key="refresh")],
        [make_btn("Загрузить JSON ключ", callback_data="adm_fb_upload", emoji_key="lock")],
        [make_btn("Админ-панель", callback_data="admin_panel", emoji_key="gear")],
    ])
    return text, kb


def build_mtproto_manage_view(viewer_id: Optional[int] = None) -> Tuple[str, InlineKeyboardMarkup]:
    mt_ok, mt_msg = _is_mtproto_ready()
    api_id, api_hash = _get_mtproto_credentials()
    masked_hash = f"{api_hash[:4]}...{api_hash[-4:]}" if len(api_hash) >= 10 else ("задан" if api_hash else "нет")
    has_session = bool(db_get_setting("mtproto_string_session", "").strip())
    status_line = f"Активен ({mt_msg})" if mt_ok else f"Не готов ({mt_msg})"

    user_extra = ""
    user_info = db_get_mtproto_user_info()
    if is_primary_phone_admin(viewer_id):
        if user_info["session"]:
            ph_disp = user_info["phone"] or "подключён"
            lbl_disp = user_info["label"] or "Telegram-профиль"
            user_extra = f"\n• <b>Личный аккаунт:</b>  <code>{esc(ph_disp)}</code> ({esc(lbl_disp)})"
        else:
            user_extra = "\n• <b>Личный аккаунт:</b>  <code>не подключён</code>"

    text = (
        f"{EMOJI['lock']} <b><u>ОПРЕДЕЛИТЕЛЬ ID (MTPROTO)</u></b>\n\n"
        + quote_block(
            f"{EMOJI['check'] if mt_ok else EMOJI['warn']} <b>Статус:</b>  <code>{esc(status_line)}</code>\n"
            f"• <b>API_ID:</b>  <code>{api_id or 'не задан'}</code>\n"
            f"• <b>API_HASH:</b>  <code>{esc(masked_hash)}</code>\n"
            f"• <b>Сохранённая сессия:</b>  <code>{'Да' if has_session else 'Будет создана при первом поиске'}</code>"
            f"{user_extra}"
        )
        + "\n\n"
        + quote_block(
            "<b>Как работает авто-определитель ID:</b>\n"
            "• По пересланным сообщениям, ответам, кнопке «Выбрать пользователя» и общим группам ID определяется мгновенно и без ключей.\n"
            "• Для глобального определения ID любого <code>@username</code> (даже если человек ни разу не писал боту) подключается официальный MTProto API Telegram (<code>contacts.ResolveUsernameRequest</code>)."
        )
    )
    rows: List[List[InlineKeyboardButton]] = [
        [make_btn("Задать API_ID и API_HASH", callback_data="adm_mtproto_set", style="primary", emoji_key="lock")],
    ]
    if is_primary_phone_admin(viewer_id):
        rows.append([make_btn("Добавить свой номер телефона", callback_data="adm_phone_start", style="primary", emoji_key="lock")])
        if user_info["session"]:
            rows.append([make_btn("Отключить личный номер", callback_data="adm_phone_clear", style="danger", emoji_key="trash")])
    if api_id or api_hash:
        rows.append([make_btn("Удалить ключи MTProto", callback_data="adm_mtproto_clear", style="danger", emoji_key="trash")])
    rows.append([make_btn("Админ-панель", callback_data="admin_panel", emoji_key="gear")])
    return text, InlineKeyboardMarkup(rows)


async def mtproto_api_set_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_MTPROTO_API
    if not is_full_admin(update.effective_user.id):
        return ConversationHandler.END

    raw = (update.message.text or "").strip()
    parts = re.split(r"[\s:;|]+", raw)
    parts = [p.strip() for p in parts if p.strip()]
    if len(parts) < 2 or not parts[0].isdigit() or int(parts[0]) <= 0 or len(parts[1]) < 16:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Неверный формат! Отправьте <code>API_ID</code> и <code>API_HASH</code> через пробел.\n\n"
            + quote_block("<i>Пример:</i> <code>12345678 abcdef1234567890abcdef1234567890</code>"),
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_MTPROTO_API

    api_id = int(parts[0])
    api_hash = parts[1]
    db_set_mtproto_credentials(api_id, api_hash)
    try:
        await update.message.delete()
    except Exception:
        pass

    context.user_data.clear()
    mt_text, mt_kb = build_mtproto_manage_view(viewer_id=update.effective_user.id)
    await safe_send_message(
        context.bot,
        chat_id=update.effective_chat.id,
        text=f"{EMOJI['check']} <b>Ключи MTProto сохранены!</b>\n\n" + mt_text,
        reply_markup=mt_kb,
    )
    return ConversationHandler.END


async def _finalize_admin_phone_auth(
    uid: int,
    entry: Dict[str, Any],
    me_obj: Any,
    chat_id: int,
    bot,
) -> None:
    backend = str(entry.get("backend") or "telethon")
    client = entry.get("client")
    phone = str(entry.get("phone") or "")
    session_str = ""
    me = me_obj
    try:
        if me is None and client is not None and hasattr(client, "get_me"):
            me = await client.get_me()
    except Exception:
        pass

    try:
        if backend == "telethon" and client is not None and hasattr(client, "session") and hasattr(client.session, "save"):
            session_str = str(client.session.save() or "").strip()
        elif backend == "pyrogram" and client is not None and hasattr(client, "export_session_string"):
            session_str = str((await client.export_session_string()) or "").strip()
    except Exception as ex:
        logger.warning("Не удалось экспортировать StringSession: %s", ex)

    me_id = getattr(me, "id", None)
    me_un = (getattr(me, "username", None) or "").strip().lstrip("@")
    me_name = " ".join(p for p in (getattr(me, "first_name", None), getattr(me, "last_name", None)) if p).strip()
    if me_name and me_un:
        label = f"{me_name} (@{me_un})"
    elif me_un:
        label = f"@{me_un}"
    elif me_name:
        label = me_name
    elif me_id:
        label = f"ID {me_id}"
    else:
        label = phone

    await _cleanup_pending_user_auth(uid)

    if not session_str:
        await safe_send_message(
            bot,
            chat_id=chat_id,
            text=f"{EMOJI['no_entry']} Не удалось сохранить строку сессии Telegram. Попробуйте повторить вход.",
            reply_markup=get_admin_panel_kb(uid),
        )
        return

    db_set_setting("mtproto_user_string_session", session_str)
    db_set_setting("mtproto_user_phone", phone)
    db_set_setting("mtproto_user_label", label)
    db_set_setting("mtproto_user_backend", backend)

    try:
        await asyncio.to_thread(firebase_manager.upload_db_to_cloud, True)
    except Exception:
        pass

    backend_disp = "Telethon" if backend == "telethon" else "Pyrogram"
    await safe_send_message(
        bot,
        chat_id=chat_id,
        text=(
            f"{EMOJI['check']} <b><u>АККАУНТ TELEGRAM ПОДКЛЮЧЁН!</u></b>\n\n"
            + quote_block(
                f"• <b>Номер телефона:</b>  <code>{esc(phone)}</code>\n"
                f"• <b>Профиль:</b>  <b>{esc(label)}</b>\n"
                f"• <b>Клиент:</b>  <code>{backend_disp} (пользовательская сессия)</code>\n\n"
                "<i>Теперь при нажатии «Занести весь чат» бот будет заходить в открытые и закрытые чаты "
                "с вашего аккаунта, считывать все сообщения и заносить уникальных участников в скам-базу.</i>"
            )
        ),
        reply_markup=get_admin_panel_kb(uid),
    )


async def admin_phone_number_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_ADMIN_PHONE
    uid = update.effective_user.id
    if not is_primary_phone_admin(uid):
        await _cleanup_pending_user_auth(uid)
        return ConversationHandler.END

    msg = update.message
    raw_txt = (msg.text or msg.caption or "").strip()
    if raw_txt.lower() in ("отмена", "❌ отмена", "назад", "отменить") and not getattr(msg, "contact", None):
        await _dismiss_reply_keyboard(msg, f"{EMOJI['cross']} Отмена...")
        await _cleanup_pending_user_auth(uid)
        context.user_data.clear()
        await safe_reply_text(msg, f"{EMOJI['cross']} <b>Подключение номера отменено.</b>", reply_markup=get_admin_panel_kb(uid))
        return ConversationHandler.END

    raw_phone = msg.contact.phone_number if getattr(msg, "contact", None) and getattr(msg.contact, "phone_number", None) else raw_txt
    phone = _normalize_phone_number(raw_phone)
    if not phone:
        await safe_reply_text(
            msg,
            f"{EMOJI['warn']} Некорректный номер телефона! Нажмите кнопку <b>«Поделиться контактом»</b> "
            f"или введите номер в международном формате (например: <code>+79991234567</code>):",
            reply_markup=build_share_contact_reply_kb(),
        )
        return WAIT_ADMIN_PHONE

    api_id, api_hash = _get_mtproto_credentials()
    if not api_id or not api_hash:
        await _dismiss_reply_keyboard(msg, f"{EMOJI['warn']} Нет API ключей...")
        context.user_data.clear()
        await safe_reply_text(
            msg,
            f"{EMOJI['warn']} Не заданы <code>API_ID</code> и <code>API_HASH</code>. Настройте их в разделе «Определитель ID».",
            reply_markup=get_admin_panel_kb(uid),
        )
        return ConversationHandler.END

    await _dismiss_reply_keyboard(msg, f"{EMOJI['clock']} Отправляю код подтверждения...")
    status_msg = await safe_reply_text(
        msg,
        f"{EMOJI['clock']} <i>Подключаюсь к Telegram и отправляю код на</i> <code>{esc(phone)}</code>...",
    )

    await _cleanup_pending_user_auth(uid)
    sent_ok = False
    err_note = ""
    retry_phone = False

    # 1. Пробуем Telethon
    try:
        from telethon import TelegramClient
        from telethon.sessions import StringSession

        client = TelegramClient(StringSession(), api_id, api_hash)
        try:
            await client.connect()
            sent = await client.send_code_request(phone)
            _PENDING_USER_AUTH[uid] = {
                "backend": "telethon",
                "client": client,
                "phone": phone,
                "phone_code_hash": getattr(sent, "phone_code_hash", ""),
                "api_id": api_id,
                "api_hash": api_hash,
                "created_at": time.time(),
            }
            sent_ok = True
        except Exception as ex:
            try:
                await client.disconnect()
            except Exception:
                pass
            ename = type(ex).__name__
            eupper = str(ex).upper()
            if "PhoneNumberInvalid" in ename or "PHONE_NUMBER_INVALID" in eupper:
                retry_phone = True
                err_note = "Неверный номер телефона. Проверьте формат (+7...) и отправьте снова:"
            elif "FloodWait" in ename or "FLOOD_WAIT" in eupper:
                wait_s = int(getattr(ex, "seconds", 60) or 60)
                err_note = f"Telegram ограничил отправку кодов (FloodWait ~{wait_s} сек.). Повторите позже."
            else:
                err_note = f"Не удалось отправить код: {ex}"
    except ImportError:
        # 2. Фолбэк на Pyrogram
        try:
            from pyrogram import Client as PyroClient

            client = PyroClient(
                f"krakaze_user_auth_{uid}",
                api_id=api_id,
                api_hash=api_hash,
                in_memory=True,
                no_updates=True,
            )
            try:
                await client.connect()
                sent = await client.send_code(phone)
                _PENDING_USER_AUTH[uid] = {
                    "backend": "pyrogram",
                    "client": client,
                    "phone": phone,
                    "phone_code_hash": getattr(sent, "phone_code_hash", ""),
                    "api_id": api_id,
                    "api_hash": api_hash,
                    "created_at": time.time(),
                }
                sent_ok = True
            except Exception as ex:
                try:
                    await client.disconnect()
                except Exception:
                    pass
                ename = type(ex).__name__
                eupper = str(ex).upper()
                if "PhoneNumberInvalid" in ename or "PHONE_NUMBER_INVALID" in eupper:
                    retry_phone = True
                    err_note = "Неверный номер телефона. Проверьте формат (+7...) и отправьте снова:"
                else:
                    err_note = f"Не удалось отправить код (Pyrogram): {ex}"
        except ImportError:
            err_note = "На сервере не установлен ни Telethon, ни Pyrogram."

    if status_msg:
        try:
            await status_msg.delete()
        except Exception:
            pass

    if not sent_ok:
        if retry_phone:
            await safe_send_message(
                context.bot,
                chat_id=update.effective_chat.id,
                text=f"{EMOJI['warn']} {esc(err_note)}",
                reply_markup=build_share_contact_reply_kb(),
            )
            return WAIT_ADMIN_PHONE
        context.user_data.clear()
        await safe_send_message(
            context.bot,
            chat_id=update.effective_chat.id,
            text=f"{EMOJI['no_entry']} <b>Ошибка авторизации:</b>\n\n" + quote_block(esc(err_note)),
            reply_markup=get_admin_panel_kb(uid),
        )
        return ConversationHandler.END

    context.user_data.pop("_awaiting_admin_phone", None)
    await safe_send_message(
        context.bot,
        chat_id=update.effective_chat.id,
        text=(
            f"{EMOJI['lock']} <b>Шаг 2/3:</b> Введите <b>код подтверждения</b>\n\n"
            + quote_block(
                f"Код отправлен в Telegram на номер <code>{esc(phone)}</code>.\n\n"
                "<i>Подсказка: если Telegram предупреждает о пересылке кода, вводите цифры через пробел или дефис "
                "(например: <code>1 2 3 4 5</code>). Сообщение с кодом будет сразу удалено.</i>"
            )
        ),
        reply_markup=get_cancel_fsm_kb(),
    )
    return WAIT_ADMIN_PHONE_CODE


async def admin_phone_code_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_ADMIN_PHONE_CODE
    uid = update.effective_user.id
    if not is_primary_phone_admin(uid):
        await _cleanup_pending_user_auth(uid)
        return ConversationHandler.END

    msg = update.message
    raw_txt = (msg.text or "").strip()
    try:
        await msg.delete()
    except Exception:
        pass

    if raw_txt.lower() in ("отмена", "❌ отмена", "назад", "отменить"):
        await _cleanup_pending_user_auth(uid)
        context.user_data.clear()
        await safe_send_message(
            context.bot,
            chat_id=update.effective_chat.id,
            text=f"{EMOJI['cross']} <b>Авторизация отменена.</b>",
            reply_markup=get_admin_panel_kb(uid),
        )
        return ConversationHandler.END

    entry = _PENDING_USER_AUTH.get(uid)
    if not entry or not entry.get("client"):
        context.user_data.clear()
        await safe_send_message(
            context.bot,
            chat_id=update.effective_chat.id,
            text=f"{EMOJI['warn']} Сессия ожидания кода истекла. Начните вход заново.",
            reply_markup=get_admin_panel_kb(uid),
        )
        return ConversationHandler.END

    code = re.sub(r"\D+", "", raw_txt)
    if len(code) < 4 or len(code) > 8:
        await safe_send_message(
            context.bot,
            chat_id=update.effective_chat.id,
            text=(
                f"{EMOJI['warn']} Некорректный код! Введите цифры кода из Telegram "
                f"(можно через пробел, например <code>1 2 3 4 5</code>):"
            ),
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_ADMIN_PHONE_CODE

    client = entry["client"]
    backend = entry["backend"]
    me_obj = None
    try:
        if backend == "telethon":
            me_obj = await client.sign_in(
                phone=entry["phone"],
                code=code,
                phone_code_hash=entry["phone_code_hash"],
            )
        else:
            me_obj = await client.sign_in(
                entry["phone"],
                entry["phone_code_hash"],
                code,
            )
    except Exception as ex:
        ename = type(ex).__name__
        eupper = str(ex).upper()
        if "SessionPasswordNeeded" in ename or "SESSION_PASSWORD_NEEDED" in eupper:
            await safe_send_message(
                context.bot,
                chat_id=update.effective_chat.id,
                text=(
                    f"{EMOJI['lock']} <b>Шаг 3/3:</b> Двухэтапная аутентификация (2FA)\n\n"
                    + quote_block(
                        "На аккаунте включён облачный пароль.\n"
                        "Введите <b>пароль от 2FA</b> ниже (сообщение с паролем будет удалено сразу после проверки):"
                    )
                ),
                reply_markup=get_cancel_fsm_kb(),
            )
            return WAIT_ADMIN_PHONE_2FA
        if "PhoneCodeInvalid" in ename or "PHONE_CODE_INVALID" in eupper:
            await safe_send_message(
                context.bot,
                chat_id=update.effective_chat.id,
                text=f"{EMOJI['warn']} <b>Неверный код подтверждения!</b> Попробуйте ввести код ещё раз:",
                reply_markup=get_cancel_fsm_kb(),
            )
            return WAIT_ADMIN_PHONE_CODE
        if "PhoneCodeExpired" in ename or "PHONE_CODE_EXPIRED" in eupper:
            await _cleanup_pending_user_auth(uid)
            context.user_data.clear()
            await safe_send_message(
                context.bot,
                chat_id=update.effective_chat.id,
                text=f"{EMOJI['warn']} Срок действия кода истёк. Нажмите «Добавить свой номер телефона» снова.",
                reply_markup=get_admin_panel_kb(uid),
            )
            return ConversationHandler.END

        await _cleanup_pending_user_auth(uid)
        context.user_data.clear()
        await safe_send_message(
            context.bot,
            chat_id=update.effective_chat.id,
            text=f"{EMOJI['no_entry']} <b>Ошибка входа по коду:</b>\n\n" + quote_block(esc(str(ex))),
            reply_markup=get_admin_panel_kb(uid),
        )
        return ConversationHandler.END

    context.user_data.clear()
    await _finalize_admin_phone_auth(uid, entry, me_obj, update.effective_chat.id, context.bot)
    return ConversationHandler.END


async def admin_phone_2fa_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_ADMIN_PHONE_2FA
    uid = update.effective_user.id
    if not is_primary_phone_admin(uid):
        await _cleanup_pending_user_auth(uid)
        return ConversationHandler.END

    msg = update.message
    pwd = msg.text or ""
    try:
        await msg.delete()
    except Exception:
        pass

    if pwd.strip().lower() in ("отмена", "❌ отмена", "назад", "отменить"):
        await _cleanup_pending_user_auth(uid)
        context.user_data.clear()
        await safe_send_message(
            context.bot,
            chat_id=update.effective_chat.id,
            text=f"{EMOJI['cross']} <b>Авторизация отменена.</b>",
            reply_markup=get_admin_panel_kb(uid),
        )
        return ConversationHandler.END

    entry = _PENDING_USER_AUTH.get(uid)
    if not entry or not entry.get("client"):
        context.user_data.clear()
        await safe_send_message(
            context.bot,
            chat_id=update.effective_chat.id,
            text=f"{EMOJI['warn']} Сессия авторизации устарела. Начните вход заново.",
            reply_markup=get_admin_panel_kb(uid),
        )
        return ConversationHandler.END

    if not pwd.strip():
        await safe_send_message(
            context.bot,
            chat_id=update.effective_chat.id,
            text=f"{EMOJI['warn']} Пароль не может быть пустым. Введите пароль от двухэтапной аутентификации:",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_ADMIN_PHONE_2FA

    client = entry["client"]
    backend = entry["backend"]
    me_obj = None
    try:
        if backend == "telethon":
            me_obj = await client.sign_in(password=pwd)
        else:
            me_obj = await client.check_password(pwd)
    except Exception as ex:
        ename = type(ex).__name__
        eupper = str(ex).upper()
        if "PasswordHashInvalid" in ename or "PASSWORD_HASH_INVALID" in eupper:
            await safe_send_message(
                context.bot,
                chat_id=update.effective_chat.id,
                text=f"{EMOJI['warn']} <b>Неверный пароль двухэтапной аутентификации!</b> Попробуйте ввести пароль ещё раз:",
                reply_markup=get_cancel_fsm_kb(),
            )
            return WAIT_ADMIN_PHONE_2FA

        await _cleanup_pending_user_auth(uid)
        context.user_data.clear()
        await safe_send_message(
            context.bot,
            chat_id=update.effective_chat.id,
            text=f"{EMOJI['no_entry']} <b>Ошибка проверки пароля 2FA:</b>\n\n" + quote_block(esc(str(ex))),
            reply_markup=get_admin_panel_kb(uid),
        )
        return ConversationHandler.END

    context.user_data.clear()
    await _finalize_admin_phone_auth(uid, entry, me_obj, update.effective_chat.id, context.bot)
    return ConversationHandler.END


async def firebase_json_upload_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_FB_JSON
    if not is_full_admin(update.effective_user.id):
        return ConversationHandler.END

    doc = update.message.document
    if not doc or not (doc.file_name or "").lower().endswith(".json"):
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Отправьте именно файл сервисного аккаунта Firebase с расширением <code>.json</code>:",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_FB_JSON

    if doc.file_size and doc.file_size > 512 * 1024:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Файл слишком большой для JSON-ключа Firebase.",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_FB_JSON

    try:
        tg_file = await doc.get_file()
        raw_bytes = bytes(await tg_file.download_as_bytearray())
        parsed = json.loads(raw_bytes.decode("utf-8"))
        if not isinstance(parsed, dict) or "private_key" not in parsed or "client_email" not in parsed:
            await safe_reply_text(
                update.message,
                f"{EMOJI['no_entry']} В JSON отсутствуют обязательные поля <code>client_email</code> и <code>private_key</code>.",
                reply_markup=get_cancel_fsm_kb(),
            )
            return WAIT_FB_JSON

        key_path = BASE_DIR / "firebase-service-account.json"
        key_path.write_bytes(raw_bytes)
        ok_init = firebase_manager.init_app(force_reload=True)
        if ok_init:
            firebase_manager.upload_db_to_cloud(force=True)
    except Exception as e:
        await safe_reply_text(
            update.message,
            f"{EMOJI['no_entry']} Ошибка чтения JSON-ключа: <code>{esc(str(e)[:200])}</code>",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_FB_JSON

    context.user_data.clear()
    fb_text, fb_kb = build_firebase_manage_view()
    await safe_reply_text(
        update.message,
        f"{EMOJI['check']} <b>Ключ Firebase успешно обновлён!</b>\n\n" + fb_text,
        reply_markup=fb_kb,
    )
    return ConversationHandler.END


async def _execute_scrape_and_report(target_msg, channel_input: str, admin_user_id: int) -> int:
    slug = parse_public_channel_slug(channel_input)
    if not slug:
        await safe_reply_text(
            target_msg,
            f"{EMOJI['warn']} Не удалось распознать канал. Отправьте ссылку вида <code>https://t.me/loneasproofs</code> или <code>@channel</code>:",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_SCRAPE_CHANNEL

    status_msg = await safe_reply_text(
        target_msg,
        f"{EMOJI['refresh']} <b>Выкачиваю данные из</b> <code>@{esc(slug)}</code>...\n"
        f"<i>Подключаюсь к каналу без добавления бота и собираю доказательства...</i>",
    )

    progress_state = {"pages": 0, "posts": 0, "records": 0}

    def _on_progress(pages: int, posts: int, records: int) -> None:
        progress_state["pages"] = pages
        progress_state["posts"] = posts
        progress_state["records"] = records

    task = asyncio.create_task(
        asyncio.to_thread(
            scrape_public_channel_sync,
            channel_input,
            admin_user_id,
            400,
            _on_progress,
        )
    )

    last_shown = (-1, -1)
    while not task.done():
        await asyncio.sleep(2.2)
        if task.done():
            break
        cur = (progress_state["pages"], progress_state["records"])
        if status_msg and cur != last_shown and progress_state["pages"] > 0:
            last_shown = cur
            try:
                await status_msg.edit_text(
                    f"{EMOJI['refresh']} <b>Выкачиваю данные из</b> <code>@{esc(slug)}</code>...\n\n"
                    + quote_block(
                        f"• <b>Загружено страниц:</b>  <code>{progress_state['pages']}</code>\n"
                        f"• <b>Обработано постов:</b>  <code>{progress_state['posts']}</code>\n"
                        f"• <b>Найдено записей:</b>  <code>{progress_state['records']}</code>"
                    )
                )
            except Exception:
                pass

    res = await task
    if not res.get("ok"):
        err_text = res.get("error", "Неизвестная ошибка")
        final_html = (
            f"{EMOJI['no_entry']} <b><u>Ошибка выкачки канала</u></b>\n\n"
            + quote_block(f"<i>{esc(err_text)}</i>")
        )
        if status_msg:
            try:
                await status_msg.edit_text(final_html, reply_markup=get_admin_panel_kb(admin_user_id))
                return ConversationHandler.END
            except Exception:
                pass
        await safe_reply_text(target_msg, final_html, reply_markup=get_admin_panel_kb(admin_user_id))
        return ConversationHandler.END

    summary_html = (
        f"{EMOJI['check']} <b><u>ВЫКАЧКА ДАННЫХ ЗАВЕРШЕНА</u></b>\n\n"
        + quote_block(
            f"• <b>Канал:</b>  <code>@{esc(res['channel'])}</code>\n"
            f"• <b>Страниц просмотрено:</b>  <code>{res['pages_fetched']}</code>\n"
            f"• <b>Постов обработано:</b>  <code>{res['posts_parsed']}</code>\n"
            f"• <b>Добавлено новых скамеров:</b>  <code>{res['inserted']}</code>\n"
            f"• <b>Пропущено дублей:</b>  <code>{res['skipped']}</code>"
        )
    )
    if status_msg:
        try:
            await status_msg.edit_text(summary_html, reply_markup=get_admin_panel_kb(admin_user_id))
            return ConversationHandler.END
        except BadRequest as e:
            if "emoji" in str(e).lower() or "icon" in str(e).lower():
                await status_msg.edit_text(summary_html, reply_markup=rebuild_markup_without_icons(get_admin_panel_kb(admin_user_id)))
                return ConversationHandler.END
        except Exception:
            pass
    await safe_reply_text(target_msg, summary_html, reply_markup=get_admin_panel_kb(admin_user_id))
    return ConversationHandler.END


async def scrape_default_channel_cb(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not query or not update.effective_user:
        return ConversationHandler.END
    if not is_full_admin(update.effective_user.id):
        await query.answer("Доступ разрешён только администраторам!", show_alert=True)
        return ConversationHandler.END
    await query.answer("Запускаю выкачку...")
    context.user_data.clear()
    return await _execute_scrape_and_report(query.message, INITIAL_SEED_CHANNEL, update.effective_user.id)


async def scrape_channel_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_SCRAPE_CHANNEL
    if not is_full_admin(update.effective_user.id):
        return ConversationHandler.END
    raw = (update.message.text or "").strip()
    if not raw:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Отправьте ссылку на канал (например, <code>https://t.me/loneasproofs</code>) или <code>@username</code>:",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_SCRAPE_CHANNEL
    context.user_data.clear()
    return await _execute_scrape_and_report(update.message, raw, update.effective_user.id)


async def mod_add_target_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_MOD_TARGET
    if not is_full_admin(update.effective_user.id):
        return ConversationHandler.END

    raw_txt = (update.message.text or update.message.caption or "").strip()
    if raw_txt.lower() in ("отмена", "❌ отмена", "назад", "отменить") and not getattr(update.message, "users_shared", None) and not getattr(update.message, "user_shared", None):
        await _dismiss_reply_keyboard(update.message, f"{EMOJI['cross']} Отмена...")
        context.user_data.clear()
        mods_text, mods_kb = build_mods_manage_view()
        await safe_reply_text(update.message, f"{EMOJI['cross']} <b>Действие отменено.</b>\n\n" + mods_text, reply_markup=mods_kb)
        return ConversationHandler.END

    q_id, q_uname, fwd_name, val_err = extract_target_from_message(update.message)
    if val_err:
        await safe_reply_text(update.message, f"{EMOJI['no_entry']} {val_err}", reply_markup=get_cancel_fsm_kb())
        return WAIT_MOD_TARGET

    if not q_id and not q_uname:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Некорректный ввод! Укажите <code>@username</code>, числовой <b>ID</b> или перешлите сообщение пользователя:",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_MOD_TARGET

    await _dismiss_reply_keyboard(update.message, f"{EMOJI['search']} Проверяю...")
    is_valid, err_text, tg_id, tg_uname, _, tg_name, _ = await validate_and_resolve_user(
        context.bot, q_id, q_uname
    )
    if not is_valid or not (tg_id or q_id):
        await safe_reply_text(
            update.message,
            f"{EMOJI['no_entry']} {err_text or 'Не удалось определить числовой Telegram ID пользователя. Нажмите «Выбрать пользователя» или перешлите его сообщение.'}",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_MOD_TARGET

    final_id = int(tg_id or q_id)
    final_uname = (tg_uname or q_uname or "").lstrip("@")
    final_name = tg_name or fwd_name or (f"@{final_uname}" if final_uname else f"ID {final_id}")

    if is_full_admin(final_id):
        context.user_data.clear()
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Пользователь <b>{esc(final_name)}</b> уже является главным администратором.",
            reply_markup=get_admin_panel_kb(update.effective_user.id),
        )
        return ConversationHandler.END

    db_add_moderator(final_id, final_uname, final_name, added_by=update.effective_user.id)
    context.user_data.clear()

    try:
        await safe_send_message(
            context.bot,
            chat_id=final_id,
            text=(
                f"{EMOJI['shield']} <b><u>Вам выдана роль модератора в {BOT_NAME}</u></b>\n\n"
                + quote_block(
                    "Теперь к вам будут приходить входящие заявки на добавление скамеров в базу.\n\n"
                    "<i>Доступные действия:</i> только <b>Принять</b> или <b>Отклонить</b> заявку."
                )
            ),
        )
    except Exception:
        pass

    mods_text, mods_kb = build_mods_manage_view()
    await safe_reply_text(
        update.message,
        f"{EMOJI['check']} <b>Модератор добавлен:</b>  <b>{esc(final_name)}</b> (<code>ID {final_id}</code>)\n\n"
        + mods_text,
        reply_markup=mods_kb,
    )
    return ConversationHandler.END


async def channel_set_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_CHANNEL_SET
    if not is_full_admin(update.effective_user.id):
        return ConversationHandler.END

    msg = update.message
    target_chat = None

    fwd_origin = getattr(msg, "forward_origin", None)
    if fwd_origin and getattr(fwd_origin, "type", "") == "channel":
        target_chat = getattr(fwd_origin, "chat", None)
    if not target_chat:
        f_chat = getattr(msg, "forward_from_chat", None)
        if f_chat and getattr(f_chat, "type", "") == ChatType.CHANNEL:
            target_chat = f_chat

    if target_chat is not None:
        chan_ref: Any = target_chat.id
    else:
        raw = (msg.text or msg.caption or "").strip()
        m_tme = re.search(r"(?:https?://)?t\.me/@?([A-Za-z][A-Za-z0-9_]{2,34})", raw, re.IGNORECASE)
        if m_tme:
            chan_ref = "@" + m_tme.group(1)
        elif re.match(r"^-100\d{5,}$", raw):
            chan_ref = int(raw)
        elif re.match(r"^@[A-Za-z][A-Za-z0-9_]{2,34}$", raw):
            chan_ref = raw
        else:
            await safe_reply_text(
                msg,
                f"{EMOJI['warn']} Не удалось распознать канал.\n\n"
                + quote_block("Перешлите пост из нужного канала, либо отправьте <code>@username</code> или ID <code>-100...</code>:"),
                reply_markup=get_cancel_fsm_kb(),
            )
            return WAIT_CHANNEL_SET

    try:
        chat = await context.bot.get_chat(chan_ref)
        if chat.type != ChatType.CHANNEL:
            await safe_reply_text(
                msg,
                f"{EMOJI['no_entry']} Это не Telegram-канал! Укажите именно канал.",
                reply_markup=get_cancel_fsm_kb(),
            )
            return WAIT_CHANNEL_SET

        member = await context.bot.get_chat_member(chat.id, context.bot.id)
        status_str = str(getattr(member, "status", "")).lower()
        if status_str not in ("administrator", "creator"):
            await safe_reply_text(
                msg,
                f"{EMOJI['warn']} Бот не является администратором канала <b>{esc(chat.title or '')}</b>.\n"
                + quote_block("Выдайте боту права администратора в этом канале и отправьте канал ещё раз."),
                reply_markup=get_cancel_fsm_kb(),
            )
            return WAIT_CHANNEL_SET

        can_post = getattr(member, "can_post_messages", True)
        if can_post is False:
            await safe_reply_text(
                msg,
                f"{EMOJI['warn']} У бота в канале отключено право публикации сообщений (<code>can_post_messages</code>). Выдайте все разрешения и повторите.",
                reply_markup=get_cancel_fsm_kb(),
            )
            return WAIT_CHANNEL_SET

        db_set_proof_channel(chat.id, chat.username or "", chat.title or "")
    except Exception as e:
        await safe_reply_text(
            msg,
            f"{EMOJI['no_entry']} Не удалось подключить канал: <code>{esc(str(e))}</code>",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_CHANNEL_SET

    context.user_data.clear()
    ch_text, ch_kb = build_channel_manage_view()
    await safe_reply_text(
        msg,
        f"{EMOJI['check']} <b>Канал пруфов успешно привязан!</b>\n\n" + ch_text,
        reply_markup=ch_kb,
    )
    return ConversationHandler.END


async def inline_cache_set_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_INLINE_CACHE_SET
    if not is_full_admin(update.effective_user.id):
        return ConversationHandler.END

    msg = update.message
    target_chat = None
    fwd_origin = getattr(msg, "forward_origin", None)
    if fwd_origin and getattr(fwd_origin, "chat", None):
        target_chat = getattr(fwd_origin, "chat", None)
    if not target_chat:
        f_chat = getattr(msg, "forward_from_chat", None)
        if f_chat:
            target_chat = f_chat

    if target_chat is not None:
        chan_ref: Any = target_chat.id
    else:
        raw = (msg.text or msg.caption or "").strip()
        m_tme = re.search(r"(?:https?://)?t\.me/@?([A-Za-z][A-Za-z0-9_]{2,34})", raw, re.IGNORECASE)
        if m_tme:
            chan_ref = "@" + m_tme.group(1)
        elif re.match(r"^-100\d{5,}$", raw):
            chan_ref = int(raw)
        elif re.match(r"^@[A-Za-z][A-Za-z0-9_]{2,34}$", raw):
            chan_ref = raw
        else:
            await safe_reply_text(
                msg,
                f"{EMOJI['warn']} Не удалось распознать канал или чат.\n\n"
                + quote_block("Перешлите пост из канала либо отправьте <code>@username</code> или ID <code>-100...</code>:"),
                reply_markup=get_cancel_fsm_kb(),
            )
            return WAIT_INLINE_CACHE_SET

    try:
        chat = await context.bot.get_chat(chan_ref)
        member = await context.bot.get_chat_member(chat.id, context.bot.id)
        status_str = str(getattr(member, "status", "")).lower()
        if status_str in ("left", "kicked"):
            await safe_reply_text(
                msg,
                f"{EMOJI['warn']} Бот должен состоять в выбранном чате/канале с правом отправки и удаления сообщений.",
                reply_markup=get_cancel_fsm_kb(),
            )
            return WAIT_INLINE_CACHE_SET
        db_set_inline_cache_chat_id(chat.id)
    except Exception as e:
        await safe_reply_text(
            msg,
            f"{EMOJI['no_entry']} Не удалось привязать чат inline-кэша: <code>{esc(str(e))}</code>",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_INLINE_CACHE_SET

    context.user_data.clear()
    ch_text, ch_kb = build_channel_manage_view()
    await safe_reply_text(
        msg,
        f"{EMOJI['check']} <b>Канал/чат inline-кэша (<code>{chat.id}</code>) сохранён!</b>\n\n" + ch_text,
        reply_markup=ch_kb,
    )
    return ConversationHandler.END


async def my_chat_member_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Автоматически фиксирует добавление/удаление бота в канале пруфов и группах."""
    cmu = getattr(update, "my_chat_member", None)
    if not cmu or not cmu.chat:
        return
    if getattr(cmu, "from_user", None):
        _cache_tg_user_obj(cmu.from_user)
    if getattr(cmu, "new_chat_member", None) and getattr(cmu.new_chat_member, "user", None):
        _cache_tg_user_obj(cmu.new_chat_member.user)
    chat = cmu.chat
    new_status = str(getattr(cmu.new_chat_member, "status", "")).lower()

    if chat.type in (ChatType.GROUP, ChatType.SUPERGROUP):
        if new_status in ("member", "administrator", "creator"):
            _record_known_chat_id(chat.id)
        elif new_status in ("left", "kicked", "banned"):
            _record_known_chat_id(chat.id, remove=True)
        return

    if chat.type != ChatType.CHANNEL:
        return

    if new_status in ("administrator", "creator"):
        _record_known_chat_id(chat.id)
        can_post = getattr(cmu.new_chat_member, "can_post_messages", True)
        db_set_proof_channel(chat.id, chat.username or "", chat.title or "")
        warn_note = (
            ""
            if can_post is not False
            else f"\n\n{EMOJI['warn']} <i>Внимание: включите право «Публиковать сообщения» для корректной отправки пруфов!</i>"
        )
        title_safe = esc(chat.title or f"ID {chat.id}")
        addr_disp = f"<code>@{esc(chat.username)}</code>" if chat.username else f"<code>{chat.id}</code>"
        for adm_id in ADMIN_IDS:
            try:
                await safe_send_message(
                    context.bot,
                    chat_id=adm_id,
                    text=(
                        f"{EMOJI['check']} <b><u>Канал пруфов подключён автоматически!</u></b>\n\n"
                        + quote_block(
                            f"• <b>Канал:</b>  <b>{title_safe}</b>\n"
                            f"• <b>Адрес / ID:</b>  {addr_disp}\n\n"
                            f"<i>Принятые заявки с пруфами будут публиковаться сюда со ссылкой на пост.</i>"
                            + warn_note
                        )
                    ),
                )
            except Exception:
                pass
    elif new_status in ("left", "kicked", "banned", "member"):
        curr_id, _, _ = db_get_proof_channel()
        if curr_id == chat.id:
            db_set_proof_channel(None)
            for adm_id in ADMIN_IDS:
                try:
                    await safe_send_message(
                        context.bot,
                        chat_id=adm_id,
                        text=f"{EMOJI['warn']} Бот был удалён или разжалован из канала <b>{esc(chat.title or str(chat.id))}</b>. Привязка канала пруфов сброшена.",
                    )
                except Exception:
                    pass


async def chat_member_update_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Пассивно кэширует ID и @username всех участников групп и каналов при входе, выходе или смене профиля."""
    cmu = getattr(update, "chat_member", None)
    if not cmu:
        return
    chat = getattr(cmu, "chat", None)
    if chat and getattr(chat, "id", None) and getattr(chat, "type", None) in (ChatType.GROUP, ChatType.SUPERGROUP, ChatType.CHANNEL):
        _record_known_chat_id(chat.id)
    if getattr(cmu, "from_user", None):
        _cache_tg_user_obj(cmu.from_user)
    for cm_attr in ("old_chat_member", "new_chat_member"):
        cm_obj = getattr(cmu, cm_attr, None)
        u_obj = getattr(cm_obj, "user", None) if cm_obj else None
        if u_obj and not getattr(u_obj, "is_bot", False):
            _cache_tg_user_obj(u_obj)
            uname = (getattr(u_obj, "username", None) or "").strip().lstrip("@").lower()
            fname = " ".join(p for p in (getattr(u_obj, "first_name", None), getattr(u_obj, "last_name", None)) if p).strip()
            if getattr(u_obj, "id", None) and uname:
                db_sync_resolved_identity(user_id=int(u_obj.id), username=uname, full_name=fname)
            if chat and getattr(chat, "id", None) and getattr(u_obj, "id", None):
                db_record_chat_activity_user(chat.id, int(u_obj.id), uname, fname)


# =====================================================================
# ПОДПИСКА PRO: ВИТРИНА, ОПЛАТА (STARS / CRYPTOBOT) И НАСТРОЙКИ
# =====================================================================
def build_pro_hub_view(user_id: int) -> Tuple[str, InlineKeyboardMarkup]:
    st = db_get_effective_pro_state(user_id=user_id)
    if st.get("pro_banned"):
        text = (
            f"{EMOJI['no_entry']} <b><u>ПОДПИСКА PRO - {BOT_NAME}</u></b>\n\n"
            + quote_block(
                f"<b>Доступ к PRO-функциям ограничен администратором.</b>\n"
                f"Покупка и использование кастомизации/приватности PRO временно заблокированы для вашего аккаунта."
            )
        )
        kb = InlineKeyboardMarkup([
            [make_btn("Главное меню", callback_data="main_home", emoji_key="gear")],
        ])
        return text, kb

    features_quote = quote_block(
        f"{EMOJI['crown']} <b>Что даёт подписка PRO:</b>\n"
        f"• <b>Кастомизация карточки:</b> свой цвет (HEX/пресет) или изображение фона, 1 обычный/кастомный эмодзи и <code>[Префикс]</code> перед ником.\n"
        f"• <b>Приватность:</b> скрытие <code>@username</code>, скрытие рейтинга/доверенности, отключение кнопок «Лайк» и «Дизлайк».\n"
        f"• <b>PRO-уведомления:</b> оповещения, когда кто-то проверяет вас или подаёт на вас жалобу.\n"
        f"• <b>Без рекламы и новостей:</b> промо-сообщения и обычные рассылки отключаются автоматически.\n"
        f"• <b>Привилегии:</b> ранний доступ к новым функциям и приоритетная поддержка."
    )

    if st.get("active"):
        bg_lbl = "Не задан"
        if st["bg_type"] == "image":
            bg_lbl = "Своя картинка"
        elif st["bg_type"] == "color":
            preset = PRO_BG_PRESETS.get(st["bg_value"].lower())
            bg_lbl = f"Цвет: {preset[0]}" if preset else f"Цвет: {st['bg_value']}"

        em_disp = st["emoji_char"] or "Нет"
        if st.get("emoji_custom_id"):
            em_disp = f'<tg-emoji emoji-id="{esc_attr(st["emoji_custom_id"])}">{esc(st["emoji_char"] or "✨")}</tg-emoji>'
        pref_disp = f"<code>[{esc(st['prefix'])}]</code>" if st.get("prefix") else "Нет"

        status_quote = quote_block(
            f"{EMOJI['check']} <b>Статус подписки:</b>  <code>АКТИВНА</code>\n"
            f"• <b>Действует до:</b>  <code>{esc(st['expires_str'])}</code> (осталось <code>{st['remaining_days']}</code> дн.)\n"
            f"• <b>Фон карточки:</b>  <code>{esc(bg_lbl)}</code>  •  <b>Эмодзи:</b> {em_disp}  •  <b>Префикс:</b> {pref_disp}"
        )
        text = (
            f"{EMOJI['fire']} <b><u>ПОДПИСКА PRO - {BOT_NAME}</u></b>\n\n"
            f"{status_quote}\n\n"
            f"{features_quote}"
        )
        kb = InlineKeyboardMarkup([
            [make_btn("Настройки PRO", callback_data="pro_settings", style="primary", emoji_key="gear")],
            [make_btn("Продлить подписку", callback_data="pro_buy_menu", style="success", emoji_key="crown")],
            [make_btn("Приоритетная поддержка", callback_data="pro_priority_support", emoji_key="shield")],
            [make_btn("Главное меню", callback_data="main_home", emoji_key="gear")],
        ])
        return text, kb

    price_quote = quote_block(
        f"{EMOJI['fire']} <b>Тарифы PRO:</b>\n"
        f"• <b>Месяц (30 дн.):</b>  <code>{PRO_STARS_MONTH} ⭐️</code> (Telegram Stars)  |  <code>${PRO_USD_MONTH:.2f}</code> (CryptoBot)\n"
        f"• <b>Год (365 дн., скидка 15%):</b>  <code>{PRO_STARS_YEAR} ⭐️</code> (Stars)  |  <code>${PRO_USD_YEAR:.2f}</code> (CryptoBot)"
    )
    text = (
        f"{EMOJI['fire']} <b><u>ПОДПИСКА PRO - {BOT_NAME}</u></b>\n\n"
        f"{features_quote}\n\n"
        f"{price_quote}"
    )
    kb = InlineKeyboardMarkup([
        [make_btn("Оформить подписку", callback_data="pro_buy_menu", style="primary", emoji_key="crown")],
        [make_btn("Главное меню", callback_data="main_home", emoji_key="gear")],
    ])
    return text, kb


def build_pro_buy_menu_view() -> Tuple[str, InlineKeyboardMarkup]:
    text = (
        f"{EMOJI['crown']} <b><u>ОФОРМЛЕНИЕ ПОДПИСКИ PRO</u></b>\n\n"
        + quote_block(
            f"Выберите удобный период и способ оплаты:\n\n"
            f"• <b>Месяц (30 дней):</b>\n"
            f"  Telegram Stars: <code>{PRO_STARS_MONTH} ⭐️</code>  |  CryptoBot: <code>${PRO_USD_MONTH:.2f}</code>\n\n"
            f"• <b>Год (365 дней • выгода 15%):</b>\n"
            f"  Telegram Stars: <code>{PRO_STARS_YEAR} ⭐️</code>  |  CryptoBot: <code>${PRO_USD_YEAR:.2f}</code>\n\n"
            f"<i>После оплаты реклама и промо-рассылки отключаются автоматически.</i>"
        )
    )
    kb = InlineKeyboardMarkup([
        [
            make_btn(f"Месяц • {PRO_STARS_MONTH} Stars", callback_data="pro_pay:stars:month", style="primary", emoji_key="crown"),
            make_btn(f"Месяц • ${PRO_USD_MONTH:.2f} CryptoBot", callback_data="pro_pay:crypto:month", style="success", emoji_key="fire"),
        ],
        [
            make_btn(f"Год (-15%) • {PRO_STARS_YEAR} Stars", callback_data="pro_pay:stars:year", style="primary", emoji_key="crown"),
            make_btn(f"Год • ${PRO_USD_YEAR:.2f} CryptoBot", callback_data="pro_pay:crypto:year", style="success", emoji_key="fire"),
        ],
        [make_btn("Назад в PRO", callback_data="pro_subscription", emoji_key="gear")],
    ])
    return text, kb


def build_pro_settings_view(user_id: int) -> Tuple[str, InlineKeyboardMarkup]:
    st = db_get_effective_pro_state(user_id=user_id)
    if not st.get("active"):
        return build_pro_hub_view(user_id)

    def _onoff(flag: bool) -> str:
        return "ВКЛ" if flag else "ВЫКЛ"

    bg_lbl = "Стандартный"
    if st["bg_type"] == "image":
        bg_lbl = "Своя картинка"
    elif st["bg_type"] == "color":
        pr = PRO_BG_PRESETS.get(st["bg_value"].lower())
        bg_lbl = pr[0] if pr else st["bg_value"]

    em_lbl = "Нет"
    if st.get("emoji_custom_id"):
        em_lbl = f'<tg-emoji emoji-id="{esc_attr(st["emoji_custom_id"])}">{esc(st["emoji_char"] or "✨")}</tg-emoji> (кастомный)'
    elif st.get("emoji_char"):
        em_lbl = esc(st["emoji_char"])

    pref_lbl = f"<code>[{esc(st['prefix'])}]</code>" if st.get("prefix") else "Нет"

    text = (
        f"{EMOJI['gear']} <b><u>НАСТРОЙКИ PRO-ПРОФИЛЯ</u></b>\n\n"
        + quote_block(
            f"<b>Кастомизация карточки и ника:</b>\n"
            f"• <b>Фон карточки:</b>  <code>{esc(bg_lbl)}</code>\n"
            f"• <b>Эмодзи перед ником:</b>  {em_lbl}\n"
            f"• <b>Префикс перед ником:</b>  {pref_lbl}\n\n"
            f"<b>Приватность и уведомления:</b>\n"
            f"• Скрыть @username:  <code>{_onoff(st['hide_username'])}</code>\n"
            f"• Скрыть рейтинг/доверенность:  <code>{_onoff(st['hide_reputation'])}</code>\n"
            f"• Убрать кнопки Лайк/Дизлайк:  <code>{_onoff(st['hide_vote_buttons'])}</code>\n"
            f"• Уведомлять о проверках вас:  <code>{_onoff(st['notify_checks'])}</code>\n"
            f"• Уведомлять о жалобах на вас:  <code>{_onoff(st['notify_reports'])}</code>\n"
            f"• Отключить рекламу и новости:  <code>{_onoff(st['disable_ads'])}</code>"
        )
    )
    kb = InlineKeyboardMarkup([
        [make_btn("Фон карточки (цвет / фото)", callback_data="pro_bg_menu", style="primary", emoji_key="eyes")],
        [
            make_btn("Задать эмодзи", callback_data="pro_emoji_set", emoji_key="crown"),
            make_btn("Убрать эмодзи", callback_data="pro_emoji_clear", emoji_key="trash"),
        ],
        [
            make_btn("Задать префикс", callback_data="pro_prefix_set", emoji_key="shield"),
            make_btn("Убрать префикс", callback_data="pro_prefix_clear", emoji_key="trash"),
        ],
        [
            make_btn(f"Скрыть @username: {_onoff(st['hide_username'])}", callback_data="pro_toggle:hide_username", emoji_key="lock"),
        ],
        [
            make_btn(f"Скрыть рейтинг: {_onoff(st['hide_reputation'])}", callback_data="pro_toggle:hide_reputation", emoji_key="lock"),
        ],
        [
            make_btn(f"Убрать Лайк/Дизлайк: {_onoff(st['hide_vote_buttons'])}", callback_data="pro_toggle:hide_vote_buttons", emoji_key="no_entry"),
        ],
        [
            make_btn(f"Увед. о проверках: {_onoff(st['notify_checks'])}", callback_data="pro_toggle:notify_checks", emoji_key="eyes"),
            make_btn(f"Увед. о жалобах: {_onoff(st['notify_reports'])}", callback_data="pro_toggle:notify_reports", emoji_key="siren"),
        ],
        [
            make_btn(f"Без рекламы/новостей: {_onoff(st['disable_ads'])}", callback_data="pro_toggle:disable_ads", emoji_key="check"),
        ],
        [
            make_btn("Приоритетная поддержка", callback_data="pro_priority_support", emoji_key="crown"),
            make_btn("Назад в PRO", callback_data="pro_subscription", emoji_key="gear"),
        ],
    ])
    return text, kb


def build_pro_bg_menu_view(user_id: int) -> Tuple[str, InlineKeyboardMarkup]:
    st = db_get_effective_pro_state(user_id=user_id)
    curr = "Стандартный"
    if st["bg_type"] == "image":
        curr = "Своё изображение"
    elif st["bg_type"] == "color":
        pr = PRO_BG_PRESETS.get(st["bg_value"].lower())
        curr = pr[0] if pr else st["bg_value"]

    text = (
        f"{EMOJI['eyes']} <b><u>ФОН КАРТОЧКИ PRO</u></b>\n\n"
        + quote_block(
            f"• <b>Текущий фон:</b>  <code>{esc(curr)}</code>\n\n"
            f"Выберите готовый градиент ниже, задайте свой HEX-цвет или загрузите картинку."
        )
    )
    rows: List[List[InlineKeyboardButton]] = []
    preset_items = list(PRO_BG_PRESETS.items())
    for i in range(0, len(preset_items), 2):
        pair = preset_items[i:i + 2]
        rows.append([
            make_btn(label, callback_data=f"pro_bg_preset:{key}", emoji_key="fire")
            for key, (label, _, _, _) in pair
        ])
    rows.append([
        make_btn("Свой HEX цвет", callback_data="pro_bg_color_start", style="primary", emoji_key="gear"),
        make_btn("Загрузить фото", callback_data="pro_bg_image_start", style="primary", emoji_key="eyes"),
    ])
    rows.append([
        make_btn("Сбросить фон", callback_data="pro_bg_clear", style="danger", emoji_key="trash"),
        make_btn("Назад к настройкам", callback_data="pro_settings", emoji_key="gear"),
    ])
    return text, InlineKeyboardMarkup(rows)


async def pre_checkout_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    pcq = getattr(update, "pre_checkout_query", None)
    if not pcq:
        return
    payload = (getattr(pcq, "invoice_payload", None) or "").strip()
    inv = db_get_pro_invoice(payload)
    uid = getattr(getattr(pcq, "from_user", None), "id", None)
    pro_st = db_get_effective_pro_state(user_id=uid) if uid else {}
    if not inv or inv.get("provider") != "stars":
        await pcq.answer(ok=False, error_message="Счёт устарел или не найден. Откройте меню PRO заново.")
        return
    if pro_st.get("pro_banned"):
        await pcq.answer(ok=False, error_message="PRO-функции ограничены для вашего аккаунта.")
        return
    await pcq.answer(ok=True)


async def successful_payment_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = getattr(update, "effective_message", None)
    user = getattr(update, "effective_user", None)
    sp = getattr(msg, "successful_payment", None) if msg else None
    if not msg or not user or not sp:
        return
    payload = (getattr(sp, "invoice_payload", None) or "").strip()
    inv = db_get_pro_invoice(payload)
    plan = (inv.get("plan") if inv else "month") or "month"
    if not inv and ":" in payload:
        parts = payload.split(":")
        if len(parts) >= 3 and parts[2] in ("month", "year"):
            plan = parts[2]
    days = 365 if plan == "year" else 30
    if inv and inv.get("status") == "paid":
        return
    if inv:
        db_mark_pro_invoice_status(payload, "paid")
    new_exp = db_activate_pro(user.id, days=days)
    exp_str = datetime.fromtimestamp(new_exp).strftime("%d.%m.%Y %H:%M")
    await safe_reply_text(
        msg,
        f"{EMOJI['crown']} <b><u>ПОДПИСКА PRO АКТИВИРОВАНА!</u></b>\n\n"
        + quote_block(
            f"• <b>Тариф:</b>  <code>{'Год (-15%)' if plan == 'year' else 'Месяц'}</code>\n"
            f"• <b>Активна до:</b>  <code>{esc(exp_str)}</code>\n"
            f"• <b>Реклама и промо-новости:</b>  <code>Отключены автоматически</code>\n\n"
            f"Перейдите в настройки PRO, чтобы выбрать фон карточки, эмодзи, префикс и приватность."
        ),
        reply_markup=InlineKeyboardMarkup([
            [make_btn("Настройки PRO", callback_data="pro_settings", style="primary", emoji_key="gear")],
            [make_btn("Главное меню", callback_data="main_home", emoji_key="crown")],
        ]),
    )


async def pro_bg_color_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.message.text or not update.effective_user:
        return WAIT_PRO_BG_COLOR
    uid = update.effective_user.id
    raw = update.message.text.strip()
    parsed = _parse_hex_rgb_triplet(raw)
    if not parsed:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Неверный HEX-код цвета! Введите например <code>#1E3A8A</code> или <code>#7C3AED</code>:",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_PRO_BG_COLOR
    norm_hex = "#" + raw.lstrip("#").upper()
    if len(norm_hex) == 4:
        norm_hex = "#" + "".join(c * 2 for c in norm_hex[1:])
    db_update_pro_setting(uid, bg_type="color", bg_value=norm_hex)
    context.user_data.clear()
    txt, kb = build_pro_settings_view(uid)
    await safe_reply_text(update.message, f"{EMOJI['check']} <b>Цвет фона {esc(norm_hex)} сохранён!</b>\n\n" + txt, reply_markup=kb)
    return ConversationHandler.END


async def pro_bg_image_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_PRO_BG_IMAGE
    uid = update.effective_user.id
    msg = update.message
    file_id = ""
    if getattr(msg, "photo", None):
        file_id = str(msg.photo[-1].file_id)
    elif getattr(msg, "document", None):
        mime = (getattr(msg.document, "mime_type", "") or "").lower()
        if mime.startswith("image/"):
            file_id = str(msg.document.file_id)
    if not file_id:
        await safe_reply_text(
            msg,
            f"{EMOJI['warn']} Отправьте именно изображение (фото или картинку-файл)!",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_PRO_BG_IMAGE
    db_update_pro_setting(uid, bg_type="image", bg_value=file_id)
    context.user_data.clear()
    txt, kb = build_pro_settings_view(uid)
    await safe_reply_text(msg, f"{EMOJI['check']} <b>Фоновое изображение карточки сохранено!</b>\n\n" + txt, reply_markup=kb)
    return ConversationHandler.END


async def pro_emoji_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_PRO_EMOJI
    uid = update.effective_user.id
    ok, ch, cid, err = _extract_single_emoji(update.message)
    if not ok:
        await safe_reply_text(update.message, f"{EMOJI['warn']} {esc(err)}", reply_markup=get_cancel_fsm_kb())
        return WAIT_PRO_EMOJI
    db_update_pro_setting(uid, emoji_char=ch, emoji_custom_id=cid)
    context.user_data.clear()
    txt, kb = build_pro_settings_view(uid)
    await safe_reply_text(update.message, f"{EMOJI['check']} <b>Эмодзи перед ником установлен!</b>\n\n" + txt, reply_markup=kb)
    return ConversationHandler.END


async def pro_prefix_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.message.text or not update.effective_user:
        return WAIT_PRO_PREFIX
    uid = update.effective_user.id
    raw = update.message.text.strip().replace("[", "").replace("]", "").replace("<", "").replace(">", "")
    raw = re.sub(r"\s+", " ", raw).strip()
    if not raw or len(raw) > 16:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Префикс должен быть от <code>1</code> до <code>16</code> символов (например: <code>VIP</code>):",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_PRO_PREFIX
    db_update_pro_setting(uid, prefix=raw)
    context.user_data.clear()
    txt, kb = build_pro_settings_view(uid)
    await safe_reply_text(
        update.message,
        f"{EMOJI['check']} <b>Префикс <code>[{esc(raw)}]</code> установлен!</b>\n\n" + txt,
        reply_markup=kb,
    )
    return ConversationHandler.END


async def pro_priority_support_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_PRO_SUPPORT
    user = update.effective_user
    uname = (user.username or "").strip().lstrip("@")
    tag = f"@{esc(uname)}" if uname else "нет username"
    header = (
        f"{EMOJI['crown']} <b><u>[PRO ПРИОРИТЕТ] Обращение в поддержку</u></b>\n\n"
        + quote_block(
            f"• <b>От:</b> <b>{esc(user.full_name or str(user.id))}</b> ({tag})\n"
            f"• <b>Telegram ID:</b> <code>{user.id}</code>"
        )
    )
    supp_kb = InlineKeyboardMarkup([
        [make_btn("Открыть карточку PRO-пользователя", callback_data=f"adm_user_card:{user.id}", emoji_key="gear")],
    ])
    for adm_id in ADMIN_IDS:
        try:
            await safe_send_message(context.bot, chat_id=adm_id, text=header, reply_markup=supp_kb)
            await context.bot.copy_message(
                chat_id=adm_id,
                from_chat_id=update.message.chat_id,
                message_id=update.message.message_id,
            )
        except Exception:
            pass
    context.user_data.clear()
    txt, kb = build_pro_hub_view(user.id)
    await safe_reply_text(
        update.message,
        f"{EMOJI['check']} <b>Ваше обращение с высоким PRO-приоритетом отправлено администраторам!</b>\n\n" + txt,
        reply_markup=kb,
    )
    return ConversationHandler.END


# =====================================================================
# АДМИНСКОЕ УПРАВЛЕНИЕ ПОЛЬЗОВАТЕЛЯМИ, ВРЕМЕННЫЙ БАН И РАССЫЛКА
# =====================================================================
_BAN_NOTICE_COOLDOWN: Dict[int, float] = {}


async def ban_gate_middleware(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = getattr(update, "effective_user", None)
    if not user or not getattr(user, "id", None):
        return
    uid = int(user.id)
    if is_full_admin(uid):
        return
    ban = db_get_active_ban(uid)
    if not ban:
        return

    rem_str = _format_ban_remaining(float(ban["banned_until"]) - time.time())
    reason_safe = esc(clip_text(ban.get("reason") or "Нарушение правил бота", 180))
    ban_msg_html = (
        f"{EMOJI['no_entry']} <b><u>Вы заблокированы в {BOT_NAME}</u></b>\n\n"
        + quote_block(
            f"• <b>Осталось:</b>  <code>{esc(rem_str)}</code>\n"
            f"• <b>Причина:</b>  <i>{reason_safe}</i>\n\n"
            f"<i>Доступ восстановится автоматически после окончания срока блокировки.</i>"
        )
    )

    if getattr(update, "callback_query", None):
        try:
            await update.callback_query.answer(
                f"Вы заблокированы! Осталось: {rem_str}. Причина: {ban.get('reason') or 'Нарушение правил'}",
                show_alert=True,
            )
        except Exception:
            pass
    elif getattr(update, "pre_checkout_query", None):
        try:
            await update.pre_checkout_query.answer(ok=False, error_message=f"Вы заблокированы на {rem_str}.")
        except Exception:
            pass
    elif getattr(update, "inline_query", None):
        try:
            art = InlineQueryResultArticle(
                id="banned_user_block",
                title="⛔ Доступ ограничен",
                description=f"Вы заблокированы ещё на {rem_str}",
                input_message_content=_make_inline_text_content(ban_msg_html),
            )
            await _safe_answer_inline_query(update.inline_query, [art], cache_time=2)
        except Exception:
            pass
    elif getattr(update, "effective_message", None):
        chat = getattr(update, "effective_chat", None)
        if chat and getattr(chat, "type", None) == ChatType.PRIVATE:
            now = time.time()
            last_n = _BAN_NOTICE_COOLDOWN.get(uid, 0.0)
            if (now - last_n) >= 8.0:
                _BAN_NOTICE_COOLDOWN[uid] = now
                if len(_BAN_NOTICE_COOLDOWN) > 3000:
                    _BAN_NOTICE_COOLDOWN.clear()
                try:
                    await safe_reply_text(update.effective_message, ban_msg_html)
                except Exception:
                    pass

    if ApplicationHandlerStop is not None:
        raise ApplicationHandlerStop()


def build_adm_users_menu_view() -> Tuple[str, InlineKeyboardMarkup]:
    stats = db_get_stats()
    _, pro_total = db_list_pro_users_page(page=1, page_size=1)
    _, ban_total = db_list_bans_page(page=1, page_size=1)
    text = (
        f"{EMOJI['crown']} <b><u>УПРАВЛЕНИЕ ПОЛЬЗОВАТЕЛЯМИ</u></b>\n\n"
        + quote_block(
            f"• <b>Всего пользователей бота:</b>  <code>{stats['total_started']}</code>\n"
            f"• <b>Подписчиков / записей PRO:</b>  <code>{pro_total}</code>\n"
            f"• <b>Активных банов:</b>  <code>{ban_total}</code>\n\n"
            f"<i>В карточке пользователя можно выдать или снять PRO, забанить PRO-функции, "
            f"удалить фон/эмодзи/префикс или заблокировать доступ к боту.</i>"
        )
    )
    kb = InlineKeyboardMarkup([
        [make_btn("Найти пользователя", callback_data="adm_user_lookup", style="primary", emoji_key="search")],
        [
            make_btn(f"Подписчики PRO ({pro_total})", callback_data="adm_pro_list:1", emoji_key="crown"),
            make_btn(f"Заблокированные ({ban_total})", callback_data="adm_ban_list:1", style="danger", emoji_key="no_entry"),
        ],
        [make_btn("Админ-панель", callback_data="admin_panel", emoji_key="gear")],
    ])
    return text, kb


def build_adm_pro_list_view(page: int = 1) -> Tuple[str, InlineKeyboardMarkup]:
    page_size = 8
    rows_data, total = db_list_pro_users_page(page=page, page_size=page_size)
    total_pages = max(1, (total + page_size - 1) // page_size)
    page = max(1, min(page, total_pages))

    lines: List[str] = []
    kb_rows: List[List[InlineKeyboardButton]] = []
    now = time.time()
    for item in rows_data:
        uid = int(item["user_id"])
        un = (item.get("cached_username") or "").strip().lstrip("@")
        nm = item.get("cached_name") or (f"@{un}" if un else f"ID {uid}")
        exp = float(item.get("expires_at") or 0)
        banned_f = bool(int(item.get("pro_banned") or 0) == 1)
        st_lbl = "PRO БАН" if banned_f else (f"до {datetime.fromtimestamp(exp).strftime('%d.%m.%Y')}" if exp > now else "истекла")
        lines.append(f"• <b>{esc(clip_text(nm, 26))}</b> (<code>{uid}</code>) - <code>{st_lbl}</code>")
        btn_lbl = f"{clip_text(nm, 22)} ({uid}) • {st_lbl}"
        kb_rows.append([make_btn(btn_lbl, callback_data=f"adm_user_card:{uid}", emoji_key="crown")])

    body = "\n".join(lines) if lines else "<i>Список PRO-подписчиков пока пуст.</i>"
    text = (
        f"{EMOJI['crown']} <b><u>ПОДПИСЧИКИ PRO ({total})</u></b>  •  <code>стр. {page}/{total_pages}</code>\n\n"
        + quote_block(body)
    )
    nav: List[InlineKeyboardButton] = []
    if page > 1:
        nav.append(make_btn("Назад", callback_data=f"adm_pro_list:{page - 1}", emoji_key="refresh"))
    if page < total_pages:
        nav.append(make_btn("Вперёд", callback_data=f"adm_pro_list:{page + 1}", emoji_key="refresh"))
    if nav:
        kb_rows.append(nav)
    kb_rows.append([make_btn("К управлению пользователями", callback_data="adm_users_menu", emoji_key="gear")])
    return text, InlineKeyboardMarkup(kb_rows)


def build_adm_ban_list_view(page: int = 1) -> Tuple[str, InlineKeyboardMarkup]:
    page_size = 8
    rows_data, total = db_list_bans_page(page=page, page_size=page_size)
    total_pages = max(1, (total + page_size - 1) // page_size)
    page = max(1, min(page, total_pages))

    lines: List[str] = []
    kb_rows: List[List[InlineKeyboardButton]] = []
    now = time.time()
    for item in rows_data:
        uid = int(item["user_id"])
        un = (item.get("cached_username") or "").strip().lstrip("@")
        nm = item.get("cached_name") or (f"@{un}" if un else f"ID {uid}")
        rem = _format_ban_remaining(float(item["banned_until"]) - now)
        lines.append(f"• <b>{esc(clip_text(nm, 24))}</b> (<code>{uid}</code>) - <code>{esc(rem)}</code>")
        kb_rows.append([make_btn(f"{clip_text(nm, 22)} • {rem}", callback_data=f"adm_user_card:{uid}", emoji_key="no_entry")])

    body = "\n".join(lines) if lines else "<i>Активных блокировок нет.</i>"
    text = (
        f"{EMOJI['no_entry']} <b><u>ЗАБЛОКИРОВАННЫЕ ({total})</u></b>  •  <code>стр. {page}/{total_pages}</code>\n\n"
        + quote_block(body)
    )
    nav: List[InlineKeyboardButton] = []
    if page > 1:
        nav.append(make_btn("Назад", callback_data=f"adm_ban_list:{page - 1}", emoji_key="refresh"))
    if page < total_pages:
        nav.append(make_btn("Вперёд", callback_data=f"adm_ban_list:{page + 1}", emoji_key="refresh"))
    if nav:
        kb_rows.append(nav)
    kb_rows.append([make_btn("К управлению пользователями", callback_data="adm_users_menu", emoji_key="gear")])
    return text, InlineKeyboardMarkup(kb_rows)


def build_adm_user_card_view(target_uid: int) -> Tuple[str, InlineKeyboardMarkup]:
    uid = int(target_uid)
    known = db_lookup_known_identity(user_id=uid)
    un = (known.get("username") or "").strip().lstrip("@")
    nm = known.get("full_name") or (f"@{un}" if un else f"ID {uid}")
    st = db_get_effective_pro_state(user_id=uid)
    ban = db_get_active_ban(uid)
    checks_cnt = db_get_profile_check_count(build_target_key(uid, un), user_id=uid, username=un)
    vol_row = db_get_volunteer(uid, un)

    if st["pro_banned"]:
        pro_status = "Функции PRO ЗАБАНЕНЫ"
    elif st["has_subscription"]:
        pro_status = f"Активна до {st['expires_str']} ({st['remaining_days']} дн.)"
    else:
        pro_status = "Не активна"

    bg_disp = "Нет"
    if st["bg_type"] == "image":
        bg_disp = "Картинка"
    elif st["bg_type"] == "color" and st["bg_value"]:
        bg_disp = st["bg_value"]

    em_disp = st["emoji_char"] or ("ID:" + st["emoji_custom_id"] if st["emoji_custom_id"] else "Нет")
    pref_disp = f"[{st['prefix']}]" if st["prefix"] else "Нет"

    if ban:
        rem = _format_ban_remaining(float(ban["banned_until"]) - time.time())
        ban_disp = f"ЗАБАНЕН ({rem}) - {clip_text(ban.get('reason') or '', 80)}"
    else:
        ban_disp = "Не заблокирован"

    vol_banned = bool(vol_row and int(vol_row.get("is_banned") or 0) == 1)
    if vol_banned:
        vol_disp = f"ЗАБАНЕН (пред.: {int(vol_row.get('warnings_count') or 0)}/2, занесено: {int(vol_row.get('approved_count') or 0)})"
    elif vol_row:
        vol_disp = f"Участник (занесено: {int(vol_row.get('approved_count') or 0)}, пред.: {int(vol_row.get('warnings_count') or 0)}/2)"
    else:
        vol_disp = "Не участвует"

    text = (
        f"{EMOJI['gear']} <b><u>КАРТОЧКА ПОЛЬЗОВАТЕЛЯ</u></b>\n\n"
        + quote_block(
            f"• <b>Имя:</b>  <b>{esc(clip_text(nm, 60))}</b>\n"
            f"• <b>Username:</b>  <code>{'@' + esc(un) if un else 'нет'}</code>\n"
            f"• <b>Telegram ID:</b>  <code>{uid}</code>\n"
            f"• <b>Проверок профиля:</b>  <code>{checks_cnt}</code>\n"
            f"• <b>Волонтёрство:</b>  <code>{esc(vol_disp)}</code>\n\n"
            f"• <b>Подписка PRO:</b>  <code>{esc(pro_status)}</code>\n"
            f"• <b>Фон карточки:</b>  <code>{esc(bg_disp)}</code>  •  <b>Эмодзи:</b>  <code>{esc(em_disp)}</code>\n"
            f"• <b>Префикс:</b>  <code>{esc(pref_disp)}</code>\n\n"
            f"• <b>Статус доступа (Бан):</b>  <code>{esc(ban_disp)}</code>"
        )
    )

    rows: List[List[InlineKeyboardButton]] = [
        [
            make_btn("Выдать PRO 30д", callback_data=f"adm_u_grant30:{uid}", style="success", emoji_key="crown"),
            make_btn("Выдать PRO 365д", callback_data=f"adm_u_grant365:{uid}", style="primary", emoji_key="crown"),
        ],
    ]
    if st["has_subscription"]:
        rows.append([make_btn("Снять подписку PRO", callback_data=f"adm_u_revoke_pro:{uid}", style="danger", emoji_key="trash")])

    pro_ban_lbl = "Разбанить функции PRO" if st["pro_banned"] else "Забанить функции PRO"
    pro_ban_style = "success" if st["pro_banned"] else "danger"
    rows.append([make_btn(pro_ban_lbl, callback_data=f"adm_u_toggle_proban:{uid}", style=pro_ban_style, emoji_key="no_entry")])

    clean_row: List[InlineKeyboardButton] = []
    if st["bg_type"] != "none" and st["bg_value"]:
        clean_row.append(make_btn("Удалить фон", callback_data=f"adm_u_clear_bg:{uid}", emoji_key="trash"))
    if st["emoji_char"] or st["emoji_custom_id"]:
        clean_row.append(make_btn("Удалить эмодзи", callback_data=f"adm_u_clear_emoji:{uid}", emoji_key="trash"))
    if clean_row:
        rows.append(clean_row)
    if st["prefix"]:
        rows.append([make_btn("Удалить префикс", callback_data=f"adm_u_clear_prefix:{uid}", emoji_key="trash")])

    rows.append([
        make_btn("Пред. волонтёру (+1)", callback_data=f"adm_u_vol_warn:{uid}", style="danger", emoji_key="warn"),
        make_btn(
            "Разбан волонтёрства" if vol_banned else "Бан волонтёрства",
            callback_data=f"adm_u_vol_ban:{uid}",
            style=("success" if vol_banned else "danger"),
            emoji_key=("check" if vol_banned else "no_entry"),
        ),
    ])

    if ban:
        rows.append([make_btn("Разблокировать (снять бан)", callback_data=f"adm_u_unban:{uid}", style="success", emoji_key="check")])
    else:
        rows.append([make_btn("Заблокировать (Бан)", callback_data=f"adm_ban_start:{uid}", style="danger", emoji_key="no_entry")])

    rows.append([make_btn("К управлению пользователями", callback_data="adm_users_menu", emoji_key="gear")])
    return text, InlineKeyboardMarkup(rows)


async def adm_user_lookup_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_ADM_USER_LOOKUP
    if not is_full_admin(update.effective_user.id):
        return ConversationHandler.END

    raw_txt = (update.message.text or update.message.caption or "").strip()
    if raw_txt.lower() in ("отмена", "❌ отмена", "назад", "отменить") and not getattr(update.message, "users_shared", None) and not getattr(update.message, "user_shared", None):
        await _dismiss_reply_keyboard(update.message, f"{EMOJI['cross']} Отмена...")
        context.user_data.clear()
        txt, kb = build_adm_users_menu_view()
        await safe_reply_text(update.message, txt, reply_markup=kb)
        return ConversationHandler.END

    q_id, q_uname, fwd_name, val_err = extract_target_from_message(update.message)
    if val_err:
        await safe_reply_text(update.message, f"{EMOJI['no_entry']} {val_err}", reply_markup=get_cancel_fsm_kb())
        return WAIT_ADM_USER_LOOKUP
    if not q_id and not q_uname:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Укажите <code>@username</code>, числовой <b>Telegram ID</b> или выберите пользователя:",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_ADM_USER_LOOKUP

    await _dismiss_reply_keyboard(update.message, f"{EMOJI['search']} Ищу пользователя...")
    is_valid, err_txt, tg_id, tg_uname, _, tg_name, _ = await validate_and_resolve_user(
        context.bot, q_id, q_uname, fetch_avatar=False
    )
    known = db_lookup_known_identity(user_id=tg_id or q_id, username=tg_uname or q_uname)
    target_uid = tg_id or known.get("user_id") or q_id
    if not target_uid:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} {err_txt or 'Не удалось определить числовой Telegram ID пользователя.'}",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_ADM_USER_LOOKUP

    db_upsert_user_cache(
        user_id=int(target_uid),
        username=(tg_uname or known.get("username") or q_uname or ""),
        full_name=(tg_name or fwd_name or known.get("full_name") or ""),
    )
    context.user_data.clear()
    txt, kb = build_adm_user_card_view(int(target_uid))
    await safe_reply_text(update.message, txt, reply_markup=kb)
    return ConversationHandler.END


async def adm_ban_target_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_ADM_BAN_TARGET
    if not is_full_admin(update.effective_user.id):
        return ConversationHandler.END

    raw_txt = (update.message.text or update.message.caption or "").strip()
    if raw_txt.lower() in ("отмена", "❌ отмена", "назад", "отменить") and not getattr(update.message, "users_shared", None) and not getattr(update.message, "user_shared", None):
        await _dismiss_reply_keyboard(update.message, f"{EMOJI['cross']} Отмена...")
        context.user_data.clear()
        await safe_reply_text(update.message, f"{EMOJI['gear']} Возврат в админ-панель.", reply_markup=get_admin_panel_kb(update.effective_user.id))
        return ConversationHandler.END

    q_id, q_uname, fwd_name, val_err = extract_target_from_message(update.message)
    if val_err:
        await safe_reply_text(update.message, f"{EMOJI['no_entry']} {val_err}", reply_markup=get_cancel_fsm_kb())
        return WAIT_ADM_BAN_TARGET
    if not q_id and not q_uname:
        await safe_reply_text(update.message, f"{EMOJI['warn']} Укажите <code>@username</code>, <b>ID</b> или выберите пользователя:", reply_markup=get_cancel_fsm_kb())
        return WAIT_ADM_BAN_TARGET

    await _dismiss_reply_keyboard(update.message, f"{EMOJI['search']} Определяю ID...")
    _, _, tg_id, tg_uname, _, tg_name, _ = await validate_and_resolve_user(
        context.bot, q_id, q_uname, fetch_avatar=False
    )
    known = db_lookup_known_identity(user_id=tg_id or q_id, username=tg_uname or q_uname)
    target_uid = tg_id or known.get("user_id") or q_id
    if not target_uid:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Не удалось определить Telegram ID пользователя. Укажите числовой ID или перешлите сообщение:",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_ADM_BAN_TARGET

    if is_full_admin(int(target_uid)):
        await safe_reply_text(update.message, f"{EMOJI['warn']} Нельзя заблокировать администратора!", reply_markup=get_cancel_fsm_kb())
        return WAIT_ADM_BAN_TARGET

    target_name = tg_name or fwd_name or known.get("full_name") or (f"@{tg_uname or q_uname}" if (tg_uname or q_uname) else f"ID {target_uid}")
    db_upsert_user_cache(
        user_id=int(target_uid),
        username=(tg_uname or known.get("username") or q_uname or ""),
        full_name=target_name,
    )
    context.user_data["adm_ban_uid"] = int(target_uid)
    context.user_data["adm_ban_name"] = target_name

    await safe_reply_text(
        update.message,
        f"{EMOJI['no_entry']} <b>Пользователь:</b> <b>{esc(target_name)}</b> (<code>{target_uid}</code>)\n\n"
        + quote_block("<b>Шаг 2/3:</b> Введите срок блокировки <b>в минутах</b> (например: <code>10</code>, <code>60</code>, <code>1440</code>):"),
        reply_markup=get_cancel_fsm_kb(),
    )
    return WAIT_ADM_BAN_MINUTES


async def adm_ban_minutes_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.message.text or not update.effective_user:
        return WAIT_ADM_BAN_MINUTES
    if not is_full_admin(update.effective_user.id):
        return ConversationHandler.END
    raw = update.message.text.strip()
    if not raw.isdigit() or int(raw) <= 0 or int(raw) > 5256000:
        await safe_reply_text(
            update.message,
            f"{EMOJI['warn']} Укажите целое число минут от <code>1</code> до <code>5256000</code> (например: <code>60</code>):",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_ADM_BAN_MINUTES
    context.user_data["adm_ban_minutes"] = int(raw)
    await safe_reply_text(
        update.message,
        f"{EMOJI['clock']} Срок: <code>{raw} мин.</code>\n\n"
        + quote_block("<b>Финальный шаг:</b> Введите <b>причину блокировки</b>:"),
        reply_markup=get_cancel_fsm_kb(),
    )
    return WAIT_ADM_BAN_REASON


async def adm_ban_reason_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.message.text or not update.effective_user:
        return WAIT_ADM_BAN_REASON
    if not is_full_admin(update.effective_user.id):
        return ConversationHandler.END
    target_uid = context.user_data.get("adm_ban_uid")
    minutes = int(context.user_data.get("adm_ban_minutes") or 60)
    target_name = context.user_data.get("adm_ban_name") or f"ID {target_uid}"
    reason = clip_text(update.message.text.strip(), 220) or "Нарушение правил бота"
    if not target_uid:
        context.user_data.clear()
        return ConversationHandler.END

    until_ts = db_ban_user(int(target_uid), minutes=minutes, reason=reason, banned_by=update.effective_user.id)
    until_str = datetime.fromtimestamp(until_ts).strftime("%d.%m.%Y %H:%M")

    try:
        await safe_send_message(
            context.bot,
            chat_id=int(target_uid),
            text=(
                f"{EMOJI['no_entry']} <b><u>Вы заблокированы в {BOT_NAME}</u></b>\n\n"
                + quote_block(
                    f"• <b>Срок:</b>  <code>{minutes} мин.</code> (до <code>{esc(until_str)}</code>)\n"
                    f"• <b>Причина:</b>  <i>{esc(reason)}</i>\n\n"
                    f"<i>Блокировка будет снята автоматически по истечении времени.</i>"
                )
            ),
        )
    except Exception:
        pass

    context.user_data.clear()
    await safe_reply_text(
        update.message,
        f"{EMOJI['check']} <b>Пользователь заблокирован!</b>\n\n"
        + quote_block(
            f"• <b>Пользователь:</b>  <b>{esc(target_name)}</b> (<code>{target_uid}</code>)\n"
            f"• <b>Срок:</b>  <code>{minutes} мин.</code> (до <code>{esc(until_str)}</code>)\n"
            f"• <b>Причина:</b>  <i>{esc(reason)}</i>"
        ),
        reply_markup=InlineKeyboardMarkup([
            [make_btn("Карточка пользователя", callback_data=f"adm_user_card:{target_uid}", emoji_key="gear")],
            [make_btn("Админ-панель", callback_data="admin_panel", emoji_key="crown")],
        ]),
    )
    return ConversationHandler.END


async def adm_broadcast_content_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message or not update.effective_user:
        return WAIT_ADM_BROADCAST_CONTENT
    if not is_full_admin(update.effective_user.id):
        return ConversationHandler.END

    msg = update.message
    if not (
        getattr(msg, "text", None)
        or getattr(msg, "photo", None)
        or getattr(msg, "video", None)
        or getattr(msg, "animation", None)
        or getattr(msg, "document", None)
    ):
        await safe_reply_text(
            msg,
            f"{EMOJI['warn']} Отправьте текст, фото или видео (с оформлением и кастомными эмодзи, если нужно):",
            reply_markup=get_cancel_fsm_kb(),
        )
        return WAIT_ADM_BROADCAST_CONTENT

    context.user_data["adm_bc_chat_id"] = msg.chat_id
    context.user_data["adm_bc_msg_id"] = msg.message_id

    normal_cnt = len(db_get_broadcast_recipients(skip_pro_ads_disabled=True))
    all_cnt = len(db_get_broadcast_recipients(skip_pro_ads_disabled=False))

    await safe_reply_text(
        msg,
        f"{EMOJI['fire']} <b><u>ПОДТВЕРЖДЕНИЕ РАССЫЛКИ</u></b>\n\n"
        + quote_block(
            f"Сообщение выше будет разослано через <code>copy_message</code> (сохраняются всё форматирование, медиа и кастомные эмодзи).\n\n"
            f"• <b>Стандартная рассылка (без PRO с выключенной рекламой):</b>  <code>{normal_cnt}</code> чел.\n"
            f"• <b>Важная рассылка (вообще всем):</b>  <code>{all_cnt}</code> чел."
        ),
        reply_markup=InlineKeyboardMarkup([
            [make_btn(f"Разослать ({normal_cnt} чел.)", callback_data="adm_bc_send:normal", style="primary", emoji_key="fire")],
            [make_btn(f"Важная всем ({all_cnt} чел.)", callback_data="adm_bc_send:force", style="danger", emoji_key="siren")],
            [make_btn("Отмена", callback_data="fsm_cancel", style="danger", emoji_key="cross")],
        ]),
    )
    return ConversationHandler.END


async def fsm_cancel_cb(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if update.effective_user:
        await _cleanup_pending_user_auth(update.effective_user.id)
    if query:
        await query.answer("Отменено")
        try:
            await safe_edit_text(
                query,
                f"{EMOJI['cross']} <b>Действие отменено.</b>",
                reply_markup=InlineKeyboardMarkup([
                    [make_btn("Главное меню", callback_data="main_home", emoji_key="gear")],
                ]),
            )
        except Exception:
            pass
    context.user_data.clear()
    return ConversationHandler.END


async def fsm_escape_to_menu_cb(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Позволяет пользователю выйти из незавершённого диалога при нажатии кнопок меню."""
    if update.effective_user:
        await _cleanup_pending_user_auth(update.effective_user.id)
    context.user_data.clear()
    await universal_callback_handler(update, context)
    return ConversationHandler.END


# =====================================================================
# ОБРАБОТЧИК ВСЕХ INLINE-КНОПОК (ПОЛЬЗОВАТЕЛЬСКИХ, МОДЕРАТОРСКИХ И АДМИНСКИХ)
# =====================================================================
async def universal_callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query or not update.effective_user:
        return

    user = update.effective_user
    _cache_tg_user_obj(user)
    is_admin = is_full_admin(user.id)
    is_mod_or_admin = is_reviewer(user.id)
    data = query.data or ""

    # 0. Приветственное соглашение (доступно до принятия условий + перечитывание)
    if data == "accept_terms":
        db_accept_terms(user.id)
        await query.answer("Условия приняты! Добро пожаловать.")
        pending_arg = context.user_data.pop("_pending_start_arg", "")
        if query.message:
            try:
                await query.message.delete()
            except Exception:
                pass
            mode, dl_id, dl_uname = _parse_inline_start_arg(pending_arg)
            if mode == "chk" and (dl_id or dl_uname):
                await perform_scam_check_and_reply(
                    update,
                    context,
                    q_id=dl_id,
                    q_uname=dl_uname,
                    raw_query=str(dl_id or dl_uname),
                )
                return
            if mode == "rep" and (dl_id or dl_uname):
                t_key = build_target_key(dl_id, dl_uname)
                await safe_reply_text(
                    query.message,
                    f"{EMOJI['check']} <b>Условия приняты!</b>\n\n"
                    + quote_block("Нажмите кнопку ниже, чтобы продолжить подачу жалобы на выбранного пользователя:"),
                    reply_markup=InlineKeyboardMarkup([
                        [make_btn("Продолжить подачу жалобы", callback_data=f"report_prefill:{t_key}", style="danger", emoji_key="siren")],
                        [make_btn("Главное меню", callback_data="main_home", emoji_key="gear")],
                    ]),
                )
                return
            await send_main_menu_photo(
                query.message,
                user.id,
                bot=context.bot,
                chat_id=query.message.chat_id,
            )
            await maybe_send_one_time_group_promo(context.bot, query.message.chat_id, user.id)
            await maybe_send_one_time_volunteer_promo(context.bot, query.message.chat_id, user.id)
        return

    if data == "reread_terms":
        await query.answer()
        accepted = db_has_accepted_terms(user.id)
        await safe_edit_text(
            query,
            build_welcome_terms_text(full_mode=True),
            reply_markup=get_welcome_terms_kb(already_accepted=accepted, full_mode=True),
        )
        return

    if data == "reread_terms_short":
        await query.answer()
        accepted = db_has_accepted_terms(user.id)
        await safe_edit_text(
            query,
            build_welcome_terms_text(full_mode=False),
            reply_markup=get_welcome_terms_kb(already_accepted=accepted, full_mode=False),
        )
        return

    is_group_public_cb = bool(
        query.message
        and getattr(getattr(query.message, "chat", None), "type", None) != ChatType.PRIVATE
        and data.startswith(("scam_proofs:", "vote:", "no_proof:"))
    )
    if not db_has_accepted_terms(user.id) and not is_mod_or_admin and not is_group_public_cb:
        await query.answer("Сначала примите политику и условия пользования!", show_alert=True)
        if query.message and getattr(getattr(query.message, "chat", None), "type", None) == ChatType.PRIVATE:
            await send_welcome_terms_prompt(query.message, user.id, full_mode=False)
        return

    # 1. Профиль (проверить себя)
    if data == "my_profile":
        await query.answer("Проверяю ваш профиль...")
        full_name = " ".join(p for p in (user.first_name, user.last_name) if p).strip()
        db_upsert_user_cache(user_id=user.id, username=user.username or "", full_name=full_name)
        await perform_scam_check_and_reply(
            update,
            context,
            q_id=user.id,
            q_uname=(user.username or "").lower(),
            fwd_name=full_name,
            raw_query=str(user.id),
        )
        return

    # 2. Главное меню
    if data in ("main_home", "admin_home"):
        if query.message:
            await safe_chat_action(context.bot, query.message.chat_id, "upload_photo")
        card_bio = await generate_main_menu_card_image()
        caption = build_main_home_text(user.id)
        kb = get_user_main_kb(user.id)

        if query.message and query.message.photo:
            try:
                await safe_edit_media_photo(query, photo=card_bio, caption=caption, reply_markup=kb)
            except Exception:
                card_bio.seek(0)
                await safe_reply_photo(query.message, photo=card_bio, caption=caption, reply_markup=kb)
        elif query.message:
            await safe_reply_photo(query.message, photo=card_bio, caption=caption, reply_markup=kb)
        if query.message and getattr(getattr(query.message, "chat", None), "type", None) == ChatType.PRIVATE:
            await maybe_send_one_time_group_promo(context.bot, query.message.chat_id, user.id)
        await query.answer()
        return

    # 2.5 Подписка PRO (витрина, оплата Stars / CryptoBot, проверка оплаты и настройки)
    if data == "pro_subscription":
        await query.answer()
        pro_text, pro_kb = build_pro_hub_view(user.id)
        await safe_edit_text(query, pro_text, reply_markup=pro_kb)
        return

    if data == "pro_buy_menu":
        pro_st = db_get_effective_pro_state(user_id=user.id)
        if pro_st.get("pro_banned"):
            await query.answer("PRO-функции ограничены для вашего аккаунта!", show_alert=True)
            return
        await query.answer()
        b_txt, b_kb = build_pro_buy_menu_view()
        await safe_edit_text(query, b_txt, reply_markup=b_kb)
        return

    if data.startswith("pro_pay:"):
        pro_st = db_get_effective_pro_state(user_id=user.id)
        if pro_st.get("pro_banned"):
            await query.answer("PRO-функции ограничены для вашего аккаунта!", show_alert=True)
            return
        parts = data.split(":")
        if len(parts) != 3 or parts[1] not in ("stars", "crypto") or parts[2] not in ("month", "year"):
            await query.answer("Некорректный тариф", show_alert=True)
            return
        provider, plan = parts[1], parts[2]
        plan_lbl = "Год (365 дн., -15%)" if plan == "year" else "Месяц (30 дн.)"

        if provider == "crypto":
            await query.answer("Создаю счёт CryptoBot...")
            amount_usd = PRO_USD_YEAR if plan == "year" else PRO_USD_MONTH
            ok, err_msg, inv_data = await asyncio.to_thread(cryptobot_create_invoice, user.id, plan, amount_usd)
            if not ok or not inv_data:
                await safe_edit_text(
                    query,
                    f"{EMOJI['warn']} <b>Не удалось создать счёт CryptoBot:</b>\n"
                    + quote_block(esc(err_msg or "Попробуйте позже.")),
                    reply_markup=InlineKeyboardMarkup([
                        [make_btn("Выбрать другой способ", callback_data="pro_buy_menu", emoji_key="gear")],
                    ]),
                )
                return
            ext_id = inv_data["invoice_id"]
            pay_url = inv_data["pay_url"]
            inv_key = f"cb_{user.id}_{ext_id}"
            db_save_pro_invoice(
                invoice_key=inv_key,
                user_id=user.id,
                provider="crypto",
                plan=plan,
                amount_label=f"${amount_usd:.2f}",
                external_id=ext_id,
                pay_url=pay_url,
                status="pending",
            )
            inv_txt = (
                f"{EMOJI['fire']} <b><u>СЧЁТ НА ОПЛАТУ CRYPTOBOT</u></b>\n\n"
                + quote_block(
                    f"• <b>Тариф:</b>  <code>{esc(plan_lbl)}</code>\n"
                    f"• <b>Сумма:</b>  <code>${amount_usd:.2f}</code>\n"
                    f"• <b>Номер счёта:</b>  <code>#{esc(ext_id)}</code>\n\n"
                    f"1) Нажмите <b>«Перейти к оплате»</b> и оплатите счёт в CryptoBot.\n"
                    f"2) Затем вернитесь сюда и нажмите <b>«Проверить оплату»</b>."
                )
            )
            inv_kb = InlineKeyboardMarkup([
                [make_btn("Перейти к оплате (CryptoBot)", url=pay_url, style="success", emoji_key="fire")],
                [make_btn("Проверить оплату", callback_data=f"pro_check_inv:{inv_key}", style="primary", emoji_key="refresh")],
                [make_btn("Назад к тарифам", callback_data="pro_buy_menu", emoji_key="gear")],
            ])
            await safe_edit_text(query, inv_txt, reply_markup=inv_kb)
            return

        # Telegram Stars (XTR)
        if LabeledPrice is None:
            await query.answer("Оплата Telegram Stars временно недоступна в текущей версии библиотеки.", show_alert=True)
            return
        stars_amt = PRO_STARS_YEAR if plan == "year" else PRO_STARS_MONTH
        inv_key = f"st_{user.id}_{plan}_{int(time.time())}"
        db_save_pro_invoice(
            invoice_key=inv_key,
            user_id=user.id,
            provider="stars",
            plan=plan,
            amount_label=f"{stars_amt} XTR",
            external_id="",
            pay_url="",
            status="pending",
        )
        await query.answer("Отправляю счёт в Telegram Stars...")
        chat_id = query.message.chat_id if query.message else user.id
        try:
            await context.bot.send_invoice(
                chat_id=chat_id,
                title=f"Подписка PRO • {plan_lbl}",
                description=(
                    f"PRO-доступ {BOT_NAME}: кастомизация фона карточки, эмодзи, [Префикс], "
                    f"приватность, уведомления о проверках и отключение рекламы."
                ),
                payload=inv_key,
                provider_token="",
                currency="XTR",
                prices=[LabeledPrice(label=f"PRO ({plan_lbl})", amount=int(stars_amt))],
            )
            await safe_send_message(
                context.bot,
                chat_id=chat_id,
                text=(
                    f"{EMOJI['crown']} <b>Счёт на {stars_amt} ⭐️ отправлен выше.</b>\n"
                    + quote_block("После оплаты подписка активируется мгновенно, либо нажмите «Проверить оплату» ниже:")
                ),
                reply_markup=InlineKeyboardMarkup([
                    [make_btn("Проверить оплату", callback_data=f"pro_check_inv:{inv_key}", style="primary", emoji_key="refresh")],
                    [make_btn("Назад в PRO", callback_data="pro_subscription", emoji_key="gear")],
                ]),
            )
        except Exception as e:
            logger.warning("Stars send_invoice error: %s", e)
            await safe_reply_text(
                query.message,
                f"{EMOJI['warn']} Не удалось выставить счёт Telegram Stars: <code>{esc(str(e)[:120])}</code>",
                reply_markup=InlineKeyboardMarkup([
                    [make_btn("Выбрать другой способ", callback_data="pro_buy_menu", emoji_key="gear")],
                ]),
            )
        return

    if data.startswith("pro_check_inv:"):
        inv_key = data.split(":", 1)[1].strip()
        inv = db_get_pro_invoice(inv_key)
        if not inv or int(inv["user_id"]) != int(user.id):
            await query.answer("Счёт не найден!", show_alert=True)
            return
        if inv["status"] == "paid":
            await query.answer("Оплата подтверждена! Подписка PRO уже активна.")
            p_txt, p_kb = build_pro_hub_view(user.id)
            await safe_edit_text(query, p_txt, reply_markup=p_kb)
            return
        if inv["provider"] == "stars":
            await query.answer(
                "Оплата Telegram Stars ещё не поступила. Оплатите счёт выше или нажмите кнопку ещё раз.",
                show_alert=True,
            )
            return
        # CryptoBot проверка статуса
        ok, st_code, err_txt = await asyncio.to_thread(cryptobot_check_invoice, inv["external_id"])
        if not ok:
            await query.answer(err_txt or "Ошибка проверки счёта", show_alert=True)
            return
        if st_code == "paid":
            db_mark_pro_invoice_status(inv_key, "paid")
            days = 365 if inv["plan"] == "year" else 30
            new_exp = db_activate_pro(user.id, days=days)
            exp_str = datetime.fromtimestamp(new_exp).strftime("%d.%m.%Y %H:%M")
            await query.answer("Оплата подтверждена! Подписка PRO активирована!")
            await safe_edit_text(
                query,
                f"{EMOJI['crown']} <b><u>ПОДПИСКА PRO АКТИВИРОВАНА!</u></b>\n\n"
                + quote_block(
                    f"• <b>Тариф:</b>  <code>{'Год (-15%)' if inv['plan'] == 'year' else 'Месяц'}</code>\n"
                    f"• <b>Активна до:</b>  <code>{esc(exp_str)}</code>\n"
                    f"• <b>Реклама и новости:</b>  <code>Отключены автоматически</code>"
                ),
                reply_markup=InlineKeyboardMarkup([
                    [make_btn("Настройки PRO", callback_data="pro_settings", style="primary", emoji_key="gear")],
                    [make_btn("Главное меню", callback_data="main_home", emoji_key="crown")],
                ]),
            )
            return
        if st_code == "expired":
            db_mark_pro_invoice_status(inv_key, "expired")
            await query.answer("Срок действия счёта истёк. Создайте новый счёт.", show_alert=True)
            b_txt, b_kb = build_pro_buy_menu_view()
            await safe_edit_text(query, b_txt, reply_markup=b_kb)
            return
        await query.answer("Счёт ещё не оплачен. Завершите оплату в CryptoBot и нажмите ещё раз.", show_alert=True)
        return

    if data == "pro_settings":
        pro_st = db_get_effective_pro_state(user_id=user.id)
        if not pro_st.get("active"):
            await query.answer("Требуется активная подписка PRO!", show_alert=True)
            p_txt, p_kb = build_pro_hub_view(user.id)
            await safe_edit_text(query, p_txt, reply_markup=p_kb)
            return
        await query.answer()
        s_txt, s_kb = build_pro_settings_view(user.id)
        await safe_edit_text(query, s_txt, reply_markup=s_kb)
        return

    if data == "pro_bg_menu":
        pro_st = db_get_effective_pro_state(user_id=user.id)
        if not pro_st.get("active"):
            await query.answer("Требуется активная подписка PRO!", show_alert=True)
            return
        await query.answer()
        bg_txt, bg_kb = build_pro_bg_menu_view(user.id)
        await safe_edit_text(query, bg_txt, reply_markup=bg_kb)
        return

    if data.startswith("pro_bg_preset:"):
        pro_st = db_get_effective_pro_state(user_id=user.id)
        if not pro_st.get("active"):
            await query.answer("Требуется активная подписка PRO!", show_alert=True)
            return
        pkey = data.split(":", 1)[1].strip().lower()
        if pkey not in PRO_BG_PRESETS:
            await query.answer("Неизвестный цвет", show_alert=True)
            return
        db_update_pro_setting(user.id, bg_type="color", bg_value=pkey)
        await query.answer(f"Установлен фон: {PRO_BG_PRESETS[pkey][0]}")
        bg_txt, bg_kb = build_pro_bg_menu_view(user.id)
        await safe_edit_text(query, bg_txt, reply_markup=bg_kb)
        return

    if data == "pro_bg_clear":
        db_clear_pro_bg(user.id)
        await query.answer("Фон карточки сброшен")
        s_txt, s_kb = build_pro_settings_view(user.id)
        await safe_edit_text(query, s_txt, reply_markup=s_kb)
        return

    if data == "pro_emoji_clear":
        db_clear_pro_emoji(user.id)
        await query.answer("Эмодзи убран")
        s_txt, s_kb = build_pro_settings_view(user.id)
        await safe_edit_text(query, s_txt, reply_markup=s_kb)
        return

    if data == "pro_prefix_clear":
        db_clear_pro_prefix(user.id)
        await query.answer("Префикс убран")
        s_txt, s_kb = build_pro_settings_view(user.id)
        await safe_edit_text(query, s_txt, reply_markup=s_kb)
        return

    if data.startswith("pro_toggle:"):
        pro_st = db_get_effective_pro_state(user_id=user.id)
        if not pro_st.get("active"):
            await query.answer("Требуется активная подписка PRO!", show_alert=True)
            return
        field = data.split(":", 1)[1].strip()
        if field not in (
            "hide_username",
            "hide_reputation",
            "hide_vote_buttons",
            "notify_checks",
            "notify_reports",
            "disable_ads",
        ):
            await query.answer("Неизвестный параметр", show_alert=True)
            return
        new_val = 0 if pro_st.get(field) else 1
        db_update_pro_setting(user.id, **{field: new_val})
        await query.answer("Сохранено")
        s_txt, s_kb = build_pro_settings_view(user.id)
        await safe_edit_text(query, s_txt, reply_markup=s_kb)
        return

    # 3. Искать пользователя (ввод текста/ID + кнопка «Выбрать пользователя» под строкой ввода)
    if data == "check_user_prompt":
        await query.answer("Отправьте данные или выберите пользователя ниже")
        is_priv = bool(update.effective_chat and update.effective_chat.type == ChatType.PRIVATE)
        if query.message:
            await send_search_user_prompt(query.message, context, is_private=is_priv)
        return

    # 4. Информация и ссылки - с разделом добавления бота в чат/группу
    if data == "info_links":
        cards_quote = quote_block(
            f"• <b>Синяя карточка</b> - пользователь не найден в списках скамеров и гарантов <i>(доступна оценка репутации)</i>.\n"
            f"• <b>Красная карточка</b> - подтверждённый скамер с описанием нарушения и доказательствами.\n"
            f"• <b>Зелёная карточка</b> - официальный проверенный гарант."
        )
        group_quote = quote_block(
            f"{EMOJI['shield']} <b>Добавьте бота в свой чат или группу:</b>\n"
            f"• При входе новых участников бот ничего не пишет и не засоряет чат.\n"
            f"• Если сообщение отправит подтверждённый скамер - бот сразу ответит на него предупреждением с причиной, ущербом, ID и ссылкой на пруфы.\n"
            f"• В группе также работает ручная проверка: <code>проверить @username</code> или <code>чек</code> в ответ на сообщение."
        )
        if PROJECT_CHAT_LINKS:
            chats_lines = "\n".join(
                f"• <a href=\"{esc_attr(u)}\">{esc(lbl)}</a>" for lbl, u in PROJECT_CHAT_LINKS
            )
            chats_quote = quote_block(chats_lines)
        else:
            chats_quote = quote_block(
                f"{EMOJI['clock']} <i>Список официальных чатов проекта скоро будет добавлен.</i>"
            )
        text = (
            f"{EMOJI['eyes']} <b><u>ИНФОРМАЦИЯ И ССЫЛКИ - {BOT_NAME}</u></b>\n\n"
            + quote_block(
                f"• <b>Бот проверки:</b>  <code>{BOT_USERNAME}</code>\n"
                f"• <b>Прямая ссылка:</b>  <a href=\"{esc_attr(BOT_URL)}\">{BOT_URL}</a>"
            )
            + "\n\n<b>Чаты проекта:</b>\n"
            + f"{chats_quote}\n\n"
            + "\n<b>Как работает проверка:</b>\n"
            + f"<i>Отправьте боту</i> <code>@username</code>, <b>Telegram ID</b>, <i>перешлите сообщение или напишите прямо в любом чате</i> <code>{BOT_USERNAME} @username</code><i>.</i>\n\n"
            + "<b>Защита чатов и групп:</b>\n"
            + f"{group_quote}\n\n"
            + "<b>Обозначения карточек:</b>\n"
            + f"{cards_quote}\n\n"
            + "<i>Если вы столкнулись с мошенником, нажмите «Занести скамера» в главном меню и приложите доказательства.</i>"
        )
        kb = InlineKeyboardMarkup([
            [make_btn("Добавить бота в чат", url=get_add_to_group_url(), style="primary", emoji_key="plus")],
            [make_btn("Политика и условия", callback_data="reread_terms", emoji_key="lock")],
            [make_btn("Главное меню", callback_data="main_home", emoji_key="gear")],
        ])
        await safe_edit_text(query, text, reply_markup=kb)
        await query.answer()
        return

    # 4.5 Настройки пользователя и Программа волонтёрства
    if data == "user_settings":
        await query.answer()
        u_txt, u_kb = build_user_settings_view(user.id)
        if query.message and query.message.photo:
            await safe_reply_text(query.message, u_txt, reply_markup=u_kb)
        else:
            await safe_edit_text(query, u_txt, reply_markup=u_kb)
        return

    if data.startswith("uset_toggle:"):
        field = data.split(":", 1)[1].strip()
        if field not in ("show_check_photos", "show_avatars", "hide_own_avatar"):
            await query.answer("Неизвестная настройка", show_alert=True)
            return
        db_toggle_user_setting(user.id, field)
        await query.answer("Настройка обновлена")
        u_txt, u_kb = build_user_settings_view(user.id)
        await safe_edit_text(query, u_txt, reply_markup=u_kb)
        return

    if data == "volunteer_menu":
        await query.answer()
        v_txt, v_kb = build_volunteer_menu_view(user.id)
        if query.message and query.message.photo:
            await safe_reply_text(query.message, v_txt, reply_markup=v_kb)
        else:
            await safe_edit_text(query, v_txt, reply_markup=v_kb)
        return

    if data == "volunteer_join":
        ok_j, msg_j = db_join_volunteer(user.id)
        await query.answer(msg_j[:180], show_alert=(not ok_j))
        v_txt, v_kb = build_volunteer_menu_view(user.id)
        await safe_edit_text(query, v_txt, reply_markup=v_kb)
        return

    if data == "volunteer_rules":
        await query.answer()
        r_txt, r_kb = build_volunteer_rules_view()
        await safe_edit_text(query, r_txt, reply_markup=r_kb)
        return

    # 5. Просмотр сохранённых медиа-пруфов по подтверждённому скамеру (отправка вместе альбомом)
    if data.startswith("scam_proofs:"):
        try:
            rec_id = int(data.split(":", 1)[1])
        except ValueError:
            await query.answer("Некорректный ID записи", show_alert=True)
            return
        row = db_get_scammer_by_id(rec_id)
        if not row:
            await query.answer("Запись не найдена", show_alert=True)
            return
        media_items = _parse_media_json(row["proof_media_json"] if "proof_media_json" in row.keys() else "[]")
        if not media_items:
            await query.answer("Медиа-пруфы к этой записи отсутствуют", show_alert=True)
            return
        await query.answer("Отправляю доказательства...")
        if query.message:
            s_id = row["user_id"]
            s_un = (row["username"] or "").strip().lstrip("@")
            s_ex = _parse_extra_usernames(row["extra_usernames"])
            s_name = row["full_name"] or (f"@{s_un}" if s_un else f"ID {s_id}")
            s_id_html = f"<code>{s_id}</code>" if s_id else "<i>Скрыт</i>"
            s_links = format_permanent_links_html(s_id, s_un, s_ex)
            cap = (
                f"{EMOJI['eyes']} <b>Доказательства по скамеру #{rec_id}</b> (<code>{len(media_items)}</code> файлов)\n\n"
                f"• <b>Профиль:</b> <b>{esc(clip_text(s_name, 56))}</b>\n"
                f"• <b>Юзернеймы:</b> {format_usernames_html(s_un, s_ex)}\n"
                f"• <b>Telegram ID:</b> {s_id_html}\n"
                f"• <b>Ссылки:</b> {s_links}\n"
                f"• <b>Ущерб:</b> <code>{esc(clip_text(row['damage'] or 'Не указан', 60))}</code>\n"
                f"• <b>Причина:</b> <i>{esc(clip_text(row['reason'] or 'Мошенничество', 160))}</i>"
            )
            await send_media_album_safe(context.bot, query.message.chat_id, media_items, caption_prefix=cap)
        return

    # 6. Голосование Лайк / Дизлайк (1 раз на 1 пользователя, работает и в ЛС, и в inline-чатах)
    if data.startswith("vote:"):
        parts = data.split(":", 2)
        if len(parts) != 3:
            await query.answer("Некорректные данные", show_alert=True)
            return

        vote_type, target_key = parts[1], parts[2]
        if vote_type not in ("like", "dislike"):
            await query.answer("Некорректный голос", show_alert=True)
            return

        v_raw_id = target_key[3:] if target_key.startswith("id:") else ""
        v_raw_un = target_key[3:] if target_key.startswith("un:") else ""
        v_uid = int(v_raw_id) if v_raw_id.isdigit() else None
        pro_vote_st = db_get_effective_pro_state(user_id=v_uid, username=v_raw_un)
        if pro_vote_st.get("active") and pro_vote_st.get("hide_vote_buttons"):
            await query.answer(
                "Пользователь отключил оценки (лайк/дизлайк) через PRO-приватность.",
                show_alert=True,
            )
            return

        ok, likes, dislikes = db_cast_vote_once(target_key, user.id, vote_type)
        if not ok:
            await query.answer(
                "Вы уже поставили оценку этому пользователю! Можно проголосовать только один раз.",
                show_alert=True,
            )
            return

        await query.answer("Лайк поставлен!" if vote_type == "like" else "Дизлайк поставлен!")

        use_custom = user_has_premium_flag(user)
        em = EMOJI if use_custom else EMOJI_PLAIN
        raw_id = target_key[3:] if target_key.startswith("id:") else ""
        raw_un = target_key[3:] if target_key.startswith("un:") else ""
        q_uid = int(raw_id) if raw_id.isdigit() else None
        known_v = db_lookup_known_identity(user_id=q_uid, username=raw_un)
        eff_uid = q_uid or known_v["user_id"]
        eff_un = raw_un or known_v["username"]
        guar_match = db_find_guarantor(user_id=eff_uid, username=eff_un, extra_usernames=known_v["extra_usernames"])
        trust_st = db_get_trust_state(target_key, likes=likes, dislikes=dislikes, user_id=eff_uid, username=eff_un)
        trust_score = trust_st["score"]
        likes, dislikes = trust_st["likes"], trust_st["dislikes"]

        if vote_type == "dislike" and trust_score < 10 and not guar_match:
            db_sync_auto_suspicious(
                target_key,
                user_id=eff_uid,
                username=eff_un,
                full_name=known_v["full_name"] or (f"@{eff_un}" if eff_un else f"ID {eff_uid}"),
            )

        if query.message:
            in_grp = bool(getattr(getattr(query.message, "chat", None), "type", None) != ChatType.PRIVATE)
            if guar_match:
                g_role = (guar_match["role_type"] if "role_type" in guar_match.keys() else "") or "guarantor"
                new_kb = build_guarantor_kb(
                    guar_match["id"],
                    is_admin=is_admin,
                    target_key=target_key,
                    likes=likes,
                    dislikes=dislikes,
                    in_group=in_grp,
                    user_id=eff_uid,
                    username=eff_un,
                    role_type=g_role,
                    with_icons=use_custom,
                )
            else:
                add_payload = f"{eff_uid or ''}|{(eff_un or '')[:24]}"
                new_kb = build_unverified_kb(
                    target_key,
                    likes,
                    dislikes,
                    add_payload,
                    is_admin=is_admin,
                    in_group=in_grp,
                    user_id=eff_uid,
                    username=eff_un,
                    with_icons=use_custom,
                )

            rep_line = (
                f"{em['fire']} <b>Репутация:</b>  "
                f"{em['check']} <code>{likes}</code>  |  {em['cross']} <code>{dislikes}</code>  •  "
                f"<b>Доверенность:</b> <code>{trust_score}/100</code>"
            )
            if query.message.caption is not None:
                old_caption = query.message.caption_html or query.message.caption
                new_caption = re.sub(
                    r".*<b>Репутация:</b>.*",
                    rep_line,
                    old_caption,
                    count=1,
                )
                new_caption = re.sub(
                    r"(<b>Доверенность:</b>\s*<code>)\d+/100(</code>)",
                    rf"\g<1>{trust_score}/100\g<2>",
                    new_caption,
                    count=1,
                )
                try:
                    await query.edit_message_caption(caption=new_caption, reply_markup=new_kb)
                    return
                except BadRequest as e:
                    if "emoji" in str(e).lower() or "icon" in str(e).lower():
                        await query.edit_message_caption(
                            caption=new_caption,
                            reply_markup=rebuild_markup_without_icons(new_kb),
                        )
                        return
                except Exception:
                    pass
            elif query.message.text is not None:
                old_text = getattr(query.message, "text_html", None) or query.message.text
                new_text = re.sub(
                    r".*<b>Репутация:</b>.*",
                    rep_line,
                    old_text,
                    count=1,
                )
                new_text = re.sub(
                    r"(<b>Доверенность:</b>\s*<code>)\d+/100(</code>)",
                    rf"\g<1>{trust_score}/100\g<2>",
                    new_text,
                    count=1,
                )
                await safe_edit_text(query, new_text, reply_markup=new_kb)
                return

            await safe_edit_reply_markup(query, reply_markup=new_kb)
        elif query.inline_message_id:
            if guar_match:
                st_kind = (guar_match["role_type"] if "role_type" in guar_match.keys() else "") or "guarantor"
            else:
                st_kind = "unverified"
            inline_kb = build_inline_result_kb(
                st_kind,
                target_key=target_key,
                user_id=eff_uid,
                username=eff_un,
                likes=likes,
                dislikes=dislikes,
                with_icons=use_custom,
            )
            try:
                await context.bot.edit_message_reply_markup(
                    inline_message_id=query.inline_message_id,
                    reply_markup=inline_kb,
                )
            except BadRequest as e:
                err_l = str(e).lower()
                if "emoji" in err_l or "icon" in err_l or "style" in err_l:
                    try:
                        await context.bot.edit_message_reply_markup(
                            inline_message_id=query.inline_message_id,
                            reply_markup=rebuild_markup_without_icons(inline_kb),
                        )
                    except Exception:
                        pass
            except Exception:
                pass
        return

    if data.startswith("no_proof:"):
        await query.answer("Ссылка на пруфы пока не добавлена.", show_alert=True)
        return

    # =================================================================
    # ЗАЯВКИ НА СКАМЕРОВ (ДОСТУПНО И МОДЕРАТОРАМ, И ГЛАВНЫМ АДМИНАМ)
    # =================================================================
    if data.startswith("rep_adm_accept_skip:"):
        await query.answer("Заявка уже рассмотрена или устарела.", show_alert=True)
        return

    if data.startswith("rep_adm_reject:"):
        if not is_mod_or_admin:
            await query.answer("Доступ разрешён только модераторам и администраторам!", show_alert=True)
            return
        report_id = int(data.split(":", 1)[1])
        report = db_get_scam_report(report_id)
        if not report or report["status"] not in ("pending", "on_hold"):
            await query.answer("Эта заявка уже рассмотрена!", show_alert=True)
            return

        try:
            old_msg_ids = json.loads(report["admin_msg_ids_json"] or "[]")
        except Exception:
            old_msg_ids = []
        await delete_previous_admin_report_messages(context.bot, report["assigned_admin_id"], old_msg_ids)

        db_finalize_report(report_id, status="rejected", admin_id=user.id, reject_reason="")
        if "is_volunteer_report" in report.keys() and int(report["is_volunteer_report"] or 0) == 1:
            db_record_volunteer_rejected(int(report["reporter_id"]))

        try:
            await safe_send_message(
                context.bot,
                chat_id=int(report["reporter_id"]),
                text=(
                    f"{EMOJI['cross']} <b><u>Ваша жалоба #{report_id} отклонена</u></b>\n\n"
                    + quote_block("<i>Если у вас появятся дополнительные доказательства, вы можете подать заявку повторно.</i>")
                ),
            )
        except Exception:
            pass

        await query.answer("Заявка отклонена!")
        confirm_kb = (
            get_admin_panel_kb(user.id)
            if is_admin
            else InlineKeyboardMarkup([[make_btn("Главное меню", callback_data="main_home", emoji_key="gear")]])
        )
        await safe_send_message(
            context.bot,
            chat_id=user.id,
            text=f"{EMOJI['cross']} Заявка <b>#{report_id}</b> отклонена.",
            reply_markup=confirm_kb,
        )
        return

    if data.startswith("rep_adm_hold:"):
        if not is_mod_or_admin:
            await query.answer("Доступ разрешён только модераторам и администраторам!", show_alert=True)
            return
        try:
            report_id = int(data.split(":", 1)[1])
        except ValueError:
            await query.answer("Некорректный ID заявки", show_alert=True)
            return
        report = db_get_scam_report(report_id)
        if not report or report["status"] not in ("pending", "on_hold"):
            await query.answer("Эта заявка уже рассмотрена!", show_alert=True)
            return
        until_ts = db_hold_report(report_id, user.id, duration_seconds=86400.0)
        until_str = datetime.fromtimestamp(until_ts).strftime("%d.%m.%Y %H:%M")
        rev_tag = f"@{user.username}" if user.username else f"ID {user.id}"
        r_kind = (report["report_kind"] if "report_kind" in report.keys() else "user") or "user"
        await query.answer(f"Взято на рассмотрение до {until_str}")
        if query.message:
            cur_html = getattr(query.message, "text_html", None) or query.message.text or ""
            hold_line = (
                f"{EMOJI['clock']} <b>На рассмотрении до</b> <code>{esc(until_str)}</code> "
                f"(проверяющий <code>{esc(rev_tag)}</code>)"
            )
            if "На рассмотрении до" in cur_html:
                new_html = re.sub(r".*На рассмотрении до.*", hold_line, cur_html, count=1)
            elif "Таймер ответа:" in cur_html:
                new_html = re.sub(r".*Таймер ответа:.*", hold_line, cur_html, count=1)
            else:
                new_html = cur_html + "\n" + hold_line
            await safe_edit_text(
                query,
                new_html,
                reply_markup=build_admin_report_kb(report_id, report_kind=r_kind, is_on_hold=True),
            )
        return

    if data.startswith("rep_adm_hold_extend:"):
        if not is_mod_or_admin:
            await query.answer("Доступ разрешён только модераторам и администраторам!", show_alert=True)
            return
        try:
            report_id = int(data.split(":", 1)[1])
        except ValueError:
            await query.answer("Некорректный ID заявки", show_alert=True)
            return
        report = db_get_scam_report(report_id)
        if not report or report["status"] not in ("pending", "on_hold"):
            await query.answer("Эта заявка уже рассмотрена!", show_alert=True)
            return
        new_until = db_extend_report_hold(report_id, user.id, add_seconds=86400.0)
        until_str = datetime.fromtimestamp(new_until).strftime("%d.%m.%Y %H:%M")
        rev_tag = f"@{user.username}" if user.username else f"ID {user.id}"
        r_kind = (report["report_kind"] if "report_kind" in report.keys() else "user") or "user"
        await query.answer(f"Продлено на 24 часа (до {until_str})")
        if query.message:
            cur_html = getattr(query.message, "text_html", None) or query.message.text or ""
            hold_line = (
                f"{EMOJI['clock']} <b>На рассмотрении до</b> <code>{esc(until_str)}</code> "
                f"(проверяющий <code>{esc(rev_tag)}</code>)"
            )
            if "На рассмотрении до" in cur_html:
                new_html = re.sub(r".*На рассмотрении до.*", hold_line, cur_html, count=1)
            elif "Таймер ответа:" in cur_html:
                new_html = re.sub(r".*Таймер ответа:.*", hold_line, cur_html, count=1)
            else:
                new_html = cur_html + "\n" + hold_line
            await safe_edit_text(
                query,
                new_html,
                reply_markup=build_admin_report_kb(report_id, report_kind=r_kind, is_on_hold=True),
            )
        return

    if data.startswith("rep_adm_reject_otherbase:"):
        if not is_mod_or_admin:
            await query.answer("Доступ разрешён только модераторам и администраторам!", show_alert=True)
            return
        try:
            report_id = int(data.split(":", 1)[1])
        except ValueError:
            await query.answer("Некорректный ID заявки", show_alert=True)
            return
        report = db_get_scam_report(report_id)
        if not report or report["status"] not in ("pending", "on_hold"):
            await query.answer("Эта заявка уже рассмотрена!", show_alert=True)
            return

        try:
            old_msg_ids = json.loads(report["admin_msg_ids_json"] or "[]")
        except Exception:
            old_msg_ids = []
        await delete_previous_admin_report_messages(context.bot, report["assigned_admin_id"], old_msg_ids)

        reject_reason_txt = "Копирование скамеров из чужой скам-базы"
        db_finalize_report(report_id, status="rejected", admin_id=user.id, reject_reason=reject_reason_txt)
        rep_uid = int(report["reporter_id"])
        if "is_volunteer_report" in report.keys() and int(report["is_volunteer_report"] or 0) == 1:
            db_record_volunteer_rejected(rep_uid)
        w_res = db_issue_volunteer_warning(rep_uid, reason=reject_reason_txt)

        if w_res["is_banned"]:
            user_notice = (
                f"{EMOJI['no_entry']} <b><u>Заявка #{report_id} отклонена  •  БАН В ВОЛОНТЁРСТВЕ</u></b>\n\n"
                + quote_block(
                    f"Вы нарушили правило запрета копирования скамеров из чужих скам-баз повторно "
                    f"(<code>{w_res['warnings_count']}/2</code>).\n\n"
                    f"<b>Доступ к программе волонтёрства заблокирован перманентно.</b>"
                )
            )
            adm_summary = (
                f"{EMOJI['no_entry']} Заявка <b>#{report_id}</b> отклонена (чужая скам-база). "
                f"Отправителю <code>{rep_uid}</code> выдан <b>перманентный бан волонтёрства</b> (2/2)."
            )
        else:
            user_notice = (
                f"{EMOJI['warn']} <b><u>Заявка #{report_id} отклонена  •  ПРЕДУПРЕЖДЕНИЕ (1/2)</u></b>\n\n"
                + quote_block(
                    f"Запрещено подавать скамеров, взятых из других антискам-ботов или чужих скам-баз.\n\n"
                    f"• <b>Выдано предупреждение:</b> <code>1/2</code>\n"
                    f"• <i>При следующем таком нарушении вы получите перманентный бан в программе волонтёрства.</i>"
                )
            )
            adm_summary = (
                f"{EMOJI['warn']} Заявка <b>#{report_id}</b> отклонена (чужая скам-база). "
                f"Отправителю <code>{rep_uid}</code> выдано <b>1-е предупреждение (1/2)</b>."
            )

        try:
            await safe_send_message(context.bot, chat_id=rep_uid, text=user_notice)
        except Exception:
            pass

        await query.answer("Отклонено: выдано предупреждение/бан!")
        confirm_kb = (
            get_admin_panel_kb(user.id)
            if is_admin
            else InlineKeyboardMarkup([[make_btn("Главное меню", callback_data="main_home", emoji_key="gear")]])
        )
        await safe_send_message(context.bot, chat_id=user.id, text=adm_summary, reply_markup=confirm_kb)
        return

    # =================================================================
    # ЛИЧНЫЕ РУЧЕННИКИ ГАРАНТОВ (ДОСТУПНО ТОЛЬКО ГАРАНТАМ ИЗ БАЗЫ)
    # =================================================================
    if data == "vouch_menu":
        if not db_find_guarantor(user_id=user.id, username=user.username or ""):
            await query.answer("Раздел доступен только гарантам из базы!", show_alert=True)
            return
        v_text, v_kb = build_vouch_menu_view(user.id)
        if query.message and query.message.photo:
            await safe_reply_text(query.message, v_text, reply_markup=v_kb)
        else:
            await safe_edit_text(query, v_text, reply_markup=v_kb)
        await query.answer()
        return

    if data.startswith("vouch_cat_view:"):
        if not db_find_guarantor(user_id=user.id, username=user.username or ""):
            await query.answer("Раздел доступен только гарантам из базы!", show_alert=True)
            return
        try:
            cat_id = int(data.split(":", 1)[1])
        except ValueError:
            await query.answer("Некорректный каталог", show_alert=True)
            return
        cat_row = db_get_guarantor_catalog_by_id(cat_id)
        if not cat_row or int(cat_row["owner_user_id"]) != int(user.id):
            await query.answer("Каталог не найден!", show_alert=True)
            return
        v_text, v_kb = build_vouch_catalog_view(cat_row)
        await safe_edit_text(query, v_text, reply_markup=v_kb)
        await query.answer()
        return

    if data.startswith("vouch_cat_del:"):
        if not db_find_guarantor(user_id=user.id, username=user.username or ""):
            await query.answer("Раздел доступен только гарантам из базы!", show_alert=True)
            return
        try:
            cat_id = int(data.split(":", 1)[1])
        except ValueError:
            await query.answer("Некорректный каталог", show_alert=True)
            return
        db_delete_guarantor_catalog(cat_id, user.id)
        await query.answer("Каталог удалён")
        v_text, v_kb = build_vouch_menu_view(user.id)
        await safe_edit_text(query, v_text, reply_markup=v_kb)
        return

    if data.startswith("vouch_item_del:"):
        if not db_find_guarantor(user_id=user.id, username=user.username or ""):
            await query.answer("Раздел доступен только гарантам из базы!", show_alert=True)
            return
        parts = data.split(":")
        try:
            vouch_id = int(parts[1])
            cat_id = int(parts[2])
        except (ValueError, IndexError):
            await query.answer("Некорректные данные", show_alert=True)
            return
        db_delete_guarantor_vouch(vouch_id, user.id)
        await query.answer("Рученик удалён")
        cat_row = db_get_guarantor_catalog_by_id(cat_id)
        if cat_row and int(cat_row["owner_user_id"]) == int(user.id):
            v_text, v_kb = build_vouch_catalog_view(cat_row)
            await safe_edit_text(query, v_text, reply_markup=v_kb)
        else:
            v_text, v_kb = build_vouch_menu_view(user.id)
            await safe_edit_text(query, v_text, reply_markup=v_kb)
        return

    # =================================================================
    # ДАЛЕЕ - ТОЛЬКО ДЛЯ ГЛАВНЫХ АДМИНИСТРАТОРОВ (ПОЛНЫЕ ПРАВА)
    # =================================================================
    if not is_admin:
        await query.answer("Этот раздел доступен только главным администраторам!", show_alert=True)
        return

    if data == "adm_scam_menu":
        sub_text = (
            f"{EMOJI['siren']} <b><u>ЗАНЕСЕНИЕ В БАЗУ НАРУШЕНИЙ</u></b>\n\n"
            + quote_block(
                "• <b>Добавить скамера</b> - полноценный профиль мошенника с причиной, ущербом и пруфами (фото/видео/документ/ссылка).\n"
                "• <b>Добавить подозрительного человека</b> - отметка высокого риска без пруфов и суммы ущерба."
            )
        )
        sub_kb = InlineKeyboardMarkup([
            [make_btn("Добавить скамера", callback_data="scam_add_start:scammer", style="danger", emoji_key="siren")],
            [make_btn("Добавить подозрительного человека", callback_data="scam_add_start:suspicious", style="primary", emoji_key="warn")],
            [make_btn("Админ-панель", callback_data="admin_panel", emoji_key="gear")],
        ])
        await safe_edit_text(query, sub_text, reply_markup=sub_kb)
        await query.answer()
        return

    if data == "adm_verified_menu":
        sub_text = (
            f"{EMOJI['shield']} <b><u>ЗАНЕСТИ ПРОВЕРЕННОГО</u></b>\n\n"
            + quote_block(
                "• <b>Занести гаранта</b> - официальный гарант сделок с зелёной карточкой и возможностью вести каталог своих рученников.\n"
                "• <b>Занести проверенного</b> - проверенный человек (разработчик, создатель и т.д., не гарант сделок)."
            )
        )
        sub_kb = InlineKeyboardMarkup([
            [make_btn("Занести гаранта", callback_data="guar_add_start:guarantor", style="success", emoji_key="crown")],
            [make_btn("Занести проверенного", callback_data="guar_add_start:verified", style="primary", emoji_key="shield")],
            [make_btn("Админ-панель", callback_data="admin_panel", emoji_key="gear")],
        ])
        await safe_edit_text(query, sub_text, reply_markup=sub_kb)
        await query.answer()
        return

    if data == "admin_panel":
        stats = db_get_stats()
        chan_id, chan_uname, chan_title = db_get_proof_channel()
        chan_disp = f"@{chan_uname}" if chan_uname else (chan_title or f"ID {chan_id}" if chan_id else "Не привязан")
        mt_ok, mt_msg = _is_mtproto_ready()
        mt_disp = f"Включён ({mt_msg})" if mt_ok else f"Не настроен ({mt_msg}) • /set_api"
        phone_line = ""
        if is_primary_phone_admin(user.id):
            uinfo = db_get_mtproto_user_info()
            ph_disp = uinfo["phone"] if uinfo["session"] else "Не подключён"
            phone_line = f"\n{EMOJI['lock']} <b>Личный номер:</b>  <code>{esc(ph_disp)}</code>"
        text = (
            f"{EMOJI['gear']} <b><u>АДМИН-ПАНЕЛЬ • {BOT_NAME}</u></b>\n\n"
            + quote_block(
                f"{EMOJI['crown']} <b>Зашли в бота (/start):</b>  <code>{stats['total_started']}</code>\n"
                f"{EMOJI['siren']} <b>Скамеров в базе:</b>  <code>{stats['total_scammers']}</code>\n"
                f"{EMOJI['shield']} <b>Гарантов в базе:</b>  <code>{stats['total_guarantors']}</code>\n"
                f"{EMOJI['shield']} <b>Модераторов заявок:</b>  <code>{stats['total_mods']}</code>\n"
                f"{EMOJI['clock']} <b>Активных жалоб в очереди:</b>  <code>{stats['pending_reports']}</code>\n"
                f"{EMOJI['eyes']} <b>Канал пруфов:</b>  <code>{esc(chan_disp)}</code>\n"
                f"{EMOJI['lock']} <b>Определитель ID (MTProto):</b>  <code>{esc(mt_disp)}</code>"
                f"{phone_line}\n"
                f"{EMOJI['search']} <b>Всего проверок 24/7:</b>  <code>{stats['total_checks']}</code>"
            )
            + "\n\n<i>Выберите действие для управления базой:</i>"
        )
        await safe_edit_text(query, text, reply_markup=get_admin_panel_kb(user.id))
        await query.answer()
        return

    if data == "adm_mtproto":
        mt_text, mt_kb = build_mtproto_manage_view(viewer_id=user.id)
        await safe_edit_text(query, mt_text, reply_markup=mt_kb)
        await query.answer()
        return

    if data == "adm_mtproto_clear":
        db_set_mtproto_credentials(None)
        await query.answer("Ключи MTProto удалены")
        mt_text, mt_kb = build_mtproto_manage_view(viewer_id=user.id)
        await safe_edit_text(query, mt_text, reply_markup=mt_kb)
        return

    if data == "adm_phone_clear":
        if not is_primary_phone_admin(user.id):
            await query.answer("Эта функция доступна только главному администратору!", show_alert=True)
            return
        await _cleanup_pending_user_auth(user.id)
        db_clear_mtproto_user_session()
        try:
            await asyncio.to_thread(firebase_manager.upload_db_to_cloud, True)
        except Exception:
            pass
        await query.answer("Личный номер и сессия отключены.")
        mt_text, mt_kb = build_mtproto_manage_view(viewer_id=user.id)
        await safe_edit_text(query, f"{EMOJI['check']} <b>Личный аккаунт отключён.</b>\n\n" + mt_text, reply_markup=mt_kb)
        return

    if data == "adm_firebase":
        fb_text, fb_kb = build_firebase_manage_view()
        await safe_edit_text(query, fb_text, reply_markup=fb_kb)
        await query.answer()
        return

    if data == "adm_fb_sync":
        await query.answer("Выгружаю base.db в Firebase...")
        if query.message:
            await animate_status_steps(
                query.message,
                [f"{EMOJI['refresh']} <i>Сжимаю и сохраняю base.db в Firestore ({esc(firebase_manager.collection_name)})...</i>"],
                delay=0.25,
            )
        ok = firebase_manager.upload_db_to_cloud(force=True)
        fb_text, fb_kb = build_firebase_manage_view()
        banner = (
            f"{EMOJI['check']} <b>Синхронизация завершена успешно!</b>\n\n"
            if ok
            else f"{EMOJI['warn']} <b>Не удалось выгрузить базу:</b> <i>{esc(firebase_manager.last_sync_status)}</i>\n\n"
        )
        await safe_edit_text(query, banner + fb_text, reply_markup=fb_kb)
        return

    if data == "adm_fb_restore":
        await query.answer("Загружаю base.db из Firebase...")
        if query.message:
            await animate_status_steps(
                query.message,
                [f"{EMOJI['refresh']} <i>Скачиваю и проверяю base.db из Firestore ({esc(firebase_manager.collection_name)})...</i>"],
                delay=0.25,
            )
        ok = firebase_manager.download_db_on_startup()
        if ok:
            init_db()
        fb_text, fb_kb = build_firebase_manage_view()
        banner = (
            f"{EMOJI['check']} <b>База base.db восстановлена из Firebase!</b>\n\n"
            if ok
            else f"{EMOJI['warn']} <b>Восстановление не выполнено:</b> <i>{esc(firebase_manager.last_sync_status)}</i>\n\n"
        )
        await safe_edit_text(query, banner + fb_text, reply_markup=fb_kb)
        return

    if data == "adm_users_menu":
        u_txt, u_kb = build_adm_users_menu_view()
        await safe_edit_text(query, u_txt, reply_markup=u_kb)
        await query.answer()
        return

    if data.startswith("adm_pro_list:"):
        page = int(data.split(":", 1)[1]) if data.split(":", 1)[1].isdigit() else 1
        p_txt, p_kb = build_adm_pro_list_view(page=page)
        await safe_edit_text(query, p_txt, reply_markup=p_kb)
        await query.answer()
        return

    if data.startswith("adm_ban_list:"):
        page = int(data.split(":", 1)[1]) if data.split(":", 1)[1].isdigit() else 1
        b_txt, b_kb = build_adm_ban_list_view(page=page)
        await safe_edit_text(query, b_txt, reply_markup=b_kb)
        await query.answer()
        return

    if data.startswith("adm_user_card:"):
        uid_s = data.split(":", 1)[1].strip()
        if not uid_s.isdigit():
            await query.answer("Некорректный ID", show_alert=True)
            return
        await query.answer()
        c_txt, c_kb = build_adm_user_card_view(int(uid_s))
        await safe_edit_text(query, c_txt, reply_markup=c_kb)
        return

    if data.startswith(("adm_u_grant30:", "adm_u_grant365:")):
        uid_s = data.split(":", 1)[1].strip()
        if not uid_s.isdigit():
            return
        t_uid = int(uid_s)
        days = 365 if data.startswith("adm_u_grant365:") else 30
        new_exp = db_activate_pro(t_uid, days=days)
        exp_str = datetime.fromtimestamp(new_exp).strftime("%d.%m.%Y %H:%M")
        await query.answer(f"PRO выдан до {exp_str}")
        try:
            await safe_send_message(
                context.bot,
                chat_id=t_uid,
                text=(
                    f"{EMOJI['crown']} <b><u>Вам выдана подписка PRO!</u></b>\n\n"
                    + quote_block(
                        f"• <b>Срок:</b>  <code>{days} дн.</code> (до <code>{esc(exp_str)}</code>)\n"
                        f"• Откройте раздел <b>«Подписка PRO»</b> в главном меню для настройки профиля."
                    )
                ),
            )
        except Exception:
            pass
        c_txt, c_kb = build_adm_user_card_view(t_uid)
        await safe_edit_text(query, c_txt, reply_markup=c_kb)
        return

    if data.startswith("adm_u_revoke_pro:"):
        uid_s = data.split(":", 1)[1].strip()
        if not uid_s.isdigit():
            return
        t_uid = int(uid_s)
        db_revoke_pro(t_uid)
        await query.answer("Подписка PRO снята")
        c_txt, c_kb = build_adm_user_card_view(t_uid)
        await safe_edit_text(query, c_txt, reply_markup=c_kb)
        return

    if data.startswith("adm_u_toggle_proban:"):
        uid_s = data.split(":", 1)[1].strip()
        if not uid_s.isdigit():
            return
        t_uid = int(uid_s)
        cur_st = db_get_effective_pro_state(user_id=t_uid)
        new_banned = not bool(cur_st.get("pro_banned"))
        db_set_pro_banned(t_uid, new_banned)
        await query.answer("PRO-функции заблокированы" if new_banned else "PRO-функции разблокированы")
        try:
            await safe_send_message(
                context.bot,
                chat_id=t_uid,
                text=(
                    f"{EMOJI['no_entry'] if new_banned else EMOJI['check']} "
                    f"<b>{'Доступ к PRO-функциям заблокирован администратором.' if new_banned else 'Доступ к PRO-функциям восстановлен администратором!'}</b>"
                ),
            )
        except Exception:
            pass
        c_txt, c_kb = build_adm_user_card_view(t_uid)
        await safe_edit_text(query, c_txt, reply_markup=c_kb)
        return

    if data.startswith("adm_u_clear_bg:"):
        uid_s = data.split(":", 1)[1].strip()
        if not uid_s.isdigit():
            return
        t_uid = int(uid_s)
        db_clear_pro_bg(t_uid)
        await query.answer("Фон пользователя удалён")
        try:
            await safe_send_message(
                context.bot,
                chat_id=t_uid,
                text=f"{EMOJI['warn']} Ваш фон карточки PRO был удалён администратором за нарушение правил.",
            )
        except Exception:
            pass
        c_txt, c_kb = build_adm_user_card_view(t_uid)
        await safe_edit_text(query, c_txt, reply_markup=c_kb)
        return

    if data.startswith("adm_u_clear_emoji:"):
        uid_s = data.split(":", 1)[1].strip()
        if not uid_s.isdigit():
            return
        t_uid = int(uid_s)
        db_clear_pro_emoji(t_uid)
        await query.answer("Эмодзи пользователя удалён")
        try:
            await safe_send_message(
                context.bot,
                chat_id=t_uid,
                text=f"{EMOJI['warn']} Ваш эмодзи PRO перед ником был удалён администратором.",
            )
        except Exception:
            pass
        c_txt, c_kb = build_adm_user_card_view(t_uid)
        await safe_edit_text(query, c_txt, reply_markup=c_kb)
        return

    if data.startswith("adm_u_clear_prefix:"):
        uid_s = data.split(":", 1)[1].strip()
        if not uid_s.isdigit():
            return
        t_uid = int(uid_s)
        db_clear_pro_prefix(t_uid)
        await query.answer("Префикс пользователя удалён")
        try:
            await safe_send_message(
                context.bot,
                chat_id=t_uid,
                text=f"{EMOJI['warn']} Ваш PRO-префикс был удалён администратором.",
            )
        except Exception:
            pass
        c_txt, c_kb = build_adm_user_card_view(t_uid)
        await safe_edit_text(query, c_txt, reply_markup=c_kb)
        return

    if data.startswith("adm_u_unban:"):
        uid_s = data.split(":", 1)[1].strip()
        if not uid_s.isdigit():
            return
        t_uid = int(uid_s)
        ok_unban = db_unban_user(t_uid)
        await query.answer("Бан снят!" if ok_unban else "Бан уже отсутствует")
        if ok_unban:
            try:
                await safe_send_message(
                    context.bot,
                    chat_id=t_uid,
                    text=f"{EMOJI['check']} <b>Ваша блокировка в {BOT_NAME} снята администратором!</b>",
                )
            except Exception:
                pass
        c_txt, c_kb = build_adm_user_card_view(t_uid)
        await safe_edit_text(query, c_txt, reply_markup=c_kb)
        return

    if data.startswith("adm_u_vol_warn:"):
        uid_s = data.split(":", 1)[1].strip()
        if not uid_s.isdigit():
            return
        t_uid = int(uid_s)
        w_res = db_issue_volunteer_warning(t_uid, reason="Предупреждение администратора по правилам волонтёрства")
        if w_res["is_banned"]:
            await query.answer("Выдано 2-е предупреждение -> бан волонтёрства!")
            msg_u = (
                f"{EMOJI['no_entry']} <b>Ваш доступ к программе волонтёрства заблокирован администратором</b> "
                f"(<code>{w_res['warnings_count']}/2</code> предупреждений)."
            )
        else:
            await query.answer(f"Выдано предупреждение ({w_res['warnings_count']}/2)")
            msg_u = (
                f"{EMOJI['warn']} <b>Вы получили предупреждение в программе волонтёрства ({w_res['warnings_count']}/2)</b>\n"
                + quote_block("<i>Повторное нарушение приведёт к перманентному бану волонтёрства.</i>")
            )
        try:
            await safe_send_message(context.bot, chat_id=t_uid, text=msg_u)
        except Exception:
            pass
        c_txt, c_kb = build_adm_user_card_view(t_uid)
        await safe_edit_text(query, c_txt, reply_markup=c_kb)
        return

    if data.startswith("adm_u_vol_ban:"):
        uid_s = data.split(":", 1)[1].strip()
        if not uid_s.isdigit():
            return
        t_uid = int(uid_s)
        vol_cur = db_get_volunteer(t_uid)
        if vol_cur and int(vol_cur.get("is_banned") or 0) == 1:
            db_unban_volunteer_admin(t_uid)
            await query.answer("Доступ к волонтёрству восстановлен")
            msg_u = f"{EMOJI['check']} <b>Ваш доступ к программе волонтёрства восстановлен администратором!</b>"
        else:
            db_ban_volunteer_admin(t_uid, reason="Заблокирован администратором")
            await query.answer("Волонтёрство заблокировано")
            msg_u = f"{EMOJI['no_entry']} <b>Ваш доступ к программе волонтёрства перманентно заблокирован администратором.</b>"
        try:
            await safe_send_message(context.bot, chat_id=t_uid, text=msg_u)
        except Exception:
            pass
        c_txt, c_kb = build_adm_user_card_view(t_uid)
        await safe_edit_text(query, c_txt, reply_markup=c_kb)
        return

    if data.startswith("adm_bc_send:"):
        mode = data.split(":", 1)[1].strip()
        src_chat_id = context.user_data.get("adm_bc_chat_id")
        src_msg_id = context.user_data.get("adm_bc_msg_id")
        if not src_chat_id or not src_msg_id:
            await query.answer("Сообщение для рассылки не найдено. Запустите рассылку заново.", show_alert=True)
            return
        await query.answer("Запускаю рассылку...")
        recipients = db_get_broadcast_recipients(skip_pro_ads_disabled=(mode != "force"))
        total_r = len(recipients)
        await safe_edit_text(
            query,
            f"{EMOJI['fire']} <b>Идёт рассылка по {total_r} пользователям...</b>\n"
            + quote_block("<i>Пожалуйста, подождите завершения отправки.</i>"),
        )
        sent_ok = 0
        blocked_cnt = 0
        failed_cnt = 0
        for rec_uid in recipients:
            try:
                await context.bot.copy_message(
                    chat_id=int(rec_uid),
                    from_chat_id=int(src_chat_id),
                    message_id=int(src_msg_id),
                )
                sent_ok += 1
            except RetryAfter as ra:
                wait_s = min(float(getattr(ra, "retry_after", 2) or 2) + 0.5, 30.0)
                await asyncio.sleep(wait_s)
                try:
                    await context.bot.copy_message(
                        chat_id=int(rec_uid),
                        from_chat_id=int(src_chat_id),
                        message_id=int(src_msg_id),
                    )
                    sent_ok += 1
                except Forbidden:
                    blocked_cnt += 1
                except Exception:
                    failed_cnt += 1
            except Forbidden:
                blocked_cnt += 1
            except (BadRequest, TimedOut, NetworkError):
                failed_cnt += 1
            except Exception:
                failed_cnt += 1
            await asyncio.sleep(0.05)

        context.user_data.pop("adm_bc_chat_id", None)
        context.user_data.pop("adm_bc_msg_id", None)
        await safe_edit_text(
            query,
            f"{EMOJI['check']} <b><u>Рассылка завершена!</u></b>\n\n"
            + quote_block(
                f"• <b>Всего в списке:</b>  <code>{total_r}</code>\n"
                f"• <b>Доставлено:</b>  <code>{sent_ok}</code>\n"
                f"• <b>Заблокировали бота:</b>  <code>{blocked_cnt}</code>\n"
                f"• <b>Ошибок доставки:</b>  <code>{failed_cnt}</code>"
            ),
            reply_markup=InlineKeyboardMarkup([
                [make_btn("Админ-панель", callback_data="admin_panel", emoji_key="gear")],
            ]),
        )
        return

    if data == "adm_mods":
        mods_text, mods_kb = build_mods_manage_view()
        await safe_edit_text(query, mods_text, reply_markup=mods_kb)
        await query.answer()
        return

    if data.startswith("adm_mod_del:"):
        try:
            mod_uid = int(data.split(":", 1)[1])
        except ValueError:
            await query.answer("Некорректный ID", show_alert=True)
            return
        removed = db_remove_moderator(mod_uid)
        await query.answer("Модератор снят!" if removed else "Уже снят")
        if removed:
            try:
                await safe_send_message(
                    context.bot,
                    chat_id=mod_uid,
                    text=f"{EMOJI['warn']} Ваша роль модератора заявок в <b>{BOT_NAME}</b> была снята администратором.",
                )
            except Exception:
                pass
        mods_text, mods_kb = build_mods_manage_view()
        await safe_edit_text(query, mods_text, reply_markup=mods_kb)
        return

    if data == "adm_channel":
        ch_text, ch_kb = build_channel_manage_view()
        await safe_edit_text(query, ch_text, reply_markup=ch_kb)
        await query.answer()
        return

    if data == "adm_channel_clear":
        db_set_proof_channel(None)
        await query.answer("Канал пруфов отвязан")
        ch_text, ch_kb = build_channel_manage_view()
        await safe_edit_text(query, ch_text, reply_markup=ch_kb)
        return

    if data == "adm_inline_cache_clear":
        db_set_inline_cache_chat_id(None)
        await query.answer("Чат inline-кэша сброшен")
        ch_text, ch_kb = build_channel_manage_view()
        await safe_edit_text(query, ch_text, reply_markup=ch_kb)
        return

    if data == "admin_stats":
        stats = db_get_stats()
        now_str = datetime.now().strftime("%H:%M:%S")
        mt_ok, mt_msg = _is_mtproto_ready()
        mt_disp = f"Активен ({mt_msg})" if mt_ok else f"Не настроен ({mt_msg})"
        text = (
            f"{EMOJI['chart']} <b><u>Статистика {BOT_NAME}</u></b>\n\n"
            + quote_block(
                f"{EMOJI['crown']} <b>Зашли в бота (/start):</b>  <code>{stats['total_started']}</code>\n"
                f"{EMOJI['check']} <b>Приняли правила:</b>  <code>{stats['total_agreed']}</code>\n"
                f"{EMOJI['search']} <b>Всего проверок 24/7:</b>  <code>{stats['total_checks']}</code>\n"
                f"{EMOJI['no_entry']} <b>Выявлено скамеров:</b>  <code>{stats['scammer_hits']}</code>\n"
                f"{EMOJI['siren']} <b>Скамеров в базе:</b>  <code>{stats['total_scammers']}</code>\n"
                f"{EMOJI['shield']} <b>Гарантов в базе:</b>  <code>{stats['total_guarantors']}</code>\n"
                f"{EMOJI['shield']} <b>Модераторов заявок:</b>  <code>{stats['total_mods']}</code>\n"
                f"{EMOJI['clock']} <b>Активных жалоб:</b>  <code>{stats['pending_reports']}</code>\n"
                f"{EMOJI['fire']} <b>Оценок поставлено:</b>  <code>{stats['total_votes']}</code>\n"
                f"{EMOJI['lock']} <b>MTProto ID:</b>  <code>{esc(mt_disp)}</code>\n"
                f"{EMOJI['clock']} <b>Аптайм:</b>  <code>{get_uptime()}</code>"
            )
            + f"\n\n<i>Обновлено в</i> <code>{now_str}</code>"
        )
        kb = InlineKeyboardMarkup([
            [make_btn("Обновить", callback_data="admin_stats", emoji_key="refresh")],
            [make_btn("Админ-панель", callback_data="admin_panel", emoji_key="gear")],
        ])
        await safe_edit_text(query, text, reply_markup=kb)
        await query.answer()
        return

    if data.startswith("scam_list:"):
        parts = data.split(":")
        try:
            page = int(parts[1])
        except (ValueError, IndexError):
            page = 1
        entry_filter = parts[2] if len(parts) > 2 and parts[2] in ("all", "scammer", "suspicious") else "all"
        rows, total_pages, total = db_get_scammers_page(page=page, page_size=6, entry_filter=entry_filter)
        filter_row = [
            make_btn(("• " if entry_filter == "all" else "") + "Все", callback_data="scam_list:1:all", emoji_key="chart"),
            make_btn(("• " if entry_filter == "scammer" else "") + "Скамеры", callback_data="scam_list:1:scammer", emoji_key="siren"),
            make_btn(("• " if entry_filter == "suspicious" else "") + "Подозр.", callback_data="scam_list:1:suspicious", emoji_key="warn"),
        ]
        if not rows:
            text = (
                f"{EMOJI['check']} <b><u>Список пока пуст</u></b>\n\n"
                + quote_block("<i>Нажмите «Занести скамера», чтобы добавить скамера или подозрительного человека.</i>")
            )
            kb = InlineKeyboardMarkup([
                filter_row,
                [make_btn("Занести скамера", callback_data="adm_scam_menu", style="danger", emoji_key="plus")],
                [make_btn("Админ-панель", callback_data="admin_panel", emoji_key="gear")],
            ])
        else:
            list_items = []
            btn_rows: List[List[InlineKeyboardButton]] = [filter_row]
            for r in rows:
                etype = (r["entry_type"] if "entry_type" in r.keys() else "") or "scammer"
                badge = "ПОДОЗР." if etype == "suspicious" else "СКАМ"
                tag = f"@{r['username']}" if r["username"] else f"ID {r['user_id']}"
                name_short = (r["full_name"] or tag)[:20]
                detail = clip_text(r["reason"] if etype == "suspicious" else (r["damage"] or "Скам"), 26)
                list_items.append(
                    f"• <b>#{r['id']} [{badge}]</b> - <b>{esc(name_short)}</b> (<code>{esc(tag)}</code>) • <i>{esc(detail)}</i>"
                )
                btn_rows.append([
                    make_btn(
                        f"#{r['id']} [{badge}] • {name_short}",
                        callback_data=f"scam_view:{r['id']}",
                        emoji_key=("warn" if etype == "suspicious" else "siren"),
                    )
                ])

            nav_btns = []
            if page > 1:
                nav_btns.append(make_btn("Назад", callback_data=f"scam_list:{page - 1}:{entry_filter}", emoji_key="search"))
            if page < total_pages:
                nav_btns.append(make_btn("Вперёд", callback_data=f"scam_list:{page + 1}:{entry_filter}", emoji_key="search"))
            if nav_btns:
                btn_rows.append(nav_btns)

            btn_rows.append([make_btn("Админ-панель", callback_data="admin_panel", emoji_key="gear")])
            text = (
                f"{EMOJI['siren']} <b><u>СПИСОК НАРУШИТЕЛЕЙ</u></b>  •  <code>Всего: {total}</code>\n"
                f"<i>Страница {page} из {total_pages}</i>\n\n"
                + quote_block("\n".join(list_items))
            )
            kb = InlineKeyboardMarkup(btn_rows)

        await safe_edit_text(query, text, reply_markup=kb)
        await query.answer()
        return

    if data.startswith("guar_list:"):
        try:
            page = int(data.split(":", 1)[1])
        except ValueError:
            page = 1
        rows, total_pages, total = db_get_guarantors_page(page=page, page_size=6)
        if not rows:
            text = (
                f"{EMOJI['crown']} <b><u>База проверенных пока пуста</u></b>\n\n"
                + quote_block("<i>Нажмите «Занести проверенного», чтобы внести гаранта или проверенного человека.</i>")
            )
            kb = InlineKeyboardMarkup([
                [make_btn("Занести проверенного", callback_data="adm_verified_menu", style="success", emoji_key="shield")],
                [make_btn("Админ-панель", callback_data="admin_panel", emoji_key="gear")],
            ])
        else:
            list_items = []
            btn_rows = []
            for r in rows:
                rtype = (r["role_type"] if "role_type" in r.keys() else "") or "guarantor"
                rbadge = "Проверенный" if rtype == "verified" else "Гарант"
                tag = f"@{r['username']}" if r["username"] else f"ID {r['user_id']}"
                name_short = (r["full_name"] or tag)[:20]
                list_items.append(
                    f"• <b>#{r['id']} [{rbadge}]</b> - <b>{esc(name_short)}</b> (<code>{esc(tag)}</code>)"
                )
                btn_rows.append([
                    make_btn(
                        f"#{r['id']} [{rbadge}] • {name_short}",
                        callback_data=f"guar_view:{r['id']}",
                        emoji_key=("shield" if rtype == "verified" else "crown"),
                    )
                ])

            nav_btns = []
            if page > 1:
                nav_btns.append(make_btn("Назад", callback_data=f"guar_list:{page - 1}", emoji_key="search"))
            if page < total_pages:
                nav_btns.append(make_btn("Вперёд", callback_data=f"guar_list:{page + 1}", emoji_key="search"))
            if nav_btns:
                btn_rows.append(nav_btns)

            btn_rows.append([make_btn("Админ-панель", callback_data="admin_panel", emoji_key="gear")])
            text = (
                f"{EMOJI['crown']} <b><u>ПРОВЕРЕННЫЕ И ГАРАНТЫ</u></b>  •  <code>Всего: {total}</code>\n"
                f"<i>Страница {page} из {total_pages}</i>\n\n"
                + quote_block("\n".join(list_items))
            )
            kb = InlineKeyboardMarkup(btn_rows)

        await safe_edit_text(query, text, reply_markup=kb)
        await query.answer()
        return

    if data.startswith("scam_view:"):
        rec_id = int(data.split(":", 1)[1])
        row = db_get_scammer_by_id(rec_id)
        if not row:
            await query.answer("Запись не найдена!", show_alert=True)
            return

        await query.answer("Загружаю карточку...")
        use_custom = user_has_premium_flag(user)
        _, _, tg_id, tg_uname, tg_extras, tg_name, avatar_bytes = await validate_and_resolve_user(
            context.bot, row["user_id"], row["username"]
        )
        final_id = tg_id or row["user_id"]
        final_uname = tg_uname or row["username"]
        row_old_un = (row["username"] or "").strip().lstrip("@").lower()
        merged_extras = _merge_username_aliases(
            final_uname,
            tg_extras,
            _parse_extra_usernames(row["extra_usernames"]),
            row_old_un if row_old_un and row_old_un != (final_uname or "").lower() else "",
        )
        final_name = tg_name or row["full_name"] or (f"@{final_uname}" if final_uname else f"ID {final_id}")
        etype = (row["entry_type"] if "entry_type" in row.keys() else "") or "scammer"
        t_key = build_target_key(final_id, final_uname)
        t_score = db_get_trust_state(t_key, user_id=final_id, username=final_uname)["score"]
        t_prem = _extract_cached_is_premium(final_id, final_uname)
        pro_st_d = db_get_effective_pro_state(user_id=final_id, username=final_uname)
        checks_cnt_d = db_get_profile_check_count(t_key, user_id=final_id, username=final_uname)
        vol_info_d = db_get_volunteer_public_stats(final_id, final_uname)
        viewer_st_d = db_get_user_settings(user.id)
        target_st_d = db_get_user_settings(final_id, final_uname)
        allow_av_d = bool(viewer_st_d.get("show_avatars", True) and not target_st_d.get("hide_own_avatar", False))
        eff_av_d = avatar_bytes if allow_av_d else None

        card_bio = await generate_scammer_card_image(
            target_user_id=final_id,
            username=final_uname,
            full_name=final_name,
            reason=row["reason"],
            damage=row["damage"],
            added_at=row["added_at"],
            case_id=row["id"],
            avatar_bytes=eff_av_d,
            entry_type=etype,
            trust_score=t_score,
            pro_profile=pro_st_d,
            bot=context.bot,
        )
        proof_url = (row["proof_url"] or "").strip()
        media_cnt = len(_parse_media_json(row["proof_media_json"] if "proof_media_json" in row.keys() else "[]"))
        caption = build_scammer_caption(
            row,
            final_name,
            final_uname,
            merged_extras,
            final_id,
            is_dossier=True,
            use_custom_emoji=use_custom,
            trust_score=t_score,
            target_is_premium=t_prem,
            pro_state=pro_st_d,
            checks_count=checks_cnt_d,
            volunteer_info=vol_info_d,
        )
        sent_scam = await safe_reply_photo(
            query.message,
            photo=card_bio,
            caption=caption,
            reply_markup=build_scammer_kb(
                row["id"],
                proof_url=proof_url,
                is_admin=True,
                proof_media_count=media_cnt,
                user_id=final_id,
                username=final_uname,
                entry_type=etype,
                with_icons=use_custom,
            ),
        )
        if sent_scam and getattr(sent_scam, "photo", None):
            try:
                fid_d = sent_scam.photo[-1].file_id
                ck_d = _build_inline_card_cache_key(
                    status_kind=etype,
                    final_id=final_id,
                    final_uname=final_uname,
                    trust_score=t_score,
                    allow_avatar=allow_av_d,
                    pro_state=pro_st_d,
                    record_id=int(row["id"]),
                )
                ck_d_fb = _build_inline_card_cache_key(
                    status_kind=etype,
                    final_id=final_id,
                    final_uname=final_uname,
                    trust_score=t_score,
                    allow_avatar=allow_av_d,
                    pro_state=pro_st_d,
                    record_id=int(row["id"]),
                    include_trust=False,
                )
                db_save_inline_card_file_id(ck_d, fid_d)
                db_save_inline_card_file_id(ck_d_fb, fid_d)
            except Exception:
                pass
        return

    if data.startswith("guar_view:"):
        rec_id = int(data.split(":", 1)[1])
        row = db_get_guarantor_by_id(rec_id)
        if not row:
            await query.answer("Запись не найдена!", show_alert=True)
            return

        await query.answer("Загружаю карточку...")
        use_custom = user_has_premium_flag(user)
        _, _, tg_id, tg_uname, tg_extras, tg_name, avatar_bytes = await validate_and_resolve_user(
            context.bot, row["user_id"], row["username"]
        )
        final_id = tg_id or row["user_id"]
        final_uname = tg_uname or row["username"]
        row_old_un = (row["username"] or "").strip().lstrip("@").lower()
        merged_extras = _merge_username_aliases(
            final_uname,
            tg_extras,
            _parse_extra_usernames(row["extra_usernames"]),
            row_old_un if row_old_un and row_old_un != (final_uname or "").lower() else "",
        )
        final_name = tg_name or row["full_name"] or (f"@{final_uname}" if final_uname else f"ID {final_id}")
        rtype = (row["role_type"] if "role_type" in row.keys() else "") or "guarantor"
        pro_st_g = db_get_effective_pro_state(user_id=final_id, username=final_uname)
        target_key = build_target_key(final_id, final_uname)
        checks_cnt_g = db_get_profile_check_count(target_key, user_id=final_id, username=final_uname)
        vol_info_g = db_get_volunteer_public_stats(final_id, final_uname)
        viewer_st_g = db_get_user_settings(user.id)
        target_st_g = db_get_user_settings(final_id, final_uname)
        allow_av_g = bool(viewer_st_g.get("show_avatars", True) and not target_st_g.get("hide_own_avatar", False))
        eff_av_g = avatar_bytes if allow_av_g else None

        card_bio = await generate_guarantor_card_image(
            target_user_id=final_id,
            username=final_uname,
            full_name=final_name,
            note=row["note"],
            added_at=row["added_at"],
            guar_id=row["id"],
            avatar_bytes=eff_av_g,
            role_type=rtype,
            pro_profile=pro_st_g,
            bot=context.bot,
        )
        t_st = db_get_trust_state(target_key, user_id=final_id, username=final_uname)
        likes, dislikes, t_score = t_st["likes"], t_st["dislikes"], t_st["score"]
        t_prem = _extract_cached_is_premium(final_id, final_uname)
        hide_votes_g = bool(pro_st_g.get("active") and pro_st_g.get("hide_vote_buttons"))
        caption = build_guarantor_caption(
            row,
            final_name,
            final_uname,
            merged_extras,
            final_id,
            is_dossier=True,
            likes=likes,
            dislikes=dislikes,
            use_custom_emoji=use_custom,
            trust_score=t_score,
            target_is_premium=t_prem,
            pro_state=pro_st_g,
            checks_count=checks_cnt_g,
            volunteer_info=vol_info_g,
        )
        sent_guar = await safe_reply_photo(
            query.message,
            photo=card_bio,
            caption=caption,
            reply_markup=build_guarantor_kb(
                row["id"],
                is_admin=True,
                target_key=target_key,
                likes=likes,
                dislikes=dislikes,
                user_id=final_id,
                username=final_uname,
                role_type=rtype,
                with_icons=use_custom,
                hide_vote_buttons=hide_votes_g,
            ),
        )
        if sent_guar and getattr(sent_guar, "photo", None):
            try:
                fid_g = sent_guar.photo[-1].file_id
                ck_g = _build_inline_card_cache_key(
                    status_kind=rtype,
                    final_id=final_id,
                    final_uname=final_uname,
                    trust_score=t_score,
                    allow_avatar=allow_av_g,
                    pro_state=pro_st_g,
                    record_id=int(row["id"]),
                )
                ck_g_fb = _build_inline_card_cache_key(
                    status_kind=rtype,
                    final_id=final_id,
                    final_uname=final_uname,
                    trust_score=t_score,
                    allow_avatar=allow_av_g,
                    pro_state=pro_st_g,
                    record_id=int(row["id"]),
                    include_trust=False,
                )
                db_save_inline_card_file_id(ck_g, fid_g)
                db_save_inline_card_file_id(ck_g_fb, fid_g)
            except Exception:
                pass
        return

    if data.startswith("scam_del_ask:"):
        rec_id = int(data.split(":", 1)[1])
        row_d = db_get_scammer_by_id(rec_id)
        is_susp_d = bool(row_d and ((row_d["entry_type"] if "entry_type" in row_d.keys() else "") == "suspicious"))
        lbl_d = "подозрительного профиля" if is_susp_d else "скамера"
        kb = InlineKeyboardMarkup([
            [
                make_btn("Да, удалить", callback_data=f"scam_del_confirm:{rec_id}", style="danger", emoji_key="check"),
                make_btn("Отмена", callback_data="scam_list:1", emoji_key="cross"),
            ]
        ])
        await safe_reply_text(
            query.message,
            f"{EMOJI['warn']} <b>Подтверждение удаления</b>\n\n"
            + quote_block(f"Вы уверены, что хотите убрать {lbl_d} <code>#{rec_id}</code> из базы?"),
            reply_markup=kb,
        )
        await query.answer()
        return

    if data.startswith("scam_del_confirm:"):
        rec_id = int(data.split(":", 1)[1])
        ok = db_delete_scammer(rec_id)
        await query.answer("Удалено" if ok else "Уже удалено")
        await safe_edit_text(
            query,
            f"{EMOJI['trash']} Запись <code>#{rec_id}</code> успешно удалена из базы.",
            reply_markup=InlineKeyboardMarkup([
                [make_btn("Админ-панель", callback_data="admin_panel", emoji_key="gear")],
            ]),
        )
        return

    if data.startswith("guar_del_ask:"):
        rec_id = int(data.split(":", 1)[1])
        kb = InlineKeyboardMarkup([
            [
                make_btn("Да, удалить", callback_data=f"guar_del_confirm:{rec_id}", style="danger", emoji_key="check"),
                make_btn("Отмена", callback_data="guar_list:1", emoji_key="cross"),
            ]
        ])
        await safe_reply_text(
            query.message,
            f"{EMOJI['warn']} <b>Подтверждение удаления</b>\n\n"
            + quote_block(f"Вы уверены, что хотите удалить гаранта <code>#{rec_id}</code> из базы?"),
            reply_markup=kb,
        )
        await query.answer()
        return

    if data.startswith("guar_del_confirm:"):
        rec_id = int(data.split(":", 1)[1])
        ok = db_delete_guarantor(rec_id)
        await query.answer("Удалено" if ok else "Уже удалено")
        await safe_edit_text(
            query,
            f"{EMOJI['trash']} Запись гаранта <code>#{rec_id}</code> успешно удалена из базы.",
            reply_markup=InlineKeyboardMarkup([
                [make_btn("Админ-панель", callback_data="admin_panel", emoji_key="gear")],
            ]),
        )
        return


# =====================================================================
# ГЛОБАЛЬНЫЙ ОБРАБОТЧИК ОШИБОК И ИНИЦИАЛИЗАЦИЯ ПРИЛОЖЕНИЯ
# =====================================================================
async def global_error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    err = context.error
    if isinstance(err, Forbidden):
        logger.warning("Доступ запрещён (пользователь заблокировал бота): %s", err)
        return
    if isinstance(err, RetryAfter):
        logger.warning("Превышен лимит Telegram API, пауза %s сек", getattr(err, "retry_after", 1))
        return
    if isinstance(err, (TimedOut, NetworkError)):
        logger.warning("Временная сетевая ошибка Telegram: %s", err)
        return
    if isinstance(err, BadRequest):
        err_l = str(err).lower()
        if "message is not modified" in err_l or "query is too old" in err_l:
            return
        logger.warning("Telegram BadRequest: %s", err)
        return
    logger.exception("Необработанная ошибка при обработке обновления %s:", update, exc_info=err)


async def post_init_setup(application: Application) -> None:
    global _FALLBACK_ROTATION_TASK
    try:
        await application.bot.set_my_commands([
            BotCommand("start", "🛡 Главное меню"),
            BotCommand("menu", "📋 Открыть меню"),
            BotCommand("check", "🔍 Искать пользователя"),
            BotCommand("profile", "👑 Проверить свой профиль"),
            BotCommand("report", "🚨 Подать жалобу на скамера"),
        ])
    except Exception as e:
        logger.debug("Не удалось установить команды бота: %s", e)

    if application.job_queue:
        application.job_queue.run_repeating(rotate_stale_reports_job, interval=60, first=30)
    else:
        _FALLBACK_ROTATION_TASK = asyncio.create_task(_fallback_rotation_loop(application.bot))

    asyncio.create_task(_initial_seed_loneasproofs_task())


async def post_shutdown_cleanup(application: Application) -> None:
    global _FALLBACK_ROTATION_TASK, _MTPROTO_CLIENT, _MTPROTO_CREDS
    await _cleanup_pending_user_auth(None)
    if _MTPROTO_CLIENT is not None:
        try:
            await asyncio.wait_for(_MTPROTO_CLIENT.disconnect(), timeout=4.0)
        except Exception:
            pass
        _MTPROTO_CLIENT = None
        _MTPROTO_CREDS = None
    if _FALLBACK_ROTATION_TASK and not _FALLBACK_ROTATION_TASK.done():
        _FALLBACK_ROTATION_TASK.cancel()
        try:
            await _FALLBACK_ROTATION_TASK
        except asyncio.CancelledError:
            pass
    try:
        firebase_manager.stop()
    except Exception:
        pass


def main() -> None:
    migrate_legacy_db_if_needed()
    firebase_manager.download_db_on_startup()
    init_db()
    if firebase_manager._cloud_doc_missing:
        firebase_manager.upload_db_to_cloud(force=True)
    firebase_manager.start_periodic_sync(interval_seconds=60)

    defaults = Defaults(parse_mode=ParseMode.HTML)
    application = (
        Application.builder()
        .token(BOT_TOKEN)
        .defaults(defaults)
        .post_init(post_init_setup)
        .post_shutdown(post_shutdown_cleanup)
        .build()
    )

    admin_filter = filters.User(user_id=ADMIN_IDS)

    if TypeHandler is not None:
        application.add_handler(TypeHandler(Update, ban_gate_middleware), group=-1)

    if PreCheckoutQueryHandler is not None:
        application.add_handler(PreCheckoutQueryHandler(pre_checkout_handler))
    if getattr(filters, "SUCCESSFUL_PAYMENT", None) is not None:
        application.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment_handler))

    # 1. Единый ConversationHandler для жалоб пользователей и админских действий
    main_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(report_start_cb, pattern=r"^report_start$"),
            CallbackQueryHandler(report_user_start_cb, pattern=r"^report_user_start$"),
            CallbackQueryHandler(report_chat_start_cb, pattern=r"^report_chat_start$"),
            CallbackQueryHandler(report_prefill_cb, pattern=r"^report_prefill:"),
            CommandHandler("report", report_start_command),
            CommandHandler("start", start_or_menu_handler),
            CallbackQueryHandler(
                fsm_start_cb,
                pattern=r"^(scam_add_start(?::(?:scammer|suspicious))?|bulk_chat_start|adm_phone_start|guar_add_start(?::(?:guarantor|verified))?|vouch_cat_create|vouch_add_start:\d+|adm_mod_add|adm_channel_set|adm_inline_cache_set|adm_fb_upload|adm_scrape_start|adm_mtproto_set|pro_bg_color_start|pro_bg_image_start|pro_emoji_set|pro_prefix_set|pro_priority_support|adm_user_lookup|adm_ban_start(?::\d+)?|adm_broadcast_start|scam_quick_add:.*|guar_quick_add:.*|rep_adm_reject_reason:.*|rep_adm_accept:.*|rep_adm_bulk_chat:\d+)$",
            ),
        ],
        states={
            # Подача жалобы пользователем (человек и скам-чат)
            REP_WAIT_TARGET: [
                MessageHandler(filters.ALL & ~filters.COMMAND, rep_target_step),
            ],
            REP_WAIT_DESC: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, rep_desc_step),
            ],
            REP_WAIT_MEDIA: [
                CallbackQueryHandler(rep_preview_actions_cb, pattern=r"^rep_media_done$"),
                MessageHandler(filters.ALL & ~filters.COMMAND, rep_media_collect_step),
            ],
            REP_PREVIEW: [
                CallbackQueryHandler(
                    rep_preview_actions_cb,
                    pattern=r"^(rep_submit|rep_edit_target|rep_edit_desc|rep_edit_media)$",
                ),
            ],
            REP_EDIT_TARGET: [
                MessageHandler(filters.ALL & ~filters.COMMAND, rep_edit_target_step),
            ],
            REP_EDIT_DESC: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, rep_edit_desc_step),
            ],
            REP_CHAT_WAIT_LINK: [
                MessageHandler(filters.ALL & ~filters.COMMAND, rep_chat_link_step),
            ],
            REP_CHAT_WAIT_MEDIA: [
                CallbackQueryHandler(rep_chat_media_done_cb, pattern=r"^rep_chat_media_done$"),
                MessageHandler(filters.ALL & ~filters.COMMAND, rep_chat_media_collect_step),
            ],
            REP_CHAT_WAIT_REASON: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, rep_chat_reason_step),
            ],
            # Отклонение и принятие жалобы с причиной (админ или модератор)
            ADM_REJECT_REASON: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, admin_reject_reason_step),
            ],
            ADM_ACCEPT_REASON: [
                CallbackQueryHandler(admin_accept_skip_cb, pattern=r"^rep_adm_accept_skip:\d+$"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, admin_accept_reason_step),
            ],
            # Админское добавление скамера / подозрительного / гаранта / проверенного / модератора / канала / MTProto / Firebase JSON
            WAIT_SCAM_TARGET: [
                MessageHandler(admin_filter & filters.ALL & ~filters.COMMAND, scam_add_target_step),
            ],
            WAIT_SCAM_REASON: [
                MessageHandler(admin_filter & filters.TEXT & ~filters.COMMAND, scam_add_reason_step),
            ],
            WAIT_SCAM_DAMAGE: [
                MessageHandler(admin_filter & filters.TEXT & ~filters.COMMAND, scam_add_damage_step),
            ],
            WAIT_SCAM_PROOF: [
                CallbackQueryHandler(scam_proof_media_done_cb, pattern=r"^scam_proof_media_done$"),
                MessageHandler(admin_filter & filters.ALL & ~filters.COMMAND, scam_add_proof_step),
            ],
            WAIT_SUSP_TARGET: [
                MessageHandler(admin_filter & filters.ALL & ~filters.COMMAND, susp_add_target_step),
            ],
            WAIT_SUSP_NOTE: [
                CallbackQueryHandler(susp_note_skip_cb, pattern=r"^susp_note_skip$"),
                MessageHandler(admin_filter & filters.TEXT & ~filters.COMMAND, susp_add_note_step),
            ],
            WAIT_GUAR_TARGET: [
                MessageHandler(admin_filter & filters.ALL & ~filters.COMMAND, guar_add_target_step),
            ],
            WAIT_GUAR_NOTE: [
                MessageHandler(admin_filter & filters.TEXT & ~filters.COMMAND, guar_add_note_step),
            ],
            WAIT_VOUCH_CAT_TITLE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, vouch_cat_title_step),
            ],
            WAIT_VOUCH_TARGET: [
                MessageHandler(filters.ALL & ~filters.COMMAND, vouch_target_step),
            ],
            WAIT_VOUCH_LIMIT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, vouch_limit_step),
            ],
            WAIT_MOD_TARGET: [
                MessageHandler(admin_filter & filters.ALL & ~filters.COMMAND, mod_add_target_step),
            ],
            WAIT_CHANNEL_SET: [
                MessageHandler(admin_filter & filters.ALL & ~filters.COMMAND, channel_set_step),
            ],
            WAIT_INLINE_CACHE_SET: [
                MessageHandler(admin_filter & filters.ALL & ~filters.COMMAND, inline_cache_set_step),
            ],
            WAIT_FB_JSON: [
                MessageHandler(admin_filter & filters.ALL & ~filters.COMMAND, firebase_json_upload_step),
            ],
            WAIT_SCRAPE_CHANNEL: [
                CallbackQueryHandler(scrape_default_channel_cb, pattern=r"^adm_scrape_default$"),
                MessageHandler(admin_filter & filters.TEXT & ~filters.COMMAND, scrape_channel_step),
            ],
            WAIT_MTPROTO_API: [
                MessageHandler(admin_filter & filters.TEXT & ~filters.COMMAND, mtproto_api_set_step),
            ],
            WAIT_BULK_CHAT_REASON: [
                MessageHandler(admin_filter & filters.TEXT & ~filters.COMMAND, bulk_chat_reason_step),
            ],
            WAIT_BULK_CHAT_DAMAGE: [
                MessageHandler(admin_filter & filters.TEXT & ~filters.COMMAND, bulk_chat_damage_step),
            ],
            WAIT_BULK_CHAT_PROOF: [
                MessageHandler(admin_filter & filters.TEXT & ~filters.COMMAND, bulk_chat_proof_step),
            ],
            WAIT_BULK_CHAT_TARGET: [
                MessageHandler(admin_filter & filters.ALL & ~filters.COMMAND, bulk_chat_target_step),
            ],
            WAIT_ADMIN_PHONE: [
                MessageHandler(admin_filter & filters.ALL & ~filters.COMMAND, admin_phone_number_step),
            ],
            WAIT_ADMIN_PHONE_CODE: [
                MessageHandler(admin_filter & filters.TEXT & ~filters.COMMAND, admin_phone_code_step),
            ],
            WAIT_ADMIN_PHONE_2FA: [
                MessageHandler(admin_filter & filters.TEXT & ~filters.COMMAND, admin_phone_2fa_step),
            ],
            WAIT_PRO_BG_COLOR: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, pro_bg_color_step),
            ],
            WAIT_PRO_BG_IMAGE: [
                MessageHandler(filters.ALL & ~filters.COMMAND, pro_bg_image_step),
            ],
            WAIT_PRO_EMOJI: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, pro_emoji_step),
            ],
            WAIT_PRO_PREFIX: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, pro_prefix_step),
            ],
            WAIT_PRO_SUPPORT: [
                MessageHandler(filters.ALL & ~filters.COMMAND, pro_priority_support_step),
            ],
            WAIT_ADM_USER_LOOKUP: [
                MessageHandler(admin_filter & filters.ALL & ~filters.COMMAND, adm_user_lookup_step),
            ],
            WAIT_ADM_BAN_TARGET: [
                MessageHandler(admin_filter & filters.ALL & ~filters.COMMAND, adm_ban_target_step),
            ],
            WAIT_ADM_BAN_MINUTES: [
                MessageHandler(admin_filter & filters.TEXT & ~filters.COMMAND, adm_ban_minutes_step),
            ],
            WAIT_ADM_BAN_REASON: [
                MessageHandler(admin_filter & filters.TEXT & ~filters.COMMAND, adm_ban_reason_step),
            ],
            WAIT_ADM_BROADCAST_CONTENT: [
                MessageHandler(admin_filter & filters.ALL & ~filters.COMMAND, adm_broadcast_content_step),
            ],
        },
        fallbacks=[
            CallbackQueryHandler(fsm_cancel_cb, pattern=r"^fsm_cancel$"),
            CallbackQueryHandler(
                fsm_escape_to_menu_cb,
                pattern=r"^(main_home|admin_home|my_profile|check_user_prompt|user_settings|uset_toggle:.*|volunteer_menu|volunteer_join|volunteer_rules|pro_subscription|pro_buy_menu|pro_settings|pro_bg_menu|info_links|admin_panel|adm_scam_menu|adm_verified_menu|adm_users_menu|adm_pro_list:\d+|adm_ban_list:\d+|adm_user_card:\d+|vouch_menu|vouch_cat_view:\d+|vouch_cat_del:\d+|vouch_item_del:\d+:\d+|adm_mods|adm_channel|adm_channel_clear|adm_inline_cache_clear|adm_mtproto|adm_mtproto_clear|adm_phone_clear|adm_firebase|adm_fb_sync|adm_fb_restore|accept_terms|reread_terms|reread_terms_short)$",
            ),
            CommandHandler(["start", "menu", "cancel"], start_or_menu_handler),
            CommandHandler("check", check_command_handler),
        ],
        allow_reentry=True,
    )
    application.add_handler(main_conv)

    # 2. Inline-режим в любом чате (@KrakazeBaseApp @username / ID)
    application.add_handler(InlineQueryHandler(inline_query_handler))

    # 3. Автоматическое определение канала пруфов и пассивное кэширование ID участников
    application.add_handler(ChatMemberHandler(my_chat_member_handler, ChatMemberHandler.MY_CHAT_MEMBER))
    application.add_handler(ChatMemberHandler(chat_member_update_handler, ChatMemberHandler.CHAT_MEMBER))

    # 4. Команды /start, /menu, /check, /profile и админская настройка MTProto /set_api
    application.add_handler(CommandHandler(["start", "menu"], start_or_menu_handler))
    application.add_handler(CommandHandler("check", check_command_handler))
    application.add_handler(CommandHandler(["profile", "me"], profile_command_handler))
    application.add_handler(CommandHandler("set_api", set_api_command_handler))

    # 5. Все inline-кнопки меню, профилей, жалоб и админ-панели
    application.add_handler(CallbackQueryHandler(universal_callback_handler))

    # 6. Проверка любого @username, ID, ссылки, контакта или пересланного сообщения 24/7
    application.add_handler(MessageHandler(filters.ALL & ~filters.COMMAND, free_text_check_handler))

    # 7. Глобальный обработчик ошибок
    application.add_error_handler(global_error_handler)

    logger.info(
        "%s (%s) запущен 24/7! База: %s | Firestore: %s/%s | ADMIN_IDS: %s",
        BOT_NAME,
        BOT_USERNAME,
        DB_PATH.name,
        firebase_manager.collection_name,
        firebase_manager.doc_name,
        ADMIN_IDS,
    )
    all_upd = getattr(Update, "ALL_TYPES", None)
    if all_upd is not None:
        application.run_polling(drop_pending_updates=True, allowed_updates=all_upd)
    else:
        application.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Бот остановлен.")
