# mp-connector

Tool untuk menghubungkan data marketplace (Shopee, Tokopedia, TikTok) dengan agen AI berbasis CrewAI.

## Setup

1. Buat virtual environment dan install dependensi:

   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. Salin `.env.example` menjadi `.env`, lalu isi API key milikmu sendiri.

3. Jalankan aplikasi:

   ```
   python app.py
   ```

## Catatan

Jangan pernah commit file `.env` atau API key ke repository.
