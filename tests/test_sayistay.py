"""Sayıştay MCP birim ve canlı entegrasyon testleri."""

from __future__ import annotations

import pytest

from sayistay_mcp.client import SayistayApiClient
from sayistay_mcp.server import mcp
from sayistay_mcp.utils import normalize_year, truncate_text


def test_normalize_year_variants() -> None:
    assert normalize_year("2024") == "2024"
    assert normalize_year("01.05.2023") == "2023"
    assert normalize_year("2025-12-31") == "2025"
    assert normalize_year("") == ""
    assert normalize_year(None) == ""


def test_truncate_text() -> None:
    text, truncated = truncate_text("abcde", max_chars=10)
    assert text == "abcde"
    assert truncated is False

    long_text = "x" * 100
    out, truncated = truncate_text(long_text, max_chars=20)
    assert truncated is True
    assert out.startswith("x" * 20)
    assert "100" in out


def test_parse_detail_html_temyiz_with_related_daire() -> None:
    sample_html = """
    <html><body>
      <div class="container">
        <div class="row">
          <div class="col-8"><h2>Temyiz Karar Detayı</h2></div>
          <div class="col-4">
            <a href="/KararlarDaire/Detay/39051">Daire Kararı</a>
          </div>
        </div>
        <div class="row"><div class="col-3">Kamu İdaresi</div><div class="col-9">Belediyeler ve Bağlı İdareler</div></div>
        <div class="row"><div class="col-3">Tutanak No</div><div class="col-9">59354</div></div>
        <div class="row">
          <div class="text-justify" id="metin">Konu: Test karar metni.<br/><br/>İkinci paragraf.</div>
        </div>
      </div>
    </body></html>
    """
    detail = SayistayApiClient.parse_detail_html(
        html_content=sample_html,
        decision_id="32630",
        decision_type="temyiz_kurulu",
        source_url="https://www.sayistay.gov.tr/KararlarTemyiz/Detay/32630/",
    )
    assert detail.error_message is None
    assert detail.title == "Temyiz Karar Detayı"
    assert detail.metadata["Tutanak No"] == "59354"
    assert detail.metadata["Kamu İdaresi"] == "Belediyeler ve Bağlı İdareler"
    assert detail.related_daire_decision_id == "39051"
    assert detail.related_daire_decision_url == "https://www.sayistay.gov.tr/KararlarDaire/Detay/39051/"
    assert "Test karar metni." in detail.markdown_content
    assert "İkinci paragraf." in detail.markdown_content


@pytest.mark.asyncio
async def test_mcp_registered_tools_and_prompts() -> None:
    tools = await mcp.list_tools()
    tool_names = {t.name for t in tools}
    expected = {
        "sayistay_tum_kararlarda_ara",
        "sayistay_genel_kurul_ara",
        "sayistay_temyiz_kurulu_ara",
        "sayistay_daire_ara",
        "sayistay_karar_detay",
        "sayistay_filtre_secenekleri",
    }
    assert expected == tool_names

    prompts = await mcp.list_prompts()
    prompt_names = {p.name for p in prompts}
    assert "sayistay_karar_degerlendirme" in prompt_names


@pytest.mark.asyncio
async def test_live_genel_kurul_search_and_detail() -> None:
    client = SayistayApiClient()
    try:
        res = await client.search_genel_kurul(query="belediye", page=1, page_size=3)
        assert res.total_filtered > 0
        assert len(res.decisions) > 0
        first = res.decisions[0]
        assert first.decision_id
        assert first.source_url.startswith("https://www.sayistay.gov.tr/KararlarGenelKurul/Detay/")

        detail = await client.get_decision_detail(
            decision_id=first.decision_id,
            decision_type="genel_kurul",
        )
        assert detail.error_message is None
        assert len(detail.markdown_content) > 100
        assert "Karar No" in detail.metadata
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_live_temyiz_kurulu_search_and_detail() -> None:
    client = SayistayApiClient()
    try:
        res = await client.search_temyiz_kurulu(
            query="ihale",
            karar_konusu="İhale Mevzuatı",
            karar_baslangic_yili="2023",
            page=1,
            page_size=3,
        )
        assert res.total_filtered > 0
        assert len(res.decisions) > 0
        first = res.decisions[0]
        assert first.decision_id

        detail = await client.get_decision_detail(
            decision_id=first.decision_id,
            decision_type="temyiz_kurulu",
        )
        assert detail.error_message is None
        assert len(detail.markdown_content) > 100
        assert detail.metadata.get("Tutanak No")
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_live_daire_search_and_detail() -> None:
    client = SayistayApiClient()
    try:
        res = await client.search_daire(
            query="ihale",
            yargilama_dairesi="6",
            karar_konusu="İhale Mevzuatı",
            page=1,
            page_size=3,
        )
        assert res.total_filtered > 0
        assert len(res.decisions) > 0
        first = res.decisions[0]
        assert first.yargilama_dairesi == 6

        detail = await client.get_decision_detail(
            decision_id=first.decision_id,
            decision_type="daire",
        )
        assert detail.error_message is None
        assert len(detail.markdown_content) > 100
        assert detail.metadata.get("Daire") == "6"
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_live_search_all_parallel() -> None:
    client = SayistayApiClient()
    try:
        res = await client.search_all(query="kamu zararı", per_type_limit=2)
        assert res.errors == {}
        assert res.counts["temyiz_kurulu"] > 0
        assert res.counts["daire"] > 0
        assert res.genel_kurul is not None
        assert res.temyiz_kurulu is not None
        assert res.daire is not None
    finally:
        await client.aclose()
