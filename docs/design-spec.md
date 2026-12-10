> **Historical design spec (Vietnamese), kept for reference.** It was written before the
> implementation. The final project differs: it uses CICIDS2017 (not RT-IoT2022 or
> CIC-IoT2023), compares Graph-BERT with GraphSAGE and other baselines, and has no Kafka
> streaming, Suricata baseline or Ollama. The checkboxes and folder tree below are the
> original plan, not the current state. See the root `README.md` for what was built.

# KLAGE-Lite — Hệ thống phát hiện tấn công mạng IoT có giải thích bằng Knowledge Graph + LLM

> Đồ án tốt nghiệp — tái hiện và mở rộng phương pháp **KLAGE** (Belcastro et al., *Future Generation Computer Systems*, 2026, DOI: 10.1016/j.future.2025.108160). Repo gốc của nhóm tác giả (chỉ có phần inference Graph-BERT): https://github.com/SCAlabUnical/KLAGE

File này là bản đặc tả (spec) để dùng làm ngữ cảnh khi "vibe coding" với Claude Desktop / Claude Code. Đưa file này vào đầu mỗi phiên làm việc, sau đó yêu cầu Claude build từng module theo đúng thứ tự ở mục 6.

---

## 1. Bối cảnh

Paper gốc đề xuất KLAGE: pipeline kết hợp Knowledge Graph (xây bằng Graph-BERT), XAI (LIME) và LLM để phát hiện + giải thích tấn công mạng trên thiết bị IoT (DDoS, ARP Poisoning, Port Scan, Brute Force...). Điểm mạnh của paper là **báo cáo bằng ngôn ngữ tự nhiên có giải thích**, không chỉ là con số phân loại.

Đồ án này **không sao chép nguyên văn** mà tái hiện lại ý tưởng cốt lõi, đơn giản hóa các phần quá nặng (Flink → Kafka + Python streaming đơn giản; GPT-4o trả phí → LLM miễn phí; ELK → dashboard tự viết), đồng thời bổ sung phần **real-time streaming** và **demo tấn công trực tiếp** mà paper gốc không triển khai thực tế.

## 2. Mục tiêu

### Bắt buộc (core scope)
- [ ] Pipeline: log mạng → flow → knowledge graph → phân loại tấn công (Graph-BERT hoặc GNN nhẹ hơn) → giải thích (LIME) → pruning graph → sinh báo cáo bằng LLM
- [ ] Chạy được trên ít nhất 1 dataset public (RT-IoT2022 hoặc CIC-IoT2023)
- [ ] Web dashboard hiển thị: đồ thị KG, kết quả phân loại, giải thích LIME, báo cáo LLM
- [ ] Demo tấn công mô phỏng trực tiếp (không chỉ chạy trên dataset tĩnh)

### Nên có (điểm cộng, tạo khác biệt so với paper)
- [ ] Streaming real-time qua Kafka với temporal knowledge graph (cửa sổ thời gian)
- [ ] So sánh nhiều LLM miễn phí (Groq / Gemini / Ollama local) bằng chính thước đo ablation của paper (Attack Identification, Classification Consistency, Network Comprehension, Explainability)
- [ ] So sánh với 1 công cụ IDS truyền thống (Suricata) làm baseline

### Không làm (out of scope, nêu rõ trong báo cáo đồ án)
- Không làm ELK/Flink full production
- Không khảo sát 10 chuyên gia bảo mật thật như paper (thay bằng self-evaluation + LLM-as-judge)
- Không xử lý APT/malware đa hình (paper gốc cũng nêu đây là hạn chế, để future work)

## 3. Kiến trúc tổng thể

```
[Lab tấn công mô phỏng]        Docker: 1 máy attacker + N container "IoT" giả lập
        │  (nmap, hping3, slowhttptest, arpspoof, hydra)
        ▼
[Bắt gói tin]                  tcpdump → CICFlowMeter (hoặc nProbe) → NetFlow-like features
        ▼
[Kafka]                        Topic "network-flows", producer đẩy từng flow
        ▼
[Stream consumer + windowing]  Python/Faust, tumbling window (vd 30s) → gom flow theo cửa sổ
        ▼
[Knowledge Graph builder]      Mỗi cửa sổ → 1 KG snapshot (node: source/dest port + attack observer;
                                edge: caused / connected) → merge vào unified graph có timestamp
        ▼
[Phân loại: Graph-BERT/GNN]    Node embedding (WL + hop + intimacy) → Graph Transformer → softmax
        ▼
[LIME]                         Giải thích feature nào ảnh hưởng đến dự đoán
        ▼
[Graph pruning]                Loại node ít quan trọng theo significance score S(n) = αC + βsim + γI
        ▼
[LLM report generation]        Prompt structured (JSON: attack, traffic metrics, LIME) → báo cáo tiếng Việt/Anh
        ▼
[Web Dashboard]                FastAPI backend + frontend (React/HTML) — giảng viên xem qua trình duyệt
```

## 4. Tech stack đề xuất

| Thành phần | Công cụ | Ghi chú |
|---|---|---|
| Ngôn ngữ chính | Python 3.11+ | toàn bộ pipeline |
| Bắt gói tin | tcpdump, CICFlowMeter (hoặc scapy/pyshark nếu cần custom) | chạy trong container attacker/gateway |
| Message queue | Apache Kafka (KRaft mode, không cần Zookeeper) | qua Docker Compose |
| Stream processing | Faust (Python) hoặc consumer thuần `kafka-python` với windowing thủ công | tránh dùng Flink để giảm độ phức tạp |
| Graph | NetworkX (xây/thao tác graph), PyTorch + `transformers`/code tham khảo từ repo KLAGE gốc cho Graph-BERT | có thể thay bằng GraphSAGE/GAT (`torch_geometric`) nếu Graph-BERT quá nặng để tự train |
| Giải thích | `lime` (pip package chính chủ) | |
| LLM | Groq API (Llama 3.3 70B, free) là chính; Google Gemini API (free tier) và Ollama local (Llama 3.1 8B/Qwen2.5) làm phương án dự phòng/so sánh | |
| Backend | FastAPI | expose REST/WebSocket cho dashboard |
| Frontend | React + vis.js hoặc D3.js (vẽ graph), hoặc đơn giản hơn: HTML + Cytoscape.js | |
| Database | SQLite (đơn giản) hoặc PostgreSQL nếu muốn "xịn" hơn | lưu kết quả phân loại, báo cáo |
| Containerization | Docker + Docker Compose | toàn bộ hệ thống (Kafka, attacker VM giả lập, backend, dashboard) chạy trên 1 server Linux |
| Attack tools (trong container attacker) | nmap, hping3, slowhttptest, ettercap/arpspoof, hydra | công cụ pentest chuẩn, dùng trong lab cô lập |

## 5. Cấu trúc thư mục dự kiến

```
klage-lite/
├── README.md                          # file này
├── docker-compose.yml                 # Kafka, attacker container, IoT giả lập, backend, dashboard
├── data/
│   ├── raw/                           # RT-IoT2022 / CIC-IoT2023 gốc
│   └── processed/                     # flow đã trích xuất, node_features.pkl, adjacency_matrix.pkl
├── lab/
│   ├── attacker/                      # Dockerfile cài nmap, hping3, slowhttptest, ettercap, hydra
│   └── iot-sim/                       # Dockerfile giả lập thiết bị IoT (vd MQTT broker + client)
├── ingestion/
│   ├── capture.py                     # tcpdump wrapper / gọi CICFlowMeter
│   ├── kafka_producer.py
│   └── kafka_consumer_windowed.py     # Faust app, tumbling window
├── graph/
│   ├── kg_builder.py                  # tương đương wl_based_graph_processing.py trong repo gốc
│   ├── feature_adjacency.py           # tương đương generate_graph_features_and_adjacency.py
│   └── temporal_merge.py              # merge các KG snapshot theo timestamp
├── model/
│   ├── graphbert.py                   # kiến trúc model (tham khảo repo gốc / torch_geometric)
│   ├── train.py                       # fine-tuning
│   ├── infer.py                       # inference
│   └── lime_explainer.py
├── pruning/
│   └── significance_pruning.py        # công thức S(n) = αC(n) + βsim(n) + γI(n)
├── reporting/
│   ├── llm_client.py                  # wrapper gọi Groq / Gemini / Ollama, chọn provider qua config
│   ├── prompt_templates.py            # prompt structured giống paper (mục 3.4)
│   └── report_generator.py
├── evaluation/
│   ├── ablation.py                    # so sánh GPT-base / int / adv, dùng Sentence-BERT cosine similarity
│   └── llm_as_judge.py
├── backend/
│   ├── main.py                        # FastAPI app
│   └── routers/
├── dashboard/                         # frontend
├── config/
│   └── settings.yaml                  # chọn LLM provider, API keys (qua .env), tham số pruning
├── .env.example
└── requirements.txt
```

## 6. Chi tiết & thứ tự triển khai từng module

Triển khai theo đúng thứ tự này — mỗi bước có thể test độc lập trước khi ghép vào pipeline.

### Bước 1 — Lab tấn công mô phỏng (`lab/`)
- Docker network riêng (`docker network create attack-lab`)
- Container `attacker`: base image Kali/Ubuntu, cài `nmap`, `hping3`, `slowhttptest`, `ettercap-graphical` hoặc `arpspoof` (dsniff), `hydra`
- 2-3 container `iot-sim`: chạy dịch vụ đơn giản (HTTP server nhẹ, MQTT broker) để có "nạn nhân" thật để tấn công
- **Definition of done**: từ container attacker, chạy được `nmap -sX <ip-iot-sim>` (XMAS scan) và thấy traffic ở container iot-sim

### Bước 2 — Thu thập & trích flow (`ingestion/capture.py`)
- Chạy `tcpdump` trên gateway/container giám sát, xuất `.pcap`
- Dùng CICFlowMeter (hoặc script scapy tự viết) để convert `.pcap` → flow features (5-tuple: src ip/port, dst ip/port, protocol + packet count, duration, bytes...)
- **Definition of done**: có file CSV flow features từ traffic tấn công vừa tạo ở bước 1

### Bước 3 — Kafka + windowing (`ingestion/kafka_producer.py`, `kafka_consumer_windowed.py`)
- Producer đọc flow (từ CSV bước 2 hoặc trực tiếp từ capture) → publish vào topic `network-flows`
- Consumer dùng Faust, tumbling window 30s, gom các flow trong cùng cửa sổ thành 1 batch
- **Definition of done**: chạy `docker-compose up kafka`, thấy consumer log ra từng batch theo đúng chu kỳ 30s

### Bước 4 — Xây Knowledge Graph (`graph/kg_builder.py`, `temporal_merge.py`)
- Với mỗi batch (cửa sổ thời gian): tạo node (source port, dest port, attack-observer node), edge `E_connected` (source↔dest), `E_caused` (attack↔source) — theo đúng định nghĩa trong paper mục 3.1
- Gắn `timestamp`/`window_id` vào mọi node/edge → đây là phần "temporal"
- Merge các snapshot liên tiếp thành 1 unified graph để phát hiện xu hướng (vd số connection tăng đột biến)
- **Definition of done**: xuất được file JSON/pickle graph đúng cấu trúc `at → sp → dp`

### Bước 5 — Graph-BERT / GNN classification (`model/`)
- Tham khảo trực tiếp 4 file Python trong repo gốc KLAGE (`wl_based_graph_processing.py`, `generate_graph_features_and_adjacency.py`, `graphbert_pretraining.py`, `graphbert_finetuning.py`, `inference_graphbert.py`)
- Nếu Graph-BERT quá nặng để tự huấn luyện trong thời gian đồ án, **phương án thay thế được chấp nhận**: dùng GraphSAGE hoặc GAT qua `torch_geometric` — vẫn giữ được ý tưởng "classification dựa trên đồ thị", chỉ cần nêu rõ lý do thay thế trong báo cáo
- **Definition of done**: accuracy > baseline ngẫu nhiên rõ rệt trên tập test của RT-IoT2022/CIC-IoT2023 (paper gốc đạt 84.1%, không cần bằng, nhưng nên > 70%)

### Bước 6 — LIME (`model/lime_explainer.py`)
- Dùng thư viện `lime` chuẩn, áp lên feature vector đầu vào của model
- Output: JSON `{feature_name: importance_weight}` cho mỗi instance
- **Definition of done**: với 1 connection bị gắn nhãn tấn công, in ra được top-5 feature quan trọng nhất

### Bước 7 — Graph pruning (`pruning/significance_pruning.py`)
- Công thức từ paper (mục 3.3): `S(n) = α·C(n) + β·sim(n) + γ·I(n)` với C = centrality (dùng `networkx.degree_centrality`/`betweenness_centrality`), sim = trung bình similarity với neighbor, I = tần suất/khối lượng traffic
- Ngưỡng cắt: `θ = μ_S + λ·σ_S`
- **Definition of done**: graph sau khi prune giảm được số node đáng kể (vd >50%) mà vẫn giữ node liên quan tấn công

### Bước 8 — LLM report generation (`reporting/`)
- `llm_client.py`: interface chung, chọn provider (Groq/Gemini/Ollama) qua `config/settings.yaml` hoặc biến môi trường
- `prompt_templates.py`: dùng đúng cấu trúc prompt trong paper mục 3.4 (Communication Parameters, Traffic Metrics, Attack Label, Explainability Criteria, Objective, Expected Output)
- Cân nhắc làm 3 mode giống paper để dùng cho ablation: `base` (chỉ log thô), `int` (có nhãn phân loại), `adv` (có KG + LIME đầy đủ)
- **Definition of done**: sinh được báo cáo dạng văn bản mạch lạc cho ít nhất 3 loại tấn công khác nhau

### Bước 9 — Web Dashboard (`backend/`, `dashboard/`)
- FastAPI expose endpoint: `/flows/live` (WebSocket, để dashboard cập nhật real-time), `/graph/{window_id}`, `/report/{connection_id}`
- Frontend: vẽ graph bằng Cytoscape.js/vis.js (tô màu theo: đỏ = source/attacker, xanh lá = dest, xanh dương = attack node — giữ đúng quy ước màu trong paper Fig.2), panel hiển thị báo cáo LLM + top feature LIME
- **Definition of done**: mở trình duyệt, thấy graph cập nhật theo thời gian thực khi có tấn công mới từ container attacker

### Bước 10 — Evaluation (`evaluation/`)
- Ablation: dùng `sentence-transformers` (`all-MiniLM-L6-v2`) tính cosine similarity giữa báo cáo sinh ra và JSON tham chiếu, theo 4 tiêu chí của paper (mục 4.3)
- LLM-as-judge: gọi LLM (có thể dùng chính Groq/Gemini) chấm điểm 1-5 theo tiêu chí informativeness/quality/coherence/attributability
- **Definition of done**: có bảng số liệu + biểu đồ so sánh base/int/adv, tương tự Table 4 và Fig.4 trong paper

## 7. Dataset

- **RT-IoT2022**: https://archive.ics.uci.edu/dataset/942/rt-iot2022 (UCI Machine Learning Repository)
- **CIC-IoT2023**: https://www.unb.ca/cic/datasets/iotdataset-2023.html (Canadian Institute for Cybersecurity)

Cả hai đều dùng NetFlow-style features (không cần thiết bị IoT thật). Với demo real-time (bước 1-3), có thể **replay** traffic từ chính pcap gốc của 2 dataset này thay vì chỉ dựa vào lab tự tấn công.

## 8. Lộ trình theo tuần (gợi ý, ~16 tuần)

| Tuần | Việc chính |
|---|---|
| 1-2 | Đọc kỹ paper + repo gốc, setup môi trường, tải dataset, viết đề cương chi tiết |
| 3-4 | Dựng lab tấn công (bước 1), thu thập flow (bước 2) |
| 5-6 | Kafka + windowing (bước 3) |
| 7-8 | Knowledge graph builder + temporal merge (bước 4) |
| 9-10 | Model classification — train + đánh giá (bước 5) |
| 11 | LIME (bước 6) |
| 12 | Graph pruning (bước 7) |
| 13 | LLM report generation, so sánh các LLM free (bước 8) |
| 14 | Web dashboard (bước 9) |
| 15 | Evaluation: ablation + LLM-as-judge (bước 10) |
| 16 | Viết báo cáo đồ án, chuẩn bị demo, quay video dự phòng |

## 9. Setup nhanh (để Claude Code tham khảo khi khởi tạo project)

```bash
# Yêu cầu: Docker Desktop (WSL2 backend trên Windows), Python 3.11+
git init klage-lite && cd klage-lite
python -m venv venv
# Windows: venv\Scripts\activate
pip install torch torch_geometric networkx lime sentence-transformers \
            fastapi uvicorn kafka-python faust-streaming groq google-generativeai \
            scapy pyshark python-dotenv

docker compose up -d kafka   # Kafka KRaft mode, xem docker-compose.yml
```

`.env.example`:
```
GROQ_API_KEY=
GOOGLE_API_KEY=
LLM_PROVIDER=groq          # groq | gemini | ollama
KAFKA_BOOTSTRAP_SERVERS=localhost:9092
```

## 10. Nguyên tắc khi vibe coding với Claude

- Luôn build và test **từng bước trong mục 6 theo đúng thứ tự** — đừng để Claude viết toàn bộ pipeline cùng lúc, dễ tạo code không chạy được và khó debug
- Sau mỗi bước, yêu cầu Claude viết kèm 1 đoạn test/script demo nhỏ để xác nhận "Definition of done"
- Khi gặp phần quá phức tạp so với thời gian còn lại (đặc biệt Graph-BERT tự train), hỏi Claude phương án đơn giản hóa và **ghi rõ lý do thay đổi vào báo cáo đồ án** (giảng viên sẽ đánh giá cao việc bạn hiểu trade-off, không chỉ chạy được code)
- Giữ file `progress.md` riêng để note lại quyết định kỹ thuật + lý do, dùng khi viết chương "Phương pháp luận" của báo cáo

## 11. Tài liệu tham khảo

- Belcastro, L., Carlucci, C., Cosentino, C., Liò, P., Marozzo, F. (2026). *Enhancing network security using knowledge graphs and large language models for explainable threat detection*. Future Generation Computer Systems, 176, 108160. https://doi.org/10.1016/j.future.2025.108160
- Repo gốc: https://github.com/SCAlabUnical/KLAGE
- Zhang et al. (2020). *Graph-BERT: Only Attention is Needed for Learning Graph Representations*. arXiv:2001.05140
- Ribeiro et al. (2016). *"Why Should I Trust You?": Explaining the Predictions of Any Classifier* (LIME). arXiv:1602.04938
