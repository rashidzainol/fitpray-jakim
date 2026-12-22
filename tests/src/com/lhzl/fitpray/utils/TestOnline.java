package com.lhzl.fitpray.utils;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStreamReader;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Arrays;

public class TestOnline {
    static final String BASE = System.getProperty("fitpray.root", ".");

    public static void main(String[] args) throws Exception {
        Method parseYear = JakimPrayer.class.getDeclaredMethod("parseYear", String.class, int.class);
        parseYear.setAccessible(true);
        File f = new File(BASE, "data/esolat/2026/WLY01.json");
        String json = new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8);
        byte[] local = (byte[]) parseYear.invoke(null, json, 2026);
        if (local == null) throw new RuntimeException("parseYear returned null");
        if (local.length != 12 + 365 * 12) throw new RuntimeException("bad length " + local.length);
        if (local[0] != 'J' || local[1] != 'K' || local[2] != 'C' || local[3] != '1') throw new RuntimeException("bad magic");

        // Compare every day against the prebuilt expected values for WLY01 2026.
        int[] expected = new int[365 * 6];
        BufferedReader br = new BufferedReader(new InputStreamReader(new FileInputStream(new File(BASE, "tests/data/expected.tsv")), StandardCharsets.UTF_8));
        int zoneIndex = TestJakim.zi("WLY01");
        for (int row = 0; row < 60 * 365; row++) {
            String line = br.readLine();
            if (row >= zoneIndex * 365 && row < (zoneIndex + 1) * 365) {
                String[] p = line.split("\t");
                int d = row - zoneIndex * 365;
                for (int i = 0; i < 6; i++) expected[d * 6 + i] = Integer.parseInt(p[2 + i]);
            }
        }
        br.close();
        for (int i = 0; i < expected.length; i++) {
            int off = 12 + i * 2;
            int got = (local[off] & 0xff) | ((local[off + 1] & 0xff) << 8);
            if (got != expected[i]) throw new RuntimeException("mismatch day " + (i / 6) + " field " + (i % 6) + " got " + got + " expected " + expected[i]);
        }
        System.out.println("PARSE_YEAR_LOCAL_OK " + local.length);

        // Also exercise the real HTTPS endpoint. If offline, this is reported but not fatal.
        Method downloadYear = JakimPrayer.class.getDeclaredMethod("downloadYear", String.class, int.class);
        downloadYear.setAccessible(true);
        try {
            byte[] live = (byte[]) downloadYear.invoke(null, "WLY01", 2026);
            if (live == null) throw new RuntimeException("live returned null");
            if (!Arrays.equals(live, local)) throw new RuntimeException("live bytes differ from local parse");
            System.out.println("LIVE_ESOLAT_DOWNLOAD_OK " + live.length);
        } catch (Throwable t) {
            System.out.println("LIVE_ESOLAT_DOWNLOAD_UNAVAILABLE " + t.getCause());
        }
    }
}
