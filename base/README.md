# APK asas

`FITPRAY_v2.1.11.apk` ialah input yang dinyahkod, ditampal dan dibina semula oleh `scripts/build.py`.

| Medan | Nilai |
|---|---|
| Pakej | `com.lhzl.fitpray` |
| Nama versi | `2.1.11` |
| Version code | `47` |
| Saiz | 65,113,786 bait |
| SHA-256 | `81b25adfb4a4062ac44d9d420fa17a8cae43324556953e96eaf0ee92bace5f49` |
| Pustaka asli | `lib/arm64-v8a/*.so` (6 fail, disimpan tanpa mampatan) |

## Sumber

Fail ini ialah **APK universal standalone** v2.1.11 (47) yang dihasilkan daripada muat turun **XAPK** di cermin APKPure (`https://d.apkpure.com/b/XAPK/com.lhzl.fitpray?versionCode=47`, 66,258,804 bait, dimuat turun pada 22 Disember 2026).

XAPK tersebut mengandungi APK asas (`com.lhzl.fitpray.apk`, 62,594,997 bait) serta 19 split konfigurasi:

- `config.arm64_v8a.apk` — 6 pustaka `lib/arm64-v8a/*.so`
- `config.xhdpi.apk` — sumber drawable xhdpi
- 17 split bahasa (`config.ar`, `config.de`, `config.en`, `config.es`, `config.fr`, `config.hi`, `config.in`, `config.it`, `config.ja`, `config.ko`, `config.my`, `config.pt`, `config.ru`, `config.th`, `config.tr`, `config.vi`, `config.zh`)

APK asas sahaja (62,594,997 bait) **tidak boleh dipasang sendiri**: manifestnya mengandungi `isSplitRequired`/`requiredSplitTypes` untuk split `base__abi` dan `base__density`, jadi PackageManager menolaknya dengan amaran seperti "App not compatible with your phone". Splits juga mengandungi pustaka asli dan sumber terjemahan.

## Cara APK universal dijana

Split diekstrak daripada XAPK ke satu folder, kemudian digabungkan dengan **APKEditor 1.4.9** ([REAndroid/APKEditor](https://github.com/REAndroid/APKEditor), Apache-2.0):

```bash
mkdir splits && cd splits
unzip ../fitpray.xapk '*.apk'
java -jar APKEditor-1.4.9.jar m -i . -o ../FITPRAY_v2.1.11.apk
```

APKEditor menggabungkan `resources.arsc`, `res/`, `lib/` dan manifest, serta membuang atribut split (`isSplitRequired`, `requiredSplitTypes`, `splitTypes`) dan mengekalkan `android:extractNativeLibs="false"`. APKEditor tidak diperlukan untuk membina semula mod; hanya `base/FITPRAY_v2.1.11.apk` yang telah digabungkan diperlukan.

Kesan pada konfigurasi peranti: XAPK yang tersedia hanya menyertakan split `arm64_v8a`, jadi APK ini menyokong peranti **64-bit ARM** sahaja. Tiada split `armeabi-v7a`, `x86` atau `x86_64`.

Ciri waktu solat asal menggunakan pengiraan PrayTimes tempatan (lalai MWL, Fajr 18°, Isha 17°) dan tiada pilihan JAKIM.

## Jika anda mempunyai APK asal sendiri

1. Simpan fail sebagai `base/FITPRAY_v2.1.11.apk` (atau guna `--base <laluan>`).
2. Pastikan versi `2.1.11` (47). `scripts/apply_smali_patch.py` menyemak versi ini sebelum menampal; jangan guna `--allow-other-version` tanpa memeriksa susun atur daftar `PrayFragment.prayTime()` secara manual.
3. Pastikan APK yang diberi ialah **standalone** (bukan APK asas daripada App Bundle). Jika ia split base, gabungkan dengan splitnya dahulu (contohnya menggunakan APKEditor seperti di atas) atau gunakan split set lengkap; `scripts/verify_apk.py` akan gagal jika manifest masih memerlukan split.
4. Bina semula:

   ```powershell
   python scripts/build.py --clean
   ```

5. Bandingkan waktu solat yang dipaparkan dengan jadual JAKIM.

## Kenapa APK asal sendiri lebih baik

- Anda tahu fail itu memang dipasang pada peranti anda dan tidak diubah suai pihak ketiga.
- Jika hash APK asal berbeza daripada jadual di atas, kandungan dalaman (atau versi tepat) mungkin berbeza walaupun nombor versi sama.
- APK daripada cermin pihak ketiga tidak disahkan oleh LHZL/FITPRAY; projek ini hanya menggunakannya sebagai asas teknikal untuk menampal waktu solat.

## Nota tandatangan

APK mod ditandatangani semula dengan kunci projek ini (`signing/keystore.properties`), bukan kunci asal. Oleh itu ia tidak boleh dipasang sebagai kemas kini ke atas aplikasi asal; nyahpasang dahulu.
