"""Pantau perubahan formasi SSCASN (dijalankan GitHub Actions tiap 6 jam).

Mengambil data formasi dari API SSCASN, membandingkannya dengan data/snapshot.json.gz,
lalu menulis:
  data/perubahan.csv : log perubahan, terbaru di atas (dibaca Google Sheet via IMPORTDATA)
  data/status.csv    : waktu pengecekan terakhir dan ringkasannya
"""
import csv, gzip, json, os, sys, urllib.request, datetime

DIR = os.path.dirname(os.path.abspath(__file__))
SNAP = os.path.join(DIR, "data", "snapshot.json.gz")
LOG = os.path.join(DIR, "data", "perubahan.csv")
STATUS = os.path.join(DIR, "data", "status.csv")
API = "https://api-rekrutmen.bkn.go.id/portal/api"
HDR = {"User-Agent": "Mozilla/5.0", "Origin": "https://sscasn.bkn.go.id", "Accept-Encoding": "gzip"}
MAX_LOG = 5000
KOLOM = ["Tanggal Cek", "Status", "Seleksi", "Instansi", "Nama Jabatan", "Lokasi Formasi",
         "Jenis Formasi", "Kebutuhan Lama", "Kebutuhan Baru", "ID Formasi"]


def get(url):
    req = urllib.request.Request(url, headers=HDR)
    with urllib.request.urlopen(req, timeout=300) as r:
        raw = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
    d = json.loads(raw)
    if d.get("error") is not False or not isinstance(d.get("data"), list):
        raise RuntimeError(f"Respon tidak valid dari {url}: {d.get('message')}")
    return d["data"]


def ringkas(r):
    return {
        "seleksi": r.get("nama_event") or "",
        "instansi": r.get("instansi") or "",
        "jabatan": r.get("nama_jabatan") or "",
        "lokasi": " ".join((r.get("lokasi_formasi") or "").split()),
        "jenis": r.get("jenis_formasi") or "",
        "jumlah": r.get("jumlah") or 0,
    }


def tulis_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def main():
    wib = datetime.timezone(datetime.timedelta(hours=7))
    now = datetime.datetime.now(wib).strftime("%Y-%m-%d %H:%M WIB")
    baru = {}
    for ev in get(f"{API}/event"):
        for r in get(f"{API}/spf/{ev['event_id']}"):
            baru[r["id"]] = ringkas(r)
    if len(baru) < 1000:
        raise RuntimeError(f"Data formasi tidak wajar ({len(baru)} baris), snapshot tidak diubah.")

    lama = None
    if os.path.exists(SNAP):
        with gzip.open(SNAP, "rt", encoding="utf-8") as f:
            lama = json.load(f)

    rows = []
    if lama is not None:
        for i, b in baru.items():
            a = lama.get(i)
            if a is None:
                rows.append([now, "Baru", b["seleksi"], b["instansi"], b["jabatan"], b["lokasi"], b["jenis"], "", b["jumlah"], i])
            elif a["jumlah"] != b["jumlah"]:
                rows.append([now, "Kuota berubah", b["seleksi"], b["instansi"], b["jabatan"], b["lokasi"], b["jenis"], a["jumlah"], b["jumlah"], i])
            elif (a["jabatan"], a["lokasi"], a["jenis"]) != (b["jabatan"], b["lokasi"], b["jenis"]):
                rows.append([now, "Data berubah", b["seleksi"], b["instansi"], b["jabatan"], b["lokasi"], b["jenis"], a["jumlah"], b["jumlah"], i])
        for i, a in lama.items():
            if i not in baru:
                rows.append([now, "Dihapus", a["seleksi"], a["instansi"], a["jabatan"], a["lokasi"], a["jenis"], a["jumlah"], "", i])

    # Log: baris baru di atas, riwayat lama di bawah (maks. MAX_LOG baris)
    lama_rows = []
    if os.path.exists(LOG):
        with open(LOG, newline="", encoding="utf-8") as f:
            lama_rows = list(csv.reader(f))[1:]
    tulis_csv(LOG, KOLOM, (rows + lama_rows)[:MAX_LOG])

    ket = "data awal pemantauan" if lama is None else f"{len(rows)} perubahan"
    tulis_csv(STATUS, ["Terakhir dicek", "Total formasi", "Ringkasan"], [[now, len(baru), ket]])

    os.makedirs(os.path.dirname(SNAP), exist_ok=True)
    with gzip.open(SNAP, "wt", encoding="utf-8") as f:
        json.dump(baru, f, ensure_ascii=False)
    print(f"{now}: {len(baru)} formasi, {ket}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("GAGAL:", e)
        sys.exit(1)
