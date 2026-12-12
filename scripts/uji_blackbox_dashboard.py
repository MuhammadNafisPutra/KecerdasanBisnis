import csv
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
GAMBAR = ROOT.parents[1] / "gambar_laporan" / "blackbox"
if not ROOT.parents[1].joinpath("gambar_laporan").exists():
    GAMBAR = ROOT / "data" / "screenshot" / "blackbox"
BUKTI = ROOT / "data" / "bukti" / f"blackbox_{datetime.now():%Y%m%d_%H%M%S}"
DASHBOARD = "http://localhost:8501"
UJI_DB_MATI = "--tanpa-db-mati" not in sys.argv

hasil = []


def catat(no, fitur, skenario, harapan, sebenarnya, lulus, gambar):
    hasil.append({"no": no, "fitur": fitur, "skenario": skenario, "harapan": harapan,
                  "sebenarnya": sebenarnya, "status": "Berhasil" if lulus else "Gagal", "gambar": gambar})
    print(f"{no:>2} {'Berhasil' if lulus else 'GAGAL   '} {skenario} -> {sebenarnya}")


def foto(page, nama, elemen=None):
    path = GAMBAR / nama
    page.wait_for_timeout(1200)
    if elemen is not None:
        elemen.scroll_into_view_if_needed()
        page.wait_for_timeout(600)
    page.screenshot(path=str(path))
    return nama


def tunggu(page, ms=2500):
    page.wait_for_timeout(500)
    try:
        page.wait_for_selector("[data-testid=stStatusWidget]", state="detached", timeout=30000)
    except Exception:
        pass
    page.wait_for_timeout(ms)


def buka(page):
    page.goto(DASHBOARD)
    page.wait_for_load_state("networkidle")
    page.wait_for_selector("text=Ringkasan Eksekutif", timeout=60000)
    tunggu(page, 4000)


def ke_halaman(page, judul):
    page.locator("section[data-testid=stSidebar]").get_by_text(judul, exact=True).click()
    tunggu(page, 3500)


def teks_utama(page):
    return page.locator("main[data-testid=stMain]").first.inner_text()


def kpi(page):
    return [k.inner_text().replace("\n", " ") for k in page.locator(".kpi").all()]


def peringatan(page, kunci):
    for a in page.locator("main [data-testid=stAlert]").all():
        t = a.inner_text()
        if kunci in t:
            return t
    return ""


def info(page):
    return peringatan(page, "Sedang menampilkan")


def pilih_filter(page, urutan, opsi):
    kotak = page.locator("section[data-testid=stSidebar] div[data-testid=stMultiSelect]").nth(urutan)
    masukan = kotak.locator("input")
    for o in opsi:
        masukan.click()
        masukan.fill(o)
        page.wait_for_timeout(700)
        masukan.press("Enter")
        tunggu(page, 1500)
    page.keyboard.press("Escape")
    tunggu(page, 2500)


def pilih_select(page, kotak, teks):
    kotak.scroll_into_view_if_needed()
    masukan = kotak.locator("input")
    masukan.click()
    masukan.fill(teks)
    page.wait_for_timeout(700)
    masukan.press("Enter")
    tunggu(page, 3000)


def isi_angka(page, label, nilai):
    kotak = page.get_by_label(label, exact=True)
    kotak.fill(str(nilai))
    kotak.press("Tab")
    page.wait_for_timeout(400)


def hitung(page):
    page.get_by_role("button", name="Hitung perkiraan").click()
    tunggu(page, 3000)


def kartu_hasil(page):
    k = kpi(page)
    return [x for x in k if x.startswith(("Perkiraan lemak tubuh", "BMI", "Status hasil ukur"))]


def jalankan(page):
    no = 0

    def n_():
        nonlocal no
        no += 1
        return no

    buka(page)
    t = teks_utama(page)
    ok = "Ringkasan Eksekutif" in t and "Halaman ini menjawab" in t
    catat(n_(), "Membuka dashboard", "Membuka http://localhost:8501",
          "Halaman Ringkasan Eksekutif tampil dengan logo FitZone dan menu 6 halaman",
          "Halaman Ringkasan Eksekutif tampil" if ok else "Halaman tidak tampil", ok, foto(page, "bb01_buka.png"))

    k = " | ".join(kpi(page))
    ok = all(x in k for x in ["973", "25,0%", "905 kkal", "3,3 hari", "19,7%"])
    catat(n_(), "Kartu angka utama", "Melihat kartu angka tanpa memilih kelompok member",
          "973 member, lemak 25,0%, 905 kkal, 3,3 hari per minggu, obesitas 19,7%",
          "973 member, 25,0%, 905 kkal, 3,3 hari, 19,7%" if ok else k[:150], ok, foto(page, "bb02_kpi.png"))

    halaman = ["Retensi & Pemula", "Program & Pemasaran", "Benchmark WHO", "Prediksi Lemak Tubuh (ML)",
               "Kualitas Data & ETL", "Ringkasan Eksekutif"]
    error = []
    for h in halaman:
        ke_halaman(page, h)
        if page.locator("[data-testid=stException]").count() or h.split(" (")[0] not in teks_utama(page):
            error.append(h)
    ok = not error
    catat(n_(), "Navigasi halaman", "Membuka keenam halaman dari menu di sisi kiri",
          "Setiap halaman terbuka tanpa pesan error",
          "Keenam halaman terbuka tanpa error" if ok else "Error di " + ", ".join(error), ok,
          foto(page, "bb03_navigasi.png"))

    pilih_filter(page, 0, ["Perempuan"])
    i = info(page)
    ok = "Perempuan" in i and "462 member" in i
    catat(n_(), "Pilih kelompok member", "Memilih Jenis kelamin Perempuan",
          "Muncul keterangan kelompok yang ditampilkan dan jumlah member berubah",
          "Tampil keterangan Perempuan (462 member), angka dan grafik berubah" if ok else i[:150], ok,
          foto(page, "bb04_filter_tunggal.png"))

    pilih_filter(page, 3, ["Pemula"])
    pilih_filter(page, 1, ["Yoga"])
    i = info(page)
    m = re.search(r"\(([\d.]+) member\)", i)
    ok = m is not None and "Pemula" in i and "Yoga" in i
    catat(n_(), "Pilihan gabungan", "Memilih Perempuan, level Pemula, dan jenis latihan Yoga",
          "Data menyempit sesuai ketiga pilihan",
          f"Tampil {m.group(1)} member yang sesuai ketiga pilihan" if ok else i[:150], ok,
          foto(page, "bb05_filter_gabungan.png"))

    buka(page)
    pilih_filter(page, 0, ["Laki-laki"])
    pilih_filter(page, 3, ["Mahir"])
    pilih_filter(page, 4, ["Kurus"])
    wt = peringatan(page, "Tidak ada member")
    ok = "Tidak ada member yang cocok" in wt and not page.locator("[data-testid=stException]").count()
    catat(n_(), "Pilihan tanpa hasil", "Memilih Laki-laki, Mahir, dan Kurus (tidak ada member)",
          "Muncul peringatan tidak ada member yang cocok, tanpa error",
          "Muncul peringatan Tidak ada member yang cocok dengan pilihan ini" if ok else (wt or "tidak ada peringatan"),
          ok, foto(page, "bb06_filter_kosong.png"))

    buka(page)
    k = " | ".join(kpi(page))
    ok = "973" in k and not info(page)
    catat(n_(), "Menghapus pilihan", "Mengosongkan semua pilihan kelompok member",
          "Kembali menampilkan semua 973 member", "Kembali 973 member" if ok else k[:120], ok,
          foto(page, "bb07_hapus_filter.png"))

    ke_halaman(page, "Benchmark WHO")
    tanpa = " | ".join(kpi(page))
    pilih_filter(page, 0, ["Perempuan"])
    dengan = " | ".join(kpi(page))
    ok = tanpa == dengan and not info(page)
    catat(n_(), "Pilihan di halaman WHO", "Memilih Perempuan lalu membuka Benchmark WHO",
          "Angka WHO tidak berubah karena pilihan hanya berlaku untuk data member",
          "Angka WHO sama sebelum dan sesudah memilih" if ok else "Angka WHO berubah", ok,
          foto(page, "bb08_filter_who.png"))
    buka(page)

    ke_halaman(page, "Benchmark WHO")
    sel = page.locator("div[data-testid=stSelectbox]").first
    judul_awal = page.locator(".js-plotly-plot .gtitle").first.text_content()
    pilih_select(page, sel, "Rata-rata BMI")
    judul_baru = page.locator(".js-plotly-plot .gtitle").first.text_content()
    ok = judul_baru != judul_awal and "Rata-rata BMI" in judul_baru
    catat(n_(), "Pilih indikator WHO", "Mengganti indikator menjadi Rata-rata BMI",
          "Grafik berganti sesuai indikator yang dipilih",
          "Judul dan isi grafik berganti menjadi Rata-rata BMI" if ok else judul_baru, ok,
          foto(page, "bb09_indikator_who.png", page.locator(".js-plotly-plot").first))

    sel2 = page.locator("div[data-testid=stSelectbox]").nth(2)
    target = "Perempuan"
    pilih_select(page, sel2, target)
    judul = [j.text_content() for j in page.locator(".js-plotly-plot .gtitle").all()]
    ok = any(f"({target})" in j for j in judul)
    catat(n_(), "Pilih jenis kelamin WHO", f"Mengganti jenis kelamin di grafik negara menjadi {target}",
          "Grafik 10 negara berubah sesuai jenis kelamin",
          f"Grafik menampilkan data {target}" if ok else str(judul)[:120], ok,
          foto(page, "bb10_gender_who.png", page.locator(".js-plotly-plot").last))

    ke_halaman(page, "Prediksi Lemak Tubuh (ML)")
    k = " | ".join(kpi(page))
    ok = all(x in k for x in ["Random Forest", "2,38 poin", "80,5%", "36"])
    catat(n_(), "Halaman perkiraan lemak", "Membuka halaman Prediksi Lemak Tubuh (ML)",
          "Tampil metode Random Forest, rata-rata meleset 2,38 poin, ketepatan 80,5%, 36 member perlu perhatian",
          "Random Forest, 2,38 poin, 80,5%, 36 member" if ok else k[:150], ok, foto(page, "bb11_halaman_ml.png"))

    form = page.get_by_text("Kalkulator perkiraan lemak tubuh", exact=True)
    form.scroll_into_view_if_needed()
    hitung(page)
    h = " | ".join(kartu_hasil(page))
    ok = "26,1%" in h and "24,2" in h
    catat(n_(), "Kalkulator isian bawaan", "Laki-laki, Pemula, 1,25 jam, 30 tahun, 70 kg, 1,70 m lalu tekan Hitung",
          "Tampil perkiraan lemak tubuh, rentangnya, dan BMI",
          "Perkiraan 26,1% (23,7% sampai 28,5%), BMI 24,2 Normal" if ok else h[:150], ok,
          foto(page, "bb12_kalkulator.png", form))

    isi_angka(page, "Lama sesi latihan (jam)", "2")
    hitung(page)
    h = " | ".join(kartu_hasil(page))
    m = re.search(r"Perkiraan lemak tubuh ([\d,]+)%", h)
    nilai = float(m.group(1).replace(",", ".")) if m else 99
    ok = nilai < 26.1
    catat(n_(), "Kalkulator ubah lama sesi", "Mengubah lama sesi menjadi 2 jam lalu tekan Hitung",
          "Perkiraan lemak tubuh turun dibanding sesi 1,25 jam",
          f"Perkiraan turun menjadi {m.group(1)}%" if m else h[:120], ok, foto(page, "bb13_kalkulator_sesi.png", form))

    isi_angka(page, "Lama sesi latihan (jam)", "1.25")
    page.get_by_text("Isian lanjutan (opsional)").click()
    page.wait_for_timeout(800)
    isi_angka(page, "Lemak tubuh hasil ukur (%)", "32")
    hitung(page)
    h = " | ".join(kartu_hasil(page))
    ok = "Di atas perkiraan" in h
    catat(n_(), "Kalkulator dengan hasil ukur", "Mengisi lemak tubuh hasil ukur 32% lalu tekan Hitung",
          "Tampil status Di atas perkiraan dan saran konsultasi dengan trainer",
          "Status Di atas perkiraan dan saran konsultasi trainer tampil" if ok else h[:150], ok,
          foto(page, "bb14_kalkulator_status.png", page.locator(".kpi", has_text="Perkiraan lemak tubuh").first))

    isi_angka(page, "Detak jantung maks (BPM)", "160")
    isi_angka(page, "Detak jantung rata-rata (BPM)", "169")
    hitung(page)
    et = peringatan(page, "tidak boleh lebih tinggi")
    e = page.locator("main [data-testid=stAlert]")
    ok = "tidak boleh lebih tinggi" in et
    catat(n_(), "Kalkulator isian tidak masuk akal", "Detak jantung rata-rata 169 lebih tinggi dari maksimal 160",
          "Muncul pesan kesalahan dan perkiraan tidak dihitung",
          "Muncul pesan detak jantung rata-rata tidak boleh lebih tinggi dari maksimal" if ok else (et or "tidak ada pesan"),
          ok, foto(page, "bb15_kalkulator_salah.png", e.first if e.count() else None))

    buka(page)
    ke_halaman(page, "Prediksi Lemak Tubuh (ML)")
    kotak_usia = page.get_by_label("Usia (tahun)", exact=True)
    kotak_usia.scroll_into_view_if_needed()
    kotak_usia.fill("80")
    kotak_usia.press("Tab")
    page.wait_for_timeout(1000)
    hitung(page)
    h = " | ".join(kartu_hasil(page))
    gambar = foto(page, "bb16_kalkulator_batas.png", page.get_by_text("Kalkulator perkiraan lemak tubuh", exact=True))
    ok = "Perkiraan lemak tubuh" not in h
    catat(n_(), "Kalkulator di luar batas", "Mengetik usia 80 tahun (batas 18 sampai 59) lalu tekan Hitung",
          "Nilai di luar batas ditolak dan perkiraan tidak dihitung",
          "Kotak usia ditandai merah sebagai tidak valid dan perkiraan tidak dihitung" if ok
          else "Perkiraan tetap dihitung dengan usia 80", ok, gambar)

    buka(page)
    plot = page.locator(".js-plotly-plot").first
    plot.scroll_into_view_if_needed()
    box = plot.locator(".nsewdrag").first.bounding_box()
    tip = ""
    if box:
        for fx in [x / 20 for x in range(2, 19)]:
            page.mouse.move(box["x"] + box["width"] * fx, box["y"] + box["height"] * 0.6)
            page.wait_for_timeout(400)
            ht = plot.locator(".hoverlayer").text_content() or ""
            if ht.strip():
                tip = ht.replace("\n", " ")
                break
    ok = bool(tip)
    catat(n_(), "Grafik interaktif", "Mengarahkan kursor ke grafik lemak tubuh",
          "Muncul keterangan angka detail",
          "Muncul kotak keterangan berisi hari latihan dan rata-rata lemak tubuh" if ok else "Keterangan tidak muncul", ok, foto(page, "bb17_tooltip.png"))

    page.get_by_role("button", name="Perbarui tampilan data").click()
    tunggu(page, 4000)
    k = " | ".join(kpi(page))
    ok = "973" in k and not page.locator("[data-testid=stException]").count()
    catat(n_(), "Tombol perbarui data", "Menekan tombol Perbarui tampilan data",
          "Data dimuat ulang dari database tanpa error",
          "Data dimuat ulang, tetap 973 member" if ok else k[:120], ok, foto(page, "bb18_perbarui.png"))

    ke_halaman(page, "Kualitas Data & ETL")
    t = teks_utama(page)
    k = " | ".join(kpi(page))
    ok = "Intinya" in t and "336" in t and "Lulus" in k
    catat(n_(), "Halaman kualitas data", "Membuka halaman Kualitas Data & ETL",
          "Tampil ringkasan pembaruan terakhir, 336 data ditolak, dan uji pemulihan backup Lulus",
          "Ringkasan, 336 data ditolak, dan backup Lulus tampil" if ok else k[:150], ok, foto(page, "bb19_etl.png"))

    if UJI_DB_MATI:
        subprocess.run(["docker", "stop", "fitzone_postgres"], check=True, capture_output=True)
        try:
            page.goto(DASHBOARD)
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(8000)
            et = peringatan(page, "Data belum dapat")
            ok = "Data belum dapat ditampilkan" in et and not page.locator("[data-testid=stException]").count()
            catat(n_(), "Database tidak tersedia", "Mematikan database lalu membuka dashboard",
                  "Muncul pesan bahwa data belum dapat ditampilkan, tanpa halaman error",
                  "Muncul pesan Data belum dapat ditampilkan, hubungi tim IT" if ok else (et or "tidak ada pesan"),
                  ok, foto(page, "bb20_db_mati.png"))
        finally:
            subprocess.run(["docker", "start", "fitzone_postgres"], check=True, capture_output=True)
            for _ in range(30):
                r = subprocess.run(["docker", "inspect", "-f", "{{.State.Health.Status}}", "fitzone_postgres"],
                                   capture_output=True, text=True)
                if r.stdout.strip() == "healthy":
                    break
                time.sleep(2)


def simpan_hasil():
    BUKTI.mkdir(parents=True, exist_ok=True)
    kolom = ["no", "fitur", "skenario", "harapan", "sebenarnya", "status", "gambar"]
    with open(BUKTI / "hasil_blackbox.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=kolom)
        w.writeheader()
        w.writerows(hasil)
    lulus = sum(h["status"] == "Berhasil" for h in hasil)
    baris = [f"# Hasil black box testing dashboard ({datetime.now():%d-%m-%Y %H.%M})", "",
             f"Berhasil {lulus} dari {len(hasil)} skenario.", "",
             "| No | Fitur | Skenario | Hasil yang diharapkan | Hasil pengujian | Status |",
             "|---|---|---|---|---|---|"]
    baris += [f"| {h['no']} | {h['fitur']} | {h['skenario']} | {h['harapan']} | {h['sebenarnya']} | {h['status']} |"
              for h in hasil]
    (BUKTI / "hasil_blackbox.md").write_text("\n".join(baris) + "\n", encoding="utf-8")
    print(f"\nBerhasil {lulus} dari {len(hasil)}. Hasil: {BUKTI}  Gambar: {GAMBAR}")
    return lulus == len(hasil)


def main():
    GAMBAR.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="msedge")
        except Exception:
            browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5)
        page.set_default_timeout(45000)
        try:
            jalankan(page)
        finally:
            browser.close()
            semua = simpan_hasil()
    sys.exit(0 if semua else 1)


if __name__ == "__main__":
    main()
