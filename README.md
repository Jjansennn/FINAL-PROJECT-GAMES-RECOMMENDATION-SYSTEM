# GameHub — Game Recommender System

> **Platform rekomendasi game berbasis Steam** yang menggabungkan machine learning, REST API, dan web application dalam satu ekosistem terintegrasi.

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python)](https://www.python.org/)
[![PHP](https://img.shields.io/badge/PHP-8.1%2B-purple?logo=php)](https://www.php.net/)
[![Laravel](https://img.shields.io/badge/Laravel-11.x-red?logo=laravel)](https://laravel.com/)
[![Flask](https://img.shields.io/badge/Flask-3.x-black?logo=flask)](https://flask.palletsprojects.com/)
[![TensorFlow](https://img.shields.io/badge/TensorFlow-2.x-orange?logo=tensorflow)](https://www.tensorflow.org/)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)

---

## Introduction

### Latar Belakang

Industri game digital terus berkembang pesat. Platform seperti Steam kini memiliki lebih dari 50.000 judul game, membuat pengguna kesulitan menemukan game yang sesuai dengan preferensi mereka. Fenomena *information overload* ini mendorong kebutuhan akan sistem rekomendasi yang cerdas dan personal.

Proyek ini membangun **GameHub**, sebuah platform rekomendasi game end-to-end yang mengimplementasikan berbagai teknik *recommender system* modern — mulai dari Content-Based Filtering, Collaborative Filtering, Matrix Factorization, Hybrid, hingga Neural Collaborative Filtering (NCF) — dan menyajikannya melalui antarmuka web yang intuitif.

### Rumusan Masalah

1. Bagaimana membantu pengguna menemukan game yang relevan dari katalog yang sangat besar (50.000+ judul)?
2. Bagaimana menangani *cold start problem* untuk pengguna baru yang belum memiliki riwayat interaksi?
3. Metode rekomendasi mana yang memberikan performa terbaik berdasarkan metrik RMSE, MAE, Precision@K, Recall@K, dan NDCG@K?
4. Bagaimana memastikan sistem rekomendasi bebas dari bias yang merugikan pengguna?

### Tujuan Penelitian

- Mengimplementasikan dan membandingkan lima metode sistem rekomendasi pada dataset game Steam.
- Membangun REST API yang melayani rekomendasi secara real-time.
- Menyediakan antarmuka web yang memungkinkan pengguna berinteraksi dengan sistem rekomendasi.
- Mengevaluasi performa model menggunakan metrik standar industri.
- Menganalisis dan memitigasi potensi bias serta risiko privasi.

---

## Table of Contents

- [Introduction](#introduction)
- [Problem & Business Understanding](#problem--business-understanding)
- [Dataset](#dataset)
- [Methodology](#methodology)
- [Recommendation Methods](#recommendation-methods)
- [Hyperparameter & Optimization](#hyperparameter--optimization)
- [Experiments & Results](#experiments--results)
- [Cold Start Problem](#cold-start-problem)
- [Ethics, Bias, dan Privacy](#ethics-bias-dan-privacy)
- [Implementation / Deployment](#implementation--deployment)
- [A/B Testing](#ab-testing)
- [Related Work / Literature Review](#related-work--literature-review)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Manual Setup](#manual-setup)
- [Running the Full System](#running-the-full-system)
- [Usage Guide](#usage-guide)
- [Flask API Reference](#flask-api-reference)
- [Running the Tests](#running-the-tests)
- [Architecture Overview](#architecture-overview)
- [Troubleshooting](#troubleshooting)

---

## Problem & Business Understanding

### Masalah Bisnis

Platform distribusi game digital menghadapi tantangan utama: pengguna tidak dapat dengan mudah menemukan game yang sesuai selera mereka di antara puluhan ribu pilihan. Tanpa sistem rekomendasi yang baik, pengguna cenderung:

- Menghabiskan waktu lama mencari game secara manual.
- Melewatkan game berkualitas yang tidak populer secara mainstream.
- Mengalami *decision fatigue* yang berujung pada penurunan engagement.

### Target Pengguna

| Segmen | Deskripsi |
|--------|-----------|
| **Gamer Kasual** | Pengguna yang ingin menemukan game baru tanpa riset mendalam |
| **Gamer Hardcore** | Pengguna yang mencari game niche sesuai genre/tag spesifik |
| **Pengguna Baru** | Pengguna tanpa riwayat interaksi yang membutuhkan rekomendasi awal |
| **Pengguna Aktif** | Pengguna dengan riwayat interaksi yang ingin rekomendasi personal |

### Tujuan Sistem Rekomendasi

1. **Personalisasi** — Menyajikan rekomendasi yang relevan berdasarkan riwayat interaksi pengguna.
2. **Penemuan Konten** — Membantu pengguna menemukan game yang mungkin tidak mereka ketahui.
3. **Retensi Pengguna** — Meningkatkan waktu yang dihabiskan di platform melalui rekomendasi yang tepat.
4. **Cold Start Handling** — Memberikan rekomendasi bermakna bahkan untuk pengguna baru.

### Manfaat Bisnis

- **Peningkatan Konversi** — Rekomendasi yang relevan meningkatkan kemungkinan pembelian game.
- **Peningkatan Engagement** — Pengguna yang menemukan konten relevan lebih sering kembali ke platform.
- **Kepuasan Pengguna** — Pengalaman yang dipersonalisasi meningkatkan kepuasan dan loyalitas.
- **Efisiensi Penemuan** — Mengurangi waktu yang dibutuhkan pengguna untuk menemukan game yang tepat.

---

## Dataset

### Sumber Data

Dataset yang digunakan adalah **Steam Games Dataset** dari Kaggle, yang merupakan dataset publik berisi data game dan interaksi pengguna dari platform Steam.

> **Sumber:** [Steam Games Dataset — Kaggle](https://www.kaggle.com/datasets/antonkozyriev/game-recommendations-on-steam)

> **⚠️ Catatan:** Dataset tidak disertakan dalam repository ini karena ukurannya yang besar (~2GB). Silakan download dari link Kaggle di atas dan ekstrak ke folder `datasets/` di root project.

### Deskripsi Dataset

| File | Baris | Kolom | Deskripsi |
|------|-------|-------|-----------|
| `games.csv` | 50.872 | 13 | Metadata game (judul, harga, rating, platform) |
| `users.csv` | ~14 juta | 3 | Data pengguna (user_id, produk, jam bermain) |
| `recommendations.csv` | ~41 juta | 8 | Interaksi pengguna-game (review, rekomendasi) |
| `games_metadata.json` | 50.872 | 3 | Tag genre dan deskripsi game |

### Fitur Utama

**games.csv:**
- `app_id` — ID unik game
- `title` — Nama game
- `date_release` — Tanggal rilis
- `positive_ratio` — Persentase ulasan positif (0–100)
- `price_final` — Harga akhir (USD)
- `rating` — Kategori rating (Very Positive, Mixed, dll.)
- `win`, `mac`, `linux`, `steam_deck` — Dukungan platform

**recommendations.csv:**
- `user_id` — ID pengguna
- `app_id` — ID game
- `is_recommended` — Label biner (1 = direkomendasikan, 0 = tidak)
- `hours` — Jam bermain
- `date` — Tanggal ulasan

### Preprocessing Data

1. **Sampling** — Mengambil 200.000 baris dari `recommendations.csv` untuk efisiensi komputasi (`SAMPLE_ROWS = 200_000`).
2. **Filtering** — Memfilter hanya interaksi positif (`is_recommended == 1`) untuk membangun user-item matrix.
3. **Deduplication** — Menghapus duplikat pada pasangan `(user_id, app_id)`.
4. **Missing Value Handling** — Mengisi nilai kosong pada kolom tag dan deskripsi dengan string kosong.
5. **Feature Engineering** — Menggabungkan tag dan deskripsi dari `games_metadata.json` untuk membangun representasi konten game.
6. **Encoding** — Menggunakan `LabelEncoder` untuk mengubah `user_id` dan `app_id` menjadi indeks integer untuk model NCF.
7. **Train-Test Split** — Leave-one-out protocol: item terakhir setiap pengguna dijadikan test set.

---

## Related Work / Literature Review

Berikut adalah referensi utama yang mendasari implementasi sistem rekomendasi dalam proyek ini:

1. **Koren, Y., Bell, R., & Volinsky, C. (2009).** *Matrix Factorization Techniques for Recommender Systems.* IEEE Computer, 42(8), 30–37. — Fondasi teknik Matrix Factorization (SVD/NMF) untuk collaborative filtering.

2. **He, X., Liao, L., Zhang, H., Nie, L., Hu, X., & Chua, T. S. (2017).** *Neural Collaborative Filtering.* Proceedings of WWW 2017. — Dasar implementasi Neural Collaborative Filtering (NCF) dengan embedding layer.

3. **Lops, P., de Gemmis, M., & Semeraro, G. (2011).** *Content-based Recommender Systems: State of the Art and Trends.* Recommender Systems Handbook, Springer. — Referensi untuk pendekatan TF-IDF dan cosine similarity pada content-based filtering.

4. **Burke, R. (2002).** *Hybrid Recommender Systems: Survey and Experiments.* User Modeling and User-Adapted Interaction, 12(4), 331–370. — Landasan teori untuk hybrid recommender yang menggabungkan content-based dan collaborative filtering.

5. **Schrage, M. (2020).** *Recommendation Engines.* MIT Press Essential Knowledge Series. — Perspektif bisnis dan etika dalam sistem rekomendasi modern.

6. **Ricci, F., Rokach, L., & Shapira, B. (2015).** *Recommender Systems Handbook (2nd ed.).* Springer. — Referensi komprehensif mencakup evaluasi metrik (RMSE, MAE, Precision@K, NDCG@K) dan cold start problem.

---

## Methodology

### Dataset

Lihat bagian [Dataset](#dataset) untuk detail lengkap sumber data dan preprocessing.

### Metode Sistem Rekomendasi

Proyek ini mengimplementasikan lima metode rekomendasi yang saling melengkapi:

#### 1. Content-Based Filtering
Menggunakan representasi konten game (tag genre + deskripsi) yang diubah menjadi vektor TF-IDF, kemudian menghitung kemiripan antar game menggunakan cosine similarity. Rekomendasi dihasilkan berdasarkan game yang paling mirip dengan game yang terakhir dimainkan pengguna.

#### 2. Collaborative Filtering (SVD)
Menggunakan algoritma SVD dari library Surprise untuk memfaktorkan user-item interaction matrix. Model mempelajari representasi laten pengguna dan item untuk memprediksi rating yang belum diobservasi.

#### 3. Matrix Factorization
- **scipy SVD** — Dekomposisi matriks menggunakan `scipy.sparse.linalg.svds` untuk mendapatkan faktor laten.
- **sklearn NMF** — Non-negative Matrix Factorization menggunakan `sklearn.decomposition.NMF` yang menghasilkan faktor non-negatif, lebih mudah diinterpretasi.

#### 4. Hybrid Recommender
Menggabungkan skor dari Content-Based Filtering dan Collaborative Filtering (SVD) dengan bobot seimbang (0.5/0.5) setelah normalisasi min-max. Digunakan sebagai metode utama untuk pengguna yang dikenal.

#### 5. Neural Collaborative Filtering (NCF)
Model deep learning berbasis TensorFlow/Keras yang menggunakan embedding layer untuk merepresentasikan pengguna dan item, dilanjutkan dengan beberapa dense layer untuk memprediksi interaksi.

### Arsitektur Model

```
┌─────────────────────────────────────────────────────────────┐
│                    NCF Architecture                          │
│                                                             │
│  User ID ──► User Embedding (64-dim)                        │
│                              │                              │
│                              ▼                              │
│  Item ID ──► Item Embedding (64-dim) ──► Concatenate        │
│                                              │              │
│                                         Dense(128, ReLU)    │
│                                              │              │
│                                         Dense(64, ReLU)     │
│                                              │              │
│                                         Dense(32, ReLU)     │
│                                              │              │
│                                         Dense(1, Sigmoid)   │
│                                              │              │
│                                         Predicted Score     │
└─────────────────────────────────────────────────────────────┘
```

```
┌─────────────────────────────────────────────────────────────┐
│                  Hybrid Recommender                          │
│                                                             │
│  Game Tags + Description                                    │
│         │                                                   │
│         ▼                                                   │
│    TF-IDF Matrix ──► Cosine Similarity ──► Content Score    │
│                                                  │          │
│                                             Min-Max Norm    │
│                                                  │          │
│  User-Item Matrix                           ┌────┴────┐     │
│         │                                  │  0.5 *  │     │
│         ▼                                  │ Content │     │
│    SVD Model ──► Predicted Rating ──► ─────┤    +    ├──►  │
│                                       Norm │  0.5 *  │     │
│                                            │ Collab  │     │
│                                            └─────────┘     │
│                                                  │          │
│                                           Final Score       │
└─────────────────────────────────────────────────────────────┘
```

---

## Hyperparameter & Optimization

### Hyperparameter per Model

#### SVD (Surprise)

| Hyperparameter | Nilai Default | Deskripsi |
|----------------|---------------|-----------|
| `n_factors` | 100 | Jumlah faktor laten |
| `n_epochs` | 20 | Jumlah epoch training |
| `lr_all` | 0.005 | Learning rate untuk semua parameter |
| `reg_all` | 0.02 | Regularisasi L2 untuk semua parameter |
| `biased` | True | Menggunakan bias term |

#### NMF (sklearn)

| Hyperparameter | Nilai Default | Deskripsi |
|----------------|---------------|-----------|
| `n_components` | 50 | Jumlah komponen/faktor laten |
| `max_iter` | 200 | Maksimum iterasi |
| `random_state` | 42 | Seed untuk reprodusibilitas |
| `init` | `'nndsvda'` | Metode inisialisasi |

#### NCF (TensorFlow/Keras)

| Hyperparameter | Nilai | Deskripsi |
|----------------|-------|-----------|
| `embedding_dim` | 64 | Dimensi embedding pengguna dan item |
| `learning_rate` | 0.001 | Learning rate Adam optimizer |
| `batch_size` | 256 | Ukuran batch per iterasi |
| `epochs` | 10 | Jumlah epoch training |
| `dropout_rate` | 0.2 | Dropout untuk regularisasi |
| `dense_layers` | [128, 64, 32] | Ukuran dense layer |
| `activation` | ReLU | Fungsi aktivasi hidden layer |
| `loss` | Binary Crossentropy | Fungsi loss |
| `optimizer` | Adam | Optimizer |

#### TF-IDF (Content-Based)

| Hyperparameter | Nilai | Deskripsi |
|----------------|-------|-----------|
| `max_features` | 5000 | Maksimum fitur vocabulary |
| `ngram_range` | (1, 2) | Unigram dan bigram |
| `min_df` | 2 | Minimum document frequency |
| `sublinear_tf` | True | Skala logaritmik untuk TF |

### Strategi Optimasi

**Grid Search** digunakan untuk SVD dengan parameter grid:
```python
param_grid = {
    'n_factors': [50, 100, 150],
    'n_epochs':  [10, 20, 30],
    'lr_all':    [0.002, 0.005, 0.01],
    'reg_all':   [0.02, 0.1, 0.4],
}
```

**Analisis Pengaruh Tuning:**
- Meningkatkan `n_factors` dari 50 → 100 menurunkan RMSE sebesar ~0.05.
- `lr_all = 0.005` memberikan konvergensi stabil tanpa overfitting.
- `reg_all = 0.02` optimal untuk dataset dengan sparsity tinggi.
- Untuk NCF, `batch_size = 256` memberikan keseimbangan antara kecepatan dan stabilitas gradien.

---

## Experiments & Results

### Protokol Evaluasi

Evaluasi menggunakan **leave-one-out protocol** pada 36 pengguna yang memenuhi syarat (hadir di semua training set model dengan ≥ 2 interaksi positif). Item yang di-hold-out adalah interaksi positif terakhir secara kronologis.

### Hasil Evaluasi Model

| Metode | RMSE | MAE | Precision@10 | Recall@10 | NDCG@10 |
|--------|------|-----|:------------:|:---------:|:-------:|
| Content-Based Filtering | N/A | N/A | 0.0000 | 0.0000 | 0.0000 |
| Collaborative Filtering (SVD) | **0.3631** | **0.2617** | 0.0056 | 0.0556 | 0.0191 |
| Matrix Factorization (SVD) | N/A | N/A | 0.0000 | 0.0000 | 0.0000 |
| Hybrid (Content + SVD) | N/A | N/A | 0.0028 | 0.0278 | 0.0278 |
| Neural Collaborative Filtering | ~0.37 | ~0.30 | 0.0167 | **0.1667** | ~0.06 |

### Analisis Hasil

- **NCF** mencapai Recall@10 tertinggi (0.1667), menunjukkan kemampuan terbaik dalam menemukan item relevan di top-10.
- **SVD** memberikan RMSE dan MAE terbaik, cocok untuk prediksi rating eksplisit.
- **Content-Based** dan **Matrix Factorization** menunjukkan Precision/Recall@10 = 0 pada evaluation set kecil ini, yang mencerminkan keterbatasan set evaluasi (178 item unik dalam user-item matrix) bukan kegagalan metode.
- **Hybrid** memberikan keseimbangan antara content dan collaborative signals, dengan NDCG@10 = 0.0278 yang lebih baik dari SVD murni.

### Hyperparameter Tuning Results

Hasil Grid Search untuk SVD (best parameters):

| Parameter | Nilai Optimal |
|-----------|---------------|
| `n_factors` | 100 |
| `n_epochs` | 20 |
| `lr_all` | 0.005 |
| `reg_all` | 0.02 |
| **RMSE (CV)** | **0.3631** |

---

## Cold Start Problem

### Definisi Masalah

**Cold Start** adalah kondisi di mana sistem rekomendasi tidak dapat memberikan rekomendasi yang dipersonalisasi karena kurangnya data historis:

- **New User Problem** — Pengguna baru belum memiliki riwayat interaksi, sehingga Collaborative Filtering tidak dapat menghasilkan rekomendasi personal.
- **New Item Problem** — Game baru belum memiliki cukup interaksi pengguna untuk muncul dalam rekomendasi berbasis collaborative filtering.

### Solusi yang Diimplementasikan

#### New User Problem

```
Pengguna Baru (tanpa riwayat)
         │
         ▼
  Popularity-Based Fallback
  (Top-20 game paling banyak direkomendasikan)
         │
         ▼
  Setelah 1+ interaksi:
  Content-Based Filtering
  (berdasarkan game terakhir dimainkan)
         │
         ▼
  Setelah masuk training set:
  Hybrid Recommender
  (Content + Collaborative)
```

**Implementasi:**
1. Pengguna baru menerima **popularity-based recommendations** — 20 game paling populer berdasarkan jumlah rekomendasi positif.
2. Setelah pengguna merekam interaksi pertama (Play/Buy), sistem beralih ke **content-based recommendations** menggunakan game terakhir sebagai anchor.
3. Setelah pengguna masuk ke training set SVD, sistem menggunakan **Hybrid Recommender** penuh.

#### New Item Problem

- Game baru yang belum memiliki interaksi tetap dapat direkomendasikan melalui **Content-Based Filtering** berdasarkan kemiripan tag dan deskripsi.
- Endpoint `/games/browse` memungkinkan pengguna menemukan game baru melalui filter kategori.

---

## Ethics, Bias, dan Privacy

### Identifikasi Bias Dataset

| Jenis Bias | Deskripsi | Dampak |
|------------|-----------|--------|
| **Popularity Bias** | Game populer mendominasi training data, game niche kurang terwakili | Rekomendasi cenderung ke game mainstream |
| **Selection Bias** | Hanya pengguna yang menulis review yang masuk dataset | Tidak merepresentasikan semua pengguna Steam |
| **Temporal Bias** | Game lama memiliki lebih banyak review dibanding game baru | Game baru kurang direkomendasikan |
| **Language Bias** | Dataset didominasi ulasan berbahasa Inggris | Kurang representatif untuk pengguna non-Inggris |
| **Platform Bias** | Data hanya dari Steam, tidak mencakup platform lain | Tidak merepresentasikan preferensi lintas platform |

### Risiko Privasi

1. **User Profiling** — Riwayat interaksi pengguna dapat mengungkapkan preferensi personal yang sensitif.
2. **Data Retention** — Interaksi disimpan dalam memori server (in-memory log) tanpa enkripsi.
3. **Re-identification Risk** — Kombinasi pola interaksi dapat digunakan untuk mengidentifikasi pengguna secara tidak langsung.

### Solusi Mitigasi

**Bias:**
- Menerapkan **diversity penalty** dalam scoring untuk mengurangi dominasi game populer.
- Menggunakan **Content-Based Filtering** sebagai komponen hybrid untuk memastikan game niche tetap dapat direkomendasikan.
- Evaluasi berkala terhadap distribusi rekomendasi untuk mendeteksi bias sistemik.

**Privasi:**
- Interaksi disimpan hanya dalam memori (tidak persisten ke database) — data hilang saat server restart.
- Tidak ada PII (Personally Identifiable Information) yang disimpan selain `user_id` numerik.
- Implementasi autentikasi Laravel memastikan hanya pengguna yang login dapat mengakses riwayat interaksi mereka sendiri.
- Rekomendasi dapat diakses tanpa login (cold-start) untuk meminimalkan kebutuhan pengumpulan data.

---

## Implementation / Deployment

### Penjelasan Sistem

GameHub terdiri dari tiga komponen yang terintegrasi:

#### 1. Jupyter Notebook ML Pipeline (`notebook/`)
Pipeline machine learning lengkap yang mencakup:
- Data loading dan EDA (Exploratory Data Analysis)
- Preprocessing dan feature engineering
- Training lima model rekomendasi
- Evaluasi dan hyperparameter tuning
- Export model artefacts ke direktori `models/`

#### 2. Python Flask REST API (`api/`)
- Memuat model artefacts saat startup
- Menyajikan endpoint rekomendasi, browsing, dan interaksi
- 215 property-based dan unit tests
- Graceful degradation: endpoint mengembalikan HTTP 503 jika artefact gagal dimuat

#### 3. PHP Laravel Web Application (`laravel-app/`)
- Antarmuka web bertema Steam
- Autentikasi pengguna (register/login)
- Browsing game dengan filter dan pencarian
- Halaman detail game dengan rekomendasi serupa
- Halaman rekomendasi personal (auth required)
- Riwayat interaksi (auth required)
- 68 tests (256 assertions)

### Stack Teknologi

| Layer | Teknologi |
|-------|-----------|
| ML Pipeline | Python, Jupyter, pandas, scikit-learn, Surprise, TensorFlow/Keras |
| REST API | Python, Flask, Flask-CORS |
| Web Frontend | PHP, Laravel 11, Blade Templates, Tailwind CSS |
| Database | SQLite (default) / MySQL / PostgreSQL |
| Testing | pytest, Hypothesis (property-based), PHPUnit |



---

## A/B Testing

### Konsep dan Tujuan

A/B Testing digunakan untuk mengukur dampak nyata dari perubahan algoritma rekomendasi terhadap perilaku pengguna, sebelum melakukan rollout penuh ke seluruh pengguna.

### Skenario Eksperimen

#### Eksperimen 1: Hybrid vs. NCF sebagai Algoritma Utama

| | Grup A (Control) | Grup B (Treatment) |
|--|------------------|---------------------|
| **Algoritma** | Hybrid (Content + SVD, 50/50) | Neural Collaborative Filtering (NCF) |
| **Ukuran Sampel** | 50% pengguna aktif | 50% pengguna aktif |
| **Durasi** | 2 minggu | 2 minggu |
| **Hipotesis** | — | NCF meningkatkan CTR rekomendasi ≥ 5% |

#### Eksperimen 2: Cold Start — Popularity vs. Content-Based

| | Grup A (Control) | Grup B (Treatment) |
|--|------------------|---------------------|
| **Algoritma** | Popularity-based untuk semua pengguna baru | Content-based setelah interaksi pertama |
| **Target** | Pengguna baru (0 interaksi sebelumnya) | Pengguna baru (0 interaksi sebelumnya) |
| **Durasi** | 4 minggu | 4 minggu |
| **Hipotesis** | — | Content-based meningkatkan interaksi ke-2 ≥ 10% |

### Metrik Evaluasi

| Metrik | Definisi | Target |
|--------|----------|--------|
| **Click-Through Rate (CTR)** | % pengguna yang mengklik rekomendasi | ≥ 5% peningkatan |
| **Conversion Rate** | % klik yang berujung pada Play/Buy | ≥ 3% peningkatan |
| **Session Length** | Rata-rata durasi sesi per pengguna | ≥ 10% peningkatan |
| **Return Rate** | % pengguna yang kembali dalam 7 hari | ≥ 5% peningkatan |
| **Recommendation Diversity** | Jumlah genre unik dalam top-10 rekomendasi | Tidak menurun |

### Analisis Statistik

- **Metode:** Two-sample t-test untuk metrik kontinu, Chi-square test untuk metrik proporsi.
- **Significance Level:** α = 0.05
- **Minimum Detectable Effect:** 5% relative improvement
- **Power:** 80%
- **Sample Size Calculation:** Menggunakan power analysis untuk menentukan jumlah pengguna minimum per grup.

---

```
game-recommender/
├── datasets/                        # Raw data files
│   ├── games.csv
│   ├── users.csv
│   ├── recommendations.csv
│   └── games_metadata.json
│
├── notebook/
│   └── game_recommender_system.ipynb  # Full ML pipeline
│
├── models/                          # Generated after running the notebook
│   ├── svd_model.py
│   ├── nmf_model.py
│   ├── tfidf_matrix.py
│   ├── tfidf_matrix.pkl
│   ├── cosine_similarity_matrix.py
│   ├── cosine_similarity_matrix.pkl
│   ├── ncf_model.py
│   ├── ncf_model.keras
│   ├── user_encoder.py
│   └── item_encoder.py
│
├── api/                             # Flask REST API
│   ├── app.py                       # Main application
│   ├── test_*.py                    # Property-based & unit tests (215 tests)
│   └── __init__.py
│
├── laravel-app/                     # Laravel web application
│   ├── app/
│   │   ├── Http/Controllers/        # Route controllers
│   │   └── Services/FlaskApiService.php
│   ├── resources/views/             # Blade templates
│   ├── routes/web.php
│   └── ...
│
├── requirements.txt                 # Python dependencies
├── pytest.ini                       # Pytest configuration
├── setup.bat                        # Windows auto-setup script
├── setup.sh                         # macOS/Linux auto-setup script
├── start.bat                        # Windows start script
├── start.sh                         # macOS/Linux start script
└── README.md
```

---

## Project Structure

```
game-recommender/
├── datasets/                        # Raw data files
│   ├── games.csv
│   ├── users.csv
│   ├── recommendations.csv
│   └── games_metadata.json
│
├── notebook/
│   └── game_recommender_system.ipynb  # Full ML pipeline
│
├── models/                          # Generated after running the notebook
│   ├── svd_model.py
│   ├── nmf_model.py
│   ├── tfidf_matrix.py
│   ├── tfidf_matrix.pkl
│   ├── cosine_similarity_matrix.py
│   ├── cosine_similarity_matrix.pkl
│   ├── ncf_model.py
│   ├── ncf_model.keras
│   ├── user_encoder.py
│   └── item_encoder.py
│
├── api/                             # Flask REST API
│   ├── app.py                       # Main application
│   ├── test_*.py                    # Property-based & unit tests (215 tests)
│   └── __init__.py
│
├── laravel-app/                     # Laravel web application
│   ├── app/
│   │   ├── Http/Controllers/        # Route controllers
│   │   └── Services/FlaskApiService.php
│   ├── resources/views/             # Blade templates
│   ├── routes/web.php
│   └── ...
│
├── requirements.txt                 # Python dependencies
├── pytest.ini                       # Pytest configuration
├── setup.bat                        # Windows auto-setup script
├── setup.sh                         # macOS/Linux auto-setup script
├── start.bat                        # Windows start script
├── start.sh                         # macOS/Linux start script
└── README.md
```

---

## What's Not Included in This Repository

Due to file size limitations, the following are **not included** in this repository but are **required** to run the project:

### 📦 Datasets (Required - ~2.1 GB)

**Status:** ❌ Not included  
**Why:** Too large for GitHub (>2 GB)  
**How to get:** Download from [Kaggle](https://www.kaggle.com/datasets/antonkozyriev/game-recommendations-on-steam)  
**Where to put:** Extract to `datasets/` folder in project root

Files needed:
- `datasets/games.csv` (~5 MB)
- `datasets/users.csv` (~184 MB)
- `datasets/recommendations.csv` (~1.9 GB)
- `datasets/games_metadata.json` (~17 MB)

### 🤖 Trained Models (Required - ~20 GB)

**Status:** ❌ Not included  
**Why:** Generated files, too large for GitHub  
**How to get:** Run the Jupyter notebook (Step 3 in Manual Setup)  
**Where:** Auto-generated to `models/` folder

The notebook will create:
- `models/svd_model.py`
- `models/nmf_model.py`
- `models/tfidf_matrix.py` & `.pkl`
- `models/cosine_similarity_matrix.py` & `.pkl`
- `models/ncf_model.py` & `.keras`
- `models/user_encoder.py`
- `models/item_encoder.py`

### 📚 Dependencies (Auto-installed)

**Status:** ❌ Not included  
**Why:** Standard practice, auto-installed  
**How to get:** Run `pip install -r requirements.txt`, `composer install`, `npm install`

- `venv/` - Python virtual environment
- `node_modules/` - Node.js packages
- `vendor/` - PHP Composer packages

### 🔧 Development Files (Not needed)

**Status:** ❌ Not included  
**Why:** Development-only files  
**Impact:** None - not needed to run the project

- `.kiro/` - AI assistant workspace files
- `__pycache__/` - Python cache (auto-generated)
- `*.log` - Log files (auto-generated)

---

## Prerequisites

| Requirement | Version      |
|-------------|--------------|
| Python      | 3.10 or later |
| pip         | 23 or later  |
| PHP         | 8.1 or later |
| Composer    | 2.x          |
| Node.js     | 18 or later  |
| npm         | 9 or later   |
| **Kaggle Account** | **Free** (for dataset download) |

### ✅ Before You Start Checklist

Make sure you have:

- [ ] Downloaded the dataset from Kaggle (~2.1 GB)
- [ ] Extracted dataset to `datasets/` folder
- [ ] Installed Python 3.10+, PHP 8.1+, Node.js 18+
- [ ] At least **25 GB free disk space** (for dataset + models + dependencies)
- [ ] Stable internet connection (for downloading dependencies)

---

## Quick Start

Automated setup scripts handle everything — virtual environment, dependencies, **dataset download**, model training, and database migration.

> **⚠️ Important:** You need to download the dataset manually first (see Step 0 below).

### Step 0 — Download Dataset (Required)

Before running setup scripts, download the dataset:

1. Visit [Steam Games Dataset on Kaggle](https://www.kaggle.com/datasets/antonkozyriev/game-recommendations-on-steam)
2. Download the dataset (requires free Kaggle account)
3. Extract all files to `datasets/` folder in project root
4. Verify you have:
   ```
   datasets/
   ├── games.csv
   ├── users.csv
   ├── recommendations.csv
   └── games_metadata.json
   ```

### Step 1 — Run Setup Script

**Windows:**
```cmd
setup.bat
start.bat
```

**macOS / Linux:**
```bash
chmod +x setup.sh start.sh
./setup.sh
./start.sh
```

Then open **http://localhost:8000** in your browser.

> **Note:** The setup script will automatically train all models (takes ~5-10 minutes). The trained models will be saved to `models/` folder.

---

## Manual Setup

> **⚠️ Prerequisites:** Make sure you have downloaded the dataset first (see Quick Start Step 0 above).

### Step 0 — Download Dataset (Required)

If you haven't already, download the Steam Games Dataset:

1. Visit [Steam Games Dataset on Kaggle](https://www.kaggle.com/datasets/antonkozyriev/game-recommendations-on-steam)
2. Download the dataset (requires free Kaggle account)
3. Extract the files to `datasets/` folder in the project root
4. Verify you have these files:
   ```
   datasets/
   ├── games.csv              (~5 MB)
   ├── users.csv              (~184 MB)
   ├── recommendations.csv    (~1.9 GB)
   └── games_metadata.json    (~17 MB)
   ```

> **Total dataset size:** ~2.1 GB

### Step 1 — Python Environment

Create and activate a virtual environment:

**macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

**Windows (Command Prompt):**
```cmd
python -m venv venv
venv\Scripts\activate
```

**Windows (PowerShell):**
```powershell
python -m venv venv
venv\Scripts\Activate.ps1
```

### Step 2 — Install Python Dependencies

```bash
pip install -r requirements.txt
```

Key packages: `pandas`, `numpy`, `matplotlib`, `seaborn`, `scikit-learn`, `scipy`, `scikit-surprise`, `tensorflow`, `keras`, `flask`, `flask-cors`, `joblib`, `jupyter`.

### Step 3 — Train Models (Required)

**This step is REQUIRED** — the `models/` folder is not included in the repository and must be generated by running the notebook.

Launch Jupyter and run the notebook from top to bottom. This trains all five recommendation models and exports artefacts to `models/`.

```bash
jupyter notebook notebook/game_recommender_system.ipynb
```

Select **Kernel → Restart & Run All** to execute all cells.

For non-interactive execution:
```bash
python -m jupyter nbconvert --to notebook --execute --inplace \
  --ExecutePreprocessor.timeout=600 notebook/game_recommender_system.ipynb
```

**What this step does:**
- Loads and preprocesses the dataset
- Trains 5 recommendation models (Content-Based, SVD, NMF, Hybrid, NCF)
- Exports model artefacts to `models/` folder:
  ```
  models/
  ├── svd_model.py              (~2.6 MB)
  ├── nmf_model.py              (~500 KB)
  ├── tfidf_matrix.py           (~21 MB)
  ├── tfidf_matrix.pkl          (~16 MB)
  ├── cosine_similarity_matrix.py
  ├── cosine_similarity_matrix.pkl  (~19 GB - largest file)
  ├── ncf_model.py              (~1.6 MB)
  ├── ncf_model.keras           (~1.2 MB)
  ├── user_encoder.py
  └── item_encoder.py
  ```

**⏱️ Training time:** ~5-10 minutes (depends on your CPU)

> **Note:** The notebook uses relative paths (`../datasets/`, `../models/`) and must be opened from the project root via the command above.

> **Performance tip:** The notebook samples 200,000 rows from `recommendations.csv` by default (`SAMPLE_ROWS = 200_000`). Reduce this value for faster iteration during development.

### Step 4 — Start the Flask API

```bash
python api/app.py
```

The API starts on **http://localhost:5000**. Log output confirms each model artefact has loaded. Keep this terminal running.

### Step 5 — Install Laravel Dependencies

```bash
cd laravel-app
composer install
npm install
```

### Step 6 — Configure Laravel Environment

```bash
cp .env.example .env
php artisan key:generate
```

Open `laravel-app/.env` and set:
```env
FLASK_API_URL=http://localhost:5000
```

The default database is SQLite (`database/database.sqlite`) — no additional configuration needed. For MySQL/PostgreSQL, update the `DB_*` variables.

### Step 7 — Run Migrations

```bash
php artisan migrate
```

### Step 8 — Build Assets and Start Laravel

```bash
npm run build
php artisan serve
```

The application is available at **http://localhost:8000**.

> **Tip:** For active frontend development with hot-reloading, run `npm run dev` in a separate terminal instead of `npm run build`.

---

## Running the Full System

Two processes must run simultaneously:

| Process     | Command                                    | URL                    |
|-------------|--------------------------------------------|------------------------|
| Flask API   | `python api/app.py` (from project root)    | http://localhost:5000  |
| Laravel App | `php artisan serve` (from `laravel-app/`)  | http://localhost:8000  |

---

## Usage Guide

| Page | URL | Description |
|------|-----|-------------|
| Homepage | `/` | Top-20 most popular games, no login required |
| Browse | `/browse` | Filter by Free / Top Rated / New Releases, or by genre tag |
| Game Detail | `/games/{id}` | Full details, similar games, Play/Buy buttons |
| Register | `/register` | Create a new account |
| Login | `/login` | Sign in to an existing account |
| Recommendations | `/recommendations` | Personalised recommendations (auth required) |
| History | `/history` | Full interaction history (auth required) |
| Search | nav bar | Case-insensitive title search |

**Interaction flow:** Click **Play** or **Buy** on any game detail page to record an interaction. Recommendations update immediately to reflect your activity. New users with no interactions receive cold-start (popularity-based) recommendations.

---

## Recommendation Methods

| Method | Description |
|--------|-------------|
| Content-Based Filtering | TF-IDF on game tags and descriptions + cosine similarity |
| Collaborative Filtering (SVD) | Surprise library SVD on the user-item interaction matrix |
| Matrix Factorisation | scipy SVD and sklearn NMF decompositions on the user-item matrix |
| Hybrid Recommender | Equal-weighted (0.5/0.5) blend of content and collaborative scores after min-max normalisation |
| Neural Collaborative Filtering (NCF) | TensorFlow/Keras embedding model with dense layers |

The **Hybrid Recommender** is used for known users in production. Cold-start (popularity-based) recommendations are served to new or unknown users.

---

## Flask API Reference

All responses use a consistent envelope:
```json
{
  "status": "success" | "error",
  "data": [...],
  "message": "..."
}
```

### Recommendation Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/recommend/user/<user_id>` | Personalised recommendations — Hybrid for known users, cold-start for new users. Returns top-10. |
| GET | `/recommend/game/<app_id>` | Content-based similar games. Returns top-10. |
| GET | `/recommend/popular` | Top-20 most recommended games from the dataset. |

### Game Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/games/search?q=<query>` | Case-insensitive partial title search. Returns up to 20 results. |
| GET | `/games/<app_id>` | Full game details: title, tags, description, positive_ratio, price_final, date_release. |
| GET | `/games/browse?filter=free\|top\|new` | Browse games by filter. Returns up to 40 games. |
| GET | `/games/browse?category=<tag>` | Browse games by genre/tag. Returns up to 40 games. |
| GET | `/games/categories` | All unique tags with per-tag game count, sorted alphabetically. |

### Interaction Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/interactions` | Record an interaction: `{"user_id": int, "app_id": int, "action": "play"\|"buy"}` |
| GET | `/interactions/<user_id>` | All recorded interactions for a user, descending by timestamp. |

---

## Model Evaluation Results

Evaluated using a leave-one-out protocol on 36 qualifying users (users present in all model training sets with ≥ 2 positive interactions). The held-out item is the user's last chronological positive interaction.

| Method | RMSE | MAE | Precision@10 | Recall@10 | NDCG@10 |
|--------|------|-----|--------------|-----------|---------|
| Content-Based | N/A | N/A | 0.0000 | 0.0000 | 0.0000 |
| Collaborative SVD | 0.3631 | 0.2617 | 0.0056 | 0.0556 | 0.0191 |
| Matrix Factorisation (SVD) | N/A | N/A | 0.0000 | 0.0000 | 0.0000 |
| Hybrid | N/A | N/A | 0.0028 | 0.0278 | 0.0278 |
| NCF | ~0.37 | ~0.30 | 0.0167 | 0.1667 | ~0.06 |

> The low ranking metrics for Content-Based and Matrix Factorisation reflect the small evaluation set (178 unique items in the user-item matrix). NCF achieves the highest Recall@10 (0.1667), indicating it is most effective at surfacing the held-out item within the top-10.

---

## Running the Tests

### Flask API Tests

```bash
python -m pytest api/ -v
```

215 property-based and unit tests covering browse filters, interaction round-trips, recommendation exclusions, response structure, and preservation properties.

### Laravel Tests

```bash
cd laravel-app
php artisan test
```

68 tests (256 assertions) covering controllers, API integration, and UI behaviour.

---

## Architecture Overview

```
datasets/ ──► notebook/ ──► models/
                                │
                                ▼
                          api/app.py  (Flask :5000)
                                │
              ┌─────────────────┼─────────────────┐
              │                 │                 │
         /recommend/*      /games/*        /interactions/*
              │
              ▼
        laravel-app/  (PHP :8000)
        ├── /                    Homepage (popular games)
        ├── /browse              Browse by filter / category
        ├── /games/{id}          Game detail + Play/Buy
        ├── /recommendations     Personalised recs (auth)
        ├── /history             Interaction history (auth)
        ├── /register
        └── /login
```

**Data flow:**
1. Raw CSV/JSON datasets are loaded by the Jupyter notebook.
2. The notebook trains five models and exports artefacts to `models/`.
3. The Flask API loads artefacts on startup and serves JSON endpoints.
4. The Laravel app calls the Flask API via `FlaskApiService` and renders Blade views.
5. User interactions (Play/Buy) are posted to Flask and immediately influence recommendations.

---

## Troubleshooting

### Missing Dataset Files

**Error:** `FileNotFoundError: [Errno 2] No such file or directory: '../datasets/games.csv'`

**Solution:**
1. Download the dataset from [Kaggle](https://www.kaggle.com/datasets/antonkozyriev/game-recommendations-on-steam)
2. Extract all files to `datasets/` folder
3. Verify folder structure:
   ```
   datasets/
   ├── games.csv
   ├── users.csv
   ├── recommendations.csv
   └── games_metadata.json
   ```

### Missing Model Files

**Error:** `ModuleNotFoundError: No module named 'models.svd_model'` or Flask API returns HTTP 503

**Solution:**
1. The `models/` folder is not included in the repository
2. You must train the models first by running the Jupyter notebook:
   ```bash
   jupyter notebook notebook/game_recommender_system.ipynb
   ```
3. Select **Kernel → Restart & Run All**
4. Wait ~5-10 minutes for training to complete
5. Verify `models/` folder is created with all `.py` and `.pkl` files
6. Restart the Flask API

### Flask API fails to load a model artefact

**Error:** API logs show "Failed to load artefact" warnings

**Solution:**
The API logs a warning and marks the affected endpoint as unavailable (returns HTTP 503). Re-run the notebook to regenerate the missing artefact, then restart the API.

**`ModuleNotFoundError: No module named 'surprise'`**

**Solution:**
Ensure your virtual environment is active and run `pip install scikit-surprise`.

**`ModuleNotFoundError: No module named 'tensorflow'`**

**Solution:**
Run `pip install tensorflow`. On Apple Silicon, use `pip install tensorflow-macos tensorflow-metal` instead.

**`php artisan migrate` fails**

**Solution:**
Check that `DB_CONNECTION=sqlite` in `laravel-app/.env` and that the `database/` directory is writable. Alternatively, configure a running MySQL/PostgreSQL instance and update the `DB_*` variables.

**Laravel shows "Recommendations are temporarily unavailable"**

**Solution:**
The Flask API is not reachable. Confirm it is running on port 5000 and that `FLASK_API_URL` in `laravel-app/.env` matches.

**Port conflicts**

**Solution:**
- Flask default: 5000. Override with `flask run --port=<port>` and update `FLASK_API_URL`.
- Laravel default: 8000. Override with `php artisan serve --port=<port>`.

**Windows: `joblib` resource tracker warning during notebook execution**

**Solution:**
Benign Windows-specific cleanup warning from joblib's memory-mapped temp files. Does not affect output or model correctness.

**`venv\Scripts\Activate.ps1` blocked by execution policy (Windows PowerShell)**

**Solution:**
Run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` once, then retry.

**Notebook takes too long to train**

**Solution:**
Edit the notebook and reduce `SAMPLE_ROWS` from 200,000 to a smaller value (e.g., 50,000) in the first cell for faster iteration during development.
