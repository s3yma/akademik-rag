import os
import time
from dotenv import load_dotenv
from google import genai
from langchain_community.document_loaders import PyPDFDirectoryLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_community.vectorstores import Chroma

load_dotenv()

DOCS_PATH = "./docs"
DB_PATH = "./chroma_db"

def get_valid_embedding_model():
    client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
    for model in client.models.list():
        if "embed" in model.name.lower():
            return model.name
    raise RuntimeError("Uygun embedding modeli bulunamadı.")

def build_vector_db():
    print("1. PDF dosyaları okunuyor...")
    loader = PyPDFDirectoryLoader(DOCS_PATH)
    raw_docs = loader.load()
    print(f"   Toplam {len(raw_docs)} sayfa yüklendi.")

    print("2. Metinler parçalara ayrılıyor...")
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
        separators=["\nMADDE ", "\nMadde ", "\n\n", "\n", ".", " "]
    )
    chunks = text_splitter.split_documents(raw_docs)
    print(f"   Toplam {len(chunks)} metin parçası (chunk) oluşturuldu.")

    print("3. Vektör veritabanı gruplar halinde oluşturuluyor...")
    model_name = get_valid_embedding_model()
    embeddings = GoogleGenerativeAIEmbeddings(model=model_name)
    
    batch_size = 50
    vector_db = None

    for i in range(0, len(chunks), batch_size):
        batch = chunks[i:i + batch_size]
        print(f"   Grup {i//batch_size + 1} işleniyor ({i+1}-{min(i+batch_size, len(chunks))}. parçalar)...")
        
        if vector_db is None:
            vector_db = Chroma.from_documents(
                documents=batch,
                embedding=embeddings,
                persist_directory=DB_PATH
            )
        else:
            vector_db.add_documents(batch)
        
        # Son grup değilse dakikalık API limitine takılmamak için bekle
        if i + batch_size < len(chunks):
            print("   API kotası için 35 saniye bekleniyor...")
            time.sleep(35)

    print(f"Tamamlandı! Veritabanı '{DB_PATH}' klasörüne kaydedildi.")

if __name__ == "__main__":
    build_vector_db()