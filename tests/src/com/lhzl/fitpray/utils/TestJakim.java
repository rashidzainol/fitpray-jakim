package com.lhzl.fitpray.utils;

import android.content.Context;
import android.location.Location;

import com.lhzl.fitpray.function.prayer.PrayerAlgorithmExtras;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Calendar;
import java.util.List;
import java.util.TimeZone;

public class TestJakim {
    static final String BASE = System.getProperty("fitpray.root", ".");
    static final String[] CODES = {
        "JHR01", "JHR02", "JHR03", "JHR04", "KDH01", "KDH02", "KDH03", "KDH04", "KDH05", "KDH06",
        "KDH07", "KTN01", "KTN02", "MLK01", "NGS01", "NGS02", "NGS03", "PHG01", "PHG02", "PHG03",
        "PHG04", "PHG05", "PHG06", "PHG07", "PRK01", "PRK02", "PRK03", "PRK04", "PRK05", "PRK06",
        "PRK07", "PLS01", "PNG01", "SBH01", "SBH02", "SBH03", "SBH04", "SBH05", "SBH06", "SBH07",
        "SBH08", "SBH09", "SWK01", "SWK02", "SWK03", "SWK04", "SWK05", "SWK06", "SWK07", "SWK08",
        "SWK09", "SGR01", "SGR02", "SGR03", "TRG01", "TRG02", "TRG03", "TRG04", "WLY01", "WLY02"
    };

    public static class Bean {
        private int id;
        private String time;
        public Bean(int id, String time) { this.id = id; this.time = time; }
        public int getId() { return id; }
        public String getTime() { return time; }
        public void setTime(String time) { this.time = time; }
    }

    public static class AlgoBean {
        private String name;
        AlgoBean(String name) { this.name = name; }
        public String getName() { return name; }
    }

    public static class SetBean {
        private String algorithmName;
        private AlgoBean algorithmBean;
        SetBean(String algorithmName, String beanName) {
            this.algorithmName = algorithmName;
            this.algorithmBean = beanName == null ? null : new AlgoBean(beanName);
        }
        public String getAlgorithmName() { return algorithmName; }
        public AlgoBean getAlgorithmBean() { return algorithmBean; }
    }

    public static class Host {
        private Context mActivity;
        private double selectLat;
        private double selectLon;
        private double locationLat;
        private double locationLon;
        private Location location;
        private Object prayerSetBean;
        Host(Context c, double slat, double slon, double llat, double llon, Location l) {
            mActivity = c; selectLat = slat; selectLon = slon; locationLat = llat; locationLon = llon; location = l;
            prayerSetBean = new SetBean(PrayerAlgorithmExtras.NAME_JAKIM, null);
        }
        Host withAlgorithm(String name) {
            prayerSetBean = new SetBean(name, null);
            return this;
        }
        Host withBeanOnly(String name) {
            prayerSetBean = new SetBean("", name);
            return this;
        }
        Host withNoPrayerSet() {
            prayerSetBean = null;
            return this;
        }
    }

    static List<Bean> newList() {
        List<Bean> list = new ArrayList<Bean>();
        int[] ids = {1, 2, 3, 4, 5, 6, 7, 0};
        for (int id : ids) {
            list.add(new Bean(id, "00:00"));
        }
        return list;
    }

    static String fmt(int m) {
        return (m / 60 < 10 ? "0" : "") + (m / 60) + ":" + (m % 60 < 10 ? "0" : "") + (m % 60);
    }

    static int zi(String code) {
        for (int i = 0; i < CODES.length; i++) if (CODES[i].equals(code)) return i;
        throw new RuntimeException("bad code " + code);
    }

    static void check(boolean cond, String msg) {
        if (!cond) throw new RuntimeException("CHECK FAILED: " + msg);
    }

    static void verify(List<Bean> list, int[] exp, String label) {
        check(list.get(0).getTime().equals(fmt(exp[0])), label + " fajr got " + list.get(0).getTime() + " exp " + fmt(exp[0]));
        check(list.get(1).getTime().equals(fmt(exp[1])), label + " syuruk got " + list.get(1).getTime() + " exp " + fmt(exp[1]));
        check(list.get(2).getTime().equals(fmt(exp[2])), label + " dhuhr got " + list.get(2).getTime() + " exp " + fmt(exp[2]));
        check(list.get(3).getTime().equals(fmt(exp[3])), label + " asr got " + list.get(3).getTime() + " exp " + fmt(exp[3]));
        check(list.get(4).getTime().equals(fmt(exp[4])), label + " sunset got " + list.get(4).getTime() + " exp " + fmt(exp[4]));
        check(list.get(5).getTime().equals(fmt(exp[4])), label + " maghrib got " + list.get(5).getTime() + " exp " + fmt(exp[4]));
        check(list.get(6).getTime().equals(fmt(exp[5])), label + " isha got " + list.get(6).getTime() + " exp " + fmt(exp[5]));
        int midnight = (((exp[1] + exp[4]) / 2) + 720) % 1440;
        check(list.get(7).getTime().equals(fmt(midnight)), label + " midnight got " + list.get(7).getTime() + " exp " + fmt(midnight));
    }

    public static void main(String[] args) throws Exception {
        Context ctx = new Context(new File(BASE, "tests/data"), new File(BASE, "assets"));
        // Load expected[yearIndex][zone][day][6]
        int[][][][] expected = new int[2][60][365][6];
        BufferedReader br = new BufferedReader(new InputStreamReader(new FileInputStream(new File(BASE, "tests/data/expected.tsv")), StandardCharsets.UTF_8));
        String line;
        int rows = 0;
        while ((line = br.readLine()) != null) {
            String[] p = line.split("\t");
            int y = rows / (60 * 365);
            int z = (rows % (60 * 365)) / 365;
            int d = rows % 365;
            for (int i = 0; i < 6; i++) expected[y][z][d][i] = Integer.parseInt(p[2 + i]);
            rows++;
        }
        br.close();
        check(rows == 43800, "expected row count " + rows);

        // Load zone points
        String[] zoneLat = new String[0];
        double[][] zpt = new double[60][2];
        br = new BufferedReader(new InputStreamReader(new FileInputStream(new File(BASE, "tests/data/zone_points.tsv")), StandardCharsets.UTF_8));
        int zc = 0;
        while ((line = br.readLine()) != null) {
            String[] p = line.split("\t");
            int z = zi(p[0]);
            zpt[z][0] = Double.parseDouble(p[1]);
            zpt[z][1] = Double.parseDouble(p[2]);
            zc++;
        }
        br.close();
        check(zc == 60, "zone points " + zc);

        int calls = 0;
        for (int yi = 0; yi < 2; yi++) {
            int year = 2026 + yi;
            for (int z = 0; z < 60; z++) {
                for (int d = 0; d < 365; d++) {
                    List<Bean> list = newList();
                    boolean ok = JakimPrayer.applyForDate(ctx, list, zpt[z][0], zpt[z][1], year, d, null);
                    check(ok, "apply failed " + CODES[z] + " " + year + " " + d);
                    verify(list, expected[yi][z][d], CODES[z] + " " + year + " " + d);
                    calls++;
                }
            }
        }
        System.out.println("ALL_ZONE_DAY_ROWS_OK " + calls);

        // 160 app cities (including Kudat just outside polygon)
        Calendar cal = Calendar.getInstance(TimeZone.getTimeZone("Asia/Kuala_Lumpur"));
        int todayYear = cal.get(Calendar.YEAR);
        int todayDoy = cal.get(Calendar.DAY_OF_YEAR) - 1;
        int testYearIdx = 0;
        int testDay = 100;
        br = new BufferedReader(new InputStreamReader(new FileInputStream(new File(BASE, "tests/data/cities.tsv")), StandardCharsets.UTF_8));
        int cityCount = 0;
        while ((line = br.readLine()) != null) {
            String[] p = line.split("\t");
            double lat = Double.parseDouble(p[1]);
            double lon = Double.parseDouble(p[2]);
            int z = zi(p[3]);
            List<Bean> list = newList();
            boolean ok = JakimPrayer.applyForDate(ctx, list, lat, lon, 2026, testDay, null);
            check(ok, "city apply failed " + p[0]);
            verify(list, expected[0][z][testDay], "city " + p[0]);
            cityCount++;
        }
        br.close();
        check(cityCount == 160, "city count " + cityCount);
        System.out.println("ALL_APP_CITIES_OK " + cityCount);

        // Non-Malaysia points must not be overridden
        double[][] outside = {{1.3521, 103.8198}, {-6.2, 106.8166}, {51.5074, -0.1278}, {13.7563, 100.5018}, {2.1896, 102.2501 - 3.0}};
        for (double[] pt : outside) {
            List<Bean> list = newList();
            boolean ok = JakimPrayer.applyForDate(ctx, list, pt[0], pt[1], 2026, 100, null);
            check(!ok, "outside should fail " + pt[0] + "," + pt[1]);
            check(list.get(0).getTime().equals("00:00"), "outside list modified");
        }
        System.out.println("OUTSIDE_POINTS_OK");

        // Kudat explicit should map to SBH05
        {
            List<Bean> list = newList();
            check(JakimPrayer.applyForDate(ctx, list, 6.88732, 116.82364, 2026, 100, null), "Kudat apply");
            verify(list, expected[0][zi("SBH05")][100], "Kudat");
            System.out.println("KUDAT_OK");
        }

        // 2028 offline cache path (leap year)
        {
            List<Bean> list = newList();
            check(JakimPrayer.applyForDate(ctx, list, 3.1412, 101.68653, 2028, 0, null), "2028 day0 apply");
            verify(list, expected[1][zi("WLY01")][0], "2028 cache day0");
            list = newList();
            check(JakimPrayer.applyForDate(ctx, list, 3.1412, 101.68653, 2028, 365, null), "2028 day365 apply");
            verify(list, expected[1][zi("WLY01")][364], "2028 cache day365");
            System.out.println("CACHE_2028_OK");
        }

        // applyFromHost paths (current Malaysia date, test runs in 2026)
        if (todayYear == 2026 || todayYear == 2027) {
            Host h1 = new Host(ctx, 3.1412, 101.68653, 0, 0, null);
            List<Bean> list = newList();
            check(JakimPrayer.applyFromHost(ctx, list, h1), "host select apply");
            verify(list, expected[todayYear - 2026][zi("WLY01")][todayDoy], "host select today");

            Host h2 = new Host(ctx, 0, 0, 5.9749, 116.0724, null);
            list = newList();
            check(JakimPrayer.applyFromHost(ctx, list, h2), "host locationLat apply");
            verify(list, expected[todayYear - 2026][zi("SBH07")][todayDoy], "host locationLat today");

            Host h3 = new Host(ctx, 0, 0, 0, 0, new Location(3.1412, 101.68653));
            list = newList();
            check(JakimPrayer.applyFromHost(ctx, list, h3), "host Location apply");
            verify(list, expected[todayYear - 2026][zi("WLY01")][todayDoy], "host Location today");

            Host h4 = new Host(ctx, 1.3521, 103.8198, 0, 0, null);
            list = newList();
            check(!JakimPrayer.applyFromHost(ctx, list, h4), "host Singapore should fail");

            list = newList();
            check(JakimPrayer.applyFromHost(null, list, h1), "host null context fallback");
            verify(list, expected[todayYear - 2026][zi("WLY01")][todayDoy], "host null context today");
            System.out.println("APPLY_FROM_HOST_OK");
        } else {
            System.out.println("APPLY_FROM_HOST_SKIPPED year=" + todayYear);
        }

        // In-place list with arbitrary ids and existing shock flags unaffected
        {
            List<Bean> list = newList();
            Bean b = new Bean(42, "keep");
            list.add(b);
            check(JakimPrayer.applyForDate(ctx, list, 3.1412, 101.68653, 2026, 355, null), "extra bean apply");
            check(b.getTime().equals("keep"), "unknown id should not change");
            System.out.println("WLY01_2026_12_22 " + list.get(0).getTime() + " " + list.get(1).getTime() + " " + list.get(2).getTime() + " " + list.get(3).getTime() + " " + list.get(4).getTime() + " " + list.get(5).getTime() + " " + list.get(6).getTime() + " " + list.get(7).getTime());
        }
        // Calculation method gate: official JAKIM times are only applied when
        // "JAKIM e-Solat" is the selected algorithm. Other methods must keep
        // their own calculated times untouched.
        if (todayYear == 2026 || todayYear == 2027) {
            String[] nonJakim = {
                "Muslim World League", "ISNA", "Karachi", "Umm Al-Qura",
                "Egyptian", "Tehran", "Jafari", "Custom",
                PrayerAlgorithmExtras.NAME_INDONESIA, PrayerAlgorithmExtras.NAME_SINGAPORE
            };
            Host gateHost = new Host(ctx, 3.1412, 101.68653, 0, 0, null);
            for (String name : nonJakim) {
                gateHost.withAlgorithm(name);
                List<Bean> list = newList();
                check(!JakimPrayer.applyFromHost(ctx, list, gateHost), "gate should skip " + name);
                check(list.get(0).getTime().equals("00:00"), "gate modified list for " + name);
            }
            gateHost.withBeanOnly(PrayerAlgorithmExtras.NAME_JAKIM);
            List<Bean> beanOnlyList = newList();
            check(JakimPrayer.applyFromHost(ctx, beanOnlyList, gateHost), "gate bean fallback");
            verify(beanOnlyList, expected[todayYear - 2026][zi("WLY01")][todayDoy], "gate bean fallback today");
            gateHost.withNoPrayerSet();
            List<Bean> noSetList = newList();
            check(!JakimPrayer.applyFromHost(ctx, noSetList, gateHost), "gate null prayerSetBean");
            check(noSetList.get(0).getTime().equals("00:00"), "gate null set modified list");
            System.out.println("ALGORITHM_GATE_OK");
        }

        // Method-specific offsets added on top of user offsets.
        {
            check("JAKIM e-Solat".equals(PrayerAlgorithmExtras.NAME_JAKIM), "JAKIM name constant");
            check("Indonesia (Kemenag)".equals(PrayerAlgorithmExtras.NAME_INDONESIA), "Indonesia name constant");
            check("Singapore (MUIS)".equals(PrayerAlgorithmExtras.NAME_SINGAPORE), "Singapore name constant");

            Host offsetHost = new Host(ctx, 3.1412, 101.68653, 0, 0, null);
            String[] unchanged = {
                PrayerAlgorithmExtras.NAME_JAKIM, "Muslim World League", "ISNA", "Karachi",
                "Umm Al-Qura", "Egyptian", "Tehran", "Jafari", "Custom"
            };
            for (String name : unchanged) {
                offsetHost.withAlgorithm(name);
                int[] offsets = {0, 0, 3, 0, 0, 0, 0};
                PrayerAlgorithmExtras.applyMethodOffsets(offsetHost, offsets);
                for (int i = 0; i < offsets.length; i++) {
                    check(offsets[i] == (i == 2 ? 3 : 0), "offset changed for " + name + " index " + i);
                }
            }

            offsetHost.withAlgorithm(PrayerAlgorithmExtras.NAME_INDONESIA);
            int[] indo = {0, 0, 3, 0, 0, 0, 0};
            PrayerAlgorithmExtras.applyMethodOffsets(offsetHost, indo);
            int[] expectIndo = {2, -2, 5, 2, 2, 2, 2};
            for (int i = 0; i < indo.length; i++) {
                check(indo[i] == expectIndo[i], "Indonesia offset index " + i + " got " + indo[i]);
            }

            offsetHost.withAlgorithm(PrayerAlgorithmExtras.NAME_SINGAPORE);
            int[] sgp = {0, 0, 3, 0, 0, 0, 0};
            PrayerAlgorithmExtras.applyMethodOffsets(offsetHost, sgp);
            int[] expectSgp = {0, 0, 4, 0, 0, 0, 0};
            for (int i = 0; i < sgp.length; i++) {
                check(sgp[i] == expectSgp[i], "Singapore offset index " + i + " got " + sgp[i]);
            }

            // Null host / too-short arrays must be harmless.
            int[] untouched = {0, 0, 3, 0, 0, 0, 0};
            PrayerAlgorithmExtras.applyMethodOffsets(null, untouched);
            PrayerAlgorithmExtras.applyMethodOffsets(offsetHost, null);
            PrayerAlgorithmExtras.applyMethodOffsets(offsetHost, new int[2]);
            check(untouched[2] == 3, "null host modified offsets");
            System.out.println("METHOD_OFFSETS_OK");
        }

        System.out.println("ALL_TESTS_PASSED");
    }
}
