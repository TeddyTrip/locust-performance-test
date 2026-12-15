# Locust Performance Test (`locust-performance-test`)

Dokumentasi pengujian performa berbasis **Locust** hasil migrasi dari skenario JMeter (`.jmx`), lengkap dengan panduan menjalankan lewat Web UI dan CLI/manual (macOS, Linux, Windows), mode *headless*, serta GitHub Actions CI.

---

## Struktur Proyek

```text
locust-performance-test/
├── .github/
│   └── workflows/
│       └── performance.yml
├── reference/
│   └── triv-web-stress-test.jmx
├── reports/
├── tests/
│   └── check_migration.py
├── .gitignore
├── Start Locust.command
├── locust.conf
├── locustfile.py
├── README.md
├── requirements.txt
└── VALIDATION.md


## Cara Menjalankan (Web UI & Manual / CLI)

Nilai bawaan proyek di locust.conf:
- host (sesuaikan dengan target yang diizinkan; jangan menembak host asli tanpa izin)
- users = 10
- spawn-rate = 0.3333333333333333
- run-time = 60s
- web-host = 127.0.0.1, web-port = 8089
- Custom parameter di locustfile.py: --think-time (>= 0), --connect-timeout (> 0), --response-timeout (> 0)

## Menjalankan Lewat Web UI

>> mac OS

cd /path/to/locust-performance-test
chmod +x "Start Locust.command"
./"Start Locust.command"

cd /path/to/locust-performance-test
source .venv/bin/activate
python -m locust -f locustfile.py


>> Linux

cd /path/to/locust-performance-test
source .venv/bin/activate
python -m locust -f locustfile.py


>> Windows (Powershell)

cd D:\Kerjaan\Automation\locust-performance-test
.\.venv\Scripts\Activate.ps1
python -m locust -f locustfile.py



## Menjalankan Manual / CLI (Mengikuti Konfigurasi locust.conf)

>> macOS

cd /path/to/locust-performance-test
source .venv/bin/activate
mkdir -p reports
python -m locust --headless \
  --csv reports/run \
  --html reports/run.html \
  --exit-code-on-error 1


>> Windows (Powershell)

cd D:\Kerjaan\Automation\locust-performance-test
.\.venv\Scripts\Activate.ps1
mkdir -Force reports | Out-Null
python -m locust --headless `
  --csv reports/run `
  --html reports/run.html `
  --exit-code-on-error 1



## Cara Membaca Hasil Pengujian

1. Metrik Utama
RPS (Requests Per Second / req/s): Jumlah request per detik yang diproses oleh Locust selama pengujian. Semakin stabil dan tinggi tanpa lonjakan error, semakin baik throughput pada beban tersebut.

p95 dan p99 (Percentiles):

p95: 95% request selesai lebih cepat atau sama dengan nilai waktu respons ini; hanya 5% terlama yang melebihinya.

p99: 99% request selesai lebih cepat atau sama dengan nilai ini; membantu mendeteksi tail latency (kelambatan ekstrem pada sebagian kecil request).

Utamakan membaca p95/p99 daripada rata-rata (Avg) saja karena rata-rata mudah tertutup oleh mayoritas request cepat.

Failures (# fails / persentase gagal): Jumlah atau persentase request yang gagal (status HTTP tidak sesuai ekspektasi, connection error, atau timeout). Dengan --exit-code-on-error 1, adanya kegagalan akan membuat proses mengembalikan exit code nonzero.

2. Perbedaan Concurrent Users vs Users per Jam
Concurrent Users (users / active users): Jumlah user simulasi yang aktif secara bersamaan pada waktu yang sama selama pengujian berjalan.

Users per Jam: Perkiraan akumulasi user atau sesi yang datang dalam rentang waktu 1 jam (tidak sama dengan jumlah user yang aktif bersamaan pada satu detik yang sama). Jumlah concurrent users jauh lebih menentukan tekanan langsung ke server pada satu saat dibanding total user per jam.

Batasan Skenario Saat Ini
Tidak ada render JavaScript: Locust (HttpUser berbasis requests) mengirim permintaan HTTP langsung ke endpoint target dan tidak menjalankan browser atau mengeksekusi skrip JS/CSS di halaman.

Tidak ada validasi isi halaman (DOM / konten HTML): Validasi saat ini berfokus pada status HTTP (seperti status 200 setelah redirect) serta connect/response timeout, bukan memeriksa elemen UI, teks konten, atau aset statis di dalam respons.



## Menjalankan Headless dan CI (GitHub Actions)

>> Mode Headless Local

mkdir -Force reports | Out-Null
python -m locust -f locustfile.py --headless `
  -H [https://target-kamu.id](https://target-kamu.id) `
  -u 10 `
  -r 0.3333333333333333 `
  -t 60s `
  --think-time 1.0 `
  --connect-timeout 5.0 `
  --response-timeout 10.0 `
  --csv reports/run `
  --html reports/run.html `
  --exit-code-on-error 1


## CI lewat GitHub Actions (.github/workflows/performance.yml)

Workflow menggunakan pemicu manual workflow_dispatch dengan input: target, users, spawn_rate, duration, think_time, connect_timeout, dan response_timeout.

Memiliki pengaturan concurrency agar tidak ada dua run berjalan bersamaan.

Menyiapkan Python 3.12, menginstal dependensi, menjalankan Locust dalam mode --headless dengan --exit-code-on-error 1 (sehingga exit code nonzero jika ada request gagal), dan mengunggah folder reports/ sebagai artifact (locust-reports) dengan retensi 7 hari (if: always()).
