# Hasil black box testing dashboard (14-12-2026 06.24)

Berhasil 20 dari 20 skenario.

| No | Fitur | Skenario | Hasil yang diharapkan | Hasil pengujian | Status |
|---|---|---|---|---|---|
| 1 | Membuka dashboard | Membuka http://localhost:8501 | Halaman Ringkasan Eksekutif tampil dengan logo FitZone dan menu 6 halaman | Halaman Ringkasan Eksekutif tampil | Berhasil |
| 2 | Kartu angka utama | Melihat kartu angka tanpa memilih kelompok member | 973 member, lemak 25,0%, 905 kkal, 3,3 hari per minggu, obesitas 19,7% | 973 member, 25,0%, 905 kkal, 3,3 hari, 19,7% | Berhasil |
| 3 | Navigasi halaman | Membuka keenam halaman dari menu di sisi kiri | Setiap halaman terbuka tanpa pesan error | Keenam halaman terbuka tanpa error | Berhasil |
| 4 | Pilih kelompok member | Memilih Jenis kelamin Perempuan | Muncul keterangan kelompok yang ditampilkan dan jumlah member berubah | Tampil keterangan Perempuan (462 member), angka dan grafik berubah | Berhasil |
| 5 | Pilihan gabungan | Memilih Perempuan, level Pemula, dan jenis latihan Yoga | Data menyempit sesuai ketiga pilihan | Tampil 32 member yang sesuai ketiga pilihan | Berhasil |
| 6 | Pilihan tanpa hasil | Memilih Laki-laki, Mahir, dan Kurus (tidak ada member) | Muncul peringatan tidak ada member yang cocok, tanpa error | Muncul peringatan Tidak ada member yang cocok dengan pilihan ini | Berhasil |
| 7 | Menghapus pilihan | Mengosongkan semua pilihan kelompok member | Kembali menampilkan semua 973 member | Kembali 973 member | Berhasil |
| 8 | Pilihan di halaman WHO | Memilih Perempuan lalu membuka Benchmark WHO | Angka WHO tidak berubah karena pilihan hanya berlaku untuk data member | Angka WHO sama sebelum dan sesudah memilih | Berhasil |
| 9 | Pilih indikator WHO | Mengganti indikator menjadi Rata-rata BMI | Grafik berganti sesuai indikator yang dipilih | Judul dan isi grafik berganti menjadi Rata-rata BMI | Berhasil |
| 10 | Pilih jenis kelamin WHO | Mengganti jenis kelamin di grafik negara menjadi Perempuan | Grafik 10 negara berubah sesuai jenis kelamin | Grafik menampilkan data Perempuan | Berhasil |
| 11 | Halaman perkiraan lemak | Membuka halaman Prediksi Lemak Tubuh (ML) | Tampil metode Random Forest, rata-rata meleset 2,38 poin, ketepatan 80,5%, 36 member perlu perhatian | Random Forest, 2,38 poin, 80,5%, 36 member | Berhasil |
| 12 | Kalkulator isian bawaan | Laki-laki, Pemula, 1,25 jam, 30 tahun, 70 kg, 1,70 m lalu tekan Hitung | Tampil perkiraan lemak tubuh, rentangnya, dan BMI | Perkiraan 26,1% (23,7% sampai 28,5%), BMI 24,2 Normal | Berhasil |
| 13 | Kalkulator ubah lama sesi | Mengubah lama sesi menjadi 2 jam lalu tekan Hitung | Perkiraan lemak tubuh turun dibanding sesi 1,25 jam | Perkiraan turun menjadi 20,0% | Berhasil |
| 14 | Kalkulator dengan hasil ukur | Mengisi lemak tubuh hasil ukur 32% lalu tekan Hitung | Tampil status Di atas perkiraan dan saran konsultasi dengan trainer | Status Di atas perkiraan dan saran konsultasi trainer tampil | Berhasil |
| 15 | Kalkulator isian tidak masuk akal | Detak jantung rata-rata 169 lebih tinggi dari maksimal 160 | Muncul pesan kesalahan dan perkiraan tidak dihitung | Muncul pesan detak jantung rata-rata tidak boleh lebih tinggi dari maksimal | Berhasil |
| 16 | Kalkulator di luar batas | Mengetik usia 80 tahun (batas 18 sampai 59) lalu tekan Hitung | Nilai di luar batas ditolak dan perkiraan tidak dihitung | Kotak usia ditandai merah sebagai tidak valid dan perkiraan tidak dihitung | Berhasil |
| 17 | Grafik interaktif | Mengarahkan kursor ke grafik lemak tubuh | Muncul keterangan angka detail | Muncul kotak keterangan berisi hari latihan dan rata-rata lemak tubuh | Berhasil |
| 18 | Tombol perbarui data | Menekan tombol Perbarui tampilan data | Data dimuat ulang dari database tanpa error | Data dimuat ulang, tetap 973 member | Berhasil |
| 19 | Halaman kualitas data | Membuka halaman Kualitas Data & ETL | Tampil ringkasan pembaruan terakhir, 336 data ditolak, dan uji pemulihan backup Lulus | Ringkasan, 336 data ditolak, dan backup Lulus tampil | Berhasil |
| 20 | Database tidak tersedia | Mematikan database lalu membuka dashboard | Muncul pesan bahwa data belum dapat ditampilkan, tanpa halaman error | Muncul pesan Data belum dapat ditampilkan, hubungi tim IT | Berhasil |
