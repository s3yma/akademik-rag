import os
import re
from dotenv import load_dotenv
from langchain_google_genai import GoogleGenerativeAIEmbeddings, ChatGoogleGenerativeAI
from langchain_community.vectorstores import Chroma

load_dotenv()

DB_PATH = "./chroma_db"

def extract_text(response) -> str:
    """Gemini 3.5'in yapısal liste çıktısını temiz metne çevirir."""
    if isinstance(response.content, list):
        return response.content[0].get("text", "")
    return str(response.content)

def load_system():
    embeddings = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")
    vector_db = Chroma(persist_directory=DB_PATH, embedding_function=embeddings)
    llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite")
    return vector_db, llm

def detect_program_codes(question: str, llm=None) -> list:
    """Hibrit Yönlendirici: Önce Regex ile kesin kod arar, bulamazsa LLM ile örtük programı çıkarır."""
    regex_codes = re.findall(r"\b22\d{2}-[A-Z]\b", question.upper())
    if regex_codes:
        return list(dict.fromkeys(regex_codes))

    if llm is None:
        return []

    router_prompt = f"""Aşağıdaki sorunun hangi TÜBİTAK burs programlarıyla ilgili olduğunu belirle.
Olası kodlar:
- 2210-A: Yurt İçi Genel Yüksek Lisans
- 2210-C: Yurt İçi Öncelikli Alanlar Yüksek Lisans
- 2210-D: Yurt İçi Sanayiye Yönelik Yüksek Lisans
- 2210-E: Yurt İçi Doğrudan/Özel Yüksek Lisans
- 2211-E: Yurt İçi Doğrudan Doktora

Sadece ilgili kodları virgülle ayırarak yaz (örnek: 2210-C). Eğer soru genel ise veya hiçbirine uymuyorsa sadece YOK yaz.

SORU: {question}
KODLAR:"""
    raw = extract_text(llm.invoke(router_prompt)).upper()
    if "YOK" in raw:
        return []
    return list(dict.fromkeys(re.findall(r"\b22\d{2}-[A-Z]\b", raw)))

def retrieve_with_routing(question: str, vector_db, llm=None, k: int = 4):
    """Tespit edilen program kodlarına göre çapraz belge kirliliğini engeller."""
    codes = detect_program_codes(question, llm=llm)
    candidates = vector_db.similarity_search(question, k=16)

    if codes:
        filtered = [
            doc for doc in candidates
            if any(code in os.path.basename(doc.metadata.get("source", "")).upper() for code in codes)
        ]
        if len(filtered) >= 2:
            return filtered[:k], codes

    return candidates[:k], codes

def generate_cited_answer(question: str, docs, llm) -> tuple:
    context = "\n\n---\n\n".join([
        f"[Kaynak: {os.path.basename(d.metadata.get('source', 'Bilinmiyor'))} | Sayfa: {d.metadata.get('page', 0) + 1}]\n{d.page_content}"
        for d in docs
    ])

    prompt = f"""Sen resmi akademik mevzuat ve burs kılavuzları konusunda uzman, katı kurallı bir asistansın.
Kurallar:
1. Yalnızca aşağıda verilen BAĞLAM metnine dayanarak yanıt ver.
2. Her önemli bilginin sonuna mutlaka parantez içinde kaynak dosya ve sayfa numarası ekle.
3. Bağlamda açıkça yazmayan hiçbir kural, tarih veya tutar hakkında tahmin yürütme; bilgi yoksa bunu açıkça belirt.

BAĞLAM:
{context}

SORU:
{question}

YANIT:"""
    return extract_text(llm.invoke(prompt)), context

def audit_answer(question: str, answer: str, context: str, llm) -> str:
    """Sıkılaştırılmış Hakem Ajan: Hem bağlama sadakati hem de program-kaynak uyumunu denetler."""
    audit_prompt = f"""Sen katı kurallı bir RAG doğruluk ve halüsinasyon denetçisisin (Auditor).
Aşağıdaki YANIT metnini ve kullanılan BAĞLAM kaynaklarını şu 3 kritere göre denetle:

1. Bağlama Sadakat: Yanıtta bağlamda geçmeyen sayı, tarih, şart veya yorum var mı?
2. Program-Kaynak Uyumu: Soruda belirli bir burs programı sorulmuşsa, kullanılan BAĞLAM kaynakları gerçekten o programın belgesinden mi geliyor? Farklı programların kılavuzlarından gelen bilgiler sorulan programa genellenmişse RİSKLİ say.
3. Kısıtlama Çarpıtması: Bağlamdaki bir yasak veya kesilme şartı yanlışlıkla hak/imkan gibi sunulmuş mu?

Çıktı Formatı (Kesinlikle bu formatı koru):
DURUM: [ONAYLANDI veya RİSKLİ]
GEREKÇE: (1-2 cümlelik net teknik değerlendirme)

BAĞLAM:
{context}

SORU:
{question}

YANIT:
{answer}

DENETİM RAPORU:"""
    return extract_text(llm.invoke(audit_prompt))

if __name__ == "__main__":
    print("Geliştirilmiş Agentic RAG sistemi yükleniyor...")
    vector_db, llm = load_system()
    print("Hazır! Çıkmak için 'q' yazabilirsin.\n")

    while True:
        soru = input("Soru: ").strip()
        if soru.lower() in ["q", "quit", "exit", "çıkış"]:
            break
        if not soru:
            continue

        docs, detected_codes = retrieve_with_routing(soru, vector_db, llm=llm, k=4)
        cevap, context = generate_cited_answer(soru, docs, llm)
        denetim = audit_answer(soru, cevap, context, llm)

        print("\n" + "="*60)
        if detected_codes:
            print(f"[HİBRİT YÖNLENDİRİCİ]: {', '.join(detected_codes)} belgelerine filtrelendi.")
        print("\nMODELİN YANITI:\n")
        print(cevap)
        print("\n" + "-"*60)
        print("HAKEM AJAN DENETİMİ:\n")
        print(denetim)
        print("\n" + "-"*60)
        print("KULLANILAN KAYNAKLAR:")
        for i, doc in enumerate(docs, 1):
            dosya = os.path.basename(doc.metadata.get("source", "Bilinmiyor"))
            sayfa = doc.metadata.get("page", 0) + 1
            print(f"  {i}. {dosya} (Sayfa {sayfa})")
        print("="*60 + "\n")