#!/bin/bash

echo "+==================================================+"
echo "|              WIRE SELECTION SYSTEM               |"
echo "+==================================================+"
echo "|                                                  |"
echo "| [!] HARAP TUNGGU...                              |"
echo "| Sedang mengaktifkan environment & memuat YOLO... |"
echo "|                                                  |"
echo "+==================================================+"

source "/home/ilham/WIRE SELECTION/venv/bin/activate"

cd "/home/ilham/WIRE SELECTION"

#__NV_PRIME_RENDER_OFFLOAD=1 \
#__GLX_VENDOR_LIBRARY_NAME=nvidia \

echo ""
echo "[✓] Proses berhasil! Harap tunggu hingga aplikasi terbuka."
echo ""

python3 "/home/ilham/WIRE SELECTION/UiBerdikari/GUI/finalcode1.py"




