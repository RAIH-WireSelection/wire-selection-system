# Wire Selection System

Sistem pemandu dan validasi pengambilan kabel berbasis computer vision untuk lini produksi wire harness.
Sistem memantau tangan operator dengan kamera (deteksi sarung tangan YOLO + marker AprilTag), mencocokkan
setiap pengambilan dengan slot pada perintah kerja, memberi peringatan bila terjadi salah ambil, dan
mencatat seluruh proses ke database untuk ditampilkan pada dashboard web supervisor.

## Struktur Repositori

```
HandDetection/                Aplikasi desktop operator
├── src/
│   ├── program.py            Aplikasi utama (GUI CustomTkinter, kamera, YOLO, AprilTag, logika validasi)
│   ├── kalibrasi.py          Jendela kalibrasi kamera / area kerja (4 tag AprilTag)
│   ├── assets/RAIHv3.pt      Model YOLO deteksi sarung tangan
│   ├── assets/IMG/           Ikon, logo, diagram alur
│   ├── Database/             barcode_data.xlsx (contoh) dan wireselection.sql (skema)
│   └── DataUser/             data_user.xlsx (contoh)
├── INSTALLATION/             Panduan instalasi Linux, rungui.sh, rungui.desktop
├── MANUALS/                  Manual teknis (phpMyAdmin, venv, kamera, ikon desktop)
├── launch_wire_selection.vbs Peluncur Windows (Laragon + aplikasi)
├── requirements.txt          Dependensi (Linux)
└── requirements-windows.txt  Dependensi (Windows, versi terkunci)

HandDetection-Server/         Server dashboard monitoring
├── server.py                 Server HTTP + REST API (tanpa framework web)
├── dashboard.html            Halaman dashboard
├── daatseed.py               Pengisi data uji untuk dashboard
├── requirements.txt          pymysql, openpyxl
└── .env.example              Contoh konfigurasi (salin menjadi .env)
```

## Kebutuhan

- Python 3.10 atau lebih baru (dikembangkan dengan Python 3.12)
- MariaDB / MySQL (Laragon di Windows, atau MariaDB + phpMyAdmin di Ubuntu)
- Kamera USB yang mendukung MJPG 640x480 @ 30 fps
- Marker AprilTag 16h5 (sisi 5 cm) pada sarung tangan operator
- Opsional: GPU NVIDIA RTX dengan CUDA untuk inferensi YOLO
- Linux: `mpg123` untuk suara buzzer (`sudo apt install mpg123`)

## Instalasi Singkat

1. **Database** — impor `HandDetection/src/Database/wireselection.sql` (membuat database `wireselection`
   beserta tabel `logproses` dan `logdeteksi`).
2. **Aplikasi desktop**
   ```bash
   cd HandDetection
   python -m venv .venv
   # Windows: .venv\Scripts\activate    Linux: source .venv/bin/activate
   pip install -r requirements-windows.txt   # atau requirements.txt di Linux
   ```
   Isi `DB_PASSWORD` dan konfigurasi database lain di bagian atas `src/program.py`.
3. **Server dashboard**
   ```bash
   cd HandDetection-Server
   python -m venv .venv
   pip install -r requirements.txt
   cp .env.example .env      # lalu isi DB_PASSWORD dan ADMIN_PIN
   python server.py          # buka http://localhost:8000
   ```
4. **Data master** — ganti file contoh `barcode_data.xlsx` dan `data_user.xlsx` dengan data produksi.
   File contoh berisi barcode `BC000001`–`BC000004` dan user `OP0001`/`OP0002` untuk uji coba.
5. **Suara peringatan** — letakkan berkas `buzzer.mp3` di folder `HandDetection/src/`.

Aplikasi dijalankan dari folder `HandDetection`:

```bash
python src/program.py
```

Path folder pada `program.py` (data Excel dan lokasi server) serta pada `launch_wire_selection.vbs`,
`rungui.sh`, dan `rungui.desktop` perlu disesuaikan dengan lokasi instalasi.

## Catatan Keamanan

- Berkas `.env` dan kredensial database tidak disimpan di repositori.
- Data produksi (perintah kerja dan data operator) tidak disertakan; repositori hanya berisi data contoh.

## Dokumentasi

Spesifikasi lengkap sistem tersedia pada dokumen SRS (Software Requirements Specification) Wire Selection System.

## Tim

Politeknik Negeri Batam
