===================================================================
                       PANDUAN INSTALASI
===================================================================

Sebelum memulai, pastikan semua langkah di bawah ini diikuti dengan benar:

1. Prasyarat Sistem:
   Pastikan PHPMyAdmin sudah terinstal di PC Anda. Jika belum, 
   silakan buka panduan instalasinya di folder: HandDetection/MANUALS.

2. Pemindahan Folder Aplikasi:
   Pindahkan atau salin folder "WIRE SELECTION" ke dalam folder "Home" (~/).

3. Setup Virtual Environment & Dependensi (Penting untuk Python):
Buka Terminal, lalu jalankan perintah berikut secara berurutan untuk
membuat lingkungan Python yang bersih dan menginstal seluruh library:

cd "~/WIRE SELECTION"
python3 -m venv venv
source venv/bin/activate

pip install -r requirements.txt

4. Pemindahan File Shortcut:
   - Pindahkan file "rungui.desktop" ke folder "Desktop".
   - Pindahkan file "rungui.sh" ke folder "Home" (~/).

5. Konfigurasi Jalur (Path):
   Buka file "rungui.desktop" dan "rungui.sh" menggunakan teks editor, 
   lalu sesuaikan jalur direktori (path) di dalamnya agar cocok dengan 
   lokasi folder di PC Anda.

6. Aktivasi Izin Eksekusi (Penting untuk Linux):
   Buka Terminal, lalu jalankan perintah berikut untuk memberikan izin eksekusi:
   
   chmod +x ~/rungui.sh
   chmod +x ~/Desktop/rungui.desktop

7. Mengaktifkan Shortcut di Desktop:
   Pergi ke Desktop Anda, klik kanan pada file "rungui.desktop", 
   lalu pilih/klik opsi "Allow Launching" agar aplikasi bisa berjalan 
   saat diklik.


