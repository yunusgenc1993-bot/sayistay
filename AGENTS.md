# Sayıştay MCP — Yapay Zekâ Araştırma Talimatları (`AGENTS.md`)

Kullanıcı bir konuyu **`sayistay-mcp`** ile araştırmayı veya Sayıştay kararları çerçevesinde değerlendirmeyi istediğinde aşağıdaki 3 katmanlı içtihat hiyerarşisini uygula:

1. **Genel Bakış (`sayistay_tum_kararlarda_ara`)**: İlk olarak üç organdaki (Genel Kurul, Temyiz Kurulu, Daire) eşleşme sayılarını ve en güncel kararları birlikte gör.
2. **Genel Kurul / İçtihadı Birleştirme (`sayistay_genel_kurul_ara`)**: Bağlayıcı emsal kararlar varsa mutlaka `sayistay_karar_detay` ile tam metnini oku.
3. **Temyiz Kurulu (`sayistay_temyiz_kurulu_ara`)**: Daire kararlarını tasdik, bozma veya kaldırma yönündeki güncel içtihatları incele; karar detayında `related_daire_decision_id` varsa gerektiğinde ilk derece Daire kararını da getir.
4. **Daire Kararları (`sayistay_daire_ara`)**: 1–8. Daire uygulamalarını kamu idaresi türü ve karar konusu filtreleriyle daraltarak incele.
5. **Kaynak Gösterimi**: Atıf yapılan her karar için karar organı, karar/tutanak/ilam numarası, tarih, daire ve resmi `sayistay.gov.tr` bağlantısını mutlaka belirt.
