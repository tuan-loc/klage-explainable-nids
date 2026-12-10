# Explainable Network Intrusion Detection with Knowledge Graphs, Graph-BERT and LLM Reports

[![Explainable intrusion detection: knowledge graph, Graph-BERT, LIME/SHAP and LLM reports](assets/klage_youtube_thumbnail.png)](https://youtu.be/ZDnuz-MQUao)

**Demo video:** [Watch on YouTube](https://youtu.be/ZDnuz-MQUao)

A reproduction and extension of **KLAGE** (Belcastro et al., *Future Generation Computer
Systems*, 2026, DOI 10.1016/j.future.2025.108160) on the CICIDS2017 dataset. Network flows
are turned into a port-level knowledge graph, classified into 7 traffic categories with
Graph-BERT (and seven baselines), explained with LIME and SHAP, pruned, and summarised in
natural language by two LLMs. A FastAPI + React dashboard serves the graph, metrics and
on-demand explanations.

This was a university course project (UIT, VNU-HCM). The authors of KLAGE published only
the Graph-BERT inference code (<https://github.com/SCAlabUnical/KLAGE>); everything else
here was written for this project.

**What this project shows**

- **End to end pipeline.** Flow preprocessing, knowledge-graph construction, Graph-BERT
  pretraining and fine-tuning, baselines, LIME/SHAP, graph pruning, LLM report generation
  and evaluation, in 11 executed notebooks.
- **Honest comparison.** Graph-BERT is compared with seven baselines on the same split, and
  the results below show where it does not win.
- **Explanations, not only labels.** Per-connection LIME/SHAP explanations and LLM-written
  reports, evaluated with an ablation over three prompt modes and an LLM judge.
- **A dashboard prototype.** Graph view, a live feed (test-set replay or packet capture) and
  on-demand LIME/SHAP and LLM reports, tried on four live attack scenarios.

## System overview

![System architecture](assets/klage_architecture_overview.png)

The notebooks (run on Kaggle) build the knowledge graph, train and compare the models and
write their artifacts to `data/processed/`. The backend loads those artifacts into one
`InferenceEngine` (GraphSAGE) shared by three input paths: replaying the test set,
capturing live traffic with CICFlowMeter, and querying a connection from the dashboard. The
React dashboard shows the scored flows, the knowledge graph, the LIME/SHAP explanation and
an on-demand LLM report.

## Results

Numbers come from the executed notebooks and the files in `data/processed/`. The project
report and the presentation slides give the same classification, baseline, ablation and
judge numbers; the live attack test appears only in the slides. Each result is a
**single run on one dataset and one split**; there are no repeated seeds or confidence
intervals, so small differences between models should not be over-read.

### 1. Data

CICIDS2017 has 2,830,743 flows and 85 columns after loading the 8 CSV files. The 15 original
labels are merged into 7 categories (for example DoS covers Hulk, GoldenEye, Slowloris,
Slowhttptest and Heartbleed). The data is very imbalanced: Benign outnumbers the rarest
original label (Heartbleed, 11 flows) by more than 200,000 to 1. Protocols are TCP
(1,829,554 flows), UDP (999,493) and HOPOPT (1,696). There are 64,640 distinct source ports
and 53,805 distinct destination ports. Infinite values (4,376 found) are replaced by 0.

| Category | Flows | Share |
|---|---:|---:|
| Benign | 2,273,097 | 80.30 % |
| DoS | 252,672 | 8.93 % |
| Port_Scan | 158,930 | 5.61 % |
| DDoS | 128,027 | 4.52 % |
| BruteForce | 13,835 | 0.49 % |
| Web_Attack | 2,180 | 0.08 % |
| Malware | 2,002 | 0.07 % |

<p align="center">
<img src="data/processed/eda_raw_label_distribution.png" alt="Distribution of the 15 original labels" width="49%">
<img src="data/processed/eda_category_distribution.png" alt="Distribution of the 7 categories" width="49%">
</p>

<p align="center">
<img src="data/processed/eda_correlation_heatmap.png" alt="Correlation heatmap of 77 numeric features" width="49%">
<img src="data/processed/eda_feature_boxplots_by_category.png" alt="Top features by category" width="49%">
</p>

### 2. Feature selection

From 77 numeric candidates, three stages keep 13 features: a variance threshold of 1e-4
(77 to 69), removal of features with absolute Pearson correlation above 0.95 (69 to 46),
and a ranking by Random Forest importance (200 trees, depth at most 12, on a stratified
sample of 199,999 flows).

| Rank | Feature | Random Forest importance |
|---|---|---:|
| 1 | `Packet Length Variance` | 0.0934 |
| 2 | `Bwd Packet Length Max` | 0.0820 |
| 3 | `Total Length of Fwd Packets` | 0.0693 |
| 4 | `Packet Length Mean` | 0.0657 |
| 5 | `Max Packet Length` | 0.0507 |
| 6 | `Fwd Packet Length Max` | 0.0410 |
| 7 | `Init_Win_bytes_forward` | 0.0395 |
| 8 | `Fwd Packet Length Mean` | 0.0352 |
| 9 | `Fwd Header Length` | 0.0336 |
| 10 | `Flow IAT Max` | 0.0333 |
| 11 | `Bwd Header Length` | 0.0303 |
| 12 | `Init_Win_bytes_backward` | 0.0303 |
| 13 | `Fwd IAT Std` | 0.0299 |

Packet-length features dominate the top of the ranking, followed by inter-arrival times and
the initial TCP window sizes.

### 3. Knowledge graph

The graph has three node types: attack type (`at_`), source port (`sp_`) and destination
port (`dp_`). It is built from a stratified sample of at most 3,000 flows per attack
category (19,182 records) and has **14,132 nodes** (7 attack types, 11,953 source ports,
2,172 destination ports), **32,648 edges** and 18,077 unique connections. Port nodes
carry the 13 selected features aggregated per port, so a connection is described by
26 features (13 for the source port and 13 for the destination port).

<p align="center">
<img src="data/processed/knowledge_graph_overview.png" alt="Knowledge graph overview" width="49%">
<img src="data/processed/knowledge_graph_attack_zoom.png" alt="Subgraph of the Malware category (18 nodes, 23 edges)" width="49%">
</p>

### 4. Graph-BERT training

| Item | Value |
|---|---|
| Architecture | hidden size 16, 4 Transformer layers, 2 heads, intermediate size 32, dropout 0.3 |
| Input per node | a sequence of 11 elements (the node and its neighbours) with WL role, hop distance and intimacy encodings |
| Pretraining | self-supervised feature reconstruction, 50 epochs, Adam, learning rate 1e-3, batch 256, all 14,132 nodes; loss 0.157 to 0.00618 |
| Fine-tuning | class-weighted cross entropy, at most 100 epochs, learning rate 1e-4, batch 128, early stopping with patience 15; stopped at epoch 99 |
| Split | 12,653 train, 1,808 validation, 3,616 test connections (stratified 70 / 10 / 20) |
| Result | best validation accuracy 93.8 %, test accuracy 92.37 %, macro F1 0.9218 |

<p align="center">
<img src="data/processed/graphbert_pretraining_loss.png" alt="Graph-BERT pretraining loss" width="49%">
<img src="data/processed/finetuning_training_history.png" alt="Graph-BERT fine-tuning history" width="49%">
</p>

### 5. Graph-BERT on the test set

| Class | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| Benign | 0.95 | 0.93 | 0.94 | 579 |
| BruteForce | 0.99 | 1.00 | 0.99 | 533 |
| DDoS | 0.91 | 0.90 | 0.90 | 581 |
| DoS | 0.88 | 0.80 | 0.84 | 544 |
| Malware | 0.99 | 0.98 | 0.99 | 379 |
| Port_Scan | 0.97 | 0.99 | 0.98 | 600 |
| Web_Attack | 0.77 | 0.86 | 0.81 | 400 |

Confusion matrix (rows are the true class):

| True \ predicted | Benign | BruteForce | DDoS | DoS | Malware | Port_Scan | Web_Attack |
|---|---:|---:|---:|---:|---:|---:|---:|
| Benign | 538 | 4 | 3 | 7 | 1 | 14 | 12 |
| BruteForce | 0 | 533 | 0 | 0 | 0 | 0 | 0 |
| DDoS | 8 | 0 | 523 | 31 | 0 | 0 | 19 |
| DoS | 3 | 0 | 33 | 437 | 0 | 0 | 71 |
| Malware | 0 | 0 | 0 | 0 | 373 | 6 | 0 |
| Port_Scan | 2 | 3 | 0 | 1 | 2 | 592 | 0 |
| Web_Attack | 16 | 0 | 17 | 23 | 0 | 0 | 344 |

BruteForce and Malware are almost perfect. The weak spots are the confusions between flood
attacks and application-layer attacks: 71 of 544 DoS connections are predicted as
Web_Attack and 33 of 581 DDoS as DoS, and the confusion runs both ways (23 Web_Attack
predicted as DoS, 17 as DDoS). Benign has 14 connections predicted as Port_Scan and 12 as
Web_Attack, which are the false alarms that matter most in operation.

<p align="center"><img src="data/processed/confusion_matrix.png" alt="Graph-BERT confusion matrix" width="55%"></p>

### 6. Comparison with baselines (3,616 test connections)

| Model | Accuracy | Macro precision | Macro recall | Macro F1 |
|---|---:|---:|---:|---:|
| GraphSAGE (torch_geometric) | 94.69 % | 94.44 % | 94.63 % | 94.51 % |
| BERT+MLP+SMOTE | 93.11 % | 93.16 % | 93.51 % | 93.15 % |
| MLP | 92.78 % | 92.57 % | 92.83 % | 92.66 % |
| **Graph-BERT (KLAGE)** | 92.37 % | 92.15 % | 92.34 % | 92.18 % |
| XGBoost | 92.12 % | 91.76 % | 91.69 % | 91.72 % |
| Random Forest | 91.62 % | 91.34 % | 91.18 % | 91.24 % |
| KNN | 91.29 % | 91.28 % | 91.05 % | 91.12 % |

GraphSAGE is the best model on every metric and Graph-BERT is fourth of seven, so the
advantage reported for Graph-BERT was not reproduced here. The gap between the best and the
worst model is only 3.4 points of macro F1, which suggests that the 13 selected features
carry most of the signal.

Baseline settings: KNN (k = 5) and MLP (hidden layers 64 and 32, at most 300 iterations) on
the 26 flat features; GraphSAGE with two `SAGEConv` layers (hidden 32, embedding 16) trained
for 400 full-batch epochs at learning rate 5e-3; BERT+MLP+SMOTE with a 2-layer, 2-head
Transformer encoder and SMOTE on the training set; Random Forest with 200 trees; XGBoost
with 200 trees, depth 6 and learning rate 0.1 (its validation log loss bottoms out near
0.145 around iteration 90 to 100 and rises to 0.181 by iteration 200, a mild overfit).

<p align="center"><img src="data/processed/baseline_comparison.png" alt="Baseline comparison" width="70%"></p>

**Autoencoder (unsupervised).** It is trained only on 2,318 Benign training samples with
the anomaly threshold at the 95th percentile of the reconstruction error (0.3647), so it
is not comparable with the table above. As a binary detector it reaches 94.7 % precision
but only 18.2 % recall, so it misses most attacks:

| True category | Flagged as anomalous |
|---|---:|
| DDoS | 51.1 % |
| DoS | 41.7 % |
| Benign | 5.4 % |
| Malware | 4.7 % |
| Web_Attack | 2.0 % |
| BruteForce | 0.4 % |
| Port_Scan | 0.3 % |

<p align="center"><img src="data/processed/autoencoder_detection_rate.png" alt="Autoencoder detection rate by category" width="55%"></p>

### 7. Explainability (LIME and SHAP)

LIME and SHAP explain Graph-BERT per connection by perturbing the 26 raw feature values of
the connection while the neighbour sequence stays frozen. On the 7 representative
connections (one per category) the top-5 features of the two methods overlap with a mean
Jaccard index of 0.40, and LIME's own top-5 set is stable across repeated runs with a Jaccard
index of 0.31. Both numbers are low, so the explanations are indicative, not definitive.

| Connection | Category | LIME vs SHAP top-5 Jaccard |
|---|---|---:|
| #2027 | Benign | 0.11 |
| #5113 | BruteForce | 0.25 |
| #7337 | DDoS | 0.25 |
| #10027 | DoS | 1.00 |
| #12917 | Malware | 0.25 |
| #14699 | Port_Scan | 0.67 |
| #17275 | Web_Attack | 0.25 |

A SHAP summary over 56 test connections (8 per category) shows `sp_Flow IAT Max` and
`sp_Fwd IAT Std` with the widest SHAP spread among the 26 features, and source-port features
generally outweigh destination-port ones.

<p align="center">
<img src="data/processed/lime_feature_importance.png" alt="LIME top-5 features per category" width="49%">
<img src="data/processed/shap_feature_importance.png" alt="SHAP top-5 features per category" width="49%">
</p>

<p align="center">
<img src="data/processed/lime_shap_agreement.png" alt="LIME vs SHAP agreement" width="49%">
<img src="data/processed/shap_summary_plot.png" alt="SHAP summary over 56 connections" width="49%">
</p>

### 8. Graph pruning

Each node gets a significance score S(n) = 0.25 C(n) + 0.25 sim(n) + 0.25 I(n) + 0.25 R(n)
(centrality, similarity to its top-K neighbours, interaction volume, recency from the number
of active 1-minute windows). A node is kept if its score reaches the threshold theta = mean + 0.2
standard deviation of the scores (mean about 0.500, standard deviation about 0.143), or if it is
one of the 7 attack-type nodes, which are always kept as anchors.

| Item | Value |
|---|---|
| Threshold theta | 0.529 |
| Nodes | 14,132 to 6,196 (56.2 % removed) |
| Adjacency matrix entries | about 80.8 % fewer (computed from the node counts) |
| Non-benign connections kept | 49.6 % |
| Categories with at least one connection kept | all 7 |

Pruning shrinks the graph a lot, but about half of the non-benign connections lose their node.

### 9. LLM reports

For the 7 representative connections, two LLMs (Groq `openai/gpt-oss-120b` and Google
`gemini-3.5-flash-lite`) wrote reports in three prompt modes, which gives 42 reports:

- `base`: communication parameters and traffic metrics only (the attack label is hidden).
- `int`: adds the predicted attack label and temporal context.
- `adv`: also adds similarity metrics and the LIME/SHAP explainability criteria.

**Ablation.** Cosine similarity (Sentence-BERT `all-MiniLM-L6-v2`) between each report and
reference texts built from the data for four criteria: IA (identify the attack), CC
(communication context), NC (network characteristics) and EX (explainability). Scores are
means over 7 reports per row.

| Mode | LLM | IA | CC | NC | EX |
|---|---|---:|---:|---:|---:|
| base | gemini | 0.484 | 0.571 | 0.475 | 0.419 |
| base | groq | 0.421 | 0.554 | 0.491 | 0.442 |
| int | gemini | 0.563 | 0.536 | 0.505 | 0.442 |
| int | groq | 0.566 | 0.577 | 0.381 | 0.340 |
| adv | gemini | 0.536 | 0.546 | 0.497 | 0.436 |
| adv | groq | 0.549 | 0.545 | 0.462 | 0.377 |

All 12 scores fall between 0.34 and 0.58. IA rises from `base` to `int` for both LLMs
(Gemini 0.484 to 0.563, Groq 0.421 to 0.566).

**LLM judge** (Groq `openai/gpt-oss-20b`, scale 1 to 5, 7 reports per row).

| Mode | LLM | Informativeness | Quality | Coherence | Attributability | Overall | Grounding |
|---|---|---:|---:|---:|---:|---:|---:|
| base | gemini | 4.00 | 4.00 | 4.00 | 3.86 | 4.00 | 5.00 |
| base | groq | 4.86 | 4.86 | 4.86 | 4.43 | 4.71 | 5.00 |
| int | gemini | 4.86 | 4.86 | 4.86 | 4.71 | 4.86 | 5.00 |
| int | groq | 4.57 | 4.57 | 4.71 | 4.43 | 4.57 | 4.43 |
| adv | gemini | 4.86 | 5.00 | 5.00 | 4.86 | 5.00 | 5.00 |
| adv | groq | 4.86 | 4.86 | 4.86 | 4.86 | 4.86 | 5.00 |

| Mode | LLM | Attack confirmation | Start time | Origin | Affected nodes | Periodic pattern | Targeted services |
|---|---|---:|---:|---:|---:|---:|---:|
| base | gemini | 3.86 | 1.86 | 3.00 | 3.43 | 3.29 | 3.86 |
| base | groq | 3.86 | 1.86 | 2.43 | 3.00 | 3.14 | 4.00 |
| int | gemini | 5.00 | 5.00 | 4.71 | 4.86 | 4.86 | 5.00 |
| int | groq | 5.00 | 4.71 | 4.43 | 4.43 | 4.57 | 4.43 |
| adv | gemini | 5.00 | 5.00 | 5.00 | 5.00 | 5.00 | 4.86 |
| adv | groq | 4.43 | 4.43 | 4.43 | 4.43 | 4.86 | 4.43 |

Domain-specific scores such as the attack start time rise clearly when context is added.
Mean grounding (resistance to made-up facts) is 5.00 for Gemini and 4.81 for Groq. In `base`
mode, where the label is hidden, Groq's report names the correct label in 57.1 % of the 7
cases (4 of 7) and Gemini in 0 %.

<p align="center">
<img src="data/processed/ablation_scores.png" alt="Ablation scores" width="49%">
<img src="data/processed/llm_judge_scores_general.png" alt="LLM judge: general criteria" width="49%">
</p>

<p align="center"><img src="data/processed/llm_judge_scores_domain.png" alt="LLM judge: domain-specific criteria" width="60%"></p>

### 10. Dashboard and live attack test

The dashboard (`KLAGE-Lite`) has a live traffic feed with a **Simulate** tab (replay of the
test set) and a **Capture** tab (CICFlowMeter on a live interface), a knowledge-graph view
(source ports in red, destination ports in green, attack types in blue), a details panel
with the LIME/SHAP explanation, and an on-demand LLM report in `base`, `int` or `adv` mode.
The screenshots below were taken in Simulate mode.

<p align="center"><img src="assets/dashboard_live_feed.png" alt="Dashboard: live feed and knowledge graph" width="85%"></p>

<p align="center"><img src="assets/dashboard_connection_detail.png" alt="Dashboard: connection details with LIME/SHAP explanation" width="85%"></p>

The presentation slides also report a small live test: attacks launched from a Kali Linux
machine over a bridged network against the stack running on Ubuntu Server, captured with
CICFlowMeter and scored in real time.

| Scenario | Tool | Result |
|---|---|---|
| BruteForce (SSH) | hydra | Correct (BruteForce) |
| DoS (SYN flood) | hping3 | Correct (flagged as malicious) |
| Port_Scan | nmap | Wrong: mostly classified as Benign |
| Web_Attack (SQL injection) | sqlmap | Wrong: unseen port, predicted Port_Scan or Malware |

This is 4 scenarios with no repeated runs, so it is an illustration, not an evaluation. The
slides attribute the misses to traffic on ports that are not in the training data. The
written project report evaluates the models offline only and presents the real-time
deployment as a proposed design.

## Repository layout

```
.
├── notebooks/        11 notebooks (00-10), executed on Kaggle, outputs included
├── backend/          FastAPI: graph, connections, metrics and live endpoints,
│                     inference engine, LIME/SHAP, LLM report client
├── dashboard/        React (Vite) + vis-network frontend, nginx config
├── data/             processed artifacts (see data/README.md for what is not included)
├── assets/           README images
├── docs/             design-spec.md, DOCKER.md, SETUP_LAB.md
├── docker-compose.yml
└── .env.example
```

## Notebooks

| Notebook | Topic |
|---|---|
| `00_eda_cicids2017` | Exploratory analysis |
| `01_prep_cicids2017_for_graph` | Cleaning, categories, feature selection, port statistics |
| `02_graph_features_adjacency` | Knowledge-graph construction, node features, adjacency matrix |
| `03_graphbert_pretraining` | Self-supervised Graph-BERT pretraining |
| `04_graphbert_finetuning` | Fine-tuning on the 7 categories |
| `05_graphbert_inference_eval` | Inference and evaluation on the test connections |
| `06_baseline_models` | KNN, MLP, GraphSAGE, BERT+MLP+SMOTE, Autoencoder, Random Forest, XGBoost |
| `07_lime_shap_explainability` | LIME, SHAP, agreement and stability checks |
| `08_graph_pruning` | Significance-based graph pruning |
| `09_llm_report_generation` | LLM reports with Groq and Gemini |
| `10_evaluation_ablation_llmjudge` | Ablation, LLM-as-judge, grounding comparison |

Notebooks 09 and 10 read `GROQ_API_KEY` (and `GEMINI_API_KEY` for 09) from Kaggle secrets
or environment variables. Without a key they fall back to mock responses, so their
reports and scores only reproduce with real keys.

## Running the parts

### Notebooks

Run them in order on Kaggle (they read `/kaggle/input` and write `/kaggle/working`). To
run locally, start Jupyter from the repository root, put CICIDS2017 in
`data/raw/cicids2017/`, and see `data/README.md`.

### Dashboard

The backend needs the large artifacts that are not in the repository (`data/README.md`).
With them in `data/processed/`:

```bash
cp .env.example .env          # set GROQ_API_KEY for on-demand LLM reports
docker compose up --build -d  # dashboard on http://localhost, backend on :8000
```

For development without Docker, run `uvicorn main:app --port 8000` from `backend/`
(PyTorch is pinned to the CPU wheel in `backend/Dockerfile`) and `npm install` then
`npm run dev` from `dashboard/`. Real packet capture and the two-VM attack lab are
described in `docs/DOCKER.md` and `docs/SETUP_LAB.md`; only attack machines you own.

## Known limitations

- **One run, one split.** No repeated seeds, no confidence intervals, no significance tests.
  The top three baselines are within about 2 points of each other.
- **Graph-BERT does not win.** It is fourth of seven here, behind GraphSAGE, BERT+MLP+SMOTE
  and a plain MLP.
- **Confusable classes.** DoS, DDoS and Web_Attack are mixed up the most (Web_Attack F1 is
  0.81, the lowest).
- **Weak explanation agreement.** LIME/SHAP agreement (0.40) and LIME stability (0.31) are
  low and were measured on only 7 connections.
- **Pruning loses attacks.** About half of the non-benign connections are dropped with the
  pruned nodes.
- **Small LLM evaluation.** 7 connections, 42 reports, a judge from the same model family
  as one of the generators, and no human evaluation (the paper surveyed security experts;
  this project does not).
- **Unseen ports.** In the live test the model misclassified nmap and sqlmap traffic; the
  slides attribute this to ports that are absent from the training data. The test has
  4 scenarios and no repeated runs.
- **Artifacts are not included.** The dashboard cannot start from a fresh clone: the
  largest files (780 MB and 150 MB adjacency matrices) must be regenerated.
- **Not re-run after the cleanup.** The backend, Docker stack and notebooks were not
  executed again when this repository was reorganised.

## License

Released under the [MIT License](LICENSE). The KLAGE paper and the CICIDS2017 dataset are not included in this repository and keep their own licenses.
