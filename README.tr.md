# Akademik Mevzuat ve Burs Kılavuzları İçin Agentic RAG

Bu proje, TÜBİTAK burs çağrı duyuruları gibi yapılandırılmış ve birbirine benzeyen resmi belgeler üzerinde soru-cevap yaparken ortaya çıkan **çapraz belge kirliliği (cross-document contamination)** ve **halüsinasyon** sorunlarını azaltmak amacıyla geliştirilmiş bir Agentic RAG (Retrieval-Augmented Generation) prototipidir.

Standart (Baseline) bir RAG boru hattı ile Hibrit Yönlendirici ve Hakem Ajan (Auditor) katmanları eklenmiş Agentic RAG mimarisinin performansı aynı test seti üzerinde karşılaştırılmıştır.

---

## Problem Tanımı

Benzer terminolojiye sahip çoklu resmi belgeler (örneğin `2210-A`, `2210-C`, `2210-D`, `2211-E` burs kılavuzları) aynı vektör veritabanında indekslendiğinde, standart anlamsal arama (similarity search) soruda belirtilen program dışındaki belgelerden de yüksek benzerlik skorlu parçalar getirebilmektedir. Bu durum:
1. Farklı programların şartlarının birbirine karıştırılmasına,
2. Kısıtlama veya kesilme maddelerinin bağlamından koparılarak yanlış yorumlanmasına yol açmaktadır.

---

## Sistem Mimarisi

Proje iki ana boru hattından oluşur:

### 1. Veri Hazırlık ve İndeksleme (`ingest.py`)
* **Belge Yükleme:** `docs/` klasöründeki 107 sayfalık resmi PDF belgeleri kaynak dosya adı ve sayfa numarası üst verileriyle (`metadata`) yüklenir.
* **Yapısal Parçalama:** Madde bütünlüğünü korumak için özel ayırıcılar (`\nMADDE `, `\nMadde `) kullanılarak `chunk_size=1000`, `chunk_overlap=200` parametreleriyle 266 metin parçası (chunk) oluşturulur.
* **Vektörleştirme ve Kalıcı Kayıt:** `models/gemini-embedding-001` modeli ile üretilen vektörler, API dakikalık kota sınırlarına (rate limit) uyacak şekilde 50'şerli gruplar (batch) halinde yerel `Chroma` veritabanına kaydedilir.

### 2. Sorgulama ve Denetim Akışı (`rag_agent.py`)
Standart RAG (`rag_baseline.py`) doğrudan en yakın `k=4` parçayı çekip yanıt üretirken, Agentic yapı 3 kademeli çalışır:
1. **Hibrit Yönlendirici (Regex + LLM Router):** Önce Regex ile sorudaki açık program kodlarını (`2210-C`, `2211-E` vb.) yakalar. Açık kod yoksa LLM tabanlı yönlendirici devreye girerek örtük ifadeleri (örneğin *"öncelikli alanlar"*, *"sanayiye yönelik"*) ilgili program koduna eşler. Geniş bir aday havuzu (`k=16`) çekilip yalnızca ilgili belgelerden en alakalı `k=4` parça filtrelenir.
2. **Kaynak Atıflı Üretici (Generator):** `gemini-3.5-flash-lite` modeli, yalnızca filtrelenmiş bağlama dayanarak her bilginin sonuna `[Dosya Adı, Sayfa X]` atfı ekleyerek yanıt üretir.
3. **Hakem Ajan (Auditor):** Üretilen yanıtı ve kullanılan bağlamı üç kritere göre denetler: *Bağlama Sadakat (Faithfulness)*, *Program-Kaynak Uyumu (Context Alignment)* ve *Kısıtlama Çarpıtması*. Çıktıyı `ONAYLANDI` veya `RİSKLİ` olarak etiketler.

---

## Değerlendirme ve Bulgular (`eval.py`)

İki mimari; açık kodlu kurallar, örtük (kodsuz) sorular, çapraz program karşılaştırmaları ve belge dışı halüsinasyon tuzaklarını içeren 10 soruluk bir test setiyle kıyaslanmıştır:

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

### Özet Metrikler
* **Ortalama Kaynak İsabeti (Retrieval Precision):** Baseline `%80.0` → Agentic `%100.0`
* **Hakem Ajan Onay Oranı:** Baseline `7/10` → Agentic `7/10`

---

## Teknik Sınırlılıklar ve Gelecek Çalışmalar

Deneysel sonuçlar, yönlendirici katmanının kaynak isabetini belirgin biçimde artırdığını ancak mimarinin şu sınırlılıklara sahip olduğunu göstermektedir:

* **Aynı Model Hakemliği (Self-Evaluation Bias):** Hem yanıt üretiminde hem de denetimde aynı hafif model (`gemini-3.5-flash-lite`) kullanılmıştır. 2. soruda Baseline sistemin %25 kaynak isabetiyle `ONAYLANDI` alması, hafif modellerin çok kriterli hakemlikte tutarsızlık (variance) gösterebildiğine işaret etmektedir.
* **Çapraz Karşılaştırmalarda Dengesiz Bağlam:** İki farklı programın kıyaslandığı sorularda (örneğin 9. soru) toplam `k=4` parça çekilmesi, bir programın baskın gelmesine ve diğer program için bağlamın eksik kalmasına yol açabilmektedir.
* **Örneklem Boyutu:** 10 soruluk set, mimari davranışları gözlemlemek için tasarlanmış bir prototip değerlendirmesidir; istatistiksel genelleme için daha geniş ve insan onaylı (ground-truth) bir veri seti gereklidir.

**Planlanan İyileştirmeler:**
* Çapraz karşılaştırma sorularında her tespit edilen program kodu için eşit sayıda parça çeken dengeli erişim (balanced retrieval) stratejisi.
* Hakem Ajan katmanında daha güçlü ve üreticiden bağımsız bir model kullanılması ile denetim gerekçelerinin yapısal JSON formatında loglanması.

---

## Proje Yapısı

```text
akademik-rag/
├── docs/               # Resmi PDF kılavuzları (yerel)
├── ingest.py           # PDF okuma, parçalama ve ChromaDB indeksleme
├── rag_baseline.py     # Standart (denetimsiz) RAG arayüzü
├── rag_agent.py        # Hibrit Yönlendirici ve Hakem Ajanlı RAG
├── eval.py             # Baseline vs. Agentic otomatik kıyaslama betiği
├── eval_report.md      # Üretilen son değerlendirme raporu
├── requirements.txt    # Python bağımlılıkları
└── .gitignore