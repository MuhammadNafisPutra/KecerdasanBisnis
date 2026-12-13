# Pipeline Big Data PT FitZone Nusantara

Proyek UAS Kecerdasan Bisnis / Big Data, Muhammad Nafis Putra (2410817210021).

Pipeline end-to-end yang menggabungkan **data internal** (ekspor CSV kebiasaan latihan member)
dan **data eksternal** (WHO Global Health Observatory API) ke dalam Data Lake dan Data Warehouse
PostgreSQL, diorkestrasi dengan Apache Airflow.

## Arsitektur

```
 CSV ekspor member (harian) ─┐
                             ├─> [Ingestion] ─> Data Lake RAW ─> Staging (stg) ─> [Transform + Quality Gate]
 WHO GHO API, JSON (bulanan)─┘     checksum,      file asli +      PostgreSQL         aturan 1-16, etl_reject
                                   retry 3x       manifest.json                              │
                                                                                             v
            Dashboard <── Data Mart (dw.mart_*) <── Data Warehouse (star schema, dw) <── Data Lake CURATED
            Model ML  <──┘                           rekonsiliasi, 1 transaksi            (parquet)
                         Orkestrasi: Airflow DAG  ·  Audit: etl_audit.etl_log / etl_reject
```

| Lapisan | Lokasi | Isi |
|---|---|---|
| Raw zone | `data_lake/raw/source=<sumber>/ingest_date=<tgl>/batch_id=<n>/` | File asli (CSV / JSON API) + `manifest.json`, tidak pernah diubah |
| Staging | schema `stg` | Salinan raw per batch, semua kolom teks |
| Curated zone | `data_lake/curated/<entitas>/batch_id=<n>/data.parquet` | Data bersih setelah transform |
| Data Warehouse | schema `dw` | 7 dimensi, 3 fakta (star schema) |
| Data Mart | `dw.mart_*` | Retensi & pemula, program & pemasaran, benchmark WHO, WHO per negara, evaluasi & prediksi ML |
| Model ML | `data_lake/models/fat_percentage/batch_id=<n>/` | File model champion (`model.joblib`) + `metrics.json` |
| Audit | schema `etl_audit` | Log batch, baris ditolak, ringkasan ETL |

## Struktur folder

```
dags/        DAG Airflow (member harian 02:00 + training model, WHO bulanan tgl 1 03:00)
etl/         kode pipeline: ingest, member, who, ml, audit, lake, notify, run_pipeline
sql/         DDL: peran, schema, audit, staging, dimensi, fakta, seed, mart, hak akses, tabel ML
docker/      skrip inisialisasi PostgreSQL
data/source/ letakkan file CSV member di sini (tidak di-upload ke GitHub bila rahasia)
data_lake/   raw dan curated zone (dibuat oleh pipeline)
scripts/     cek WHO API, backup database
tests/       uji aturan transform dan uji pipeline ke database
```

## Kebutuhan

- Windows 10/11 dengan **Docker Desktop** (WSL2), RAM 8 GB ke atas (diuji untuk 12 GB)
- Python 3.11 (untuk menjalankan tes dan skrip di VS Code; opsional)

Agar Docker tidak memakai seluruh RAM, buat file `C:\Users\<nama>\.wslconfig`:

```ini
[wsl2]
memory=6GB
processors=4
```

lalu jalankan `wsl --shutdown` dan buka ulang Docker Desktop.

## Cara menjalankan

```powershell
# 1. Siapkan konfigurasi dan isi kata sandi
copy .env.example .env
notepad .env

# 2. Letakkan file sumber
#    data\source\gym_members_exercise_tracking.csv

# 3. Build dan jalankan (pertama kali sekitar 5-10 menit)
docker compose build
docker compose up -d
docker compose ps          # tunggu airflow-webserver "healthy"

# 4. Buka Airflow: http://localhost:8090 (login sesuai AIRFLOW_ADMIN_USER / PASSWORD di .env)
#    Aktifkan DAG fitzone_member_daily dan fitzone_who_monthly, lalu klik "Trigger DAG".
```

Saat volume database masih kosong, container PostgreSQL otomatis membuat database `airflow`,
peran (`etl_user`, `bi_analyst`, `dashboard_ro`), schema, tabel, seed, dan data mart.
Bila skrip SQL diubah dan ingin dibuat ulang dari nol: `docker compose down -v` (menghapus isi database lokal).

### Menjalankan tanpa Airflow (terminal VS Code)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
# Di .env (untuk akses dari laptop ke container): DW_HOST=localhost

python -m etl.run_pipeline member          # CSV -> Data Lake -> DWH
python -m etl.run_pipeline who             # WHO API -> Data Lake -> DWH
python -m etl.run_pipeline ml              # latih ulang model prediksi lemak tubuh
python -m etl.run_pipeline status          # 10 batch terakhir
python -m etl.run_pipeline replay member 5 # proses ulang batch 5 dari raw zone
python scripts\cek_who_api.py              # cek jumlah record WHO per indikator
```

## Pemeriksaan hasil (untuk konsultasi / demo)

```powershell
docker exec -it fitzone_postgres psql -U etl_user -d fitzone_dw
```

```sql
-- Log batch: status, jumlah baris, error
SELECT batch_id, source_name, stage, status, rows_read, rows_loaded, rows_rejected, duration_sec
FROM etl_audit.v_ringkasan_etl ORDER BY batch_id DESC;

-- Rekonsiliasi member (harus sama dengan jumlah baris bersih)
SELECT (SELECT COUNT(*) FROM dw.dim_member) AS dim_member,
       (SELECT COUNT(*) FROM dw.fact_workout_session) AS fact_session,
       (SELECT COUNT(*) FROM dw.fact_body_measurement) AS fact_body;

-- Data WHO: jumlah baris dan negara
SELECT COUNT(*) AS baris, COUNT(DISTINCT country_key) AS negara FROM dw.fact_who_benchmark;

-- Benchmark member vs Indonesia (tahun WHO terbaru)
SELECT * FROM dw.mart_benchmark_who ORDER BY who_code, gender;
```

## Machine Learning: prediksi persentase lemak tubuh

Task `train_model` berjalan otomatis di DAG `fitzone_member_daily` setelah `load`
(bisa juga `python -m etl.run_pipeline ml`).

| Langkah | Isi |
|---|---|
| Data latih | Star schema batch member terakhir (sudah lolos aturan ETL), bukan CSV mentah |
| Fitur | umur, tinggi, berat, level pengalaman, durasi sesi, frekuensi/minggu, kalori, air, BPM maks/rata-rata/istirahat, gender, jenis latihan (BMI tidak dipakai) |
| Pembagian | 80% latih / 20% uji, validasi silang 5 lipat pada data latih |
| Model | Baseline **Linear Regression**; kandidat **Random Forest** dan **Gradient Boosting** |
| Champion | MAE validasi silang terkecil |
| Gerbang kualitas | R² uji champion ≥ `ML_MIN_R2` (bawaan 0,3); bila gagal, hasil lama tetap dipakai |
| Output | `dw.ml_model_run` (metrik semua model), `dw.ml_prediction` (prediksi tiap member), view `dw.mart_ml_evaluasi` dan `dw.mart_ml_prediksi_lemak` |

```sql
SELECT model_name, is_champion, test_mae, test_rmse, test_r2, mae_lebih_baik_pct FROM dw.mart_ml_evaluasi;
SELECT status_prediksi, COUNT(*) FROM dw.mart_ml_prediksi_lemak GROUP BY 1;
```

Database lama tidak perlu dibuat ulang: tabel dan view ML dibuat otomatis saat training pertama.

## Evaluasi performa

**Durasi per tahap** dicatat otomatis setiap batch di `etl_audit.etl_stage_log`
(ingest, stage, transform, load, ml_load_data, ml_train, ml_write), juga bila tahap gagal.

```sql
SELECT * FROM etl_audit.v_durasi_tahap ORDER BY batch_id DESC;
```

**Uji skala** 1x / 10x / 100x / 1000x memakai database terpisah agar data demo tidak berubah:

```powershell
# sekali saja: buat database uji
docker compose exec postgres createdb -U db_admin -O etl_user fitzone_bench

# jalankan (di container agar memori bisa diukur); hasil di data\uji_skala\
docker compose exec airflow-scheduler python -m etl.uji_skala
docker compose exec airflow-scheduler python -m etl.uji_skala --skala 1 10 100 --tanpa-ml
```

Data 10x ke atas adalah salinan data asli dengan variasi kecil (data sintetis untuk uji beban).
Akurasi model hanya dinilai pada data asli; pada data salinan terjadi kebocoran latih-uji.
Bila data lebih besar dari `ML_MAX_TRAIN_ROWS` (bawaan 50.000), model dilatih pada sampel acak
dan prediksi tetap dibuat untuk semua member.

## Penanganan kegagalan

| Kejadian | Penanganan |
|---|---|
| File CSV tidak ada / korup / kolom berubah / kosong | Batch FAILED di tahap ingest, DWH tidak berubah |
| File sama dengan batch sukses terakhir (checksum) | Batch SKIPPED, kecuali DAG dijalankan manual dengan parameter `paksa=true` (misalnya untuk melatih ulang model) |
| WHO API timeout / HTTP error / respons kosong / struktur berubah | Retry 3x jeda 5 menit, lalu FAILED; data WHO lama tetap dipakai |
| Baris ditolak > 5% | Quality gate menghentikan batch sebelum load, baris dicatat di `etl_reject` |
| Error saat load / rekonsiliasi tidak cocok | Rollback satu transaksi, DWH tetap berisi batch valid terakhir |
| Pemulihan | `replay` memproses ulang dari raw/curated zone tanpa mengambil ulang sumber |
| Training model gagal / R² di bawah batas | Batch `ml_fat_model` FAILED, data member tetap termuat, prediksi lama tetap dipakai |
| Notifikasi | Email lewat SMTP bila diisi di `.env`; selalu tercatat di log Airflow |

## Pengujian

```powershell
pytest -q                                   # uji aturan transform dan modul ML (tanpa database)

# Uji pipeline ke database KHUSUS UJI (tabel akan dikosongkan!)
$env:FITZONE_TEST_DB="1"; pytest -q tests\test_pipeline_db.py
```

Data uji di `tests/fixtures.py` dibuat acak (bukan data perusahaan).

### Black box testing dashboard

20 skenario dashboard diuji dari sisi pengguna tanpa melihat kode: membuka halaman, memilih filter,
mengisi kalkulator perkiraan lemak tubuh (termasuk isian salah dan di luar batas), dan mematikan database.
Skrip `scripts/uji_blackbox_dashboard.py` menjalankan semuanya otomatis dengan Playwright di Microsoft Edge.

Syarat: Docker Desktop menyala, semua layanan berjalan (`docker compose up -d`), dashboard bisa dibuka di
http://localhost:8501, dan Playwright terpasang (`pip install playwright`).

```powershell
python scripts/uji_blackbox_dashboard.py                 # 20 skenario, database dimatikan sebentar di skenario 20
python scripts/uji_blackbox_dashboard.py --tanpa-db-mati # skenario 1-19 saja
```

Hasil tersimpan di `data/bukti/blackbox_<tanggal_jam>/` (`hasil_blackbox.md`, `hasil_blackbox.csv`, dan
tangkapan layar `bb01`-`bb20`). Hasil 12 Desember 2026: 20 dari 20 skenario berhasil
(`data/bukti/blackbox_20261212_213914/`).

## Backup

```powershell
powershell -ExecutionPolicy Bypass -File scripts\backup_dw.ps1
```

## Sumber data

- Data internal: ekspor CSV kebiasaan latihan member (973 baris, 15 kolom).
- Data eksternal: [WHO Global Health Observatory OData API](https://www.who.int/data/gho/info/gho-odata-api) —
  indikator `NCD_BMI_30A`, `NCD_BMI_25A`, `NCD_BMI_MEAN`, `NCD_PAA` untuk semua negara.

## Dashboard (Streamlit)

Dashboard membaca **hanya data mart** (`dw.mart_*`, `etl_audit.v_ringkasan_etl`, `v_durasi_tahap`) memakai role
baca-saja `dashboard_ro`, sehingga tidak ada akses ke tabel mentah atau staging.

| Halaman | Isi |
|---|---|
| Ringkasan Eksekutif | KPI (jumlah member, lemak tubuh, kalori, frekuensi, % BMI ≥ 30) dan sebaran member |
| Retensi & Pemula | Keteraturan latihan (≥ 3x/minggu) per level, menit latihan per minggu vs batas WHO 150 |
| Program & Pemasaran | Kalori per jam, lama sesi, lemak tubuh dan peminat per jenis latihan |
| Benchmark WHO | Member vs Indonesia (WHO), peringkat Indonesia di antara negara |
| Prediksi Lemak Tubuh (ML) | Baseline vs model lain, model terpilih, aktual vs prediksi, galat, fitur berpengaruh |
| Kualitas Data & ETL | Riwayat proses, status, baris ditolak, durasi per tahap |

Filter: jenis kelamin, jenis latihan, kelompok usia, level pengalaman, kategori BMI. Cache 1 jam
(tombol "Muat ulang data" untuk memaksa muat ulang).

Rancangan awal tata letak halaman dashboard (wireframe) sebelum implementasi:

![Wireframe dashboard](docs/gambar/wireframe_dashboard.png)

```bash
docker compose up -d --build dashboard
# buka http://localhost:8501
```

## Backup dan Disaster Recovery

DAG `fitzone_backup_daily` berjalan **setiap hari pukul 01:00 WIB**, sebelum pipeline member pukul 02:00.

| Aspek | Ketentuan |
|---|---|
| Yang dibackup | Database DWH `fitzone_dw` (pg_dump format custom) + Data Lake raw dan model ML (tar.gz) |
| Lokasi | `./backups/<YYYYMMDD_HHMMSS>/` berisi `fitzone_dw.dump`, `data_lake_raw.tar.gz`, `manifest.json`. Salinan kedua opsional lewat `BACKUP_OFFSITE_DIR` |
| Frekuensi | Harian 01:00 WIB |
| Retensi | Semua backup 7 hari terakhir + 1 backup per minggu selama 4 minggu |
| Verifikasi | Setiap backup langsung di-restore ke database sementara `fitzone_restore_test`. Checksum sha256 dan jumlah baris setiap tabel dibandingkan dengan manifest, lalu database sementara dihapus |
| Pencatatan | `etl_audit.backup_log`, tampil di dashboard halaman Kualitas Data & ETL |
| Pengaman | Backup lama hanya dihapus bila uji restore backup baru LULUS |

Alur `backup_database → backup_data_lake → uji_restore → hapus_backup_lama`

### Prosedur pemulihan (restore)

```bash
# 1. lihat daftar backup
docker compose exec airflow-scheduler python -m etl.backup list
# 2. pulihkan database dan Data Lake raw dari backup yang dipilih (menimpa data, wajib --ya)
docker compose exec airflow-scheduler python -m etl.backup restore --folder 20261114_010000 --ya
# 3. bila ada batch setelah waktu backup, proses ulang dari raw zone (lihat batch di: run_pipeline status)
docker compose exec airflow-scheduler python -m etl.run_pipeline replay member <batch_id>
```

Uji restore manual tanpa menyentuh data produksi: `python -m etl.backup verify`.
