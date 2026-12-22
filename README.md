# FITPRAY JAKIM Mod

Mod tidak rasmi untuk **FITPRAY** Android (`com.lhzl.fitpray`, versi 2.1.11, versionCode 47) yang menambah **jadual rasmi JAKIM e-Solat** serta pilihan algoritma **Indonesia (Kemenag)** dan **Singapore (MUIS)** pada waktu solat, tanpa mengganggu pilihan algoritma sedia ada.

Hanya bahagian waktu solat dan pembaca kompas (kiblat) diubah. Nama pakej, versi, UI, ciri lain dan `AlgorithmId` asal dikekalkan.

> **Nota status:** ujian JVM (semua 60 zon × 365 hari × 2 tahun, 160 bandar, carian zon, cache, kemas kini dalam talian, gate algoritma dan offset kaedah) lulus. Ujian pada peranti fizikal, kompas/kiblat dan penyegerakan jam belum dijalankan dalam persekitaran pembangunan ini — sila uji pada telefon sebelum edaran meluas.

---

## Apa yang mod ini buat

- Mengenal pasti **zon JAKIM** daripada koordinat (poligon daerah ADM2 untuk 60 zon).
- Membundel jadual rasmi e-Solat **2026 dan 2027** untuk semua 60 zon secara **offline** dalam APK.
- Untuk tahun lain (contoh 2028+), memuat turun jadual tahunan terus daripada endpoint e-Solat JAKIM, menyimpannya dalam cache peribadi aplikasi, dan memohonnya pada muat semula seterusnya.
- Memetakan medan rasmi ke senarai waktu FITPRAY (`prayLists`):

  | Paparan FITPRAY | Sumber JAKIM |
  |---|---|
  | Subuh (Fajr) | `fajr` |
  | Syuruk | `syuruk` |
  | Zohor (Dhuhr) | `dhuhr` |
  | Asar (Asr) | `asr` |
  | Terbenam / Maghrib | `maghrib` |
  | Isyak (Isha) | `isha` |
  | Tengah malam | `(((syuruk + maghrib) / 2) + 720) % 1440` |

- Offset waktu solat (`prayer_offset_time`) pengguna **masih dikenakan** selepas waktu JAKIM dipasang.
- Lokasi di luar poligon Malaysia (atau di luar kotak sempadan Malaysia) tidak diubah — aplikasi terus guna tingkah laku asal.
- Untuk titik pantai/pelabuhan yang jatuh sedikit di luar poligon (contoh Kudat), carian menggunakan toleransi **0.02° (~2.2 km)** kepada poligon terdekat. Singapura dan lokasi jauh di luar Malaysia ditolak.
- Menambah tiga pilihan baharu dalam **Prayer time algorithm** (sebelum **Custom**, yang kekal sebagai item terakhir):
  - **JAKIM e-Solat** — jadual rasmi JAKIM digunakan untuk koordinat dalam Malaysia.
  - **Indonesia (Kemenag)** — Fajr 20°, Isha 18°, ihtiyat +2 minit pada Subuh, Zohor, Asar, Maghrib dan Isyak serta −2 minit pada Syuruk.
  - **Singapore (MUIS)** — Fajr 20°, Isha 18°, tambahan +1 minit pada Zohor.
- Pilihan algoritma sedia ada (Karachi, ISNA, MWL, Umm Al-Qura, Egyptian, Tehran, Jafari, Custom) tidak diubah. Offset waktu solat pengguna ditambah di atas offset kaedah baharu.
- Membaiki kompas kiblat untuk peranti yang mempunyai masalah sensor (contoh Honor/MagicOS): utamakan sensor **rotation vector**, jatuh balik kepada akselerometer + magnetometer jika tiada, pastikan `Compass` dicipta dan dimulakan dalam `TowardsFragment.onStart()` walaupun callback GPS/geocoder tidak berlaku, dan paparkan petunjuk jika sensor disekat oleh sistem.
- Membaiki arah kiblat: bearing dikira daripada koordinat bandar tersimpan (`locationLat`/`locationLng` atau `custom_city`, bukan `(0, 0)` yang memberi ~58.5°), dikira semula apabila `LocationEvent` tiba, dan anak panah diputar ke `kiblat - azimuth` (bukan `-azimuth`).

### Perkara yang perlu diketahui

- **Aktifkan JAKIM e-Solat:** waktu rasmi JAKIM hanya digunakan apabila **JAKIM e-Solat** dipilih dalam tetapan **Prayer time algorithm**. Jika pilihan lain (termasuk MWL lalai) digunakan, FITPRAY mengira waktu mengikut pilihan itu seperti biasa. Ini membolehkan semua algoritma wujud bersama tanpa saling menimpa.
- **Tandatangan berbeza:** APK ini ditandatangani dengan kunci baharu, bukan kunci asal FITPRAY/LHZL. Nyahpasang aplikasi asal dahulu; kemas kini di tempat tidak mungkin tanpa kunci asal. Data aplikasi asal akan hilang jika tidak dibackup.
- **Tahun di luar 2026–2027:** jika peranti offline dan tahun belum ada dalam cache, mod tidak dapat memohon waktu JAKIM dan FITPRAY akan memaparkan pengiraan asal sehingga muat turun berjaya. Muat turun berlaku di latar belakang dan UI disegarkan melalui `updatePray()`.
- **Data e-Solat boleh berubah:** JAKIM boleh mengemas kini jadual. Jalankan `scripts/fetch_esolat.py` dan bina semula aset jika perlu.
- **Kod zon:** mod kekal dengan 60 kod zon JAKIM sedia ada. Jika JAKIM memperkenalkan kod/zon baharu pada masa depan, peta dan senarai zon perlu dikemas kini.
- **Bukan rasmi:** projek ini tidak bergabung dengan FITPRAY, LHZL atau JAKIM.
- **APK standalone:** `base/FITPRAY_v2.1.11.apk` ialah APK universal v2.1.11 (47) yang digabungkan daripada XAPK APKPure (APK asas + semua split konfigurasi) menggunakan APKEditor 1.4.9, supaya boleh dipasang terus tanpa split. Butiran dan langkah gabungan: `base/README.md`. Jika anda mempunyai APK asal sendiri, ganti fail ini dan bina semula.
- **Seni bina:** APK mengandungi pustaka asli `arm64-v8a` sahaja (mengikut split yang tersedia dalam XAPK); peranti 32-bit `armeabi-v7a` tidak disokong oleh binaan ini.

---

## Struktur repositori

```text
fitpray-jakim/
├─ assets/jakim/                 Aset binari yang dibundel ke dalam APK
│  ├─ geo_60zones.bin            Poligon 60 zon JAKIM (JKG1)
│  └─ times_2026_2027.bin        Waktu rasmi 60 zon × 2 tahun × 365 hari (JKT1)
├─ base/
│  ├─ FITPRAY_v2.1.11.apk        APK universal standalone untuk ditampal (arm64-v8a)
│  └─ README.md                  Butiran APK asas, split XAPK dan cara ganti
├─ data/
│  ├─ esolat/2026, 2027/         Respons mentah e-Solat (60 fail setiap tahun)
│  ├─ geo/                       Poligon ADM2 + pemetaan daerah → zon JAKIM
│  ├─ zones.json                 Senarai 60 zon JAKIM
│  └─ my_cities.json             Senarai bandar FITPRAY (untuk ujian)
├─ docs/DATA.md                  Format binari, sumber data dan lesen
├─ scripts/
│  ├─ build.py                   Bina → tampal smali → d8 → apktool → zipalign → tandatangan → sahkan
│  ├─ fetch_esolat.py            Muat turun jadual tahunan JAKIM
│  ├─ build_assets.py            Jana aset JKG1/JKT1 secara deterministik
│  ├─ make_testdata.py           Jana fixture ujian
│  ├─ apply_smali_patch.py       Tampal resource, senarai/params algoritma, hook prayTime() dan offset kaedah
│  ├─ make_keystore.py           Cipta keystore + signing/keystore.properties
│  ├─ verify_apk.py              Sahkan kandungan, metadata dan hash APK
│  ├─ run_tests.py               Kompil dan jalankan ujian JVM
│  └─ project_tools.py           Pencarian JDK/Android SDK
├─ src/com/lhzl/fitpray/
│  ├─ utils/JakimPrayer.java     Helper utama (carian zon, bacaan aset/cache, fetch, apply)
│  └─ function/prayer/
│     ├─ PrayerAlgorithmExtras.java  Gate JAKIM + offset Kemenag/MUIS
│     └─ utiles/Compass.java     Kompas kiblat (rotation vector + fallback)
├─ tests/                        Ujian JVM, stub Android, fixture
├─ signing/                      Keystore & properties (rahsia, di-.gitignore)
├─ tools/apktool.jar             Apktool 2.12.1 (Apache-2.0)
└─ .github/workflows/tests.yml   CI: aset deterministik + ujian JVM
```

---

## Keperluan bina

- **Python 3.9+**
- **JDK 17+** (diuji dengan JDK 21) — `javac`, `java`, `keytool`
- **Android SDK**
  - Platform `android-36` (`platforms/android-36/android.jar`)
  - Build-tools `36.1.0` (`zipalign`, `lib/d8.jar`, `lib/apksigner.jar`, `aapt2`)
- **Apktool 2.12.1** — sudah disertakan di `tools/apktool.jar`

Skrip mencari JDK melalui `JAVA_HOME`/`PATH` dan Android SDK melalui `ANDROID_HOME`, `ANDROID_SDK_ROOT`, atau lokasi lalai (`%LOCALAPPDATA%\Android\Sdk`, `~/Android/Sdk`). Anda juga boleh nyatakan `--jdk`, `--sdk`, `--android-jar` dan `--build-tools`.

### Tandatangan

Kunci penandatangan **tidak** dijejak dalam Git. Fail tempatan yang diperlukan:

```text
signing/fitpray-jakim.keystore
signing/keystore.properties
```

Cipta baharu (jika belum ada):

```powershell
python scripts/make_keystore.py
```

Atau salin `signing/keystore.properties.example` kepada `signing/keystore.properties` dan isi nilai kunci sedia ada. **Backup kedua-dua fail di luar repo** — semua keluaran masa depan mesti ditandatangani dengan kunci yang sama supaya boleh dipasang sebagai kemas kini.

---

## Bina APK

Semua contoh dari akar repositori.

### Windows (PowerShell)

```powershell
$env:JAVA_HOME = "C:\path\to\jdk-21"
python scripts/build.py            # guna semula pokok apktool yang telah dinyahkod
python scripts/build.py --clean    # nyahkod semula APK asas dari awal
```

### Linux / macOS

```bash
export JAVA_HOME=/path/to/jdk-21
python3 scripts/build.py
```

Hasil:

```text
dist/FITPRAY_v2.1.11_JAKIM.apk
dist/FITPRAY_v2.1.11_JAKIM.apk.sha256
```

Langkah yang dijalankan oleh `scripts/build.py`:

1. `apktool d base/FITPRAY_v2.1.11.apk -o build/apk_out`
2. `apply_smali_patch.py` menambah 6 string/ID baharu, menyisipkan JAKIM/Indonesia/Singapore ke `PrayerAlgorithmActivity.listData()` sebelum Custom, mengajar `PrayFragment.paramsChoose()` nama baharu, memasukkan panggilan offset `PrayerAlgorithmExtras.applyMethodOffsets(...)` selepas array `tune` dibentuk, memasukkan `JakimPrayer.applyFromHost(context, prayLists, this)` pada label `:cond_b` dalam `PrayFragment.prayTime()` (sebelum gelung offset), dan membuang kelas Compass asal.
3. Salin `assets/jakim/*.bin` yang telah disahkan hash.
4. `javac` (Java 8 bytecode, `android.jar`) + `d8 --release --min-api 23` → `build/dexout/classes.dex` (mengandungi `JakimPrayer`, `PrayerAlgorithmExtras` dan `Compass`; SHA-256 semasa: `4f5f98c0…03168`).
5. `apktool b` → buang APK belum ditandatangan → **tambah** `classes6.dex` ke dalam ZIP.
6. `zipalign -f -p 4` → `apksigner sign` (v1, v2, v3) → `apksigner verify`.
7. `verify_apk.py`: semak ZIP, 6 dex, 2 aset JAKIM (hash + header), `resources.arsc` tidak dimampatkan, 6 pustaka `lib/arm64-v8a/*.so` dimampatkan-tak (stored) untuk `extractNativeLibs=false`, manifest tanpa `isSplitRequired`/`requiredSplitTypes`, metadata pakej/versi dan `native-code: 'arm64-v8a'` melalui `aapt2`, dan tulis fail `.sha256`.

Pilihan berguna:

```text
--base <apk>         APK asas lain (lihat base/README.md)
--out <apk>          Laluan output
--keystore <file>    Override storeFile
--ks-alias <alias>   Override keyAlias
--ks-pass <pass>     Override storePassword
--key-pass <pass>    Override keyPassword
--clean              Nyahkod semula APK asas dari awal
--skip-verify        Langkau pengesahan akhir (tidak disyorkan)
```

Nota: `apktool` menormalkan beberapa nama folder resource (contoh `-v4`, `-v21`, `-v23`) dan menandatangani semula APK. ID/nama resource, bilangan konfigurasi dan kandungan semantik dikekalkan; `apksigner` akan memberi amaran biasa tentang entri `META-INF/...` yang tidak dilindungi oleh tandatangan v1, tetapi v2/v3 melindungi keseluruhan APK.

---

## Pasang pada peranti

1. Backup data penting FITPRAY asal jika perlu.
2. Nyahpasang FITPRAY asal (`com.lhzl.fitpray`).
3. Pasang `FITPRAY_v2.1.11_JAKIM.apk` (benarkan "Install unknown apps" jika perlu).
4. Buka aplikasi, pilih lokasi Malaysia, buka tetapan **Prayer time algorithm** dan pilih **JAKIM e-Solat**, kemudian semak waktu solat berbanding [e-Solat JAKIM](https://www.e-solat.gov.my/).
5. Untuk Indonesia atau Singapura, pilih **Indonesia (Kemenag)** atau **Singapore (MUIS)** dalam senarai yang sama; **Custom** kekal di hujung senarai.
6. Uji juga: tukar lokasi ke luar Malaysia, tukar offset waktu solat, uji kompas kiblat (khususnya Honor/MagicOS) dan semak penyegerakan jam jika digunakan.

---

## Ujian

```powershell
python scripts/run_tests.py
# atau tanpa panggilan rangkaian langsung:
python scripts/run_tests.py --skip-online
```

Ujian menggunakan stub Android kecil di `tests/stubs/` dan `tests/lib/json-20240303.jar`, serta `android.jar` daripada SDK.

Liputan `TestJakim`:

- `ALL_ZONE_DAY_ROWS_OK 43800` — semua 60 zon × 365 hari × 2 tahun sepadan dengan data e-Solat mentah.
- `ALL_APP_CITIES_OK 160` — semua bandar Malaysia yang dibundel FITPRAY dipetakan ke zon yang dijangka.
- `OUTSIDE_POINTS_OK` — titik di luar Malaysia tidak diubah.
- `KUDAT_OK` — kes pantai dalam toleransi 2.2 km.
- `CACHE_2028_OK` — bacaan cache tahun lompat 2028 (fixture sintetik).
- `APPLY_FROM_HOST_OK` — resolusi lat/lon melalui reflection `PrayFragment` dan pemetaan ID waktu.
- `ALGORITHM_GATE_OK` — waktu rasmi JAKIM hanya digunakan apabila algoritma JAKIM dipilih; MWL/ISNA/Karachi/Makkah/Egypt/Tehran/Jafari/Custom/Indonesia/Singapore tidak ditimpa.
- `METHOD_OFFSETS_OK` — offset ihtiyat Kemenag (+2/−2) dan MUIS (+1 Zohor) ditambah di atas offset pengguna; kaedah lain tidak berubah.
- `WLY01_2026_12_22 06:01 07:13 13:14 16:37 19:12 19:12 20:26 01:12` — contoh output untuk Kuala Lumpur.

`TestOnline` mengesahkan `parseYear` terhadap data tempatan dan memanggil endpoint e-Solat sebenar (`PARSE_YEAR_LOCAL_OK 4392`, `LIVE_ESOLAT_DOWNLOAD_OK 4392`). Kegagalan rangkaian dilaporkan tetapi tidak menggagalkan suite.

Jana semula fixture selepas mengemas kini data:

```powershell
python scripts/fetch_esolat.py --years 2026 2027
python scripts/build_assets.py
python scripts/make_testdata.py
python scripts/run_tests.py
```

---

## Mengemas kini data e-Solat

```powershell
# Muat turun tahun baharu (fail sedia ada yang sah akan dilangkau)
python scripts/fetch_esolat.py --years 2028

# Paksa muat turun semula tahun tertentu / zon tertentu
python scripts/fetch_esolat.py --years 2026 --zones WLY01 JHR01 --force

# Jana semula aset binari + fixture
python scripts/build_assets.py
python scripts/make_testdata.py
```

Endpoint yang digunakan:

```text
POST https://www.e-solat.gov.my/index.php?r=esolatApi/takwimsolat&period=duration&zone=<ZON>
Content-Type: application/x-www-form-urlencoded

datestart=YYYY-01-01&dateend=YYYY-12-31
```

Tahun yang belum diterbitkan memulangkan `NO_RECORD!` dan akan dilaporkan tanpa menggagalkan muat turun tahun lain.

**Membundel tahun tambahan:** pada masa ini `JakimPrayer.java` dan `scripts/build_assets.py` (serta hash dalam `scripts/build.py`) diikat kepada dua tahun 2026–2027 (JKT1 `yearCount=2`, `daysPerYear=365`). Untuk membundel tahun lompat atau menambah tahun, kemas kini `BUNDLED_YEARS`, logik `readBundled()`/`getTimes()` dalam Java, dan jangkaan hash aset. Tanpa perubahan itu, tahun lain tetap berfungsi melalui muat turun + cache (cache menyokong 365/366 hari).

---

## Lesen dan atribusi

- Kod mod asli (Java, skrip, dokumentasi): MIT — lihat `LICENSE`.
- Data e-Solat: hak milik JAKIM; disimpan untuk kegunaan peribadi dan rujukan. Rujuk terma e-Solat sebelum edaran semula.
- Poligon ADM2: geoBoundaries (MYS ADM2, CC BY 3.0), dipetakan kepada zon JAKIM oleh [simplesolat-data](https://github.com/ragibkl/simplesolat-data) (MIT). Fail yang digunakan: `ss_MY-adm2-geojson-20261102.json` dan `ss_MY-adm2-mapping-20261102.json`.
- APK asas FITPRAY: hak milik LHZL/FITPRAY; disertakan hanya sebagai input tampalan.
- `tools/apktool.jar`: Apktool 2.12.1, Apache-2.0.
- `tests/lib/json-20240303.jar`: JSON-java (Maven `org.json:json:20240303`).

Butiran penuh dan format binari: [`docs/DATA.md`](docs/DATA.md), [`NOTICE.md`](NOTICE.md).
