# Secure Cloud — Railway Backend + Base44 Frontend

[Base44 AI Frontend]  --HTTP + X-API-Key-->  [Railway Python Server]
     secureStorage.js                              server.py + SQLite

## File Structure

server.py                     <- Python backend (deploy ke Railway)
requirements.txt              <- Dependencies
railway.json                  <- Konfigurasi Railway
Procfile                      <- Start command
base44-frontend/
└── secureStorage.js          <- Paste ke Base44

## LANGKAH 1 — Deploy ke Railway

1. Push semua file ke GitHub repo baru
2. Buka railway.app/new → Deploy from GitHub
3. Pilih repo → Railway otomatis build & deploy

Set Environment Variables di Railway Dashboard → Variables:
- API_KEY     = buat sendiri (min. 32 karakter acak)
- ALLOWED_ORIGINS = https://app-kamu.base44.app

Catat URL Railway setelah deploy, contoh:
  https://secure-cloud-production.railway.app

## LANGKAH 2 — Setup di Base44

Edit base44-frontend/secureStorage.js:
  const BACKEND_URL = "https://secure-cloud-production.railway.app";
  const API_KEY     = "API_KEY_yang_sama_dengan_di_Railway";

Lalu paste/upload file itu ke Base44 → Code → Custom Files.

Gunakan di AI/komponen Base44:
  import { secureStore, secureRetrieve } from "./secureStorage";
  await secureStore("kunci", "nilai rahasia");
  const nilai = await secureRetrieve("kunci");

## Test

Buka di browser:
  https://secure-cloud-production.railway.app/

Harusnya muncul:
  { "status": "Online", "version": "3.1.0" }

## Keamanan

- API Key dicek di setiap request
- Data dienkripsi RSA-4096 + AES-256-GCM sebelum disimpan
- SQLite persisten — data tidak hilang saat redeploy
- RSA key pair disimpan di data/keys/ — jangan dihapus
- Set ALLOWED_ORIGINS ke domain Base44 spesifik untuk production
