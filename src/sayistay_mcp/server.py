"""Sayıştay MCP — T.C. Sayıştay Başkanlığı Genel Kurul, Temyiz Kurulu ve Daire kararları MCP sunucusu."""

from __future__ import annotations

import argparse
from typing import Annotated, Any, Literal

from fastmcp import FastMCP
from pydantic import Field

from .client import SayistayApiClient
from .models import (
    DAIRE_LISTESI,
    DaireCode,
    KAMU_IDARESI_TURLERI,
    KamuIdaresiTuru,
    SayistayDecisionType,
    SayistayFilterOptions,
    WEB_KARAR_KONUSU_MAPPING,
    WebKararKonusu,
)

mcp = FastMCP(
    name="sayistay-mcp",
    instructions=(
        "T.C. Sayıştay Başkanlığı yargı kararları araştırma sunucusu. "
        "Yalnızca resmi `sayistay.gov.tr` üzerindeki üç karar organına canlı olarak erişir: "
        "(1) Genel Kurul / İçtihadı Birleştirme Kararları, "
        "(2) Temyiz Kurulu Kararları, "
        "(3) 1–8. Daire İlk Derece Yargılama Kararları.\n\n"
        "ARAŞTIRMA PROTOKOLÜ:\n"
        "1. Konuya hızlı genel bakış için önce `sayistay_tum_kararlarda_ara` ile üç organdaki "
        "eşleşme dağılımını ve öne çıkan kararları gör.\n"
        "2. Bağlayıcılık hiyerarşisini gözet: Genel Kurul (İçtihadı Birleştirme) kararları en üst "
        "emsaldir; ardından Temyiz Kurulu kararları (Daire ilamlarını tasdik/bozma/kaldırma); "
        "son olarak 1–8. Daire ilk derece kararları incelenir.\n"
        "3. Gerekirse `sayistay_genel_kurul_ara`, `sayistay_temyiz_kurulu_ara` ve `sayistay_daire_ara` "
        "araçlarıyla kamu idaresi türü, karar konusu, daire, hesap yılı, karar yılı, ilam/dosya/tutanak "
        "numarası gibi daraltıcı filtreler uygula.\n"
        "4. Öne çıkan kararların tam metnini mutlaka `sayistay_karar_detay` ile oku. Temyiz Kurulu "
        "karar detayında `related_daire_decision_id` döndüyse, gerektiğinde o ilk derece Daire "
        "kararını da `sayistay_karar_detay(decision_id=..., decision_type='daire')` ile incele.\n"
        "5. Yanıtlarda karar organını, karar/tutanak/ilam numarasını, tarihini, daire bilgisini ve "
        "resmi `sayistay.gov.tr` bağlantısını mutlaka belirt."
    ),
)

_client = SayistayApiClient()


@mcp.tool()
async def sayistay_tum_kararlarda_ara(
    query: Annotated[
        str,
        Field(description="Aranacak anahtar kelime veya ifade (örn. 'kamu zararı', 'doğrudan temin', 'harcırah', 'ek ödeme')."),
    ],
    kamu_idaresi_turu: Annotated[
        KamuIdaresiTuru,
        Field(description="Temyiz Kurulu ve Daire kararları için kamu idaresi türü filtresi (varsayılan: ALL)."),
    ] = "ALL",
    karar_konusu: Annotated[
        WebKararKonusu,
        Field(description="Temyiz Kurulu ve Daire kararları için konu filtresi (örn. 'İhale Mevzuatı', 'Personel Mevzuatı', varsayılan: ALL)."),
    ] = "ALL",
    daire: Annotated[
        DaireCode,
        Field(description="Temyiz Kurulu ve Daire kararları için daire filtresi ('1'..'8' veya 'ALL')."),
    ] = "ALL",
    baslangic_yili: Annotated[
        str,
        Field(description="Opsiyonel karar başlangıç yılı (YYYY, örn. '2020')."),
    ] = "",
    bitis_yili: Annotated[
        str,
        Field(description="Opsiyonel karar bitiş yılı (YYYY, örn. '2026')."),
    ] = "",
    per_type_limit: Annotated[
        int,
        Field(ge=1, le=10, description="Her karar organı için döndürülecek en fazla karar sayısı (1-10)."),
    ] = 5,
) -> dict[str, Any]:
    """Genel Kurul, Temyiz Kurulu ve Daire kararlarında tek seferde paralel canlı arama yapar."""
    result = await _client.search_all(
        query=query,
        kamu_idaresi_turu=kamu_idaresi_turu,
        karar_konusu=karar_konusu,
        daire=daire,
        baslangic_yili=baslangic_yili,
        bitis_yili=bitis_yili,
        per_type_limit=per_type_limit,
    )
    return result.model_dump()


@mcp.tool()
async def sayistay_genel_kurul_ara(
    query: Annotated[
        str,
        Field(description="Karar metninde aranacak kelime veya ifade (boş bırakılırsa tüm kararlar listelenir)."),
    ] = "",
    karar_no: Annotated[str, Field(description="Karar numarası (örn. '5415').")] = "",
    karar_ek: Annotated[str, Field(description="Karar ek numarası (örn. '1').")] = "",
    baslangic_yili: Annotated[str, Field(description="Başlangıç yılı (YYYY, 2006–2025).")] = "",
    bitis_yili: Annotated[str, Field(description="Bitiş yılı (YYYY, 2006–2025).")] = "",
    page: Annotated[int, Field(ge=1, description="Sayfa numarası (1'den başlar).")] = 1,
    page_size: Annotated[int, Field(ge=1, le=25, description="Sayfa başına kayıt sayısı (1-25).")] = 10,
    sort_direction: Annotated[Literal["desc", "asc"], Field(description="Karar tarihine göre sıralama yönü.")] = "desc",
) -> dict[str, Any]:
    """Sayıştay Genel Kurul ve İçtihadı Birleştirme kararlarında canlı arama yapar."""
    result = await _client.search_genel_kurul(
        query=query,
        karar_no=karar_no,
        karar_ek=karar_ek,
        baslangic_yili=baslangic_yili,
        bitis_yili=bitis_yili,
        page=page,
        page_size=page_size,
        sort_direction=sort_direction,
    )
    return result.model_dump()


@mcp.tool()
async def sayistay_temyiz_kurulu_ara(
    query: Annotated[
        str,
        Field(description="Temyiz karar metninde aranacak kelime veya ifade."),
    ] = "",
    ilam_dairesi: Annotated[
        DaireCode,
        Field(description="İlamı veren yargılama dairesi ('1'..'8' veya tümü için 'ALL')."),
    ] = "ALL",
    kamu_idaresi_turu: Annotated[
        KamuIdaresiTuru,
        Field(description="Kamu idaresi türü filtresi (örn. 'Belediyeler ve Bağlı İdareler', 'Yüksek Öğretim Kurumları')."),
    ] = "ALL",
    karar_konusu: Annotated[
        WebKararKonusu,
        Field(description="Karar konu kategorisi (örn. 'İhale Mevzuatı', 'Personel Mevzuatı', 'Harcırah Mevzuatı')."),
    ] = "ALL",
    hesap_yili: Annotated[str, Field(description="Denetlenen hesap yılı (YYYY, 1993–2023).")] = "",
    karar_baslangic_yili: Annotated[str, Field(description="Temyiz karar başlangıç yılı (YYYY, 2000–2026).")] = "",
    karar_bitis_yili: Annotated[str, Field(description="Temyiz karar bitiş yılı (YYYY, 2000–2026).")] = "",
    ilam_no: Annotated[str, Field(description="İlam numarası.")] = "",
    dosya_no: Annotated[str, Field(description="Dosya numarası.")] = "",
    temyiz_tutanak_no: Annotated[str, Field(description="Temyiz Kurulu tutanak numarası.")] = "",
    page: Annotated[int, Field(ge=1, description="Sayfa numarası (1'den başlar).")] = 1,
    page_size: Annotated[int, Field(ge=1, le=25, description="Sayfa başına kayıt sayısı (1-25).")] = 10,
    sort_direction: Annotated[Literal["desc", "asc"], Field(description="Tutanak tarihine göre sıralama yönü.")] = "desc",
) -> dict[str, Any]:
    """Sayıştay Temyiz Kurulu kararlarında canlı arama yapar."""
    result = await _client.search_temyiz_kurulu(
        query=query,
        ilam_dairesi=ilam_dairesi,
        hesap_yili=hesap_yili,
        karar_baslangic_yili=karar_baslangic_yili,
        karar_bitis_yili=karar_bitis_yili,
        kamu_idaresi_turu=kamu_idaresi_turu,
        karar_konusu=karar_konusu,
        ilam_no=ilam_no,
        dosya_no=dosya_no,
        temyiz_tutanak_no=temyiz_tutanak_no,
        page=page,
        page_size=page_size,
        sort_direction=sort_direction,
    )
    return result.model_dump()


@mcp.tool()
async def sayistay_daire_ara(
    query: Annotated[
        str,
        Field(description="Daire karar metninde aranacak kelime veya ifade."),
    ] = "",
    yargilama_dairesi: Annotated[
        DaireCode,
        Field(description="Yargılama dairesi ('1'..'8' veya tümü için 'ALL')."),
    ] = "ALL",
    kamu_idaresi_turu: Annotated[
        KamuIdaresiTuru,
        Field(description="Kamu idaresi türü filtresi."),
    ] = "ALL",
    karar_konusu: Annotated[
        WebKararKonusu,
        Field(description="Karar konu kategorisi."),
    ] = "ALL",
    hesap_yili: Annotated[str, Field(description="Denetlenen hesap yılı (YYYY, 2005 / 2008–2023).")] = "",
    karar_baslangic_yili: Annotated[str, Field(description="Karar başlangıç yılı (YYYY, 2012–2026).")] = "",
    karar_bitis_yili: Annotated[str, Field(description="Karar bitiş yılı (YYYY, 2012–2026).")] = "",
    ilam_no: Annotated[str, Field(description="İlam numarası.")] = "",
    page: Annotated[int, Field(ge=1, description="Sayfa numarası (1'den başlar).")] = 1,
    page_size: Annotated[int, Field(ge=1, le=25, description="Sayfa başına kayıt sayısı (1-25).")] = 10,
    sort_direction: Annotated[Literal["desc", "asc"], Field(description="Karar tarihine göre sıralama yönü.")] = "desc",
) -> dict[str, Any]:
    """Sayıştay 1–8. Daire ilk derece yargılama kararlarında canlı arama yapar."""
    result = await _client.search_daire(
        query=query,
        yargilama_dairesi=yargilama_dairesi,
        karar_baslangic_yili=karar_baslangic_yili,
        karar_bitis_yili=karar_bitis_yili,
        hesap_yili=hesap_yili,
        kamu_idaresi_turu=kamu_idaresi_turu,
        karar_konusu=karar_konusu,
        ilam_no=ilam_no,
        page=page,
        page_size=page_size,
        sort_direction=sort_direction,
    )
    return result.model_dump()


@mcp.tool()
async def sayistay_karar_detay(
    decision_id: Annotated[
        str,
        Field(description="Arama sonuçlarından alınan karar ID değeri (örn. '42134', '32630', '40189')."),
    ],
    decision_type: Annotated[
        SayistayDecisionType,
        Field(description="Karar türü: 'genel_kurul', 'temyiz_kurulu' veya 'daire'."),
    ],
    max_chars: Annotated[
        int,
        Field(ge=1000, le=100000, description="Döndürülecek maksimum Markdown karakter sayısı."),
    ] = 24000,
) -> dict[str, Any]:
    """Sayıştay kararının üst verilerini, temiz Markdown tam metnini ve (Temyiz kararlarında varsa) bağlı Daire karar ID'sini getirir."""
    detail = await _client.get_decision_detail(
        decision_id=decision_id,
        decision_type=decision_type,
        max_chars=max_chars,
    )
    return detail.model_dump()


@mcp.tool()
def sayistay_filtre_secenekleri() -> dict[str, Any]:
    """Sayıştay arama araçlarında kullanılabilecek daire, kamu idaresi türü, karar konusu ve yıl aralıklarını listeler."""
    options = SayistayFilterOptions(
        decision_types=["genel_kurul", "temyiz_kurulu", "daire"],
        daireler=DAIRE_LISTESI,
        kamu_idaresi_turleri=KAMU_IDARESI_TURLERI,
        karar_konulari={k: v for k, v in WEB_KARAR_KONUSU_MAPPING.items() if k != "ALL"},
        yil_araliklari={
            "genel_kurul": {"karar_yili": "2006-2025"},
            "temyiz_kurulu": {"karar_yili": "2000, 2006-2026", "hesap_yili": "1993-2023"},
            "daire": {"karar_yili": "2012-2026", "hesap_yili": "2005, 2008-2023"},
        },
    )
    return options.model_dump()


@mcp.prompt()
def sayistay_karar_degerlendirme(
    konu: Annotated[
        str,
        Field(description="Araştırılacak Sayıştay / kamu maliyesi konusu (örn. 'doğrudan temin parçalama', 'belediye taşınmaz tahsisi', 'ek ders ücreti kamu zararı')."),
    ],
    kamu_idaresi_turu: Annotated[
        str | None,
        Field(description="Varsa ilgili kamu idaresi türü (örn. 'Belediyeler ve Bağlı İdareler', 'Yüksek Öğretim Kurumları')."),
    ] = None,
) -> str:
    """Bir konuyu Genel Kurul, Temyiz Kurulu ve Daire kararları hiyerarşisinde değerlendirmek için şablon talimat üretir."""
    idare_notu = f" (kamu idaresi türü: {kamu_idaresi_turu})" if kamu_idaresi_turu else ""
    return (
        f"'{konu}'{idare_notu} konusunu yalnızca `sayistay-mcp` araçlarını kullanarak 3 katmanlı Sayıştay içtihat hiyerarşisinde değerlendir:\n"
        "1. İlk olarak `sayistay_tum_kararlarda_ara` ile Genel Kurul, Temyiz Kurulu ve Daire kararlarındaki eşleşme dağılımını çıkar.\n"
        "2. Bağlayıcı Genel Kurul / İçtihadı Birleştirme kararı varsa `sayistay_genel_kurul_ara` ve `sayistay_karar_detay` ile tam metnini incele.\n"
        "3. Güncel Temyiz Kurulu kararlarını `sayistay_temyiz_kurulu_ara` ve `sayistay_karar_detay` ile oku; ilamın tasdik/bozma/kaldırma gerekçelerini ve varsa bağlı ilk derece Daire kararını (`related_daire_decision_id`) kontrol et.\n"
        "4. Güncel 1–8. Daire kararlarını `sayistay_daire_ara` ve `sayistay_karar_detay` ile tarayarak tazmin / ilişilecek husus bulunmadığına ilişkin kriterleri özetle.\n"
        "Sonucu şu başlıklarla sun: (1) Genel Kurul / İçtihadı Birleştirme Kararları, (2) Temyiz Kurulu İçtihatları, (3) Daire Kararları, (4) Sorumluluk ve Kamu Zararı Açısından Uygulama Özeti (her karar için tarih, numara, daire ve resmi sayistay.gov.tr linkiyle)."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Sayıştay Kararları MCP Sunucusu")
    parser.add_argument(
        "--transport",
        choices=["stdio", "http", "sse"],
        default="stdio",
        help="MCP aktarım protokolü (varsayılan: stdio)",
    )
    parser.add_argument("--host", default="127.0.0.1", help="HTTP/SSE sunucu adresi")
    parser.add_argument("--port", type=int, default=8000, help="HTTP/SSE sunucu portu")
    args = parser.parse_args()

    if args.transport == "stdio":
        mcp.run(transport="stdio")
    else:
        mcp.run(transport=args.transport, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
