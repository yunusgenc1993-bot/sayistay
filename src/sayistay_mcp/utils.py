"""HTML/Markdown metin dönüştürme ve normalizasyon yardımcıları."""

from __future__ import annotations

import html
import re
from typing import Any

from bs4 import BeautifulSoup
import html2text


def clean_str(value: Any) -> str:
    """Değeri temizlenmiş string'e dönüştürür."""
    if value is None:
        return ""
    text = html.unescape(str(value))
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text.strip()


def normalize_year(value: str | int | None) -> str:
    """Yıl veya tarih bilgisinden 4 haneli yıl değerini (YYYY) çıkarır."""
    if value is None:
        return ""
    raw = str(value).strip()
    if not raw:
        return ""
    match = re.search(r"\b(19\d{2}|20\d{2})\b", raw)
    return match.group(1) if match else raw


def parse_optional_int(value: Any) -> int | None:
    """Güvenli şekilde int değerine çevirir; çevrilemezse None döner."""
    if value is None:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def html_to_markdown(html_content: str | None) -> str:
    """HTML parçasını temiz, okunabilir Markdown metnine dönüştürür."""
    if not html_content or not html_content.strip():
        return ""

    soup = BeautifulSoup(html_content, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    converter = html2text.HTML2Text()
    converter.ignore_links = False
    converter.ignore_images = True
    converter.body_width = 0
    converter.unicode_snob = True
    converter.single_line_break = False

    md = converter.handle(str(soup))
    md = re.sub(r"[ \t]+\n", "\n", md)
    md = re.sub(r"\n{3,}", "\n\n", md)
    return md.strip()


def truncate_text(text: str, max_chars: int = 24000) -> tuple[str, bool]:
    """Çok uzun metinleri güvenli biçimde kırpar ve kırpılma bilgisini döndürür."""
    if max_chars <= 0 or len(text) <= max_chars:
        return text, False
    truncated = text[:max_chars].rstrip()
    return (
        f"{truncated}\n\n... [Metin toplam {len(text)} karakterdir; ilk {max_chars} karakter gösterildi. "
        "Daha fazlası için max_chars parametresini artırabilirsiniz.]",
        True,
    )
