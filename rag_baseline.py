import os
from dotenv import load_dotenv
from langchain_google_genai import GoogleGenerativeAIEmbeddings, ChatGoogleGenerativeAI
from langchain_community.vectorstores import Chroma

load_dotenv()

DB_PATH = "./chroma_db"

def load_rag_system():
    # ingest.py'de kullandığımız aynı embedding modelini yüklüyoruz
    embeddings = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")
    
    # Yerel veritabanını diskten oku (yeniden embedding yapmaz, kota harcamaz)
    vector_db = Chroma(
        persist_directory=DB_PATH,
        embedding_function=embeddings
    )
    
    # Cevap üretecek dil modeli (temperature=0.2 -> daha tutarlı, daha az yaratıcı)
    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite"
    )
    return vector_db, llm

def ask_baseline(question: str, vector_db, llm, k: int = 4):
    # 1. Soruya anlamca en yakın k (4) metin parçasını getir
    docs = vector_db.similarity_search(question, k=k)
    
    # 2. Bulunan parçaları tek bir bağlam (context) metninde birleştir
    context = "\n\n---\n\n".join([
        f"[Kaynak: {os.path.basename(d.metadata.get('source', 'Bilinmiyor'))} - Sayfa {d.metadata.get('page', 0) + 1}]\n{d.page_content}"
        for d in docs
    ])
    
    # 3. Standart (basit) RAG istemi
    prompt = f"""Aşağıdaki resmi belgelere dayanarak soruyu yanıtla.

BAĞLAM:
{context}

SORU:
{question}

YANIT:"""

    response = llm.invoke(prompt)
    text = response.content[0]["text"] if isinstance(response.content, list) else response.content
    return text, docs

if __name__ == "__main__":
    print("Veritabanı ve model yükleniyor...")
    vector_db, llm = load_rag_system()
    print("Hazır! Çıkmak için 'q' yazabilirsin.\n")

    while True:
        soru = input("Soru: ").strip()
        if soru.lower() in ["q", "quit", "exit", "çıkış"]:
            break
        if not soru:
            continue

        cevap, kaynaklar = ask_baseline(soru, vector_db, llm)
        
        print("\n" + "="*50)
        print("MODELİN YANITI:\n")
        print(cevap)
        print("\n" + "-"*50)
        print("KULLANILAN KAYNAKLAR:")
        for i, doc in enumerate(kaynaklar, 1):
            dosya = os.path.basename(doc.metadata.get("source", "Bilinmiyor"))
            sayfa = doc.metadata.get("page", 0) + 1
            print(f"  {i}. {dosya} (Sayfa {sayfa})")
        print("="*50 + "\n")