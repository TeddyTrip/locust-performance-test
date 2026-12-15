---

### `VALIDATION.md`

```markdown
# Catatan Validasi Migrasi (`VALIDATION.md`)

Dokumen ini mencatat lingkungan pengujian, item yang sudah lulus diverifikasi, dan item yang belum diverifikasi pada migrasi skenario JMeter ke Locust.

---

## Environment yang Dipakai

- **Sistem Operasi**: Windows 10/11 (PowerShell)
- **Python**: Python 3.13 di lingkungan lokal (`.venv`); workflow CI target menggunakan Python 3.12
- **Framework**: Locust `2.48.0` (beserta dependensi seperti `flask`, `gevent`, `requests`)
- **Target Uji Saat Validasi**: Dummy HTTP server lokal di `127.0.0.1` (aman, tidak menembak *host*/server asli)

---

## Daftar yang Lulus Diverifikasi

- [x] `python -m locust --list` menampilkan `HomepageUser`
- [x] `python tests/check_migration.py` lulus seluruh skenario uji lokal terhadap *dummy server* `127.0.0.1`:
  - Penolakan `--think-time` negatif pada CLI sebelum *load* dimulai
  - Mode *headless* untuk redirect `302` ke `200` (sukses, exit code `0`, CSV & HTML terbentuk)
  - Mode *headless* untuk HTTP `503` (gagal, exit code nonzero, CSV & HTML terbentuk)
  - Mode *headless* untuk *read timeout* (gagal, exit code nonzero, CSV & HTML terbentuk)
  - Pengiriman header `User-Agent` dan `Connection: keep-alive`
  - Isolasi *cookie* antar iterasi (`cookies.clear()`)
  - Jeda antar iterasi mengikuti `--think-time`
  - Endpoint Web UI: kemunculan *custom field* (`think_time`, `connect_timeout`, `response_timeout`), penolakan input tidak valid (`HTTP 400`) pada `POST /swarm`, jeda awal sebelum *request* pertama, *auto-stop* saat `run-time` habis, *restart/stop*, serta unduhan HTML dan CSV
- [x] `python -m pip check` tidak menemukan konflik dependensi (`No broken requirements found.`)
- [x] Nilai bawaan di Web UI (`127.0.0.1:8089`) tampil sesuai konfigurasi tanpa menekan **Start** ke *host* asli

---