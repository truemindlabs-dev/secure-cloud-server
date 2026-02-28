"""
Secure Cloud Server — Railway/VPS Backend
==========================================
- E2E Encrypted: RSA-4096 + AES-256-GCM
- API Key auth (X-API-Key header)
- SQLite persistent storage
- CORS diaktifkan agar Base44 frontend bisa akses
"""

import os
import sqlite3
import logging
import secrets
from contextlib import contextmanager
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException, Depends, Security
from fastapi.security import APIKeyHeader
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.backends import default_backend

import uvicorn

# ─────────────────────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────────────────────
_KEY_FILE = "data/api.key"
os.makedirs("data/keys", exist_ok=True)

if os.getenv("API_KEY"):
    API_KEY = os.getenv("API_KEY")
elif os.path.exists(_KEY_FILE):
    with open(_KEY_FILE) as f:
        API_KEY = f.read().strip()
else:
    API_KEY = secrets.token_urlsafe(32)
    with open(_KEY_FILE, "w") as f:
        f.write(API_KEY)
    os.chmod(_KEY_FILE, 0o600)

# Domain Base44 kamu — ubah sesuai URL app kamu di base44
# Contoh: https://myapp.base44.app
# Gunakan "*" untuk development (tidak aman untuk production)
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*").split(",")

DB_PATH          = "data/securecloud.db"
PRIVATE_KEY_PATH = "data/keys/server_private.pem"
PUBLIC_KEY_PATH  = "data/keys/server_public.pem"
PORT             = int(os.getenv("PORT", 8000))  # Railway inject PORT otomatis

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler("data/audit.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("SecureCloud")

app = FastAPI(
    title="Secure Cloud — Railway Backend",
    description="E2E Encrypted API untuk Base44 Frontend",
    version="3.1.0"
)

# ── CORS — wajib agar Base44 bisa memanggil server ini ───────
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


# ─────────────────────────────────────────────────────────────
# AUTH
# ─────────────────────────────────────────────────────────────
def verify_api_key(key: Optional[str] = Security(api_key_header)):
    if key != API_KEY:
        logger.warning("Akses ditolak — API Key tidak valid.")
        raise HTTPException(status_code=403, detail="Invalid or missing API Key.")
    return key


# ─────────────────────────────────────────────────────────────
# DATABASE
# ─────────────────────────────────────────────────────────────
def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS encrypted_data (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                data_key      TEXT NOT NULL UNIQUE,
                ciphertext    TEXT NOT NULL,
                nonce         TEXT NOT NULL,
                encrypted_key TEXT NOT NULL,
                created_at    TEXT DEFAULT (datetime('now')),
                updated_at    TEXT DEFAULT (datetime('now'))
            )
        """)
        conn.commit()
    logger.info("Database siap: %s", DB_PATH)

@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────────
# ENCRYPTION ENGINE
# ─────────────────────────────────────────────────────────────
class EncryptionEngine:
    def __init__(self):
        if os.path.exists(PRIVATE_KEY_PATH):
            self._load_keys()
            logger.info("RSA key pair loaded dari disk.")
        else:
            self._generate_and_save_keys()
            logger.info("RSA-4096 key pair baru dibuat dan disimpan.")

    def _generate_and_save_keys(self):
        self._private_key = rsa.generate_private_key(
            public_exponent=65537, key_size=4096, backend=default_backend()
        )
        self._public_key = self._private_key.public_key()
        with open(PRIVATE_KEY_PATH, "wb") as f:
            f.write(self._private_key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.TraditionalOpenSSL,
                serialization.NoEncryption()
            ))
        os.chmod(PRIVATE_KEY_PATH, 0o600)
        with open(PUBLIC_KEY_PATH, "wb") as f:
            f.write(self._public_key.public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo
            ))

    def _load_keys(self):
        with open(PRIVATE_KEY_PATH, "rb") as f:
            self._private_key = serialization.load_pem_private_key(
                f.read(), password=None, backend=default_backend()
            )
        self._public_key = self._private_key.public_key()

    @property
    def public_key_pem(self) -> str:
        return self._public_key.public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo
        ).decode()

    def encrypt(self, plaintext: str) -> dict:
        data       = plaintext.encode()
        aes_key    = AESGCM.generate_key(bit_length=256)
        nonce      = os.urandom(12)
        ciphertext = AESGCM(aes_key).encrypt(nonce, data, None)
        encrypted_key = self._public_key.encrypt(
            aes_key,
            padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()),
                         algorithm=hashes.SHA256(), label=None)
        )
        return {
            "ciphertext":    ciphertext.hex(),
            "nonce":         nonce.hex(),
            "encrypted_key": encrypted_key.hex()
        }

    def decrypt(self, payload: dict) -> str:
        aes_key = self._private_key.decrypt(
            bytes.fromhex(payload["encrypted_key"]),
            padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()),
                         algorithm=hashes.SHA256(), label=None)
        )
        plaintext = AESGCM(aes_key).decrypt(
            bytes.fromhex(payload["nonce"]),
            bytes.fromhex(payload["ciphertext"]),
            None
        )
        return plaintext.decode()


# ─────────────────────────────────────────────────────────────
# STARTUP
# ─────────────────────────────────────────────────────────────
engine = EncryptionEngine()
init_db()

logger.info("=" * 55)
logger.info("API Key: %s", API_KEY)
logger.info("Port   : %s", PORT)
logger.info("Origins: %s", ALLOWED_ORIGINS)
logger.info("=" * 55)


# ─────────────────────────────────────────────────────────────
# MODELS
# ─────────────────────────────────────────────────────────────
class DataPayload(BaseModel):
    key: str
    value: str


# ─────────────────────────────────────────────────────────────
# ROUTES
# ─────────────────────────────────────────────────────────────
@app.get("/")
def health_check():
    return {"status": "Online", "version": "3.1.0", "encryption": "RSA-4096 + AES-256-GCM"}

@app.post("/store", tags=["Storage"])
def store_data(payload: DataPayload, _=Depends(verify_api_key)):
    encrypted = engine.encrypt(payload.value)
    with get_db() as conn:
        conn.execute("""
            INSERT INTO encrypted_data (data_key, ciphertext, nonce, encrypted_key, updated_at)
            VALUES (?, ?, ?, ?, datetime('now'))
            ON CONFLICT(data_key) DO UPDATE SET
                ciphertext    = excluded.ciphertext,
                nonce         = excluded.nonce,
                encrypted_key = excluded.encrypted_key,
                updated_at    = datetime('now')
        """, (payload.key, encrypted["ciphertext"], encrypted["nonce"], encrypted["encrypted_key"]))
        conn.commit()
    logger.info("Stored: %s", payload.key)
    return {"status": "stored", "key": payload.key}

@app.get("/retrieve/{key}", tags=["Storage"])
def retrieve_data(key: str, _=Depends(verify_api_key)):
    with get_db() as conn:
        row = conn.execute("""
            SELECT ciphertext, nonce, encrypted_key, created_at, updated_at
            FROM encrypted_data WHERE data_key = ?
        """, (key,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail=f"Key '{key}' tidak ditemukan.")
    plaintext = engine.decrypt({
        "ciphertext":    row["ciphertext"],
        "nonce":         row["nonce"],
        "encrypted_key": row["encrypted_key"]
    })
    logger.info("Retrieved: %s", key)
    return {"key": key, "value": plaintext, "created_at": row["created_at"], "updated_at": row["updated_at"]}

@app.get("/list", tags=["Storage"])
def list_keys(_=Depends(verify_api_key)):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT data_key, created_at, updated_at FROM encrypted_data ORDER BY updated_at DESC"
        ).fetchall()
    return {
        "keys": [{"key": r["data_key"], "created_at": r["created_at"], "updated_at": r["updated_at"]} for r in rows],
        "count": len(rows)
    }

@app.delete("/delete/{key}", tags=["Storage"])
def delete_data(key: str, _=Depends(verify_api_key)):
    with get_db() as conn:
        result = conn.execute("DELETE FROM encrypted_data WHERE data_key = ?", (key,))
        conn.commit()
        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail=f"Key '{key}' tidak ditemukan.")
    logger.info("Deleted: %s", key)
    return {"status": "deleted", "key": key}

@app.get("/audit-log", tags=["Admin"])
def get_audit_log(limit: int = 50, _=Depends(verify_api_key)):
    try:
        with open("data/audit.log", "r") as f:
            lines = f.readlines()[-limit:]
        return {"entries": lines, "count": len(lines)}
    except FileNotFoundError:
        return {"entries": [], "count": 0}


# ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    uvicorn.run("server:app", host="0.0.0.0", port=PORT, reload=False)
