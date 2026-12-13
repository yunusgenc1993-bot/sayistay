# Sayıştay Kararları MCP (`sayistay-mcp`)

Yalnızca **T.C. Sayıştay Başkanlığı** kararlarını (Genel Kurul / İçtihadı Birleştirme, Temyiz Kurulu ve 1–8. Daire kararları) yapay zekâ asistanlarına (Antigravity, Claude Desktop, Cursor, VS Code vb.) **Model Context Protocol (MCP)** üzerinden canlı olarak bağlayan bağımsız Python (FastMCP) sunucusu.

---

## Veri Kaynağı

Bu proje içinde statik bir veritabanı yer almaz; her araç çağrısında doğrudan resmi **`https://www.sayistay.gov.tr`** karar servislerine canlı HTTP istekleri atılır ve dönen karar sayfalarının yalnızca üst veri + karar metni (`#metin`) bölümü temiz Markdown formatına dönüştürülür:

| Karar Organı | Resmi Uç Nokta | Kapsam |
| :--- | :--- | :--- |
| **Genel Kurul Kararları** | `/KararlarGenelKurul` | İçtihadı Birleştirme ve Genel Kurul kararları (2006–2025) |
| **Temyiz Kurulu Kararları** | `/KararlarTemyiz` | Daire ilamlarına karşı temyiz inceleme kararları (2000, 2006–2026) ve bağlı Daire karar bağlantısı |
| **Daire Kararları** | `/KararlarDaire` | 1–8. Daire ilk derece yargılama kararları (2012–2026) |

---

## Sunulan MCP Araçları (6 Araç + 1 Prompt)

1. **`sayistay_tum_kararlarda_ara`** — Tek çağrıda Genel Kurul, Temyiz Kurulu ve Daire kararlarında paralel canlı arama yapar; her organdaki eşleşme sayısını ve en güncel kararları döndürür.
2. **`sayistay_genel_kurul_ara`** — Genel Kurul / İçtihadı Birleştirme kararlarında metin, karar no, karar ek no ve yıl aralığıyla arama yapar.
3. **`sayistay_temyiz_kurulu_ara`** — Temyiz Kurulu kararlarında ilam dairesi, kamu idaresi türü, karar konusu, hesap yılı, karar yılı, ilam/dosya/tutanak no ve metin filtresiyle arama yapar.
4. **`sayistay_daire_ara`** — 1–8. Daire kararlarında yargılama dairesi, kamu idaresi türü, karar konusu, hesap yılı, karar yılı, ilam no ve metin filtresiyle arama yapar.
5. **`sayistay_karar_detay`** — Karar ID ve karar türüyle (`genel_kurul`, `temyiz_kurulu`, `daire`) yapılandırılmış üst verileri, temiz Markdown tam metni ve Temyiz Kurulu kararlarında mevcutsa ilgili ilk derece Daire kararının ID/URL bilgisini getirir.
6. **`sayistay_filtre_secenekleri`** — Desteklenen daireleri, kamu idaresi türlerini, karar konularını ve yıl aralıklarını listeler.
7. **Prompt: `sayistay_karar_degerlendirme`** — Bir konuyu Genel Kurul → Temyiz Kurulu → Daire içtihat hiyerarşisinde bütüncül incelemek için hazır araştırma şablonu üretir.

---

## Kurulum ve Çalıştırma

Proje [uv](https://docs.astral.sh/uv/) ile yönetilmektedir (Python 3.11+).

```bash
# Bağımlılıkları kur
uv sync --extra dev

# MCP sunucusunu stdio modunda başlat
uv run sayistay-mcp

# Veya HTTP/SSE modunda başlat
uv run sayistay-mcp --transport http --host 127.0.0.1 --port 8000
```

### MCP İstemci Yapılandırması (`mcp_config.json`)

```json
{
  "mcpServers": {
    "sayistay-mcp": {
      "command": "uv",
      "args": [
        "--directory",
        "/path/to/sayistay-mcp",
        "run",
        "sayistay-mcp"
      ]
    }
  }
}
```

---

## Testler

Birim ve canlı `sayistay.gov.tr` entegrasyon testlerini çalıştırmak için:

```bash
uv run pytest -v
```

---

## Lisans

MIT
