# Baseline RAG vs. Agentic RAG Değerlendirme Raporu (v2)

| Soru | Kategori | Yönlendirilen Kod | Baseline İsabet | Agentic İsabet | Baseline Denetim | Agentic Denetim |
|---|---|---|---|---|---|---|
| 1 | Açık Kodlu Kural | 2210-C | %100 | %100 | RİSKLİ | ONAYLANDI |
| 2 | Açık Kodlu Kural | 2210-A | %25 | %100 | ONAYLANDI | RİSKLİ |
| 3 | Açık Kodlu Kural | 2210-D | %100 | %100 | ONAYLANDI | ONAYLANDI |
| 4 | Açık Kodlu Kural | 2211-E | %50 | %100 | RİSKLİ | ONAYLANDI |
| 5 | Örtük (Kodsuz) Soru | 2210-C | %75 | %100 | RİSKLİ | ONAYLANDI |
| 6 | Örtük (Kodsuz) Soru | 2210-D | %100 | %100 | ONAYLANDI | ONAYLANDI |
| 7 | Örtük (Kodsuz) Soru | 2211-E | %75 | %100 | ONAYLANDI | RİSKLİ |
| 8 | Çapraz Karşılaştırma | 2210-A, 2210-C | %100 | %100 | ONAYLANDI | ONAYLANDI |
| 9 | Çapraz Karşılaştırma | 2210-C, 2211-E | %75 | %100 | ONAYLANDI | RİSKLİ |
| 10 | Halüsinasyon Tuzağı | 2210-C | %100 | %100 | ONAYLANDI | ONAYLANDI |

## Özet Metrikler
- **Ortalama Kaynak İsabeti (Retrieval Precision):** Baseline `%80.0` -> Agentic `%100.0`
- **Hakem Ajan Onay Oranı:** Baseline `7/10` -> Agentic `7/10`