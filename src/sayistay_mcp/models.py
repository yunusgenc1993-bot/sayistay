"""Sayıştay kararları için Pydantic modelleri ve sabit filtre tanımları."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

SayistayDecisionType = Literal["genel_kurul", "temyiz_kurulu", "daire"]

DaireCode = Literal["ALL", "1", "2", "3", "4", "5", "6", "7", "8"]

KamuIdaresiTuru = Literal[
    "ALL",
    "Genel Bütçe Kapsamındaki İdareler",
    "Yüksek Öğretim Kurumları",
    "Diğer Özel Bütçeli İdareler",
    "Düzenleyici ve Denetleyici Kurumlar",
    "Sosyal Güvenlik Kurumları",
    "Özel İdareler",
    "Belediyeler ve Bağlı İdareler",
    "Diğer",
]

WebKararKonusu = Literal[
    "ALL",
    "Harcırah Mevzuatı",
    "İhale Mevzuatı",
    "İş Mevzuatı",
    "Personel Mevzuatı",
    "Sorumluluk ve Yargılama Usulleri",
    "Vergi Resmi Harç ve Diğer Gelirler",
    "Çeşitli Konular",
]

WEB_KARAR_KONUSU_MAPPING: dict[str, str] = {
    "ALL": "",
    "Harcırah Mevzuatı": "Harcırah Mevzuatı ile İlgili Kararlar",
    "İhale Mevzuatı": "İhale Mevzuatı ile İlgili Kararlar",
    "İş Mevzuatı": "İş Mevzuatı ile İlgili Kararlar",
    "Personel Mevzuatı": "Personel Mevzuatı ile İlgili Kararlar",
    "Sorumluluk ve Yargılama Usulleri": "Sorumluluk ve Yargılama Usulleri ile İlgili Kararlar",
    "Vergi Resmi Harç ve Diğer Gelirler": "Vergi Resmi Harç ve Diğer Gelirlerle İlgili Kararlar",
    "Çeşitli Konular": "Çeşitli Konuları İlgilendiren Kararlar",
}

KAMU_IDARESI_TURLERI: list[str] = [
    "Genel Bütçe Kapsamındaki İdareler",
    "Yüksek Öğretim Kurumları",
    "Diğer Özel Bütçeli İdareler",
    "Düzenleyici ve Denetleyici Kurumlar",
    "Sosyal Güvenlik Kurumları",
    "Özel İdareler",
    "Belediyeler ve Bağlı İdareler",
    "Diğer",
]

DAIRE_LISTESI: list[str] = ["1", "2", "3", "4", "5", "6", "7", "8"]


class GenelKurulDecision(BaseModel):
    """Sayıştay Genel Kurul / İçtihadı Birleştirme karar özeti."""

    decision_id: str = Field(..., description="Benzersiz karar ID değeri")
    karar_no: str = Field("", description="Karar numarası (örn. '5415/1')")
    karar_tarihi: str = Field("", description="Karar tarihi (GG.AA.YYYY)")
    karar_ozeti: str = Field("", description="Karar özeti")
    source_url: str = Field(..., description="Resmi sayistay.gov.tr karar detay bağlantısı")


class GenelKurulSearchResponse(BaseModel):
    """Sayıştay Genel Kurul arama sonucu."""

    decision_type: Literal["genel_kurul"] = "genel_kurul"
    total_records: int = Field(0, description="Toplam kayıt sayısı")
    total_filtered: int = Field(0, description="Filtrelenmiş kayıt sayısı")
    page: int = Field(1, description="Mevcut sayfa numarası (1'den başlar)")
    page_size: int = Field(10, description="Sayfa başına kayıt sayısı")
    decisions: list[GenelKurulDecision] = Field(default_factory=list)


class TemyizKuruluDecision(BaseModel):
    """Sayıştay Temyiz Kurulu karar özeti."""

    decision_id: str = Field(..., description="Benzersiz karar ID değeri")
    temyiz_tutanak_tarihi: str = Field("", description="Temyiz tutanak tarihi (GG.AA.YYYY)")
    ilam_dairesi: int | None = Field(None, description="İlamın verildiği Daire numarası (1-8)")
    temyiz_karar_ozeti: str = Field("", description="Karar metninden alıntı / özet")
    source_url: str = Field(..., description="Resmi sayistay.gov.tr karar detay bağlantısı")


class TemyizKuruluSearchResponse(BaseModel):
    """Sayıştay Temyiz Kurulu arama sonucu."""

    decision_type: Literal["temyiz_kurulu"] = "temyiz_kurulu"
    total_records: int = Field(0, description="Toplam kayıt sayısı")
    total_filtered: int = Field(0, description="Filtrelenmiş kayıt sayısı")
    page: int = Field(1, description="Mevcut sayfa numarası (1'den başlar)")
    page_size: int = Field(10, description="Sayfa başına kayıt sayısı")
    decisions: list[TemyizKuruluDecision] = Field(default_factory=list)


class DaireDecision(BaseModel):
    """Sayıştay Daire karar özeti."""

    decision_id: str = Field(..., description="Benzersiz karar ID değeri")
    yargilama_dairesi: int | None = Field(None, description="Yargılama dairesi (1-8)")
    karar_tarihi: str = Field("", description="Karar tarihi (GG.AA.YYYY)")
    karar_no: str = Field("", description="Karar numarası")
    ilam_no: str = Field("", description="İlam numarası")
    madde_no: int | None = Field(None, description="Madde numarası")
    kamu_idaresi_turu: str = Field("", description="Kamu idaresi türü")
    hesap_yili: int | None = Field(None, description="Hesap yılı")
    web_karar_konusu: str = Field("", description="Karar konu kategorisi")
    karar_metni_ozeti: str = Field("", description="Karar metninden alıntı / özet")
    source_url: str = Field(..., description="Resmi sayistay.gov.tr karar detay bağlantısı")


class DaireSearchResponse(BaseModel):
    """Sayıştay Daire kararları arama sonucu."""

    decision_type: Literal["daire"] = "daire"
    total_records: int = Field(0, description="Toplam kayıt sayısı")
    total_filtered: int = Field(0, description="Filtrelenmiş kayıt sayısı")
    page: int = Field(1, description="Mevcut sayfa numarası (1'den başlar)")
    page_size: int = Field(10, description="Sayfa başına kayıt sayısı")
    decisions: list[DaireDecision] = Field(default_factory=list)


class SayistayDecisionDetail(BaseModel):
    """Sayıştay kararının tam metni ve yapılandırılmış üst verisi."""

    decision_id: str = Field(..., description="Karar ID")
    decision_type: SayistayDecisionType = Field(..., description="Karar türü: genel_kurul, temyiz_kurulu veya daire")
    title: str = Field("", description="Sayfa başlığı")
    source_url: str = Field(..., description="Resmi sayistay.gov.tr karar detay bağlantısı")
    metadata: dict[str, str] = Field(default_factory=dict, description="Karar üst verileri (Daire, Tarih, Karar/Tutanak No, Konu vb.)")
    related_daire_decision_id: str | None = Field(
        None,
        description="Temyiz Kurulu kararlarında bağlantı verilen ilk derece Daire kararının ID'si (varsa)",
    )
    related_daire_decision_url: str | None = Field(
        None,
        description="Temyiz Kurulu kararlarında bağlantı verilen ilk derece Daire kararının resmi URL'si (varsa)",
    )
    markdown_content: str = Field("", description="Kararın temizlenmiş Markdown tam metni")
    total_chars: int = Field(0, description="Tam metnin toplam karakter sayısı")
    truncated: bool = Field(False, description="max_chars sınırı nedeniyle kırpılıp kırpılmadığı")
    error_message: str | None = Field(None, description="Hata oluştuysa açıklama")


class SayistayCombinedSearchResponse(BaseModel):
    """Üç Sayıştay karar organında paralel arama özeti ve sonuçları."""

    query: str = Field(..., description="Aranan kelime veya ifade")
    counts: dict[str, int] = Field(
        default_factory=dict,
        description="Her organdaki toplam filtrelenmiş eşleşme sayısı",
    )
    genel_kurul: GenelKurulSearchResponse | None = None
    temyiz_kurulu: TemyizKuruluSearchResponse | None = None
    daire: DaireSearchResponse | None = None
    errors: dict[str, str] = Field(
        default_factory=dict,
        description="Herhangi bir organda hata oluştuysa hata mesajı",
    )


class SayistayFilterOptions(BaseModel):
    """Sayıştay arama araçlarında kullanılabilecek geçerli filtre seçenekleri."""

    decision_types: list[str]
    daireler: list[str]
    kamu_idaresi_turleri: list[str]
    karar_konulari: dict[str, str]
    yil_araliklari: dict[str, dict[str, Any]]
