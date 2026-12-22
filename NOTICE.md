# Notis pihak ketiga

Lesen MIT dalam `LICENSE` hanya terpakai kepada kod, skrip dan dokumentasi asli projek ini (iaitu `src/`, `scripts/`, `tests/src/`, `tests/stubs/`, `docs/` dan `README.md`).

Fail berikut ialah karya pihak ketiga dan **tidak** dilesenkan di bawah MIT projek ini:

- `base/FITPRAY_v2.1.11.apk` — hak milik LHZL / FITPRAY. APK universal standalone yang digabungkan daripada APK asas dan split konfigurasi XAPK APKPure menggunakan APKEditor 1.4.9 (REAndroid, Apache-2.0); disertakan hanya sebagai input tampalan untuk kegunaan peribadi.
- `data/esolat/` — data jadual waktu solat daripada JAKIM e-Solat. Hak milik JAKIM; rujuk terma portal e-Solat untuk sebarang edaran semula.
- `data/geo/ss_MY-adm2-geojson-20261102.json` — sempadan ADM2 geoBoundaries (MYS), lesen CC BY 3.0 (https://www.geoboundaries.org). Diedarkan oleh simplesolat-data.
- `data/geo/ss_MY-adm2-mapping-20261102.json` — pemetaan zon daripada [ragibkl/simplesolat-data](https://github.com/ragibkl/simplesolat-data), lesen MIT.
- `data/my_cities.json` — disalin daripada APK FITPRAY (`assets/country/city/my.json`); hak milik FITPRAY/LHZL.
- `tools/apktool.jar` — Apktool 2.12.1, lesen Apache License 2.0 (https://github.com/iBotPeaches/Apktool).
- `tests/lib/json-20240303.jar` — JSON-java (`org.json:json:20240303`), public domain.

## Atribusi geoBoundaries / simplesolat-data

> Boundary data © geoBoundaries (MYS ADM2, CC BY 3.0), mapped to JAKIM prayer zones by simplesolat-data (MIT).

Perubahan yang dibuat pada data sempadan hanyalah penukaran koordinat kepada integer berskala 100000, pembuangan titik pendua berturutan, dan pembungkusan ke dalam format binari `JKG1`.
