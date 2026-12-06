# Pemantau formasi CPNS

GitHub Actions menjalankan `pantau.py` tiap 6 jam. Script mengambil data formasi publik dari
SSCASN, membandingkannya dengan data sebelumnya, lalu menulis:

- `data/perubahan.csv`: formasi baru, kuota berubah, dan formasi dihapus (terbaru di atas).
- `data/status.csv`: waktu pengecekan terakhir.

Tidak ada kata sandi atau kunci apa pun di repo ini.
