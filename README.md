# Multi-Domain RAG Assistant

> Health ve Law alanlarında kaynak tabanlı, kişiselleştirilmiş cevaplar üreten RAG sistemi.  
> Tamamen lokal çalışır — Ollama + LLaMA 3.2 · ChromaDB · FastAPI

---

## Neden Bu Proje?

Çoğu RAG demo'su tek domain, tek prompt, sıfır hafıza ile çalışır. Bu projede farklı olarak:

- Gelen mesaj **otomatik olarak domain'e yönlendirilir** (health / law)
- Retrieval'a giden sorgu **LLM ile yeniden yazılır** — kullanıcının bozuk/kısa cümleleri bile doğru dokümanı bulur
- Bulunan chunk'lar **distance threshold + keyword gate** ile filtrelenir; alakasız sonuç prompt'a girmez
- Her session'da **sohbet hafızası** tutulur; follow-up sorularda kullanıcı kendini tekrar etmez
- Kullanıcı hakkında tespit edilen bilgiler (hastalık, ülke, rol) **profil olarak saklanır** ve cevabı kişiselleştirir
- Kaynak yoksa sistem **cevap üretmeyi reddeder** — hallucination yerine sessiz kalır

---

## Mimari

```mermaid
flowchart TD
  A["POST /ask"] --> B[Domain Router<br><i>LLM-based classifier</i>]
  B -->|health| C1[Health Chain]
  B -->|law| C2[Law Chain]
  B -->|other / fallback| F{"Last domain<br>in session?"}
  F -->|yes| C1
  F -->|no| Z[Clarification response]

  C1 --> D[Query Rewrite<br><i>LLM reformulation</i>]
  C2 --> D

  D --> E[ChromaDB<br>similarity search]
  E --> G["Threshold Filter<br><i>distance ≤ 1.5</i>"]
  G --> K{Docs found?}
  K -->|no| R["Retry with<br>original message"]
  R --> G
  K -->|yes| H["Keyword Gate<br><i>topic relevance check</i>"]
  H --> I["Prompt Assembly<br>sources + history + profile"]
  I --> J["Ollama · LLaMA 3.2"]
  J --> M["JSON Response<br>answer + citations + metadata"]
```

---

## Tech Stack

| Katman | Teknoloji | Neden? |
|--------|-----------|--------|
| API | FastAPI | Async-ready, otomatik docs |
| LLM | Ollama — LLaMA 3.2 | Lokal, ücretsiz, hızlı iterasyon |
| Embeddings | `all-MiniLM-L6-v2` | Hafif, yeterli doğruluk |
| Vector DB | ChromaDB | Persist + kolay entegrasyon |
| Orchestration | LangChain (minimal) | Sadece LLM wrapper + loader |
| Memory | Custom `MemoryStore` | Session × domain bazlı, sliding window |
| Profile | Custom `ProfileStore` | Rule-based extraction, prompt injection |

---

## Proje Yapısı

```
├── app/
│   ├── main.py                  # FastAPI endpoint + orchestration
│   ├── router.py                # LLM-based domain classifier
│   ├── memory_store.py          # Session chat history (per domain)
│   ├── profile_store.py         # User profile dataclass + store
│   ├── profile_extract.py       # Rule-based profile extraction
│   ├── build_indexes.py         # data/ → ChromaDB index builder
│   ├── config.py                # App configuration
│   ├── chains/
│   │   ├── health.py            # Health RAG pipeline
│   │   ├── law.py               # Law RAG pipeline
│   │   └── rewrite.py           # Query rewrite for retrieval
│   └── prompts/
│       ├── router.txt           # Domain classification prompt
│       ├── health_rag.txt       # Health answer generation prompt
│       ├── law_rag.txt          # Law answer generation prompt
│       └── rewrite.txt          # Query rewrite prompt
├── data/
│   ├── health/                  # 8 curated health documents
│   └── law/                     # 8 curated law documents
├── chroma_health/               # Persisted health vector index
├── chroma_law/                  # Persisted law vector index
└── requirements.txt
```

---

## Kurulum

### Gereksinimler

- Python 3.10+
- [Ollama](https://ollama.com/) (lokal LLM çalıştırmak için)

### Adımlar

```bash
# 1. Modeli indir (bir kere)
ollama pull llama3.2

# 2. Sanal ortam oluştur ve aktif et
python -m venv .venv

# Windows PowerShell:
& .\.venv\Scripts\Activate.ps1

# 3. Bağımlılıkları kur
pip install -r requirements.txt

# 4. Dokümanları indexle
python app/build_indexes.py

# 5. API'yi başlat
uvicorn app.main:app --reload
```

API varsayılan olarak `http://127.0.0.1:8000` adresinde açılır.  
Swagger UI: `http://127.0.0.1:8000/docs`

---

## Kullanım

### Temel İstek

```bash
POST /ask
Content-Type: application/json

{
  "session_id": "user-1",
  "message": "I have diabetes. What should I eat for breakfast?"
}
```

### Örnek Yanıt

```json
{
  "domain": "health",
  "answer": "1) Focus on low-glycemic foods such as whole grains and non-starchy vegetables [diabetes_basics.txt]\n2) Include lean protein sources to help stabilize blood sugar levels [meal_planning_basics.txt]\n3) Limit added sugars and refined carbohydrates [prediabetes_basics.txt]",
  "retrieval_query": "breakfast food recommendations for diabetic patients",
  "risk_level": "medium",
  "sources": [
    {
      "source": "diabetes_basics.txt",
      "chunk_id": "1",
      "preview": "Diabetes is a chronic condition that affects how your body turns food into energy..."
    },
    {
      "source": "meal_planning_basics.txt",
      "chunk_id": "2",
      "preview": "Meal planning is the act of deciding what you will eat ahead of time..."
    }
  ]
}
```

### Follow-up (Aynı session)

```json
{
  "session_id": "user-1",
  "message": "What about lunch options?"
}
```

Router sohbet geçmişini görür → soruyu yine `health` domain'ine yönlendirir → profildeki `diabetes` bilgisini kullanarak kişiselleştirilmiş cevap üretir.

---

## Nasıl Çalışıyor — Detay

### 1. Domain Routing

Router, LLM'e mesaj + son sohbet geçmişini vererek `health` / `law` / `other` etiketlerinden birini döndürür. Eğer `other` gelirse ve session'da daha önce aktif bir domain varsa, sistem follow-up olarak o domain'e yönlendirir (fallback mekanizması).

### 2. Query Rewrite

Kullanıcının orijinal mesajı cevap üretiminde aynen kullanılır, ama **retrieval için ayrı bir LLM çağrısıyla yeniden yazılır**. Bu sayede "What about lunch?" gibi kısa mesajlar bile ChromaDB'de doğru dokümanları bulur.

Guard: Rewrite sonucu 8 karakterden kısaysa orijinal mesaja düşer.

### 3. Retrieval + Filtreleme

ChromaDB'den `similarity_search_with_score` ile en yakın `k=3` chunk çekilir. Ardından iki aşamalı filtre uygulanır:

| Filtre | Mantık |
|--------|--------|
| **Distance threshold** | `score ≤ 1.5` — Chroma distance-based skor kullanır (düşük = daha iyi) |
| **Keyword gate** | Kullanıcı mesajındaki 5+ harfli kelimeler, bulunan chunk'larda geçmiyorsa docs boşaltılır |

Eğer rewrite sorgusu hiç sonuç getirmezse, orijinal mesajla ikinci bir arama yapılır (retry fallback).

### 4. Prompt Assembly

Nihai prompt 4 bileşenden oluşur:

```
┌──────────────────────────────┐
│  User Profile                │  ← conditions, country, role
│  Chat History                │  ← son 6 tur (domain bazlı)
│  Sources (retrieved chunks)  │  ← SOURCE: dosya.txt + CONTENT
│  User Message                │  ← orijinal soru
└──────────────────────────────┘
```

### 5. Grounded Generation

LLM (temperature=0) yalnızca verilen kaynaklardan cevap üretir. Her maddenin sonuna kaynak dosya adı eklenir (`[diabetes_basics.txt]`). Kaynak bulunamazsa:

> *"I don't have enough source material to answer reliably."*

---

## Memory Sistemi

```
Session "user-1"
├── health: [Turn1, Turn2, Turn3]  ← son 6 tur
└── law:    [Turn1]                ← ayrı domain, ayrı geçmiş
```

- **Domain-izole**: Health sohbeti law cevaplarını etkilemez
- **Sliding window**: `max_turns=6` ile eski turlar düşer
- **Router'a özet**: Router tüm domain'lerden son 3'er turu görür → follow-up'ları doğru yönlendirir
- **In-memory**: Sunucu restart'ında sıfırlanır

---

## Profil Sistemi

Kullanıcı mesajlarından otomatik olarak bilgi çıkarılır:

| Tespit | Örnek Tetikleyici | Profil Alanı |
|--------|-------------------|--------------|
| Sağlık durumu | "I have diabetes" | `conditions: ["diabetes"]` |
| Sağlık durumu | "high blood pressure" | `conditions: ["hypertension"]` |
| Ülke | "I live in Turkey" | `country: "Turkey"` |
| Hukuki rol | "I am a tenant" | `role: "tenant"` |

Profil, her istekte güncellenir ve prompt'a enjekte edilir. Böylece kullanıcı her mesajda durumunu tekrar belirtmek zorunda kalmaz.

---

## Güvenlik Katmanları

| Katman | Ne Yapar |
|--------|----------|
| Source grounding | Cevap yalnızca bulunan kaynaklardan üretilir |
| Threshold filter | Düşük benzerlikli sonuçlar prompt'a girmez |
| Keyword gate | Konu dışı chunk'lar ekstra kontrol ile elenir |
| Refusal | Kaynak yoksa cevap üretmeyi reddeder |
| Disclaimer | Tıbbi/hukuki tavsiye vermez, uzman yönlendirmesi yapar |
| Retry fallback | Rewrite başarısızsa orijinal sorguyla tekrar dener |

---

## Dokümanları Genişletme

Yeni doküman eklemek için:

1. `.txt` dosyasını `data/health/` veya `data/law/` klasörüne koy
2. Index'i yeniden oluştur:

```bash
python app/build_indexes.py
```

Mevcut dokümanlar:

<details>
<summary>Health (8 dosya)</summary>

- `diabetes_basics.txt`
- `prediabetes_basics.txt`
- `hypertension_basics.txt`
- `cholesterol_basics.txt`
- `weight_management_basics.txt`
- `meal_planning_basics.txt`
- `food_labels_basics.txt`
- `hydration_basics.txt`
</details>

<details>
<summary>Law (8 dosya)</summary>

- `tenancy_eviction_basics.txt`
- `tenancy_eviction_checklist.txt`
- `contract_basics.txt`
- `consumer_disputes_basics.txt`
- `employment_disputes_basics.txt`
- `criminal_complaint_basics.txt`
- `debt_enforcement_basics.txt`
- `mediation_basics.txt`
</details>

---

## Bilinen Kısıtlamalar

- Memory ve profil RAM'de — sunucu restart'ında kaybolur
- Profil çıkarımı kural tabanlı; karmaşık cümlelerde atlayabilir
- Router kısa/belirsiz mesajlarda `other` dönebilir (fallback ile yönetiliyor)
- Tek dil: dokümanlar ve promptlar İngilizce

---

## Olası Geliştirmeler

- [ ] LangGraph ile agent orchestration
- [ ] Hybrid retrieval (semantic + BM25 keyword)
- [ ] RAGAS / TruLens ile otomatik evaluation
- [ ] Redis veya SQLite ile kalıcı memory/profile
- [ ] Web search tool entegrasyonu (corpus dışı sorular için)
- [ ] Streaming response desteği
- [ ] Multi-language prompt ve doküman desteği
