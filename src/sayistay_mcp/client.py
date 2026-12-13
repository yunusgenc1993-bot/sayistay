"""T.C. Sayıştay Başkanlığı canlı karar arama ve tam metin istemcisi."""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Literal
from urllib.parse import urlencode

from bs4 import BeautifulSoup
import httpx

from .models import (
    DaireCode,
    DaireDecision,
    DaireSearchResponse,
    GenelKurulDecision,
    GenelKurulSearchResponse,
    KamuIdaresiTuru,
    SayistayCombinedSearchResponse,
    SayistayDecisionDetail,
    SayistayDecisionType,
    TemyizKuruluDecision,
    TemyizKuruluSearchResponse,
    WEB_KARAR_KONUSU_MAPPING,
    WebKararKonusu,
)
from .utils import clean_str, html_to_markdown, normalize_year, parse_optional_int, truncate_text

logger = logging.getLogger(__name__)


class SayistayWafError(RuntimeError):
    """sayistay.gov.tr güvenlik duvarı isteği geçici olarak kısıtladığında fırlatılır."""


class SayistayApiClient:
    """T.C. Sayıştay Başkanlığı karar arama portalları için asenkron HTTP istemcisi.

    Doğrudan resmi `https://www.sayistay.gov.tr` üzerindeki üç karar servisini sorgular:
    - Genel Kurul Kararları (`/KararlarGenelKurul`)
    - Temyiz Kurulu Kararları (`/KararlarTemyiz`)
    - Daire Kararları (`/KararlarDaire`)
    """

    BASE_URL = "https://www.sayistay.gov.tr"

    PAGE_PATHS: dict[SayistayDecisionType, str] = {
        "genel_kurul": "/KararlarGenelKurul",
        "temyiz_kurulu": "/KararlarTemyiz",
        "daire": "/KararlarDaire",
    }

    LIST_ENDPOINTS: dict[SayistayDecisionType, str] = {
        "genel_kurul": "/KararlarGenelKurul/DataTablesList",
        "temyiz_kurulu": "/KararlarTemyiz/DataTablesList",
        "daire": "/KararlarDaire/DataTablesList",
    }

    _WAF_BLOCK_MARKER = "Bilgi Güvenliği Politikaları Gereği Kısıtlanmıştır"

    def __init__(self, timeout: float = 45.0) -> None:
        self._timeout = timeout
        self._csrf_tokens: dict[SayistayDecisionType, str] = {}
        self._init_lock = asyncio.Lock()
        self._http_client: httpx.AsyncClient | None = None

    def _get_http_client(self) -> httpx.AsyncClient:
        if self._http_client is None or self._http_client.is_closed:
            self._http_client = httpx.AsyncClient(
                base_url=self.BASE_URL,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/131.0.0.0 Safari/537.36"
                    ),
                    "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
                },
                timeout=self._timeout,
                follow_redirects=True,
            )
        return self._http_client

    async def aclose(self) -> None:
        if self._http_client is not None and not self._http_client.is_closed:
            await self._http_client.aclose()
            self._http_client = None
        self._csrf_tokens.clear()

    def _check_waf(self, response: httpx.Response, label: str) -> None:
        if response.status_code == 418 or self._WAF_BLOCK_MARKER in response.text:
            raise SayistayWafError(
                f"sayistay.gov.tr güvenlik duvarı {label} isteğini kısıtladı "
                f"(HTTP {response.status_code}). Bu durum sunucu taraflıdır; kısa süre sonra tekrar deneyin."
            )

    async def _ensure_csrf_token(
        self,
        decision_type: SayistayDecisionType,
        *,
        force_refresh: bool = False,
    ) -> str:
        if not force_refresh and decision_type in self._csrf_tokens:
            return self._csrf_tokens[decision_type]

        async with self._init_lock:
            if not force_refresh and decision_type in self._csrf_tokens:
                return self._csrf_tokens[decision_type]

            client = self._get_http_client()
            page_path = self.PAGE_PATHS[decision_type]
            response = await client.get(page_path)
            self._check_waf(response, decision_type)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, "html.parser")
            token_input = soup.find("input", {"name": "__RequestVerificationToken"})
            token = token_input.get("value") if token_input else None
            if not token:
                raise RuntimeError(
                    f"Sayıştay {page_path} sayfasından __RequestVerificationToken alınamadı."
                )

            self._csrf_tokens[decision_type] = str(token)
            return self._csrf_tokens[decision_type]

    async def _post_datatables(
        self,
        decision_type: SayistayDecisionType,
        form_builder,
    ) -> dict:
        """CSRF korumalı DataTables POST isteğini çalıştırır; oturum düşerse 1 kez yeniler."""
        endpoint = self.LIST_ENDPOINTS[decision_type]
        page_path = self.PAGE_PATHS[decision_type]
        client = self._get_http_client()

        for attempt in range(2):
            token = await self._ensure_csrf_token(decision_type, force_refresh=(attempt > 0))
            form_data = form_builder(token)
            encoded = urlencode(form_data, encoding="utf-8")

            response = await client.post(
                endpoint,
                content=encoded.encode("utf-8"),
                headers={
                    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                    "Accept": "application/json, text/javascript, */*; q=0.01",
                    "X-Requested-With": "XMLHttpRequest",
                    "Origin": self.BASE_URL,
                    "Referer": f"{self.BASE_URL}{page_path}",
                },
            )
            self._check_waf(response, decision_type)

            if response.status_code in (400, 403) and attempt == 0:
                logger.info("Sayıştay CSRF oturumu yenileniyor (%s)...", decision_type)
                self._csrf_tokens.pop(decision_type, None)
                continue

            response.raise_for_status()
            return response.json()

        raise RuntimeError(f"Sayıştay {decision_type} araması başarısız oldu.")

    @staticmethod
    def _resolve_daire(value: str | None) -> str:
        raw = (value or "ALL").strip()
        if not raw or raw.upper() == "ALL" or raw.lower() == "tüm daireler":
            return "Tüm Daireler"
        match = re.search(r"[1-8]", raw)
        return match.group(0) if match else "Tüm Daireler"

    @staticmethod
    def _resolve_kamu_idaresi(value: str | None) -> str:
        raw = (value or "ALL").strip()
        if not raw or raw.upper() == "ALL" or raw.lower() == "tüm kurumlar":
            return ""
        return raw

    @staticmethod
    def _resolve_karar_konusu(value: str | None) -> str:
        raw = (value or "ALL").strip()
        if not raw or raw.upper() == "ALL" or raw.lower() == "tüm konular":
            return ""
        if raw in WEB_KARAR_KONUSU_MAPPING:
            return WEB_KARAR_KONUSU_MAPPING[raw]
        lowered = raw.lower()
        for short_name, full_name in WEB_KARAR_KONUSU_MAPPING.items():
            if short_name == "ALL":
                continue
            if lowered == short_name.lower() or lowered == full_name.lower():
                return full_name
        return raw

    @staticmethod
    def _build_datatables_base(
        *,
        start: int,
        length: int,
        columns: list[tuple[str, bool]],
        order_col: int,
        order_dir: Literal["asc", "desc"],
    ) -> list[tuple[str, str]]:
        params: list[tuple[str, str]] = [
            ("draw", "1"),
            ("start", str(start)),
            ("length", str(length)),
            ("search[value]", ""),
            ("search[regex]", "false"),
        ]
        for idx, (col_data, orderable) in enumerate(columns):
            params.extend(
                [
                    (f"columns[{idx}][data]", col_data),
                    (f"columns[{idx}][name]", ""),
                    (f"columns[{idx}][searchable]", "true"),
                    (f"columns[{idx}][orderable]", "true" if orderable else "false"),
                    (f"columns[{idx}][search][value]", ""),
                    (f"columns[{idx}][search][regex]", "false"),
                ]
            )
        params.extend(
            [
                ("order[0][column]", str(order_col)),
                ("order[0][dir]", order_dir),
            ]
        )
        return params

    async def search_genel_kurul(
        self,
        *,
        query: str = "",
        karar_no: str = "",
        karar_ek: str = "",
        baslangic_yili: str = "",
        bitis_yili: str = "",
        page: int = 1,
        page_size: int = 10,
        sort_direction: Literal["desc", "asc"] = "desc",
    ) -> GenelKurulSearchResponse:
        """Sayıştay Genel Kurul / İçtihadı Birleştirme kararlarında canlı arama yapar."""
        start = (page - 1) * page_size
        start_year = normalize_year(baslangic_yili)
        end_year = normalize_year(bitis_yili)

        def build_form(token: str) -> list[tuple[str, str]]:
            form = self._build_datatables_base(
                start=start,
                length=page_size,
                columns=[
                    ("KARARNO", False),
                    ("KARARNO", True),
                    ("KARARTARIH", True),
                    ("KARAROZETI", False),
                    ("", False),
                ],
                order_col=2,
                order_dir=sort_direction,
            )
            form.extend(
                [
                    ("KararlarGenelKurulAra.KARARNO", karar_no.strip()),
                    ("__Invariant[]", "KararlarGenelKurulAra.KARARNO"),
                    ("__Invariant[]", "KararlarGenelKurulAra.KARAREK"),
                    ("KararlarGenelKurulAra.KARAREK", karar_ek.strip()),
                    (
                        "KararlarGenelKurulAra.KARARTARIHBaslangic",
                        start_year if start_year else "Başlangıç Tarihi",
                    ),
                    (
                        "KararlarGenelKurulAra.KARARTARIHBitis",
                        end_year if end_year else "Bitiş Tarihi",
                    ),
                    ("KararlarGenelKurulAra.KARARTAMAMI", query.strip()),
                    ("__RequestVerificationToken", token),
                ]
            )
            return form

        payload = await self._post_datatables("genel_kurul", build_form)
        decisions: list[GenelKurulDecision] = []
        for item in payload.get("data", []):
            dec_id = clean_str(item.get("Id"))
            decisions.append(
                GenelKurulDecision(
                    decision_id=dec_id,
                    karar_no=clean_str(item.get("KARARNO")),
                    karar_tarihi=clean_str(item.get("KARARTARIH")),
                    karar_ozeti=clean_str(item.get("KARAROZETI")),
                    source_url=f"{self.BASE_URL}/KararlarGenelKurul/Detay/{dec_id}/",
                )
            )

        return GenelKurulSearchResponse(
            total_records=int(payload.get("recordsTotal") or 0),
            total_filtered=int(payload.get("recordsFiltered") or 0),
            page=page,
            page_size=page_size,
            decisions=decisions,
        )

    async def search_temyiz_kurulu(
        self,
        *,
        query: str = "",
        ilam_dairesi: DaireCode = "ALL",
        hesap_yili: str = "",
        karar_baslangic_yili: str = "",
        karar_bitis_yili: str = "",
        kamu_idaresi_turu: KamuIdaresiTuru = "ALL",
        karar_konusu: WebKararKonusu | str = "ALL",
        ilam_no: str = "",
        dosya_no: str = "",
        temyiz_tutanak_no: str = "",
        page: int = 1,
        page_size: int = 10,
        sort_direction: Literal["desc", "asc"] = "desc",
    ) -> TemyizKuruluSearchResponse:
        """Sayıştay Temyiz Kurulu kararlarında canlı arama yapar."""
        start = (page - 1) * page_size
        yili_val = normalize_year(hesap_yili)
        start_year = normalize_year(karar_baslangic_yili)
        end_year = normalize_year(karar_bitis_yili)

        def build_form(token: str) -> list[tuple[str, str]]:
            form = self._build_datatables_base(
                start=start,
                length=page_size,
                columns=[
                    ("TEMYIZTUTANAKTARIHI", False),
                    ("TEMYIZTUTANAKTARIHI", True),
                    ("ILAMDAIRESI", True),
                    ("TEMYIZKARAR", False),
                    ("", False),
                ],
                order_col=1,
                order_dir=sort_direction,
            )
            form.extend(
                [
                    ("KararlarTemyizAra.ILAMDAIRESI", self._resolve_daire(ilam_dairesi)),
                    ("KararlarTemyizAra.YILI", yili_val),
                    ("KararlarTemyizAra.KARARTRHBaslangic", start_year),
                    ("KararlarTemyizAra.KARARTRHBitis", end_year),
                    (
                        "KararlarTemyizAra.KAMUIDARESITURU",
                        self._resolve_kamu_idaresi(kamu_idaresi_turu),
                    ),
                    ("KararlarTemyizAra.ILAMNO", ilam_no.strip()),
                    ("KararlarTemyizAra.DOSYANO", dosya_no.strip()),
                    ("KararlarTemyizAra.TEMYIZTUTANAKNO", temyiz_tutanak_no.strip()),
                    ("__Invariant", "KararlarTemyizAra.TEMYIZTUTANAKNO"),
                    ("KararlarTemyizAra.TEMYIZKARAR", query.strip()),
                    (
                        "KararlarTemyizAra.WEBKARARKONUSU",
                        self._resolve_karar_konusu(karar_konusu),
                    ),
                    ("__RequestVerificationToken", token),
                ]
            )
            return form

        payload = await self._post_datatables("temyiz_kurulu", build_form)
        decisions: list[TemyizKuruluDecision] = []
        for item in payload.get("data", []):
            dec_id = clean_str(item.get("Id"))
            decisions.append(
                TemyizKuruluDecision(
                    decision_id=dec_id,
                    temyiz_tutanak_tarihi=clean_str(item.get("TEMYIZTUTANAKTARIHI")),
                    ilam_dairesi=parse_optional_int(item.get("ILAMDAIRESI")),
                    temyiz_karar_ozeti=clean_str(item.get("TEMYIZKARAR")),
                    source_url=f"{self.BASE_URL}/KararlarTemyiz/Detay/{dec_id}/",
                )
            )

        return TemyizKuruluSearchResponse(
            total_records=int(payload.get("recordsTotal") or 0),
            total_filtered=int(payload.get("recordsFiltered") or 0),
            page=page,
            page_size=page_size,
            decisions=decisions,
        )

    async def search_daire(
        self,
        *,
        query: str = "",
        yargilama_dairesi: DaireCode = "ALL",
        karar_baslangic_yili: str = "",
        karar_bitis_yili: str = "",
        hesap_yili: str = "",
        kamu_idaresi_turu: KamuIdaresiTuru = "ALL",
        karar_konusu: WebKararKonusu | str = "ALL",
        ilam_no: str = "",
        page: int = 1,
        page_size: int = 10,
        sort_direction: Literal["desc", "asc"] = "desc",
    ) -> DaireSearchResponse:
        """Sayıştay 1–8. Daire ilk derece yargılama kararlarında canlı arama yapar."""
        start = (page - 1) * page_size
        start_year = normalize_year(karar_baslangic_yili)
        end_year = normalize_year(karar_bitis_yili)
        hesap_val = normalize_year(hesap_yili)

        def build_form(token: str) -> list[tuple[str, str]]:
            form = self._build_datatables_base(
                start=start,
                length=page_size,
                columns=[
                    ("YARGILAMADAIRESI", False),
                    ("KARARTRH", True),
                    ("KARARNO", True),
                    ("YARGILAMADAIRESI", True),
                    ("WEBKARARMETNI", False),
                    ("", False),
                ],
                order_col=1,
                order_dir=sort_direction,
            )
            form.extend(
                [
                    ("KararlarDaireAra.YARGILAMADAIRESI", self._resolve_daire(yargilama_dairesi)),
                    ("KararlarDaireAra.KARARTRHBaslangic", start_year),
                    ("KararlarDaireAra.KARARTRHBitis", end_year),
                    ("KararlarDaireAra.ILAMNO", ilam_no.strip()),
                    (
                        "KararlarDaireAra.KAMUIDARESITURU",
                        self._resolve_kamu_idaresi(kamu_idaresi_turu),
                    ),
                    ("KararlarDaireAra.HESAPYILI", hesap_val),
                    (
                        "KararlarDaireAra.WEBKARARKONUSU",
                        self._resolve_karar_konusu(karar_konusu),
                    ),
                    ("KararlarDaireAra.WEBKARARMETNI", query.strip()),
                    ("__RequestVerificationToken", token),
                ]
            )
            return form

        payload = await self._post_datatables("daire", build_form)
        decisions: list[DaireDecision] = []
        for item in payload.get("data", []):
            dec_id = clean_str(item.get("Id"))
            decisions.append(
                DaireDecision(
                    decision_id=dec_id,
                    yargilama_dairesi=parse_optional_int(item.get("YARGILAMADAIRESI")),
                    karar_tarihi=clean_str(item.get("KARARTRH")),
                    karar_no=clean_str(item.get("KARARNO")),
                    ilam_no=clean_str(item.get("ILAMNO")),
                    madde_no=parse_optional_int(item.get("MADDENO")),
                    kamu_idaresi_turu=clean_str(item.get("KAMUIDARESITURU")),
                    hesap_yili=parse_optional_int(item.get("HESAPYILI")),
                    web_karar_konusu=clean_str(item.get("WEBKARARKONUSU")),
                    karar_metni_ozeti=clean_str(item.get("WEBKARARMETNI")),
                    source_url=f"{self.BASE_URL}/KararlarDaire/Detay/{dec_id}/",
                )
            )

        return DaireSearchResponse(
            total_records=int(payload.get("recordsTotal") or 0),
            total_filtered=int(payload.get("recordsFiltered") or 0),
            page=page,
            page_size=page_size,
            decisions=decisions,
        )

    async def search_all(
        self,
        *,
        query: str,
        kamu_idaresi_turu: KamuIdaresiTuru = "ALL",
        karar_konusu: WebKararKonusu | str = "ALL",
        daire: DaireCode = "ALL",
        baslangic_yili: str = "",
        bitis_yili: str = "",
        per_type_limit: int = 5,
    ) -> SayistayCombinedSearchResponse:
        """Genel Kurul, Temyiz Kurulu ve Daire kararlarında paralel arama yapar."""
        # Önce ortak antiforgery çerezinin yarış olmadan başlatılmasını sağla
        await self._ensure_csrf_token("genel_kurul")

        tasks = {
            "genel_kurul": self.search_genel_kurul(
                query=query,
                baslangic_yili=baslangic_yili,
                bitis_yili=bitis_yili,
                page=1,
                page_size=per_type_limit,
            ),
            "temyiz_kurulu": self.search_temyiz_kurulu(
                query=query,
                ilam_dairesi=daire,
                karar_baslangic_yili=baslangic_yili,
                karar_bitis_yili=bitis_yili,
                kamu_idaresi_turu=kamu_idaresi_turu,
                karar_konusu=karar_konusu,
                page=1,
                page_size=per_type_limit,
            ),
            "daire": self.search_daire(
                query=query,
                yargilama_dairesi=daire,
                karar_baslangic_yili=baslangic_yili,
                karar_bitis_yili=bitis_yili,
                kamu_idaresi_turu=kamu_idaresi_turu,
                karar_konusu=karar_konusu,
                page=1,
                page_size=per_type_limit,
            ),
        }

        keys = list(tasks.keys())
        results = await asyncio.gather(*tasks.values(), return_exceptions=True)

        gk_res: GenelKurulSearchResponse | None = None
        tk_res: TemyizKuruluSearchResponse | None = None
        daire_res: DaireSearchResponse | None = None
        counts: dict[str, int] = {}
        errors: dict[str, str] = {}

        for key, res in zip(keys, results):
            if isinstance(res, Exception):
                errors[key] = str(res)
                counts[key] = 0
            elif key == "genel_kurul":
                gk_res = res
                counts[key] = res.total_filtered
            elif key == "temyiz_kurulu":
                tk_res = res
                counts[key] = res.total_filtered
            elif key == "daire":
                daire_res = res
                counts[key] = res.total_filtered

        return SayistayCombinedSearchResponse(
            query=query,
            counts=counts,
            genel_kurul=gk_res,
            temyiz_kurulu=tk_res,
            daire=daire_res,
            errors=errors,
        )

    @classmethod
    def parse_detail_html(
        cls,
        *,
        html_content: str,
        decision_id: str,
        decision_type: SayistayDecisionType,
        source_url: str,
        max_chars: int = 24000,
    ) -> SayistayDecisionDetail:
        """Sayıştay karar detay sayfasının HTML'inden üst veri ve temiz metni çıkarır."""
        soup = BeautifulSoup(html_content, "html.parser")
        metin_div = soup.find("div", id="metin")
        if metin_div is None:
            return SayistayDecisionDetail(
                decision_id=decision_id,
                decision_type=decision_type,
                source_url=source_url,
                error_message="Karar metni (#metin) bulunamadı. Karar ID veya karar türü hatalı olabilir.",
            )

        container = metin_div.find_parent("div", class_="container") or soup
        h2 = container.find("h2")
        title = clean_str(h2.get_text(" ", strip=True)) if h2 else ""

        metadata: dict[str, str] = {}
        for row in container.find_all("div", class_="row", recursive=False):
            label_el = row.find("div", class_="col-3", recursive=False)
            value_el = row.find("div", class_="col-9", recursive=False)
            if label_el and value_el:
                key = clean_str(label_el.get_text(" ", strip=True))
                val = clean_str(value_el.get_text("\n", strip=True))
                if key:
                    metadata[key] = val

        related_daire_id: str | None = None
        related_daire_url: str | None = None
        if decision_type == "temyiz_kurulu":
            daire_link = container.find("a", href=re.compile(r"/KararlarDaire/Detay/\d+"))
            if daire_link and daire_link.get("href"):
                href = str(daire_link["href"]).strip()
                m = re.search(r"/KararlarDaire/Detay/(\d+)", href)
                if m:
                    related_daire_id = m.group(1)
                    related_daire_url = f"{cls.BASE_URL}/KararlarDaire/Detay/{related_daire_id}/"

        body_md = html_to_markdown(str(metin_div))
        total_chars = len(body_md)
        final_md, truncated = truncate_text(body_md, max_chars=max_chars)

        return SayistayDecisionDetail(
            decision_id=decision_id,
            decision_type=decision_type,
            title=title,
            source_url=source_url,
            metadata=metadata,
            related_daire_decision_id=related_daire_id,
            related_daire_decision_url=related_daire_url,
            markdown_content=final_md,
            total_chars=total_chars,
            truncated=truncated,
        )

    async def get_decision_detail(
        self,
        *,
        decision_id: str | int,
        decision_type: SayistayDecisionType,
        max_chars: int = 24000,
    ) -> SayistayDecisionDetail:
        """Karar ID ve türüyle Sayıştay kararının tam metnini Markdown olarak getirir."""
        dec_id = str(decision_id).strip()
        if not dec_id:
            return SayistayDecisionDetail(
                decision_id="",
                decision_type=decision_type,
                source_url="",
                error_message="decision_id boş olamaz.",
            )

        page_path = self.PAGE_PATHS[decision_type]
        source_url = f"{self.BASE_URL}{page_path}/Detay/{dec_id}/"
        client = self._get_http_client()

        try:
            response = await client.get(
                f"{page_path}/Detay/{dec_id}/",
                headers={
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "Referer": f"{self.BASE_URL}{page_path}",
                },
            )
            self._check_waf(response, f"{decision_type} detay")
            response.raise_for_status()
        except SayistayWafError as exc:
            return SayistayDecisionDetail(
                decision_id=dec_id,
                decision_type=decision_type,
                source_url=source_url,
                error_message=str(exc),
            )
        except httpx.HTTPStatusError as exc:
            return SayistayDecisionDetail(
                decision_id=dec_id,
                decision_type=decision_type,
                source_url=source_url,
                error_message=f"HTTP {exc.response.status_code} hatası: Karar sayfası alınamadı.",
            )
        except httpx.RequestError as exc:
            return SayistayDecisionDetail(
                decision_id=dec_id,
                decision_type=decision_type,
                source_url=source_url,
                error_message=f"Ağ hatası: {exc}",
            )

        return self.parse_detail_html(
            html_content=response.text,
            decision_id=dec_id,
            decision_type=decision_type,
            source_url=source_url,
            max_chars=max_chars,
        )
