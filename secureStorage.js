/**
 * secureStorage.js — Base44 Frontend
 * =====================================
 * Paste file ini ke Base44 sebagai Custom Code / API Integration.
 * 
 * Ganti BACKEND_URL dan API_KEY sesuai deployment Railway kamu.
 * Lebih baik simpan API_KEY di Base44 Secrets, bukan hardcode.
 */

// ── Konfigurasi — WAJIB diubah ────────────────────────────────
const BACKEND_URL = "https://your-app.railway.app"; // URL Railway kamu
const API_KEY     = "ISI_API_KEY_DARI_DATA_API_KEY"; // API Key dari Railway log

// ─────────────────────────────────────────────────────────────
// SECURE STORAGE CLIENT
// ─────────────────────────────────────────────────────────────

const headers = {
  "Content-Type": "application/json",
  "X-API-Key": API_KEY,
};

/**
 * Simpan data terenkripsi ke Railway backend.
 * @param {string} key   - Nama/identifier data
 * @param {string} value - Nilai yang ingin disimpan
 */
export async function secureStore(key, value) {
  const res = await fetch(`${BACKEND_URL}/store`, {
    method: "POST",
    headers,
    body: JSON.stringify({ key, value }),
  });
  if (!res.ok) throw new Error(`Store gagal: ${await res.text()}`);
  return await res.json();
}

/**
 * Ambil dan dekripsi data dari Railway backend.
 * @param {string} key - Nama/identifier data
 * @returns {string} nilai asli (sudah didekripsi)
 */
export async function secureRetrieve(key) {
  const res = await fetch(`${BACKEND_URL}/retrieve/${encodeURIComponent(key)}`, {
    method: "GET",
    headers,
  });
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`Retrieve gagal: ${await res.text()}`);
  const data = await res.json();
  return data.value;
}

/**
 * Daftar semua key yang tersimpan.
 * @returns {Array<{key, created_at, updated_at}>}
 */
export async function secureList() {
  const res = await fetch(`${BACKEND_URL}/list`, {
    method: "GET",
    headers,
  });
  if (!res.ok) throw new Error(`List gagal: ${await res.text()}`);
  return (await res.json()).keys;
}

/**
 * Hapus data berdasarkan key.
 * @param {string} key
 */
export async function secureDelete(key) {
  const res = await fetch(`${BACKEND_URL}/delete/${encodeURIComponent(key)}`, {
    method: "DELETE",
    headers,
  });
  if (!res.ok) throw new Error(`Delete gagal: ${await res.text()}`);
  return await res.json();
}

/**
 * Cek apakah Railway backend aktif.
 */
export async function checkBackend() {
  try {
    const res = await fetch(`${BACKEND_URL}/`, { method: "GET" });
    return await res.json();
  } catch {
    return { status: "Offline" };
  }
}


// ─────────────────────────────────────────────────────────────
// CONTOH PEMAKAIAN DI BASE44
// ─────────────────────────────────────────────────────────────
/*

import { secureStore, secureRetrieve, secureList, secureDelete, checkBackend } from "./secureStorage";

// Cek backend aktif
const status = await checkBackend();
console.log(status); // { status: "Online", version: "3.1.0" }

// Simpan data AI
await secureStore("openai_key", "sk-abc123...");
await secureStore("user_config", JSON.stringify({ theme: "dark", lang: "id" }));

// Ambil data
const apiKey = await secureRetrieve("openai_key");
const config = JSON.parse(await secureRetrieve("user_config"));

// Daftar semua
const keys = await secureList();

// Hapus
await secureDelete("openai_key");

*/
