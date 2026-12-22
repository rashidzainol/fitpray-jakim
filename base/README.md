# APK asas

`FITPRAY_v2.1.11.apk` ialah input yang dinyahkod, ditampal dan dibina semula oleh `scripts/build.py`.

| Medan | Nilai |
|---|---|
| Pakej | `com.lhzl.fitpray` |
| Nama versi | `2.1.11` |
| Version code | `47` |
| Saiz | 62,594,997 bait |
| SHA-256 | `2c65f772afc757dc602ba588dfe4ba728f76e87080478f0906209421b29b19df` |

## Sumber

Fail ini ialah salinan APK v2.1.11 (47) yang dimuat turun daripada cermin APKPure. Ia **bukan** APK yang diambil terus daripada peranti atau akaun pemilik aplikasi. Ciri waktu solat asal menggunakan pengiraan PrayTimes tempatan (lalai MWL, Fajr 18°, Isha 17°) dan tiada pilihan JAKIM.

Jika anda mempunyai APK asal sendiri (contohnya diekstrak daripada peranti sendiri):

1. Simpan fail sebagai `base/FITPRAY_v2.1.11.apk` (atau guna `--base <laluan>`).
2. Pastikan versi `2.1.11` (47). `scripts/apply_smali_patch.py` menyemak versi ini sebelum menampal; jangan guna `--allow-other-version` tanpa memeriksa susun atur daftar `PrayFragment.prayTime()` secara manual.
3. Bina semula:

   ```powershell
   python scripts/build.py --clean
   ```

4. Bandingkan waktu solat yang dipaparkan dengan jadual JAKIM.

## Kenapa APK asal sendiri lebih baik

- Anda tahu fail itu memang dipasang pada peranti anda dan tidak diubah suai pihak ketiga.
- Jika hash APK asal berbeza daripada jadual di atas, kandungan dalaman (atau versi tepat) mungkin berbeza walaupun nombor versi sama.
- APK daripada cermin pihak ketiga tidak disahkan oleh LHZL/FITPRAY; projek ini hanya menggunakannya sebagai asas teknikal untuk menampal waktu solat.

## Nota tandatangan

APK mod ditandatangani semula dengan kunci projek ini (`signing/keystore.properties`), bukan kunci asal. Oleh itu ia tidak boleh dipasang sebagai kemas kini ke atas aplikasi asal; nyahpasang dahulu.
