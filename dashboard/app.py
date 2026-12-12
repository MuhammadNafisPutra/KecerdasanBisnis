"""Dashboard BI PT FitZone Nusantara. Membaca hanya data mart di PostgreSQL (role dashboard_ro).

Dirancang agar mudah dibaca orang awam:
- tiap halaman dibuka dengan pertanyaan bisnis yang dijawab halaman itu;
- kartu angka utama disertai penjelasan singkat dalam bahasa sehari-hari;
- tiap grafik diikuti temuan dan rekomendasi yang angkanya dihitung
  otomatis dari data, sehingga tetap benar saat filter diubah atau data diperbarui;
- keterangan cara membaca grafik ditulis langsung pada subjudul grafik.

Identitas visual mengikuti logo FitZone: tinta #16181d, kertas #f4f3ef, aksen oranye #e4572e.
Warna kategori urutan tetap yang lolos uji buta warna (oranye, biru, aqua);
satu hal yang disorot diberi warna, sisanya abu-abu; selisih kecil memakai dot plot.
"""
import json
import os

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from pathlib import Path

from PIL import Image

import db

LOGO = Path(__file__).parent / "assets" / "logo.png"

st.set_page_config(page_title="FitZone BI", page_icon=Image.open(LOGO) if LOGO.exists() else None,
                   layout="wide")

# ---------------------------------------------------------------- palet
BIRU = "#2a78d6"
TINTA = "#16181d"     # warna gelap logo
KERTAS = "#f4f3ef"    # warna terang logo
ORANYE = "#e4572e"    # oranye logo
AQUA = "#1baf7a"
KUNING = "#eda100"
MERAH_MUDA = "#e87ba4"
ABU = "#c3c2b7"
ABU_TUA = "#8a8984"
TEKS = "#0b0b0b"
TEKS2 = "#52514e"
GRID = "#ebeae6"
SURFACE = "rgba(0,0,0,0)"   # transparan: grafik menyatu dengan latar halaman

HALAMAN = [
    "Ringkasan Eksekutif",
    "Retensi & Pemula",
    "Program & Pemasaran",
    "Benchmark WHO",
    "Prediksi Lemak Tubuh (ML)",
    "Kualitas Data & ETL",
]
FILTER_KOLOM = {
    "Jenis kelamin": "gender",
    "Jenis latihan": "workout_type",
    "Kelompok usia": "age_group",
    "Level pengalaman": "experience_name",
    "Kategori BMI": "bmi_category",
}
URUT_LEVEL = ["Pemula", "Menengah", "Mahir"]
URUT_DURASI = ["< 1 jam", "1 - 1,5 jam", "> 1,5 jam"]
URUT_BMI = ["Underweight", "Normal", "Overweight", "Obese"]
BMI_ID = {"Underweight": "Kurus", "Normal": "Normal", "Overweight": "Gemuk", "Obese": "Obesitas"}
GENDER_ID = {"Male": "Laki-laki", "Female": "Perempuan", "Both sexes": "Semua"}

st.markdown(
    """
    <style>
      .block-container {padding-top: 3.2rem;}
      .judul h1 {font-size: 1.6rem; margin: 0 0 2px 0; padding: 0; color: #0b0b0b;}
      .judul .tanya {font-size: 0.95rem; color: #0b0b0b; margin: 0 0 4px 0;}
      .judul .ket {font-size: 0.85rem; color: #52514e; margin: 0 0 4px 0; max-width: 980px;}
      .kpi-grid {display: grid; gap: 10px; margin: 16px 0 18px 0;}
      .kpi {background: #fff; border: 1px solid #e3e2dd; border-radius: 8px; padding: 10px 14px;}
      .kpi .lab {font-size: 0.8rem; color: #52514e;}
      .kpi .val {font-size: 1.45rem; font-weight: 600; color: #0b0b0b; margin: 2px 0;}
      .kpi .sub {font-size: 0.76rem; color: #6b6a66; line-height: 1.3;}
      .temuan {border: 1px solid #e3e2dd; border-radius: 8px; padding: 12px 18px; background: #fff;
               margin-bottom: 8px;}
      .temuan ol {margin: 0; padding-left: 18px;}
      .temuan li {font-size: 0.9rem; color: #1f1f1e; line-height: 1.5; margin: 3px 0;}
      .kotak {font-size: 0.9rem; line-height: 1.6; color: #2b2b29; margin: 4px 0 10px 0; padding: 8px 12px;
              border-left: 3px solid #8a8984; border-radius: 4px; background: #fbfaf8;}
      .kotak.artinya {border-left-color: #2a78d6;}
      .kotak.saran {border-left-color: #1baf7a;}
      .kotak.awas {border-left-color: #e4572e; background: #fdf1ed;}
      .kotak.intinya {border-left-color: #16181d; background: #ffffff; font-size: 0.95rem;}
      .merek {display: flex; align-items: center; gap: 12px; margin: -8px 0 18px 0;}
      .merek img {width: 52px; height: 52px; border-radius: 6px;}
      .merek .nama {font-size: 1.25rem; font-weight: 700; letter-spacing: 0.02em; color: #f4f3ef;}
      .merek .sub {font-size: 0.78rem; color: #a9a7a0; letter-spacing: 0.04em;}
      .judul {margin-bottom: 6px;}
      .kpi .val {color: #16181d;}
      .bagian {font-size: 1.05rem; font-weight: 600; margin: 22px 0 8px 0; color: #0b0b0b;}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------- format angka Indonesia
def n(v, d=0) -> str:
    """Angka format Indonesia: titik pemisah ribuan, koma desimal."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "-"
    s = f"{v:,.{d}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def pct(v, d=1) -> str:
    return f"{n(v, d)}%"


# ---------------------------------------------------------------- komponen teks
def hero(judul, pertanyaan, ket=""):
    st.markdown(f"<div class='judul'><h1>{judul}</h1><p class='tanya'>Halaman ini menjawab: {pertanyaan}</p>"
                f"<p class='ket'>{ket}</p></div>", unsafe_allow_html=True)


def kpi(kartu: list):
    """kartu: list of (ikon, label, nilai, penjelasan, warna); ikon dan warna tidak dipakai."""
    isi = "".join(f"<div class='kpi'><div class='lab'>{lab}</div><div class='val'>{val}</div>"
                  f"<div class='sub'>{sub}</div></div>" for _, lab, val, sub, _ in kartu)
    st.markdown(f"<div class='kpi-grid' style='grid-template-columns:repeat({len(kartu)},1fr)'>{isi}</div>",
                unsafe_allow_html=True)


def temuan(daftar: list):
    """daftar: list of (judul, isi, warna)."""
    isi = "".join(f"<li><b>{jdl}.</b> {teks}</li>" for jdl, teks, _ in daftar)
    st.markdown(f"<div class='temuan'><ol>{isi}</ol></div>", unsafe_allow_html=True)


def kotak(jenis, teks):
    label = {"artinya": "Artinya", "saran": "Saran", "awas": "Perhatian", "info": "Keterangan",
             "intinya": "Intinya"}[jenis]
    st.markdown(f"<div class='kotak {jenis}'><b>{label}:</b> {teks}</div>", unsafe_allow_html=True)


def bagian(teks):
    st.markdown(f"<div class='bagian'>{teks}</div>", unsafe_allow_html=True)


# ---------------------------------------------------------------- model untuk form prediksi
MODEL_DIR = Path(os.getenv("MODEL_DIR", "/models")) / "fat_percentage"
NILAI_DEFAULT = Path(__file__).parent / "assets" / "nilai_default_prediksi.json"
LEVEL_KODE = {"Pemula": 1, "Menengah": 2, "Mahir": 3}


@st.cache_resource(show_spinner=False)
def muat_model():
    """Model terpilih dari batch terbaru di Data Lake (data_lake/models, di-mount baca-saja)."""
    folder = [f for f in MODEL_DIR.glob("batch_id=*") if (f / "model.joblib").exists()]
    if not folder:
        return None, None, None
    terbaru = max(folder, key=lambda f: int(f.name.split("=")[1]))
    import joblib
    meta = json.loads((terbaru / "metrics.json").read_text(encoding="utf-8"))
    return joblib.load(terbaru / "model.joblib"), meta, int(terbaru.name.split("=")[1])


def kategori_bmi(bmi: float) -> str:
    """Sama dengan aturan transform di etl/member.py."""
    if bmi < 18.5:
        return "Underweight"
    if bmi < 25.0:
        return "Normal"
    if bmi < 30.0:
        return "Overweight"
    return "Obese"


def form_prediksi(mae: float, program: pd.DataFrame | None = None):
    """Kalkulator: 6 input, fitur lain diisi median member dengan jenis kelamin dan level yang sama."""
    model, meta, batch = muat_model()
    if model is None or not NILAI_DEFAULT.exists():
        st.info("Kalkulator belum bisa dipakai karena hasil pelatihan belum tersedia. Minta tim IT menjalankan "
                "tugas train_model di Airflow.")
        return
    acuan = json.loads(NILAI_DEFAULT.read_text(encoding="utf-8"))
    rg = acuan["rentang"]
    with st.form("form_prediksi"):
        a, b, c = st.columns(3)
        gender = a.selectbox("Jenis kelamin", ["Male", "Female"], format_func=lambda g: GENDER_ID[g])
        level = b.selectbox("Level pengalaman", list(LEVEL_KODE))
        durasi = c.number_input("Lama sesi latihan (jam)", *rg["session_duration_hours"], value=1.25, step=0.05,
                                format="%.2f")
        d, e, f = st.columns(3)
        usia = d.number_input("Usia (tahun)", *map(int, rg["age"]), value=30, step=1)
        berat = e.number_input("Berat badan (kg)", *rg["weight_kg"], value=70.0, step=0.5, format="%.1f")
        tinggi = f.number_input("Tinggi badan (m)", *rg["height_m"], value=1.70, step=0.01, format="%.2f")
        g = acuan["grup"][f"{gender}|{LEVEL_KODE[level]}"]
        with st.expander("Isian lanjutan (opsional)"):
            st.caption("Bila tidak diubah, nilai di bawah diisi otomatis dengan nilai tengah member yang jenis "
                       "kelamin dan levelnya sama. Kosongkan kolom lemak hasil ukur bila tidak ada.")
            h, i, j = st.columns(3)
            frek = h.number_input("Frekuensi latihan (hari/minggu)", *map(int, rg["workout_frequency_days_week"]),
                                  value=None, step=1, placeholder=f"{n(g['workout_frequency_days_week'])} (otomatis)")
            air = i.number_input("Asupan air (liter/hari)", *rg["water_intake_liters"], value=None, step=0.1,
                                 format="%.1f", placeholder=f"{n(g['water_intake_liters'], 1)} (otomatis)")
            jenis = j.selectbox("Jenis latihan", acuan["jenis_latihan"], index=None,
                                placeholder=f"{g['workout_type']} (otomatis)")
            k, m, o = st.columns(3)
            maks = k.number_input("Detak jantung maks (BPM)", *map(int, rg["max_bpm"]), value=None, step=1,
                                  placeholder=f"{n(g['max_bpm'])} (otomatis)")
            rata = m.number_input("Detak jantung rata-rata (BPM)", *map(int, rg["avg_bpm"]), value=None, step=1,
                                  placeholder=f"{n(g['avg_bpm'])} (otomatis)")
            istirahat = o.number_input("Detak jantung istirahat (BPM)", *map(int, rg["resting_bpm"]), value=None,
                                       step=1, placeholder=f"{n(g['resting_bpm'])} (otomatis)")
            p, q, _ = st.columns(3)
            kalori = p.number_input("Kalori per sesi (kkal)", *map(int, rg["calories_burned"]), value=None,
                                    step=10, placeholder="otomatis")
            aktual = q.number_input("Lemak tubuh hasil ukur (%)", *rg["fat_percentage"], value=None, step=0.1,
                                    format="%.1f", placeholder="tidak diisi")
        hitung = st.form_submit_button("Hitung perkiraan", type="primary")
    if not hitung:
        st.caption("Isi data member lalu tekan Hitung perkiraan.")
        return
    if maks is not None and rata is not None and rata > maks:
        st.error("Detak jantung rata-rata tidak boleh lebih tinggi dari detak jantung maksimal.")
        return
    kalori_isi = kalori if kalori is not None else min(max(durasi * g["kkal_per_jam"], rg["calories_burned"][0]),
                                                       rg["calories_burned"][1])
    baris = pd.DataFrame([{
        "age": usia, "height_m": tinggi, "weight_kg": berat, "experience_level": LEVEL_KODE[level],
        "session_duration_hours": durasi,
        "workout_frequency_days_week": frek if frek is not None else g["workout_frequency_days_week"],
        "calories_burned": kalori_isi,
        "water_intake_liters": air if air is not None else g["water_intake_liters"],
        "max_bpm": maks if maks is not None else g["max_bpm"],
        "avg_bpm": rata if rata is not None else g["avg_bpm"],
        "resting_bpm": istirahat if istirahat is not None else g["resting_bpm"],
        "gender": gender, "workout_type": jenis if jenis is not None else g["workout_type"],
    }])[meta["features"]]
    prediksi = float(model.predict(baris)[0])
    bmi = berat / tinggi ** 2
    kartu = [
        ("", "Perkiraan lemak tubuh", pct(prediksi, 1),
         f"kemungkinan {pct(prediksi - mae, 1)} sampai {pct(prediksi + mae, 1)}", BIRU),
        ("", "BMI", n(bmi, 1), f"kategori {kategori_bmi(bmi)}", AQUA),
    ]
    if aktual is not None:
        selisih = aktual - prediksi
        status = ("Di atas perkiraan" if selisih >= 3 else "Di bawah perkiraan" if selisih <= -3
                  else "Sesuai perkiraan")
        kartu.append(("", "Status hasil ukur", status, f"selisih {n(selisih, 1).replace('-', '−')} poin "
                                                       f"(aktual {pct(aktual, 1)})", ORANYE))
    kpi(kartu)
    kotak("info", f"Dengan data yang diisi, lemak tubuh member ini diperkirakan sekitar {pct(prediksi, 1)}, "
                  f"kemungkinan berada di antara {pct(prediksi - mae, 1)} dan {pct(prediksi + mae, 1)}. Angka ini "
                  "adalah perkiraan, bukan hasil pengukuran. Untuk angka pasti, ukur dengan alat ukur komposisi "
                  "tubuh. Kolom yang tidak diisi dianggap sama dengan kebiasaan member lain yang jenis kelamin dan "
                  "levelnya sama.")
    if aktual is not None and aktual - prediksi >= 3:
        kotak("saran", "Lemak tubuh hasil ukur lebih dari 3 poin di atas perkiraan untuk kebiasaan latihan "
                       "seperti ini. Member perlu konsultasi dengan trainer, misalnya tentang pola makan dan "
                       "teknik latihan.")
    elif durasi <= 1.5 and program is not None and {"duration_group", "fat_percentage"} <= set(program.columns):
        lemak = program.groupby("duration_group").fat_percentage.mean()
        if "> 1,5 jam" in lemak and "1 - 1,5 jam" in lemak:
            kotak("saran", f"Member FitZone yang berlatih lebih dari 1,5 jam per sesi rata-rata memiliki lemak "
                           f"tubuh {pct(lemak['> 1,5 jam'], 1)}, sedangkan yang berlatih 1 sampai 1,5 jam "
                           f"rata-rata {pct(lemak['1 - 1,5 jam'], 1)}. Coba ubah lama sesi latihan di atas untuk "
                           "melihat pengaruhnya.")


# ---------------------------------------------------------------- bantu grafik
def _gaya(fig, judul, sub=None, xlabel="", ylabel="", tinggi=360, legend=False):
    teks = f"<b>{judul}</b>"
    if sub:
        teks += f"<br><span style='font-size:12px;color:{TEKS2}'>{sub}</span>"
    fig.update_layout(
        title=dict(text=teks, x=0, xanchor="left", font=dict(size=15, color=TEKS)),
        height=tinggi, margin=dict(l=80, r=30, t=80 if sub else 55, b=60),
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE, separators=",.",
        font=dict(family="Inter, Segoe UI, sans-serif", size=12, color=TEKS2),
        showlegend=legend, hovermode="closest", bargap=0.35,
        hoverlabel=dict(bgcolor="white", font_size=13, bordercolor=GRID),
        legend=dict(orientation="h", y=-0.34 if xlabel else -0.18, yanchor="top", x=0,
                    font=dict(color=TEKS2)),
    )
    fig.update_xaxes(title=xlabel, showgrid=False, linecolor=GRID, tickfont=dict(color=TEKS2),
                     zeroline=False, automargin=True)
    fig.update_yaxes(title=ylabel, gridcolor=GRID, linecolor=GRID, tickfont=dict(color=TEKS2),
                     zeroline=False, automargin=True)
    try:
        fig.update_layout(barcornerradius=4)
    except ValueError:  # plotly lama
        pass
    return fig


def tampil(fig):
    st.plotly_chart(fig, config={"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"]})


def batang(series, judul, sub=None, sorot=None, warna=None, des=0, satuan="", ylabel="",
           horizontal=False, urut=None, tinggi=340, warna_per=None, label=None, hover_satuan=None):
    """Batang. `sorot` = kunci yang diberi warna (sisanya abu-abu); `warna_per` = warna per kunci;
    `label` = teks di atas batang (default: nilai + satuan)."""
    s = series.copy()
    if urut is not None:
        s = s.reindex([u for u in urut if u in s.index])
    x = [str(i) for i in s.index]
    y = [float(v) for v in s.values]
    if warna_per:
        warna_bar = [warna_per.get(k, ABU) for k in x]
    elif sorot is None:
        warna_bar = [warna or TINTA] * len(x)
    else:
        sorot = set(sorot) if isinstance(sorot, (list, tuple, set)) else {sorot}
        warna_bar = [(warna or ORANYE) if k in sorot else ABU for k in x]
    teks = label if label is not None else [f"{n(v, des)}{satuan}" for v in y]
    hs = hover_satuan if hover_satuan is not None else satuan
    if horizontal:
        fig = go.Figure(go.Bar(y=x, x=y, orientation="h", marker_color=warna_bar, text=teks,
                               textposition="outside", cliponaxis=False,
                               hovertemplate="<b>%{y}</b><br>%{x:,." + str(des) + "f}" + hs + "<extra></extra>"))
        fig.update_yaxes(autorange="reversed", showgrid=False)
        fig.update_xaxes(showgrid=True, gridcolor=GRID, showticklabels=False, range=[0, max(y) * 1.22])
    else:
        fig = go.Figure(go.Bar(x=x, y=y, marker_color=warna_bar, text=teks, textposition="outside",
                               cliponaxis=False,
                               hovertemplate="<b>%{x}</b><br>%{y:,." + str(des) + "f}" + hs + "<extra></extra>"))
        fig.update_yaxes(range=[0, max(y) * 1.2] if y else None)
    fig.update_traces(textfont=dict(color=TEKS, size=13))
    return _gaya(fig, judul, sub, ylabel=ylabel, tinggi=tinggi)


def dot_plot(series, judul, satuan="", des=0, tinggi=320):
    """Cleveland dot plot dengan sumbu diperbesar dan garis rata-rata, untuk nilai yang berdekatan."""
    s = series.astype(float).sort_values()
    rata = float(s.mean())
    lo, hi = float(s.min()), float(s.max())
    pad = max((hi - lo) * 0.6, abs(rata) * 0.01, 0.5)
    fig = go.Figure()
    for k, v in s.items():
        fig.add_trace(go.Scatter(x=[rata, v], y=[k, k], mode="lines", line=dict(color=ABU, width=3),
                                 hoverinfo="skip"))
    warna = [ORANYE if v == hi else (AQUA if v == lo else TINTA) for v in s.values]
    teks = [f"{n(v, des)}{satuan} ({'+' if v >= rata else '−'}{n(abs(v - rata), des)})" for v in s.values]
    fig.add_trace(go.Scatter(
        x=s.values, y=list(s.index), mode="markers+text",
        marker=dict(size=15, color=warna, line=dict(color="white", width=2)), text=teks,
        textposition=["middle left" if v < rata else "middle right" for v in s.values],
        textfont=dict(color=TEKS, size=12), cliponaxis=False,
        hovertemplate="<b>%{y}</b><br>%{x:,." + str(des) + "f}" + satuan + "<extra></extra>"))
    fig.add_vline(x=rata, line_dash="dot", line_color=ABU_TUA,
                  annotation_text=f"rata-rata {n(rata, des)}{satuan}", annotation_position="top",
                  annotation_font=dict(color=TEKS2, size=11))
    fig.update_xaxes(range=[lo - pad * 2.4, hi + pad * 2.4], showgrid=True, gridcolor=GRID)
    fig.update_yaxes(showgrid=False)
    sub = (f"Selisih tertinggi dan terendah {n(hi - lo, des)}{satuan} "
           f"({pct(100 * (hi - lo) / rata)} dari rata-rata)")
    return _gaya(fig, judul, sub, tinggi=tinggi)


def garis(x, y, judul, sub=None, satuan="", des=1, xlabel="", ylabel="", tinggi=340):
    fig = go.Figure(go.Scatter(
        x=x, y=y, mode="lines+markers+text", line=dict(color=TINTA, width=3),
        marker=dict(size=11, color=ORANYE, line=dict(color="white", width=2)),
        fill="tozeroy", fillcolor="rgba(22,24,30,0.05)",
        text=[f"{n(v, des)}{satuan}" for v in y], textposition="top center",
        textfont=dict(color=TEKS, size=13), cliponaxis=False,
        hovertemplate="<b>%{x}</b><br>%{y:,." + str(des) + "f}" + satuan + "<extra></extra>"))
    lo, hi = min(y), max(y)
    fig.update_yaxes(range=[max(0, lo - (hi - lo) * 0.6), hi + (hi - lo) * 0.35])
    fig.update_xaxes(range=[-0.35, len(x) - 0.65])
    if len(y) >= 2 and y[0]:
        beda = y[-1] - y[0]
        arah = "turun" if beda < 0 else "naik"
        fig.add_annotation(x=1, y=1.0 if beda < 0 else 0.02, xref="paper", yref="paper", xanchor="right",
                           yanchor="top" if beda < 0 else "bottom",
                           showarrow=False, align="right",
                           text=f"{x[0]} → {x[-1]}<br>" + f"<b>{arah} {n(abs(beda), des)} poin</b><br>({pct(100 * abs(beda) / y[0], 0)})",
                           font=dict(color=ORANYE, size=12), bgcolor="rgba(0,0,0,0)", borderpad=4)
    return _gaya(fig, judul, sub, xlabel=xlabel, ylabel=ylabel, tinggi=tinggi)


def terapkan_filter(df: pd.DataFrame, pilihan: dict) -> pd.DataFrame:
    for kolom, nilai in pilihan.items():
        if nilai and kolom in df.columns:
            df = df[df[kolom].isin(nilai)]
    return df


# ---------------------------------------------------------------- sidebar & data
ok, pesan = db.tersedia()
if not ok:
    st.error("Data belum dapat ditampilkan karena dashboard tidak terhubung ke database. Coba muat ulang "
             "halaman beberapa saat lagi, atau hubungi tim IT.")
    st.caption(f"Detail teknis untuk tim IT: pastikan container postgres berjalan dan DASHBOARD_PASSWORD di "
               f"file .env benar ({pesan}).")
    st.stop()

if LOGO.exists():
    import base64
    _logo64 = base64.b64encode(LOGO.read_bytes()).decode()
    st.sidebar.markdown(
        f"<div class='merek'><img src='data:image/png;base64,{_logo64}'/>"
        "<div><div class='nama'>FitZone</div><div class='sub'>Business Intelligence</div></div></div>",
        unsafe_allow_html=True)
else:
    st.sidebar.markdown("## FitZone BI")
halaman = st.sidebar.radio("Halaman", HALAMAN, captions=[
    "Gambaran umum kondisi member", "Apakah member baru rutin berlatih", "Latihan mana yang paling efektif",
    "Member dibanding Indonesia dan dunia", "Kalkulator dan ketepatan perkiraan",
    "Apakah data terbaru dan aman"])

retensi = db.query("SELECT * FROM dw.mart_retensi_pemula")
program = db.query("SELECT * FROM dw.mart_program_pemasaran")
pred = db.query("SELECT * FROM dw.mart_ml_prediksi_lemak")
for df_ in (retensi, program, pred):
    for c in df_.columns:
        if df_[c].dtype == object and c not in FILTER_KOLOM.values() and c not in (
                "split", "status_prediksi", "model_name", "duration_group"):
            try:
                df_[c] = pd.to_numeric(df_[c])
            except (ValueError, TypeError):
                pass

st.sidebar.markdown("---")
st.sidebar.markdown("**Pilih kelompok member**")
pilihan = {}
for label, kolom in FILTER_KOLOM.items():
    sumber = retensi if kolom in retensi.columns else program
    opsi = sorted(sumber[kolom].dropna().unique().tolist())
    pilihan[kolom] = st.sidebar.multiselect(label, opsi, placeholder="Semua",
                                            format_func=lambda v: GENDER_ID.get(v, BMI_ID.get(v, v)))
aktif = [f"{k} {', '.join(GENDER_ID.get(x, BMI_ID.get(x, str(x))) for x in v)}"
         for k, v in zip(FILTER_KOLOM, pilihan.values()) if v]
if st.sidebar.button("Perbarui tampilan data"):
    st.cache_data.clear()
    st.rerun()
st.sidebar.caption("Biarkan kosong untuk melihat semua member. Pilihan ini tidak berlaku di halaman "
                   "Benchmark WHO dan Kualitas Data & ETL. Angka diperbarui otomatis setiap 1 jam.")
r = terapkan_filter(retensi, pilihan)
p = terapkan_filter(program, pilihan)
pr = terapkan_filter(pred, pilihan)


def info_filter():
    if aktif:
        st.info("Sedang menampilkan: " + " · ".join(aktif) + f" ({n(len(r))} member). Kosongkan pilihan di "
                "sisi kiri untuk melihat semua member.")


def kosong(df) -> bool:
    if df.empty:
        st.warning("Tidak ada member yang cocok dengan pilihan ini. Kurangi pilihan di sisi kiri.")
        return True
    return False


# ================================================================ halaman
if halaman == "Ringkasan Eksekutif":
    hero("Ringkasan Eksekutif", "Bagaimana kondisi kebugaran member FitZone saat ini?",
         "Arahkan kursor (mouse) ke grafik untuk melihat angka detail. Gunakan pilihan di sisi kiri untuk "
         "melihat kelompok member tertentu, misalnya hanya perempuan atau hanya pemula.")
    info_filter()
    if not kosong(r):
        gemuk = r.bmi_category.isin(["Overweight", "Obese"]).mean() * 100
        obes = (r.bmi >= 30).mean() * 100
        kpi([
            ("", "Jumlah member", n(len(r)), "member yang tercatat", BIRU),
            ("", "Rata-rata lemak tubuh", pct(r.fat_percentage.mean()),
             "bagian berat badan yang berupa lemak", ORANYE),
            ("", "Kalori per latihan", f"{n(r.calories_burned.mean())} kkal",
             "rata-rata kalori terbakar dalam sekali latihan", AQUA),
            ("", "Latihan per minggu", f"{n(r.workout_frequency_days_week.mean(), 1)} hari",
             "rata-rata jumlah hari latihan", BIRU),
            ("", "Member obesitas", pct(obes),
             "BMI 30 ke atas (BMI = berat dibanding tinggi badan)", ORANYE),
        ])

        fq = r.groupby("workout_frequency_days_week").fat_percentage.mean()
        lv = r.groupby("experience_name").fat_percentage.mean()
        pemula = r[r.experience_level == 1]
        belum = int((pemula.workout_frequency_days_week < 3).sum())
        bagian("Hal penting yang perlu diketahui")
        tem = []
        if len(fq) >= 2:
            tem.append(("Frekuensi latihan",
                        f"Rata-rata lemak tubuh turun dari {pct(fq.iloc[0])} pada {int(fq.index[0])} hari "
                        f"per minggu menjadi {pct(fq.iloc[-1])} pada {int(fq.index[-1])} hari per minggu.", BIRU))
        tem.append(("Pemula",
                    f"{n(belum)} dari {n(len(pemula))} pemula "
                    f"({pct(100 * belum / max(len(pemula), 1))}) berlatih kurang dari 3 hari per minggu dan "
                    "menjadi kelompok yang paling berisiko berhenti.", ORANYE))
        if {"Pemula", "Mahir"} <= set(lv.index):
            tem.append(("Level pengalaman",
                        f"Rata-rata lemak tubuh member mahir {pct(lv['Mahir'])}, jauh di bawah pemula "
                        f"({pct(lv['Pemula'])}).", AQUA))
        tem.append(("BMI",
                    f"{pct(obes)} member memiliki BMI minimal 30. Pada member laki-laki, BMI tinggi "
                    "lebih banyak disebabkan massa otot, sehingga persentase lemak tubuh lebih tepat dipakai "
                    "sebagai ukuran utama.", ORANYE))
        temuan(tem)

        bagian("Penjelasan per topik")
        a, b = st.columns(2)
        with a, st.container(border=True):
            tampil(garis([f"{int(i)} hari" for i in fq.index], list(fq.values),
                         "Lemak tubuh turun saat member berlatih lebih sering",
                         "Rata-rata % lemak tubuh menurut jumlah hari latihan per minggu",
                         satuan="%", ylabel="% lemak tubuh", xlabel="Hari latihan per minggu"))
            if len(fq) >= 3:
                turun = fq.diff().iloc[1:]
                tajam = turun.idxmin()
                kotak("artinya", f"Lemak tubuh member yang berlatih 2 dan 3 hari per minggu hampir sama. "
                                 f"Penurunan terbesar terjadi pada {int(tajam)} hari per minggu, yaitu "
                                 f"{n(abs(turun.min()), 1)} poin.")
                kotak("saran", "Ajak member yang baru berlatih 2-3 hari per minggu untuk menambah hari latihan "
                               "sedikit demi sedikit.")
        with b, st.container(border=True):
            s = r.groupby("bmi_category").size().reindex([u for u in URUT_BMI if u in r.bmi_category.unique()])
            tot = s.sum()
            s.index = [BMI_ID.get(i, i) for i in s.index]
            tampil(batang(s, "Sebaran member menurut kategori BMI",
                          "BMI: Kurus < 18,5 · Normal 18,5–24,9 · Gemuk 25–29,9 · Obesitas ≥ 30",
                          warna_per={"Kurus": ABU, "Normal": AQUA, "Gemuk": KUNING, "Obesitas": ORANYE},
                          label=[f"{n(v)} ({pct(100 * v / tot, 0)})" for v in s.values],
                          ylabel="Jumlah member", hover_satuan=" member"))
            kotak("artinya", f"{pct(100 * s.get('Normal', 0) / tot, 0)} member berada pada kategori normal dan "
                             f"{pct(gemuk, 0)} di atas normal. BMI hanya membandingkan berat dan tinggi, sehingga "
                             "orang berotot pun bisa tergolong gemuk.")
            kotak("saran", "Pakai BMI untuk pemeriksaan awal saja. Ukuran utama kebugaran member sebaiknya "
                           "persentase lemak tubuh.")
        c, d = st.columns(2)
        with c, st.container(border=True):
            tampil(batang(lv, "Lemak tubuh menurut level pengalaman",
                          "Rata-rata persentase lemak tubuh. Oranye = level dengan hasil terbaik", urut=URUT_LEVEL, sorot="Mahir", des=1,
                          satuan="%", ylabel="% lemak tubuh"))
            if {"Pemula", "Menengah", "Mahir"} <= set(lv.index):
                kotak("artinya", f"Lemak tubuh pemula ({pct(lv['Pemula'])}) dan menengah ({pct(lv['Menengah'])}) "
                                 f"hampir sama, sedangkan member mahir jauh lebih rendah ({pct(lv['Mahir'])}).")
                kotak("saran", "Buat program bertahap: lama latihan ditambah sedikit demi sedikit seiring naiknya "
                               "level member.")
        with d, st.container(border=True):
            s = r.workout_type.value_counts().sort_values(ascending=False)
            tampil(batang(s, "Jumlah peminat per jenis latihan", "Jumlah member, diurutkan dari yang terbanyak",
                          horizontal=True, tinggi=300, satuan=" member",
                          sorot=s.index[0], hover_satuan=" member"))
            kotak("artinya", f"{s.index[0]} paling banyak diikuti ({n(s.iloc[0])} member). Selisihnya dengan "
                             f"{s.index[-1]} hanya {n(s.iloc[0] - s.iloc[-1])} member, sehingga minat terhadap "
                             "keempat jenis latihan relatif merata.")

elif halaman == "Retensi & Pemula":
    hero("Retensi & Pemula", "Apakah member baru (pemula) sudah berlatih secara rutin?",
         "Data tidak mencatat kapan member bergabung atau berhenti, sehingga keaktifan dilihat dari seberapa "
         "sering member berlatih. Member disebut rutin bila berlatih minimal 3 hari per minggu. Pemula yang "
         "belum rutin adalah kelompok yang paling mudah berhenti.")
    info_filter()
    if not kosong(r):
        pemula = r[r.experience_level == 1]
        belum = int((pemula.workout_frequency_days_week < 3).sum())
        wm = r.weekly_minutes.astype(float)
        kurang = int((wm < 150).sum())
        kpi([
            ("", "Member pemula", n(len(pemula)), f"{pct(100 * len(pemula) / len(r))} dari semua member", BIRU),
            ("", "Pemula belum rutin", n(belum),
             f"{pct(100 * belum / max(len(pemula), 1))} pemula berlatih kurang dari 3 hari", ORANYE),
            ("", "Member rutin", pct(100 * r.is_rutin_3x.astype(bool).mean()),
             "member yang berlatih minimal 3 hari per minggu", AQUA),
            ("", "Menit latihan per minggu", n(wm.mean()), "rata-rata; anjuran WHO minimal 150 menit "
             "(2,5 jam)", BIRU),
        ])
        a, b = st.columns(2)
        with a, st.container(border=True):
            s = r.groupby("experience_name").is_rutin_3x.apply(lambda x: x.astype(bool).mean() * 100)
            tampil(batang(s, "Persentase member yang sudah rutin, per level",
                          "Rutin = berlatih minimal 3 hari per minggu",
                          urut=URUT_LEVEL, sorot="Pemula", warna=ORANYE, des=1, satuan="%",
                          ylabel="% member rutin"))
            if "Pemula" in s.index:
                lain = ", ".join(f"{k.lower()} {pct(v)}" for k, v in s.items() if k != "Pemula")
                kotak("artinya", f"Baru {pct(s['Pemula'])} pemula yang rutin berlatih ({lain}). Sebanyak "
                                 f"{n(belum)} pemula belum rutin dan paling berisiko berhenti.")
                kotak("saran", "Buat program pendampingan 8 minggu untuk pemula dengan target minimal 3 kali "
                               "latihan per minggu, disertai pengingat jadwal.")
        with b, st.container(border=True):
            t = r.groupby(["workout_frequency_days_week", "experience_name"]).size().unstack(fill_value=0)
            fig = go.Figure()
            for lvl, w in zip(URUT_LEVEL, [ORANYE, BIRU, AQUA]):
                if lvl in t.columns:
                    fig.add_trace(go.Bar(name=lvl, x=[f"{int(i)} hari" for i in t.index], y=t[lvl],
                                         marker_color=w, text=[str(int(v)) if v > 0 else "" for v in t[lvl]],
                                         textposition="outside", cliponaxis=False, textfont=dict(color=TEKS),
                                         hovertemplate=f"<b>{lvl}</b><br>" + "%{x}/minggu: %{y} member<extra></extra>"))
            fig.add_vrect(x0=-0.5, x1=1.5 if len(t.index) > 1 else 0.5, fillcolor=ORANYE, opacity=0.06,
                          line_width=0, annotation_text="zona belum rutin", annotation_position="top left",
                          annotation_font=dict(color=ORANYE, size=11))
            fig.update_layout(barmode="group", bargroupgap=0.08)
            fig.update_yaxes(range=[0, float(t.values.max()) * 1.28])
            tampil(_gaya(fig, "Frekuensi latihan per minggu menurut level",
                         "Jumlah member menurut berapa hari mereka berlatih dalam seminggu", ylabel="Jumlah member",
                         xlabel="Hari latihan per minggu", legend=True))
            kotak("artinya", "Pemula berlatih 2-3 hari per minggu, sedangkan member menengah dan mahir "
                             "berlatih 3-5 hari per minggu.")
        c, d = st.columns(2)
        with c, st.container(border=True):
            fig = go.Figure()
            fig.add_trace(go.Histogram(x=wm[wm < 150], xbins=dict(start=0, end=150, size=30),
                                       marker_color=ORANYE, name="Di bawah anjuran (< 150 menit)",
                                       hovertemplate="%{x} menit: %{y} member<extra></extra>"))
            fig.add_trace(go.Histogram(x=wm[wm >= 150], xbins=dict(start=150, end=wm.max() + 30, size=30),
                                       marker_color=TINTA, name="Memenuhi anjuran (≥ 150 menit)",
                                       hovertemplate="%{x} menit: %{y} member<extra></extra>"))
            fig.add_vline(x=150, line_dash="dash", line_color=TEKS, line_width=1.5,
                          annotation_text="← batas WHO 150 menit", annotation_position="top right",
                          annotation_font=dict(color=TEKS, size=11))
            fig.update_layout(barmode="overlay", bargap=0.08)
            tampil(_gaya(fig, "Total menit latihan per minggu",
                         f"{n(kurang)} member ({pct(100 * kurang / len(r))}) belum memenuhi anjuran WHO",
                         xlabel="Menit latihan per minggu", ylabel="Jumlah member", legend=True))
            kotak("artinya", f"{pct(100 - 100 * kurang / len(r))} member sudah memenuhi anjuran WHO, sedangkan "
                             f"{n(kurang)} member masih berlatih kurang dari 150 menit per minggu. Angka ini hanya "
                             "menghitung latihan di gym.")
        with d, st.container(border=True):
            s = r.groupby("experience_name").session_duration_hours.mean() * 60
            tampil(batang(s, "Rata-rata lama satu sesi latihan, per level",
                          "Dalam menit",
                          urut=URUT_LEVEL, sorot="Pemula", warna=ORANYE, satuan=" menit", ylabel="Menit per sesi"))
            if {"Pemula", "Mahir"} <= set(s.index):
                kotak("artinya", f"Rata-rata satu sesi pemula {n(s['Pemula'])} menit, sedangkan member mahir "
                                 f"{n(s['Mahir'])} menit.")
                kotak("saran", "Tambah lama latihan pemula secara bertahap, jangan langsung disamakan dengan "
                               "member mahir.")

elif halaman == "Program & Pemasaran":
    hero("Program & Pemasaran", "Program latihan seperti apa yang paling efektif untuk dipromosikan?",
         "Hasil latihan (kalori terbakar dan lemak tubuh) dibandingkan menurut lama latihan dan jenis kelas. "
         "Satu sesi = satu kali datang berlatih.")
    info_filter()
    if not kosong(p):
        dur = p.groupby("duration_group").calories_burned.mean().reindex(URUT_DURASI).dropna()
        cph = p.groupby("workout_type").calories_per_hour.mean()
        kpi([
            ("", "Kalori per jam", f"{n(p.calories_per_hour.mean())} kkal", "rata-rata semua jenis latihan", ORANYE),
            ("", "Sesi panjang vs pendek",
             f"{n(dur.iloc[-1] / dur.iloc[0], 1)}x" if len(dur) >= 2 else "-",
             "kalori sesi lebih dari 1,5 jam dibanding sesi kurang dari 1 jam", BIRU),
            ("", "Kalori per jam tertinggi", str(cph.idxmax()),
             f"{n(cph.max())} kkal per jam, selisih {n(cph.max() - cph.min())} kkal dengan yang terendah", AQUA),
            ("", "Rata-rata lemak tubuh", pct(p.fat_percentage.mean()), "rata-rata member pada filter ini", BIRU),
        ])
        bagian("Pengaruh lama sesi")
        a, b = st.columns(2)
        with a, st.container(border=True):
            tampil(batang(dur, "Kalori terbakar per sesi, menurut lama sesi",
                          "Rata-rata kkal per sesi", sorot="> 1,5 jam", satuan=" kkal", ylabel="kkal per sesi"))
            if len(dur) >= 2:
                kotak("artinya", f"Kalori per sesi naik dari {n(dur.iloc[0])} kkal pada sesi di bawah 1 jam "
                                 f"menjadi {n(dur.iloc[-1])} kkal pada sesi lebih dari 1,5 jam.")
        with b, st.container(border=True):
            s = p.groupby("duration_group").fat_percentage.mean()
            tampil(batang(s, "Lemak tubuh menurut lama sesi", "Rata-rata persentase lemak tubuh",
                          urut=URUT_DURASI, sorot="> 1,5 jam", des=1, satuan="%", ylabel="% lemak tubuh"))
            s2 = s.reindex(URUT_DURASI).dropna()
            if len(s2) >= 2:
                kotak("artinya", f"Member dengan sesi lebih dari 1,5 jam memiliki rata-rata lemak {pct(s2.iloc[-1])}, "
                                 f"sedangkan sesi yang lebih pendek sekitar {pct(s2.iloc[:-1].mean())}. Kelompok sesi "
                                 "panjang didominasi member mahir.")
        kotak("saran", "Susun paket layanan berdasarkan lama latihan, misalnya paket 60 menit dan 90 menit.")

        bagian("Perbandingan jenis latihan")
        c, d = st.columns(2)
        with c, st.container(border=True):
            tampil(dot_plot(cph, "Kalori per jam, per jenis latihan", satuan=" kkal"))
        with d, st.container(border=True):
            tampil(dot_plot(p.groupby("workout_type").fat_percentage.mean(), "Lemak tubuh, per jenis latihan",
                            satuan="%", des=1))
        kotak("artinya", f"Kalori per jam keempat jenis latihan hampir sama ({n(cph.min())}-{n(cph.max())} kkal), "
                         "begitu pula rata-rata lemak tubuhnya. Jadi hasil latihan lebih ditentukan oleh lamanya "
                         "latihan, bukan oleh jenis kelas.")
        kotak("saran", "Promosi tidak perlu menyebut satu kelas paling membakar kalori. Biarkan member memilih "
                       "kelas yang paling mereka sukai.")
        bagian("Ringkasan per jenis latihan")
        tabel = p.groupby("workout_type").agg(
            member=("member_key", "count"), kalori_per_jam=("calories_per_hour", "mean"),
            durasi_jam=("session_duration_hours", "mean"), frekuensi=("workout_frequency_days_week", "mean"),
            lemak_pct=("fat_percentage", "mean"),
        ).astype(float).sort_values("kalori_per_jam", ascending=False)
        tabel.index.name = "Jenis latihan"
        st.dataframe(tabel, column_config={
            "member": st.column_config.NumberColumn("Jumlah member", format="%d"),
            "kalori_per_jam": st.column_config.ProgressColumn(
                "Kalori per jam", format="%.0f kkal", min_value=0, max_value=float(tabel.kalori_per_jam.max())),
            "durasi_jam": st.column_config.NumberColumn("Lama sesi (jam)", format="%.2f"),
            "frekuensi": st.column_config.NumberColumn("Hari/minggu", format="%.1f"),
            "lemak_pct": st.column_config.NumberColumn("Lemak tubuh", format="%.1f%%"),
        })

elif halaman == "Benchmark WHO":
    hero("Benchmark WHO", "Bagaimana kondisi member dibanding penduduk Indonesia dan dunia?",
         "Angka pembanding diambil dari WHO (Organisasi Kesehatan Dunia), tahun terbaru yang tersedia. Member "
         "gym berbeda dengan penduduk pada umumnya, jadi perbandingan ini hanya sebagai gambaran.")
    bm = db.query("SELECT * FROM dw.mart_benchmark_who ORDER BY indicator_name, gender")
    nama = {"obesity_pct": "Obesitas (BMI ≥ 30)", "overweight_pct": "Kelebihan berat badan (BMI ≥ 25)",
            "mean_bmi": "Rata-rata BMI", "insufficient_activity_pct": "Kurang aktif bergerak"}
    satuan_ind = {"mean_bmi": ""}
    bagian("Member FitZone vs penduduk dewasa Indonesia")
    indikator = st.selectbox("Pilih indikator", list(nama), format_func=lambda x: nama[x])
    stn = satuan_ind.get(indikator, "%")
    sub = bm[bm.indicator_name == indikator].dropna(subset=["who_value"])
    if sub.empty:
        st.info("Belum ada data WHO untuk indikator ini.")
    else:
        gx = [GENDER_ID.get(g, g) for g in sub.gender]
        mv = sub.member_value.astype(float).tolist()
        wv = sub.who_value.astype(float).tolist()
        th = int(sub.who_year.iloc[0])
        with st.container(border=True):
            fig = go.Figure([
                go.Bar(name="Member FitZone", x=gx, y=mv, marker_color=ORANYE,
                       text=[f"{n(v, 1)}{stn}" for v in mv], textposition="outside", cliponaxis=False,
                       hovertemplate="<b>Member FitZone</b> · %{x}<br>%{y:,.1f}" + stn + "<extra></extra>"),
                go.Bar(name=f"Penduduk Indonesia (WHO {th})", x=gx, y=wv, marker_color=TINTA,
                       text=[f"{n(v, 1)}{stn}" for v in wv], textposition="outside", cliponaxis=False,
                       hovertemplate="<b>Indonesia</b> · %{x}<br>%{y:,.1f}" + stn + "<extra></extra>"),
            ])
            fig.update_layout(barmode="group", bargroupgap=0.08)
            fig.update_yaxes(range=[0, max(mv + wv) * 1.22])
            fig.update_traces(textfont=dict(color=TEKS, size=13))
            tampil(_gaya(fig, nama[indikator], "Member FitZone dibanding penduduk dewasa Indonesia",
                         legend=True, ylabel=nama[indikator] + (" (%)" if stn else "")))
            kalimat = []
            for g, m_, w_ in zip(gx, mv, wv):
                arah = "lebih tinggi" if m_ > w_ else "lebih rendah"
                kalimat.append(f"{g.lower()} {n(m_, 1)}{stn} terhadap {n(w_, 1)}{stn}, "
                               f"{n(abs(m_ - w_), 1)} poin {arah}")
            kotak("artinya", "Member FitZone dibanding penduduk Indonesia: " + "; ".join(kalimat) + ".")
            if indikator in ("obesity_pct", "overweight_pct", "mean_bmi"):
                kotak("saran", "BMI member laki-laki yang tinggi lebih banyak disebabkan otot, bukan lemak. "
                               "Karena itu ukuran utama tetap persentase lemak tubuh; angka WHO dipakai sebagai "
                               "pembanding saja.")
        with st.expander("Lihat tabel angka"):
            st.dataframe(sub.assign(gender=gx)[["gender", "n_member", "member_value", "who_value", "who_low",
                                                "who_high", "selisih_member_minus_who"]],
                         hide_index=True, column_config={
                             "gender": "Jenis kelamin", "n_member": "Jumlah member", "member_value": "Member",
                             "who_value": "Indonesia (WHO)", "who_low": "Perkiraan terendah WHO",
                             "who_high": "Perkiraan tertinggi WHO", "selisih_member_minus_who": "Selisih"})

    bagian("Posisi Indonesia di antara negara lain")
    ct_all = db.query("SELECT * FROM dw.mart_who_country_latest")
    if ct_all.empty:
        st.info("Data negara WHO belum tersedia.")
        st.stop()
    c1, c2 = st.columns(2)
    ind_who = c1.selectbox("Indikator WHO", sorted(ct_all.indicator_name.unique()), key="who_ind",
                           format_func=lambda x: nama.get(x, x))
    jk = c2.selectbox("Jenis kelamin", sorted(ct_all.gender.unique()), key="who_jk",
                      format_func=lambda g: GENDER_ID.get(g, g))
    stn2 = satuan_ind.get(ind_who, "%")
    ct = ct_all[(ct_all.indicator_name == ind_who) & (ct_all.gender == jk)].copy()
    if ct.empty:
        st.info("Data negara untuk kombinasi ini tidak tersedia.")
    else:
        ct["value"] = ct["value"].astype(float)
        ct = ct.sort_values("value", ascending=False).reset_index(drop=True)
        idn = ct[ct.country_code == "IDN"]
        median = float(ct.value.median())
        if not idn.empty:
            rank = idn.index[0] + 1
            vi = float(idn.value.iloc[0])
            kpi([
                ("", "Peringkat Indonesia", f"{rank} dari {len(ct)}", "peringkat 1 = angka tertinggi di dunia", BIRU),
                ("", "Angka Indonesia", f"{n(vi, 1)}{stn2}", f"data tahun {int(idn.year.iloc[0])}", ORANYE),
                ("", "Nilai tengah dunia", f"{n(median, 1)}{stn2}",
                 "separuh negara di atas angka ini, separuh di bawah", ABU_TUA),
            ])
        top = pd.concat([ct.head(10), idn]).drop_duplicates("country_code")
        warna = [ORANYE if c == "IDN" else ABU for c in top.country_code]
        with st.container(border=True):
            fig = go.Figure(go.Bar(
                y=top.country_name, x=top.value, orientation="h", marker_color=warna,
                text=[f"{n(v, 1)}{stn2}" for v in top.value], textposition="outside", cliponaxis=False,
                textfont=dict(color=TEKS), hovertemplate="<b>%{y}</b><br>%{x:,.1f}" + stn2 + "<extra></extra>"))
            fig.add_vline(x=median, line_dash="dot", line_color=TEKS2, annotation_text="nilai tengah dunia",
                          annotation_position="top", annotation_font=dict(color=TEKS2, size=11))
            fig.update_yaxes(autorange="reversed", showgrid=False)
            fig.update_xaxes(showgrid=True, gridcolor=GRID, range=[0, top.value.max() * 1.18])
            tampil(_gaya(fig, f"{nama.get(ind_who, ind_who)}: 10 negara tertinggi dan Indonesia "
                              f"({GENDER_ID.get(jk, jk)})",
                         "Garis titik-titik = nilai tengah seluruh negara", tinggi=460))
            if not idn.empty:
                posisi = ("di atas" if vi > median else "di bawah") if abs(vi - median) > 0.05 else "sama dengan"
                kotak("artinya", f"Indonesia berada di peringkat {rank} dari {len(ct)} negara dengan nilai "
                                 f"{n(vi, 1)}{stn2}, {posisi} nilai tengah dunia ({n(median, 1)}{stn2}).")

elif halaman == "Prediksi Lemak Tubuh (ML)":
    hero("Prediksi Lemak Tubuh (ML)", "Berapa perkiraan lemak tubuh seorang member, dan seberapa tepat "
         "perkiraannya?",
         f"Sistem belajar dari data {n(len(pred))} member untuk memperkirakan persentase lemak tubuh dari kebiasaan "
         "latihan, seperti lama latihan, level, dan berat badan. Member yang lemak tubuhnya jauh di atas "
         "perkiraan menjadi prioritas pendampingan trainer.")
    ev = db.query("SELECT * FROM dw.mart_ml_evaluasi ORDER BY test_mae")
    if ev.empty or pred.empty:
        st.warning("Hasil perkiraan belum tersedia. Minta tim IT menjalankan tugas train_model di Airflow.")
    else:
        for c in ("test_mae", "test_rmse", "test_r2", "cv_mae_mean", "cv_r2_mean", "mae_lebih_baik_pct",
                  "train_sec"):
            ev[c] = pd.to_numeric(ev[c], errors="coerce")
        champ = ev[ev.is_champion].iloc[0]
        base = ev[ev.model_role == "baseline"].iloc[0]
        nama_model = {"linear_regression": "Linear Regression (pembanding)", "random_forest": "Random Forest",
                      "gradient_boosting": "Gradient Boosting"}
        nm_champ = nama_model.get(champ.model_name, champ.model_name)
        uji = pr[pr.split == "uji"].copy()
        for c in ("fat_actual", "fat_predicted", "residual"):
            if c in uji:
                uji[c] = uji[c].astype(float)
        tepat = 100 * (uji.residual.abs() < 3).mean() if not uji.empty else float("nan")
        kpi([
            ("", "Metode yang dipakai", nm_champ, "paling tepat dari 3 metode yang dicoba", BIRU),
            ("", "Rata-rata meleset", f"{n(champ.test_mae, 2)} poin",
             f"metode pembanding meleset {n(base.test_mae, 2)} poin (MAE)", AQUA),
            ("", "Tingkat ketepatan", pct(100 * champ.test_r2, 1),
             f"perbedaan lemak antar member yang bisa dijelaskan; pembanding {pct(100 * base.test_r2, 1)} (R²)",
             BIRU),
            ("", "Perlu perhatian trainer", n((uji.residual >= 3).sum()) if not uji.empty else "-",
             f"dari {n(len(uji))} member yang diuji, lemaknya lebih dari 3 poin di atas perkiraan", ORANYE),
        ])
        kotak("artinya", f"Perkiraan lemak tubuh rata-rata hanya meleset {n(champ.test_mae, 2)} poin persen, "
                         f"{n(champ.mae_lebih_baik_pct, 1)}% lebih tepat dibanding metode pembanding yang sederhana. "
                         f"Sebanyak {pct(tepat, 0)} perkiraan meleset kurang dari 3 poin.")
        bagian("Kalkulator perkiraan lemak tubuh")
        st.caption("Isi data seorang member, lalu tekan Hitung perkiraan. Hasilnya bisa dibandingkan dengan "
                   "hasil ukur alat bila ada.")
        with st.container(border=True):
            form_prediksi(float(champ.test_mae), program)
        bagian("Perbandingan 3 metode perhitungan")
        a, b = st.columns(2)
        with a, st.container(border=True):
            s = ev.set_index(ev.model_name.map(lambda m: nama_model.get(m, m))).test_mae.sort_values()
            tampil(batang(s, "Rata-rata meleset per metode", "Dalam poin persen lemak tubuh; makin kecil makin tepat",
                          sorot=nm_champ, des=2, satuan=" poin", horizontal=True, tinggi=300))
        with b, st.container(border=True):
            s = ev.set_index(ev.model_name.map(lambda m: nama_model.get(m, m))).test_r2.sort_values(
                ascending=False) * 100
            tampil(batang(s, "Tingkat ketepatan per metode", "Makin besar makin tepat",
                          sorot=nm_champ, des=1, satuan="%", horizontal=True, tinggi=300))
        with st.expander("Detail teknis untuk tim data"):
            tab = ev[["model_name", "model_role", "cv_mae_mean", "cv_r2_mean", "test_mae", "test_rmse", "test_r2",
                      "mae_lebih_baik_pct", "train_sec", "is_champion"]].copy()
            tab["model_name"] = tab.model_name.map(lambda m: nama_model.get(m, m))
            st.dataframe(tab, hide_index=True, column_config={
                "model_name": "Metode", "model_role": "Peran", "cv_mae_mean": "MAE validasi silang",
                "cv_r2_mean": "R² validasi silang", "test_mae": "MAE uji", "test_rmse": "RMSE uji",
                "test_r2": "R² uji", "mae_lebih_baik_pct": "Lebih baik dari pembanding (%)",
                "train_sec": "Waktu latih (detik)", "is_champion": "Terpilih"})
        if uji.empty:
            st.info("Tidak ada member yang diuji pada pilihan ini. Kurangi pilihan di sisi kiri.")
        else:
            bagian(f"Uji ketepatan pada {n(len(uji))} member")
            st.caption("Sebelum dipakai, perkiraan dicek pada member yang hasil ukurnya sudah diketahui tetapi "
                       "tidak dipakai saat sistem belajar. Hasilnya dibandingkan di bawah ini.")
            c, d = st.columns(2)
            warna_status = {"Sesuai perkiraan": BIRU, "Di atas perkiraan": ORANYE, "Di bawah perkiraan": AQUA}
            with c, st.container(border=True):
                fig = go.Figure()
                lo = float(min(uji.fat_actual.min(), uji.fat_predicted.min())) - 1
                hi = float(max(uji.fat_actual.max(), uji.fat_predicted.max())) + 1
                fig.add_trace(go.Scatter(x=[lo, hi, hi, lo], y=[lo - 3, hi - 3, hi + 3, lo + 3], fill="toself",
                                         fillcolor="rgba(42,120,214,0.07)", line=dict(width=0), mode="lines",
                                         showlegend=False, hoverinfo="skip"))
                fig.add_trace(go.Scatter(x=[lo, hi], y=[lo, hi], mode="lines", name="Perkiraan tepat",
                                         line=dict(color=ABU_TUA, dash="dot", width=1.5), hoverinfo="skip"))
                for status, w in warna_status.items():
                    g = uji[uji.status_prediksi == status]
                    if g.empty:
                        continue
                    fig.add_trace(go.Scatter(
                        x=g.fat_actual, y=g.fat_predicted, mode="markers", name=f"{status} ({len(g)})",
                        marker=dict(color=w, size=9, opacity=0.85, line=dict(color="white", width=1.5)),
                        customdata=g[["member_key", "gender", "workout_type", "residual"]].values,
                        hovertemplate="<b>Member %{customdata[0]}</b> (%{customdata[1]}, %{customdata[2]})<br>"
                                      "Hasil ukur %{x:.1f}% · perkiraan %{y:.1f}%<br>"
                                      "Selisih %{customdata[3]:+.1f} poin<extra></extra>"))
                tampil(_gaya(fig, "Hasil ukur dibanding perkiraan",
                             "Satu titik = satu member. Makin dekat ke garis titik-titik, makin tepat; "
                             "pita biru = meleset kurang dari 3 poin",
                             xlabel="Lemak tubuh hasil ukur (%)", ylabel="Lemak tubuh perkiraan (%)", tinggi=450,
                             legend=True))
            with d, st.container(border=True):
                fig = go.Figure()
                res = uji.residual
                for nm_, mask, w in [("Di bawah perkiraan", res <= -3, AQUA),
                                     ("Sesuai perkiraan", (res > -3) & (res < 3), BIRU),
                                     ("Di atas perkiraan", res >= 3, ORANYE)]:
                    fig.add_trace(go.Histogram(x=res[mask], name=f"{nm_} ({int(mask.sum())})", marker_color=w,
                                               xbins=dict(start=np.floor(res.min()), end=np.ceil(res.max()),
                                                          size=1),
                                               hovertemplate="Selisih %{x} poin: %{y} member<extra></extra>"))
                fig.update_layout(barmode="overlay", bargap=0.08)
                for x in (-3, 3):
                    fig.add_vline(x=x, line_dash="dot", line_color=ABU_TUA)
                fig.add_annotation(x=0, y=1.02, yref="paper", text="sesuai perkiraan", showarrow=False,
                                   font=dict(color=BIRU, size=11))
                tampil(_gaya(fig, "Seberapa jauh perkiraan meleset",
                             "Selisih = hasil ukur dikurangi perkiraan; di antara dua garis = sesuai perkiraan",
                             xlabel="Selisih (poin persen)", ylabel="Jumlah member", tinggi=450, legend=True))
                atas = int((res >= 3).sum())
                kotak("artinya", f"{n(atas)} dari {n(len(uji))} member yang diuji ({pct(100 * atas / len(uji))}) "
                                 "memiliki lemak tubuh lebih dari 3 poin di atas perkiraan. Hasil mereka lebih buruk "
                                 "dari yang wajar untuk kebiasaan latihannya.")
            fi = champ.feature_importance
            if isinstance(fi, dict) and fi:
                label = {"session_duration_hours": "Lama sesi", "experience_level": "Level pengalaman",
                         "gender_Male": "Jenis kelamin", "weight_kg": "Berat badan",
                         "water_intake_liters": "Asupan air", "max_bpm": "Detak jantung maks",
                         "avg_bpm": "Detak jantung rata-rata", "age": "Usia", "height_m": "Tinggi badan",
                         "resting_bpm": "Detak jantung istirahat", "calories_burned": "Kalori",
                         "workout_frequency_days_week": "Frekuensi latihan"}
                s = pd.Series(fi).astype(float).sort_values(ascending=False)
                total = s.sum()
                s = (s.head(8) / total * 100)
                s.index = [label.get(i, i.replace("workout_type_", "Jenis: ")) for i in s.index]
                with st.container(border=True):
                    tampil(batang(s, "Hal yang paling memengaruhi perkiraan",
                                  "Persentase pengaruh tiap data terhadap hasil perkiraan",
                                  sorot=list(s.index[:3]), des=1, satuan="%", horizontal=True, tinggi=360))
                    kotak("artinya", f"{s.index[0]}, {s.index[1].lower()}, dan {s.index[2].lower()} menyumbang "
                                     f"{pct(s.iloc[:3].sum(), 0)} pengaruh. Ini menunjukkan data yang paling "
                                     "diperhatikan sistem, bukan berarti satu hal menjadi penyebab langsung lemak "
                                     "tubuh.")
            bagian("Daftar prioritas pendampingan trainer")
            prio = uji[uji.residual >= 3].sort_values("residual", ascending=False)
            kotak("saran", "Setiap minggu trainer memakai daftar ini untuk mengajak member berkonsultasi lebih "
                           "dulu, misalnya tentang pola makan dan teknik latihan. Urutan teratas paling jauh dari "
                           "perkiraan.")
            prio = prio.assign(gender=prio.gender.map(lambda g: GENDER_ID.get(g, g)))
            st.dataframe(prio[["member_key", "gender", "age_group", "experience_name", "workout_type",
                               "fat_actual", "fat_predicted", "residual"]], hide_index=True, column_config={
                "member_key": "No. member", "gender": "Jenis kelamin", "age_group": "Kelompok usia",
                "experience_name": "Level", "workout_type": "Jenis latihan",
                "fat_actual": st.column_config.NumberColumn("Lemak hasil ukur", format="%.1f%%"),
                "fat_predicted": st.column_config.NumberColumn("Lemak perkiraan", format="%.1f%%"),
                "residual": st.column_config.NumberColumn("Selisih (poin)", format="%+.1f")})

else:  # Kualitas Data & ETL
    hero("Kualitas Data & ETL", "Apakah data di dashboard ini sudah benar, terbaru, dan aman?",
         "Setiap hari sistem otomatis mengambil data member dan data WHO, memeriksa kebenarannya, lalu "
         "menyimpannya ke gudang data (proses ini disebut ETL). Setiap malam data juga dicadangkan (backup). "
         "Halaman ini menunjukkan apakah kedua proses itu berjalan lancar.")
    sumber_id = {"gym_csv": "Data member (CSV)", "who_gho_api": "Data WHO (API)",
                 "ml_fat_model": "Model perkiraan lemak"}
    etl = db.query("SELECT * FROM etl_audit.v_ringkasan_etl ORDER BY batch_id DESC, started_at DESC")
    if etl.empty:
        st.info("Belum ada riwayat pembaruan data.")
    else:
        sukses = int((etl.status == "SUCCESS").sum())
        gagal = int((etl.status == "FAILED").sum())
        lewat = int((etl.status == "SKIPPED").sum())
        # proses yang dilewati (file sama) atau masih berjalan tidak ikut dihitung
        berhasil = pct(100 * sukses / (sukses + gagal), 0) if sukses + gagal else "-"
        # hanya batch sukses terakhir tiap sumber, agar baris yang sama tidak terhitung berulang
        terakhir = etl[etl.status == "SUCCESS"].drop_duplicates("source_name")
        tolak = int(pd.to_numeric(terakhir.rows_rejected).fillna(0).sum())
        if not terakhir.empty:
            akhir = pd.to_datetime(terakhir.started_at).max()
            kotak("intinya", f"Pembaruan data terakhir berhasil pada {akhir:%d-%m-%Y pukul %H.%M}. "
                             f"{berhasil} proses yang dijalankan berhasil, dan {n(tolak)} baris data yang tidak "
                             "valid otomatis ditolak sehingga tidak ikut dihitung di dashboard.")
        kpi([
            ("", "Total proses", n(len(etl)), "pembaruan data yang tercatat", BIRU),
            ("", "Tingkat keberhasilan", berhasil,
             f"{n(sukses)} dari {n(sukses + gagal)} proses; {n(lewat)} dilewati karena datanya tidak berubah", AQUA),
            ("", "Proses gagal", n(gagal), "sistem mencoba ulang otomatis hingga 3 kali", ORANYE),
            ("", "Data ditolak", n(tolak), "baris tidak valid pada pembaruan terakhir tiap sumber", ABU_TUA),
        ])
        if gagal:
            g = etl[etl.status == "FAILED"].iloc[0]
            kotak("awas", f"Proses gagal terakhir: {sumber_id.get(g.source_name, g.source_name)} pada tahap "
                          f"{g.stage}. Pesan: {str(g.error_message)[:160]}. Dashboard tetap memakai data benar "
                          "yang terakhir.")
        a, b = st.columns(2)
        status_id = {"SUCCESS": "Berhasil", "FAILED": "Gagal", "RUNNING": "Berjalan", "SKIPPED": "Dilewati"}
        with a, st.container(border=True):
            s = etl.status.value_counts()
            s.index = [status_id.get(i, i) for i in s.index]
            tampil(batang(s, "Hasil proses pembaruan data", "Dilewati = data tidak berubah sehingga tidak "
                          "perlu diproses ulang",
                          warna_per={"Berhasil": AQUA, "Gagal": ORANYE, "Berjalan": BIRU, "Dilewati": ABU},
                          ylabel="Jumlah proses", satuan=" proses"))
        with b, st.container(border=True):
            t = etl.groupby("source_name").rows_loaded.max().fillna(0).astype(float)
            t.index = [sumber_id.get(i, i) for i in t.index]
            tampil(batang(t, "Jumlah data yang masuk per sumber", "Jumlah baris data pada proses terbesar tiap sumber",
                          horizontal=True, tinggi=300, satuan=" baris"))
        with st.expander("Riwayat 40 proses terbaru (detail teknis)"):
            st.dataframe(etl[["batch_id", "source_name", "stage", "status", "rows_read", "rows_loaded",
                              "rows_rejected", "duration_sec", "started_at", "error_message"]].head(40),
                         hide_index=True, column_config={
                             "batch_id": "Batch", "source_name": "Sumber", "stage": "Tahap", "status": "Status",
                             "rows_read": "Baris dibaca", "rows_loaded": "Baris dimuat",
                             "rows_rejected": "Baris ditolak", "duration_sec": "Durasi (detik)",
                             "started_at": "Mulai", "error_message": "Pesan error"})
    dur = db.query("SELECT * FROM etl_audit.v_durasi_tahap ORDER BY batch_id DESC LIMIT 8")
    if not dur.empty:
        d = dur.sort_values("batch_id")
        idx = "Proses " + d.batch_id.astype(str) + "<br>" + d.source_name.map(lambda x: sumber_id.get(x, x))
        tahap = [("ingest_sec", "Ambil data", BIRU), ("stage_sec", "Simpan sementara", ORANYE),
                 ("transform_sec", "Periksa & bersihkan", AQUA), ("load_sec", "Masukkan ke gudang data", KUNING),
                 ("ml_sec", "Latih model", MERAH_MUDA)]
        with st.container(border=True):
            fig = go.Figure()
            for kol, nm_, w in tahap:
                fig.add_trace(go.Bar(name=nm_, x=idx.tolist(), y=pd.to_numeric(d[kol]).fillna(0).tolist(),
                                     marker_color=w, marker_line=dict(color=KERTAS, width=1),
                                     hovertemplate="%{x}<br>" + nm_ + ": %{y:.2f} detik<extra></extra>"))
            fig.update_layout(barmode="stack")
            tampil(_gaya(fig, "Waktu yang dibutuhkan tiap proses", "Delapan proses terbaru, dalam detik per tahap. "
                         "Proses yang dilewati tidak memakan waktu",
                         ylabel="Detik", tinggi=420, legend=True))
            total = d[[t[0] for t in tahap]].apply(pd.to_numeric).fillna(0).sum(axis=1)
            kotak("artinya", f"Proses terlama selesai dalam {n(total.max(), 1)} detik, sehingga data baru sudah "
                             "tampil di dashboard tidak lama setelah diambil.")
    bagian("Cadangan data (backup) harian")
    try:
        bk = db.query("SELECT folder, started_at, status, db_dump_mb, raw_archive_mb, n_tables, total_rows, "
                      "restore_status, restore_sec, deleted_old, notes FROM etl_audit.backup_log "
                      "ORDER BY started_at DESC LIMIT 20")
    except Exception:
        bk = pd.DataFrame()
    if bk.empty:
        st.info("Belum ada riwayat backup. Minta tim IT menjalankan DAG fitzone_backup_daily di Airflow.")
    else:
        t = bk.iloc[0]
        nilai = lambda v, dflt=0: dflt if pd.isna(v) else v
        ok_bk = str(t.status) == "SUCCESS"
        rs = str(nilai(t.restore_status, "-"))
        ok_rs = rs == "LULUS"
        kpi([
            ("", "Backup terakhir", str(t.started_at)[:16], "dibuat otomatis setiap pukul 01.00", BIRU),
            ("", "Status backup", status_id.get(str(t.status), str(t.status)),
             f"{n(nilai(t.n_tables))} tabel, {n(nilai(t.total_rows))} baris", AQUA if ok_bk else ORANYE),
            ("", "Uji pemulihan", "Lulus" if ok_rs else ("Gagal" if rs == "GAGAL" else rs),
             f"cadangan berhasil dipulihkan dalam {n(float(nilai(t.restore_sec)), 1)} detik" if ok_rs
             else "cadangan belum berhasil dipulihkan", AQUA if ok_rs else ORANYE),
            ("", "Ukuran cadangan", f"{n(float(nilai(t.db_dump_mb)) + float(nilai(t.raw_archive_mb)), 1)} MB",
             "database + arsip data asli", ABU_TUA),
        ])
        if ok_bk and ok_rs:
            kotak("artinya", "Setiap malam pukul 01.00 seluruh data dicadangkan, lalu dicoba dipulihkan ke "
                             "database percobaan. Dengan begitu cadangan dipastikan benar-benar bisa dipakai bila "
                             "terjadi kerusakan.")
        else:
            kotak("awas", "Backup atau uji pemulihan terakhir gagal. Catatan: "
                          f"{str(nilai(t.notes, '-'))[:200]}. Hubungi tim IT untuk memeriksa DAG "
                          "fitzone_backup_daily di Airflow.")
        with st.expander("Riwayat backup (detail teknis)"):
            st.dataframe(bk, hide_index=True, column_config={
                "folder": "Folder", "started_at": "Waktu", "status": "Status", "db_dump_mb": "Database (MB)",
                "raw_archive_mb": "Data asli (MB)", "n_tables": "Jumlah tabel", "total_rows": "Jumlah baris",
                "restore_status": "Uji pemulihan", "restore_sec": "Lama pemulihan (detik)",
                "deleted_old": "Backup lama dihapus", "notes": "Catatan"})
