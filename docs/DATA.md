# Format data dan provenance

Dokumen ini menerangkan fail data yang dijejak dalam repo, cara aset binari dijana, dan format yang dibaca oleh `src/com/lhzl/fitpray/utils/JakimPrayer.java`.

## 1. Sumber data

### 1.1 Jadual waktu solat (JAKIM e-Solat)

- Sumber: portal rasmi **JAKIM e-Solat**, `https://www.e-solat.gov.my/`
- Endpoint: `POST https://www.e-solat.gov.my/index.php?r=esolatApi/takwimsolat&period=duration&zone=<ZON>` dengan badan `datestart=YYYY-01-01&dateend=YYYY-12-31`.
- Fail disimpan: `data/esolat/<tahun>/<ZON>.json` (60 zon setiap tahun).
- Tahun dibundel: **2026** dan **2027**, dimuat turun pada **22 Disember 2026**.
- Setiap fail mengandungi 365 baris (`prayerTime`) dengan medan `date`, `fajr`, `syuruk`, `dhuhr`, `asr`, `maghrib`, `isha` (format `HH:MM:SS` waktu Malaysia, UTC+8).
- Tahun 2028 belum diterbitkan oleh e-Solat (`NO_RECORD!`); runtime akan cuba memuat turunnya apabila tahun tersebut diperlukan.

Medan yang digunakan oleh mod:

| Indeks JKT1 | Medan e-Solat | Widget FITPRAY (id) |
|---|---|---|
| 0 | `fajr` | Subuh (1) |
| 1 | `syuruk` | Syuruk (2) |
| 2 | `dhuhr` | Zohor (3) |
| 3 | `asr` | Asar (4) |
| 4 | `maghrib` | Terbenam (5) dan Maghrib (6) |
| 5 | `isha` | Isyak (7) |

Tengah malam (id 0) dikira daripada `syuruk` dan `maghrib` rasmi:

```text
midnight = (((syuruk + maghrib) / 2) + 720) % 1440
```

Nota: JAKIM boleh mengubah suai jadual dari semasa ke semasa. Jalankan `scripts/fetch_esolat.py --force` dan bina semula aset untuk mendapatkan snapshot terkini.

### 1.2 Poligon zon dan pemetaan

- `data/geo/ss_MY-adm2-geojson-20261102.json` — sempadan daerah ADM2 Malaysia (173 bentuk) daripada **geoBoundaries** (MYS ADM2), lesen **CC BY 3.0**, diedarkan oleh [simplesolat-data](https://github.com/ragibkl/simplesolat-data) di `https://simplesolat-data.netlify.app/geojson/MY-adm2-geojson-20261102.json`.
- `data/geo/ss_MY-adm2-mapping-20261102.json` — pemetaan `shapeName` → `{zone, state}` daripada simplesolat-data (`https://simplesolat-data.netlify.app/mappings/MY-adm2-mapping-20261102.json`), lesen MIT.
- `data/zones.json` — senarai tertib 60 kod JAKIM (`JHR01`…`WLY02`) dengan negeri dan daerah. Tertib ini menentukan indeks zon dalam aset JKT1/JKG1 dan mesti sepadan dengan array `ZONES` dalam `JakimPrayer.java`.
- Nota: simplesolat-data telah beralih kepada peta OSM bertarikh 2026-11-09 untuk versi terkini mereka. Repo ini menyimpan fail ADM2 bertarikh 2026-11-02 secara sengaja kerana ia telah diuji dengan semua bandar FITPRAY dan 60 zon. Untuk menukar peta, ganti fail di `data/geo/`, jana semula aset dan uji semula.

### 1.3 Senarai bandar ujian

- `data/my_cities.json` — disalin daripada `assets/country/city/my.json` dalam APK asas FITPRAY. Digunakan hanya untuk menjana `tests/data/cities.tsv` dan mengesahkan 160 bandar Malaysia.

### 1.4 Alat pihak ketiga

| Fail | Versi | Sumber | Lesen |
|---|---|---|---|
| `tools/apktool.jar` | 2.12.1 | https://github.com/iBotPeaches/Apktool/releases/tag/v2.12.1 | Apache-2.0 |
| `tests/lib/json-20240303.jar` | 20240303 | Maven `org.json:json:20240303` | Public domain (JSON-java) |
| `base/FITPRAY_v2.1.11.apk` | 2.1.11 (47) | XAPK APKPure, digabungkan (universal) dengan APKEditor 1.4.9; lihat `base/README.md` | Hak milik LHZL/FITPRAY |

APKEditor 1.4.9 (`https://github.com/REAndroid/APKEditor/releases/tag/V1.4.9`, Apache-2.0, SHA-256 `a9cd40df818845456be6d696de6110c89edf4b0a0580cb83438ed6b25a366e67`) hanya digunakan untuk menghasilkan APK asas universal daripada split XAPK dan tidak dijejak dalam repo.

SHA-256 fail yang dijejak:

```text
tools/apktool.jar              66cf4524a4a45a7f56567d08b2c9b6ec237bcdd78cee69fd4a59c8a0243aeafa
tests/lib/json-20240303.jar    3cf6cd6892e32e2b4c1c39e0f52f5248a2f5b37646fdfbb79a66b46b618414ed
base/FITPRAY_v2.1.11.apk       81b25adfb4a4062ac44d9d420fa17a8cae43324556953e96eaf0ee92bace5f49
```

## 2. Format binari

Semua integer adalah **little-endian**. Koordinat disimpan sebagai integer berskala `round(degree × 100000)`.

### 2.1 `assets/jakim/geo_60zones.bin` — `JKG1`

Dijana oleh `scripts/build_assets.py` daripada poligon ADM2. Saiz semasa: **411,224 bait** (394 poligon, 50,021 verteks, 4 lubang, 60 zon), SHA-256 `2eb88869027eccc5ba9b93a2fe252ece644dfd0dd05abbc235d13af7208489ea`.

```text
magic[4]                 "JKG1"
int32 polygonCount
repeat polygonCount:
    int32 zoneIndex      0..59 (indeks dalam data/zones.json)
    int32 minX, minY, maxX, maxY   (kotak sempadan, skala 100000)
    int32 outerCount
    int32 x, int32 y      × outerCount
    int32 holeCount
    repeat holeCount:
        int32 holePointCount
        int32 x, int32 y  × holePointCount
```

Carian zon dalam `JakimPrayer`:

1. Titik mesti berada dalam kotak sempadan Malaysia: latitud `0.5..7.8`, longitud `99.0..120.0`.
2. Uji point-in-polygon (ray casting) pada setiap poligon, tolak lubang.
3. Jika tiada poligon mengandungi titik, cari segi empat sama jarak terdekat dari tepi poligon Luar; jika jarak ≤ `NEAREST_MAX_SCALED` (`2000` unit = `0.02°`, ~2.2 km), guna zon itu. Ini menangani kes pantai seperti Kudat tanpa menerima Singapura.

### 2.2 `assets/jakim/times_2026_2027.bin` — `JKT1`

Dijana daripada fail e-Solat 2026 dan 2027. Saiz semasa: **525,616 bait**, SHA-256 `d01131b49c8ea126f4d58be8493cd204ebe5e3be2c1c22a1e595efcce78afbe5`.

```text
magic[4]                 "JKT1"
int32 zoneCount          = 60
int32 yearCount          = 2
int32 daysPerYear        = 365
// Data disusun: tahun (2026, 2027) → zon (0..59) → hari (0..364) → 6 medan
uint16 minutes[6]        fajr, syuruk, dhuhr, asr, maghrib, isha
```

- Saiz fail = `16 + 60 × 2 × 365 × 6 × 2 = 525,616` bait.
- Minit ialah minit waktu tempatan Malaysia sejak 00:00 (`0..1439`).
- `JakimPrayer.readBundled()` pada masa ini mengesahkan `zoneCount == 60`, `yearCount == 2`, `daysPerYear == 365` dan mengira `yearIndex = year - 2026`.

### 2.3 Cache runtime — `JKC1`

Disimpan dalam direktori fail peribadi aplikasi:

```text
<filesDir>/jakim_cache/<ZON>_<TAHUN>.bin
```

```text
magic[4]                 "JKC1"
int32 year
int32 dayCount           365 atau 366 (tahun lompat)
uint16 minutes[6]        × dayCount
```

- Saiz = `12 + dayCount × 12` bait.
- Dijana oleh `JakimPrayer.parseYear()` daripada respons e-Solat dan ditulis secara atomik (fail sementara + rename).
- Tahun 2028 (lompat) diuji dengan fixture sintetik `tests/data/files/jakim_cache/WLY01_2028.bin`.

## 3. Aliran runtime

```text
PrayFragment.prayTime()
   ├─ pilihan algoritma (prayerSetBean):
   │    ├─ JAKIM e-Solat / Indonesia (Kemenag) / Singapore (MUIS) → paramsChoose() = Custom (7)
   │    ├─ setFajrAngle / setIshaAngle daripada AlgorithmBean (20° / 18°)
   │    └─ kaedah sedia ada (Karachi … Jafari) kekal seperti asal
   ├─ bina array tune [Fajr, Syuruq, Dhuhr, Asr, Sunset, Maghrib, Isha] + offset Dhuhr pengguna
   ├─ PrayerAlgorithmExtras.applyMethodOffsets(host, tune):
   │    ├─ Indonesia (Kemenag) → +2 Fajr/Dhuhr/Asr/Sunset/Maghrib/Isha, −2 Sunrise
   │    ├─ Singapore (MUIS) → +1 Dhuhr
   │    └─ kaedah lain → tiada perubahan
   ├─ PrayTime.getPrayerTimes() (tuneTimes() menggunakan offset di atas)
   ├─ bina prayLists + salin bendera shock seperti asal
   ├─ JakimPrayer.applyFromHost(context, prayLists, this)
   │    ├─ gate: PrayerAlgorithmExtras.isJakimSelected(host) — hanya "JAKIM e-Solat"
   │    ├─ baca lat/lon melalui reflection (selectLat/selectLon, locationLat/locationLon, location, mActivity)
   │    ├─ findZone() → kod zon JAKIM (atau null jika luar Malaysia)
   │    ├─ getTimes():
   │    │    ├─ tahun 2026/2027 → readBundled() (aset JKT1)
   │    │    ├─ tahun lain → readCache() (JKC1)
   │    │    └─ tiada cache → requestFetch() (async HTTPS e-Solat; simpan JKC1; refreshHost via updatePray)
   │    ├─ tulis waktu ke PrayTimeBean mengikut id (0..7), bendera shock dikekalkan
   │    └─ pulangkan true/false
   └─ gelung offset pengguna (prayer_offset_time) seperti asal
```

- Kegagalan rangkaian dicuba semula selepas 10 minit (`RETRY_DELAY_MS`), dan hanya satu muat turun bagi setiap zon+tahun pada satu masa (`FETCHING`).
- Jika `applyFromHost()` mengembalikan `false` (termasuk bila algoritma bukan JAKIM), senarai asal FITPRAY tidak diubah.

### 3.1 Parameter kaedah tambahan

Nama algoritma dalam `PrayerAlgorithmExtras` mesti sepadan dengan string `algorithm_jakim`, `algorithm_indonesia` dan `algorithm_singapore` dalam `res/values/strings.xml`.

| Pilihan | Fajr | Isha | Offset kaedah | Rujukan |
|---|---|---|---|---|
| JAKIM e-Solat | — (data rasmi) | — (data rasmi) | Data rasmi JAKIM menggantikan pengiraan; fallback lalai 20° / 18° | Portal e-Solat JAKIM |
| Indonesia (Kemenag) | 20° | 18° | Ihtiyat +2 min (Subuh, Zohor, Asar, Maghrib, Isyak), −2 min (Syuruq) | Kriteria hisab Kemenag; ihtiyat ±2 minit |
| Singapore (MUIS) | 20° | 18° | Dhuhr +1 min | `adhan-java` `CalculationMethod.SINGAPORE` |

- Offset kaedah ditambah pada array `tune` PrayTime, iaitu **di atas** offset Dhuhr pengguna (`SpUtils "dhuhr"`). Offset `prayer_offset_time` pengguna kemudian dikenakan selepas waktu dikira.
- Untuk JAKIM, data rasmi menggantikan waktu selepas pengiraan; offset Dhuhr pengguna dan `prayer_offset_time` masih dikenakan selepas penggantian.

## 4. Kebolehulangan

- `scripts/build_assets.py` deterministik: output GeoJSON/JSON yang sama menghasilkan aset dengan SHA-256 yang sama (disemak dalam CI).
- Kompilasi `JakimPrayer.java`, `PrayerAlgorithmExtras.java` dan `Compass.java` dengan `javac -source 8 -target 8` (bootclasspath `android.jar` API 36) + `d8 --release --min-api 23` menghasilkan `classes.dex` dengan SHA-256 `4f5f98c0cc1cc2c02876494a3b34eee3d3eda7ede94ef9a5eb15761514d03168` (27,540 bait).
- APK akhir **tidak** mempunyai hash yang sama antara binaan kerana tandatangan dan metadata ZIP; kerana itu `scripts/verify_apk.py` mengesahkan kandungan (aset, dex, resources, metadata) dan bukan keseluruhan hash APK.
