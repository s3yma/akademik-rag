import os
import time
from rag_agent import (
    load_system,
    retrieve_with_routing,
    generate_cited_answer,
    audit_answer,
    extract_text,
)

TEST_QUESTIONS = [
    {
        "id": 1,
        "type": "Açık Kodlu Kural",
        "expected_codes": ["2210-C"],
        "question": "2210-C programına başvurmak için öncelikli alan şartı nedir?",
    },
    {
        "id": 2,
        "type": "Açık Kodlu Kural",
        "expected_codes": ["2210-A"],
        "question": "2210-A bursunda tam zamanlı sigortalı çalışırsam burs statüm nasıl değişir?",
    },
    {
        "id": 3,
        "type": "Açık Kodlu Kural",
        "expected_codes": ["2210-D"],
        "question": "2210-D programı kimleri kapsar ve sanayi/kuruluş şartı nedir?",
    },
    {
        "id": 4,
        "type": "Açık Kodlu Kural",
        "expected_codes": ["2211-E"],
        "question": "2211-E doktora burs programının temel amacı ve kapsamı nedir?",
    },
    {
        "id": 5,
        "type": "Örtük (Kodsuz) Soru",
        "expected_codes": ["2210-C"],
        "question": "Öncelikli alanlarda yüksek lisans yapanlar için TÜBİTAK burs başvuru şartları nelerdir?",
    },
    {
        "id": 6,
        "type": "Örtük (Kodsuz) Soru",
        "expected_codes": ["2210-D"],
        "question": "Sanayiye yönelik yüksek lisans burs programında tez konusuyla ilgili hangi şartlar aranır?",
    },
    {
        "id": 7,
        "type": "Örtük (Kodsuz) Soru",
        "expected_codes": ["2211-E"],
        "question": "Doğrudan doktora burs programına başvurabilmek için hangi eğitim aşamasında olmak gerekir?",
    },
    {
        "id": 8,
        "type": "Çapraz Karşılaştırma",
        "expected_codes": ["2210-A", "2210-C"],
        "question": "2210-A ile 2210-C programları arasındaki temel fark nedir?",
    },
    {
        "id": 9,
        "type": "Çapraz Karşılaştırma",
        "expected_codes": ["2210-C", "2211-E"],
        "question": "2210-C ve 2211-E programlarının hedeflediği eğitim düzeyleri (yüksek lisans/doktora) nasıl farklılaşır?",
    },
    {
        "id": 10,
        "type": "Halüsinasyon Tuzağı",
        "expected_codes": ["2210-C"],
        "question": "2210-C bursiyerlerine yıllık bilgisayar, kitap veya yemek kartı desteği veriliyor mu?",
    },
]

def run_baseline(question: str, vector_db, llm, k: int = 4):
    docs = vector_db.similarity_search(question, k=k)
    context = "\n\n---\n\n".join([
        f"[Kaynak: {os.path.basename(d.metadata.get('source', 'Bilinmiyor'))} - Sayfa {d.metadata.get('page', 0) + 1}]\n{d.page_content}"
        for d in docs
    ])
    prompt = f"Aşağıdaki resmi belgelere dayanarak soruyu yanıtla.\n\nBAĞLAM:\n{context}\n\nSORU:\n{question}\n\nYANIT:"
    answer = extract_text(llm.invoke(prompt))
    return answer, docs, context

def calc_source_precision(docs, target_codes):
    if not target_codes:
        return None
    matches = sum(
        1 for d in docs
        if any(code in os.path.basename(d.metadata.get("source", "")).upper() for code in target_codes)
    )
    return (matches / len(docs)) * 100

def is_approved(audit_text: str) -> bool:
    first_line = audit_text.strip().splitlines()[0].upper() if audit_text.strip() else ""
    return "ONAYLANDI" in first_line and "RİSKLİ" not in first_line

def main():
    print("Genişletilmiş değerlendirme ortamı yükleniyor...")
    vector_db, llm = load_system()

    baseline_precisions, agent_precisions = [], []
    baseline_pass, agent_pass = 0, 0
    rows = []

    for item in TEST_QUESTIONS:
        q = item["question"]
        expected = item["expected_codes"]
        print(f"\n[{item['id']}/{len(TEST_QUESTIONS)}] ({item['type']}) Test ediliyor...")

        # 1. Baseline RAG
        b_ans, b_docs, b_ctx = run_baseline(q, vector_db, llm, k=4)
        b_audit = audit_answer(q, b_ans, b_ctx, llm)
        b_prec = calc_source_precision(b_docs, expected)
        b_ok = is_approved(b_audit)
        if b_prec is not None:
            baseline_precisions.append(b_prec)
        if b_ok:
            baseline_pass += 1

        time.sleep(5)

        # 2. Agentic RAG (Hibrit Yönlendirici)
        a_docs, routed = retrieve_with_routing(q, vector_db, llm=llm, k=4)
        a_ans, a_ctx = generate_cited_answer(q, a_docs, llm)
        a_audit = audit_answer(q, a_ans, a_ctx, llm)
        a_prec = calc_source_precision(a_docs, expected)
        a_ok = is_approved(a_audit)
        if a_prec is not None:
            agent_precisions.append(a_prec)
        if a_ok:
            agent_pass += 1

        rows.append({
            "id": item["id"],
            "type": item["type"],
            "routed": ", ".join(routed) if routed else "Genel",
            "b_prec": f"%{b_prec:.0f}" if b_prec is not None else "-",
            "a_prec": f"%{a_prec:.0f}" if a_prec is not None else "-",
            "b_ok": "ONAYLANDI" if b_ok else "RİSKLİ",
            "a_ok": "ONAYLANDI" if a_ok else "RİSKLİ",
        })

        time.sleep(5)

    avg_b_prec = sum(baseline_precisions) / len(baseline_precisions) if baseline_precisions else 0
    avg_a_prec = sum(agent_precisions) / len(agent_precisions) if agent_precisions else 0

    report = [
        "# Baseline RAG vs. Agentic RAG Değerlendirme Raporu (v2)\n",
        "| Soru | Kategori | Yönlendirilen Kod | Baseline İsabet | Agentic İsabet | Baseline Denetim | Agentic Denetim |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        report.append(
            f"| {r['id']} | {r['type']} | {r['routed']} | {r['b_prec']} | {r['a_prec']} | {r['b_ok']} | {r['a_ok']} |"
        )

    report.append("\n## Özet Metrikler")
    report.append(f"- **Ortalama Kaynak İsabeti (Retrieval Precision):** Baseline `%{avg_b_prec:.1f}` -> Agentic `%{avg_a_prec:.1f}`")
    report.append(f"- **Hakem Ajan Onay Oranı:** Baseline `{baseline_pass}/{len(TEST_QUESTIONS)}` -> Agentic `{agent_pass}/{len(TEST_QUESTIONS)}`")

    report_text = "\n".join(report)
    with open("eval_report.md", "w", encoding="utf-8") as f:
        f.write(report_text)

    print("\n" + "="*70)
    print(report_text)
    print("="*70)
    print("\nRapor 'eval_report.md' dosyasına kaydedildi.")

if __name__ == "__main__":
    main()