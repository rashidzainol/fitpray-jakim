package com.lhzl.fitpray.utils;

import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.lang.reflect.Method;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Calendar;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TimeZone;

/**
 * Overrides FITPRAY's locally calculated prayer times with official JAKIM
 * (e-Solat) timetable data for Malaysian coordinates.
 *
 * 2026 and 2027 are bundled offline. Other years are fetched from e-Solat,
 * written to app-private cache, and then applied on the next refresh.
 */
public final class JakimPrayer {
    private static final String TAG = "JakimPrayer";
    private static final String GEO_ASSET = "jakim/geo_60zones.bin";
    private static final String TIME_ASSET = "jakim/times_2026_2027.bin";
    private static final String CACHE_DIR = "jakim_cache";
    private static final String CACHE_MAGIC = "JKC1";
    private static final int SCALE = 100000;
    private static final int NEAREST_MAX_SCALED = 2000; // 0.02 degree (~2.2 km) coastal tolerance
    private static final long RETRY_DELAY_MS = 10L * 60L * 1000L;
    private static final TimeZone MALAYSIA_TZ = TimeZone.getTimeZone("Asia/Kuala_Lumpur");

    private static final String[] ZONES = {
        "JHR01", "JHR02", "JHR03", "JHR04", "KDH01", "KDH02", "KDH03", "KDH04", "KDH05", "KDH06",
        "KDH07", "KTN01", "KTN02", "MLK01", "NGS01", "NGS02", "NGS03", "PHG01", "PHG02", "PHG03",
        "PHG04", "PHG05", "PHG06", "PHG07", "PRK01", "PRK02", "PRK03", "PRK04", "PRK05", "PRK06",
        "PRK07", "PLS01", "PNG01", "SBH01", "SBH02", "SBH03", "SBH04", "SBH05", "SBH06", "SBH07",
        "SBH08", "SBH09", "SWK01", "SWK02", "SWK03", "SWK04", "SWK05", "SWK06", "SWK07", "SWK08",
        "SWK09", "SGR01", "SGR02", "SGR03", "TRG01", "TRG02", "TRG03", "TRG04", "WLY01", "WLY02",
    };

    private static final String[] TIME_FIELDS = {"fajr", "syuruk", "dhuhr", "asr", "maghrib", "isha"};
    private static final int[] DAYS_BEFORE_MONTH = {0, 0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334};
    private static final Map<String, Integer> MONTHS = new HashMap<String, Integer>();

    private static final Object LOCK = new Object();
    private static volatile byte[] geoData;
    private static volatile byte[] yearData;
    private static final Set<String> FETCHING = Collections.synchronizedSet(new HashSet<String>());
    private static final Map<String, Long> RETRY_AFTER = new HashMap<String, Long>();

    static {
        MONTHS.put("jan", Integer.valueOf(1));
        MONTHS.put("feb", Integer.valueOf(2));
        MONTHS.put("mac", Integer.valueOf(3));
        MONTHS.put("mar", Integer.valueOf(3));
        MONTHS.put("apr", Integer.valueOf(4));
        MONTHS.put("mei", Integer.valueOf(5));
        MONTHS.put("may", Integer.valueOf(5));
        MONTHS.put("jun", Integer.valueOf(6));
        MONTHS.put("jul", Integer.valueOf(7));
        MONTHS.put("ogos", Integer.valueOf(8));
        MONTHS.put("ogo", Integer.valueOf(8));
        MONTHS.put("aug", Integer.valueOf(8));
        MONTHS.put("sep", Integer.valueOf(9));
        MONTHS.put("okt", Integer.valueOf(10));
        MONTHS.put("oct", Integer.valueOf(10));
        MONTHS.put("nov", Integer.valueOf(11));
        MONTHS.put("dis", Integer.valueOf(12));
        MONTHS.put("dec", Integer.valueOf(12));
    }

    private JakimPrayer() {
    }

    /**
     * Convenience entry point for PrayFragment. Resolves the same latitude and
     * longitude that PrayFragment.prayTime() used.
     */
    public static boolean applyFromHost(Context context, List list, Object host) {
        if (host == null) {
            return false;
        }
        // Official JAKIM times are only used when the user selects the
        // "JAKIM e-Solat" calculation method. Other methods (MWL, ISNA,
        // Karachi, Indonesia, Singapore, Custom, ...) keep their own times.
        if (!com.lhzl.fitpray.function.prayer.PrayerAlgorithmExtras.isJakimSelected(host)) {
            return false;
        }
        try {
            if (context == null) {
                context = (Context) getField(host, "mActivity");
            }
            double latitude = getDoubleField(host, "selectLat");
            double longitude = getDoubleField(host, "selectLon");
            if (latitude == 0.0d && longitude == 0.0d) {
                latitude = getDoubleField(host, "locationLat");
                longitude = getDoubleField(host, "locationLon");
                if (latitude == 0.0d && longitude == 0.0d) {
                    Object location = getField(host, "location");
                    if (!(location instanceof android.location.Location)) {
                        return false;
                    }
                    android.location.Location loc = (android.location.Location) location;
                    latitude = loc.getLatitude();
                    longitude = loc.getLongitude();
                }
            }
            return apply(context, list, latitude, longitude, host);
        } catch (Throwable t) {
            Log.w(TAG, "Unable to resolve host coordinates", t);
            return false;
        }
    }

    private static Object getField(Object target, String name) throws Exception {
        Class<?> type = target.getClass();
        while (type != null) {
            try {
                java.lang.reflect.Field field = type.getDeclaredField(name);
                field.setAccessible(true);
                return field.get(target);
            } catch (NoSuchFieldException e) {
                type = type.getSuperclass();
            }
        }
        throw new NoSuchFieldException(name);
    }

    private static double getDoubleField(Object target, String name) throws Exception {
        Object value = getField(target, name);
        return value instanceof Number ? ((Number) value).doubleValue() : 0.0d;
    }

    /**
     * Applies JAKIM times to the supplied PrayTimeBean list in place.
     * Returns true only when official times were found and written.
     */
    public static boolean apply(Context context, List list, double latitude, double longitude, Object host) {
        if (context == null || list == null || list.size() < 8) {
            return false;
        }
        if (Double.isNaN(latitude) || Double.isInfinite(latitude)
                || Double.isNaN(longitude) || Double.isInfinite(longitude)) {
            return false;
        }
        Calendar cal = Calendar.getInstance(MALAYSIA_TZ);
        return applyForDate(context, list, latitude, longitude,
                cal.get(Calendar.YEAR), cal.get(Calendar.DAY_OF_YEAR) - 1, host);
    }

    /**
     * Applies official times for an explicit date. Exposed for verification;
     * normal callers use apply()/applyFromHost().
     */
    static boolean applyForDate(Context context, List list, double latitude, double longitude,
            int year, int dayOfYear, Object host) {
        if (context == null || list == null || list.size() < 8) {
            return false;
        }
        if (Double.isNaN(latitude) || Double.isInfinite(latitude)
                || Double.isNaN(longitude) || Double.isInfinite(longitude)) {
            return false;
        }
        // Broad Malaysian bounding box; fine-grained decision uses zone polygons.
        if (latitude < 0.5d || latitude > 7.8d || longitude < 99.0d || longitude > 120.0d) {
            return false;
        }

        String zone = findZone(context, latitude, longitude);
        if (zone == null) {
            return false;
        }
        int zoneIndex = zoneIndex(zone);
        if (zoneIndex < 0) {
            return false;
        }

        int[] times = getTimes(context, zoneIndex, zone, year, dayOfYear, host);
        if (times == null) {
            return false;
        }
        for (int i = 0; i < times.length; i++) {
            if (times[i] < 0 || times[i] >= 1440) {
                return false;
            }
        }

        String fajr = formatMinutes(times[0]);
        String sunrise = formatMinutes(times[1]);
        String dhuhr = formatMinutes(times[2]);
        String asr = formatMinutes(times[3]);
        String maghrib = formatMinutes(times[4]);
        String isha = formatMinutes(times[5]);
        // Keep the app's existing Midnight convention: midpoint of sunrise and
        // sunset/maghrib shifted by 12 hours, but use official JAKIM anchors.
        int midnightMinutes = (((times[1] + times[4]) / 2) + 720) % 1440;
        String midnight = formatMinutes(midnightMinutes);

        try {
            for (int i = 0; i < list.size(); i++) {
                Object bean = list.get(i);
                if (bean == null) {
                    continue;
                }
                int id = getPrayerId(bean);
                String value;
                switch (id) {
                    case 1:
                        value = fajr;
                        break;
                    case 2:
                        value = sunrise;
                        break;
                    case 3:
                        value = dhuhr;
                        break;
                    case 4:
                        value = asr;
                        break;
                    case 5:
                        value = maghrib; // Sunset row follows official Maghrib
                        break;
                    case 6:
                        value = maghrib;
                        break;
                    case 7:
                        value = isha;
                        break;
                    case 0:
                        value = midnight;
                        break;
                    default:
                        continue;
                }
                setPrayerTime(bean, value);
            }
        } catch (Throwable t) {
            Log.w(TAG, "Unable to apply JAKIM times", t);
            return false;
        }
        Log.d(TAG, "Applied JAKIM zone " + zone + " for " + year + " day " + (dayOfYear + 1));
        return true;
    }

    private static int getPrayerId(Object bean) throws Exception {
        Method method = bean.getClass().getMethod("getId");
        Object value = method.invoke(bean);
        return ((Integer) value).intValue();
    }

    private static void setPrayerTime(Object bean, String value) throws Exception {
        Method method = bean.getClass().getMethod("setTime", String.class);
        method.invoke(bean, value);
    }

    private static String formatMinutes(int minutes) {
        int h = minutes / 60;
        int m = minutes % 60;
        return (h < 10 ? "0" : "") + h + ":" + (m < 10 ? "0" : "") + m;
    }

    private static int zoneIndex(String zone) {
        for (int i = 0; i < ZONES.length; i++) {
            if (ZONES[i].equals(zone)) {
                return i;
            }
        }
        return -1;
    }

    // ---------------------------------------------------------------------
    // Zone lookup
    // ---------------------------------------------------------------------

    private static String findZone(Context context, double latitude, double longitude) {
        byte[] data = getGeoData(context);
        if (data == null || data.length < 8) {
            return null;
        }
        if (data[0] != 'J' || data[1] != 'K' || data[2] != 'G' || data[3] != '1') {
            return null;
        }
        ByteBuffer bb = ByteBuffer.wrap(data).order(ByteOrder.LITTLE_ENDIAN);
        int polygonCount = bb.getInt(4);
        if (polygonCount <= 0) {
            return null;
        }
        int x = (int) Math.round(longitude * SCALE);
        int y = (int) Math.round(latitude * SCALE);
        int pos = 8;
        for (int i = 0; i < polygonCount; i++) {
            if (pos + 24 > data.length) {
                return null;
            }
            int zone = bb.getInt(pos);
            int minX = bb.getInt(pos + 4);
            int minY = bb.getInt(pos + 8);
            int maxX = bb.getInt(pos + 12);
            int maxY = bb.getInt(pos + 16);
            int outerCount = bb.getInt(pos + 20);
            pos += 24;
            if (outerCount < 3 || pos + outerCount * 8 + 4 > data.length) {
                return null;
            }
            int outerOffset = pos;
            pos += outerCount * 8;
            int holeCount = bb.getInt(pos);
            pos += 4;
            if (holeCount < 0) {
                return null;
            }
            int holesOffset = pos;
            int holesEnd = holesOffset;
            for (int h = 0; h < holeCount; h++) {
                if (holesEnd + 4 > data.length) {
                    return null;
                }
                int hc = bb.getInt(holesEnd);
                holesEnd += 4;
                if (hc < 3 || holesEnd + hc * 8 > data.length) {
                    return null;
                }
                holesEnd += hc * 8;
            }
            boolean inside = false;
            if (minX <= x && x <= maxX && minY <= y && y <= maxY
                    && pointInRing(bb, outerOffset, outerCount, x, y)) {
                inside = true;
                int hp = holesOffset;
                for (int h = 0; h < holeCount; h++) {
                    int hc = bb.getInt(hp);
                    hp += 4;
                    if (pointInRing(bb, hp, hc, x, y)) {
                        inside = false;
                        break;
                    }
                    hp += hc * 8;
                }
            }
            pos = holesEnd;
            if (inside && zone >= 0 && zone < ZONES.length) {
                return ZONES[zone];
            }
        }

        // Coastal/geometry tolerance: accept only a point within ~2.2 km of
        // a zone edge (covers small mapping offsets while excluding Singapore).
        if (x >= 0) {
            double bestD2 = (double) NEAREST_MAX_SCALED * NEAREST_MAX_SCALED;
            int bestZone = -1;
            ByteBuffer nb = ByteBuffer.wrap(data).order(ByteOrder.LITTLE_ENDIAN);
            int nPos = 8;
            for (int i = 0; i < polygonCount; i++) {
                if (nPos + 24 > data.length) {
                    break;
                }
                int zone = nb.getInt(nPos);
                int outerCount = nb.getInt(nPos + 20);
                nPos += 24;
                if (outerCount < 3 || nPos + outerCount * 8 + 4 > data.length) {
                    break;
                }
                int ringOffset = nPos;
                nPos += outerCount * 8;
                int holeCount = nb.getInt(nPos);
                nPos += 4;
                for (int h = 0; h < holeCount; h++) {
                    if (nPos + 4 > data.length) {
                        return null;
                    }
                    int hc = nb.getInt(nPos);
                    nPos += 4 + hc * 8;
                }
                if (nPos > data.length) {
                    return null;
                }
                int prevX = nb.getInt(ringOffset + (outerCount - 1) * 8);
                int prevY = nb.getInt(ringOffset + (outerCount - 1) * 8 + 4);
                for (int p = 0; p < outerCount; p++) {
                    int curX = nb.getInt(ringOffset + p * 8);
                    int curY = nb.getInt(ringOffset + p * 8 + 4);
                    double d2 = segmentDistanceSquared(x, y, prevX, prevY, curX, curY);
                    if (d2 < bestD2) {
                        bestD2 = d2;
                        bestZone = zone;
                    }
                    prevX = curX;
                    prevY = curY;
                }
            }
            if (bestZone >= 0 && bestZone < ZONES.length) {
                return ZONES[bestZone];
            }
        }
        return null;
    }

    private static boolean pointInRing(ByteBuffer bb, int offset, int count, int x, int y) {
        boolean inside = false;
        int last = offset + (count - 1) * 8;
        int jx = bb.getInt(last);
        int jy = bb.getInt(last + 4);
        for (int i = 0; i < count; i++) {
            int p = offset + i * 8;
            int ix = bb.getInt(p);
            int iy = bb.getInt(p + 4);
            if (((iy > y) != (jy > y))
                    && ((double) x < (double) (jx - ix) * (double) (y - iy) / (double) (jy - iy) + (double) ix)) {
                inside = !inside;
            }
            jx = ix;
            jy = iy;
        }
        return inside;
    }

    private static double segmentDistanceSquared(int px, int py, int ax, int ay, int bx, int by) {
        double dx = (double) bx - ax;
        double dy = (double) by - ay;
        double den = dx * dx + dy * dy;
        if (den == 0.0d) {
            double ex = (double) px - ax;
            double ey = (double) py - ay;
            return ex * ex + ey * ey;
        }
        double t = (((double) px - ax) * dx + ((double) py - ay) * dy) / den;
        if (t < 0.0d) {
            t = 0.0d;
        } else if (t > 1.0d) {
            t = 1.0d;
        }
        double qx = (double) ax + t * dx;
        double qy = (double) ay + t * dy;
        double ex = (double) px - qx;
        double ey = (double) py - qy;
        return ex * ex + ey * ey;
    }

    // ---------------------------------------------------------------------
    // Timetable loading
    // ---------------------------------------------------------------------

    private static int[] getTimes(Context context, int zoneIndex, String zone, int year, int dayOfYear, Object host) {
        if (year == 2026 || year == 2027) {
            int[] bundled = readBundled(context, year, zoneIndex, dayOfYear);
            if (bundled != null) {
                return bundled;
            }
        }
        int[] cached = readCache(context, zone, year, dayOfYear);
        if (cached != null) {
            return cached;
        }
        requestFetch(context, zone, year, host);
        return null;
    }

    private static int[] readBundled(Context context, int year, int zoneIndex, int dayOfYear) {
        if (zoneIndex < 0 || zoneIndex >= ZONES.length || dayOfYear < 0 || dayOfYear >= 365) {
            return null;
        }
        byte[] data = getYearData(context);
        if (data == null || data.length < 16) {
            return null;
        }
        if (data[0] != 'J' || data[1] != 'K' || data[2] != 'T' || data[3] != '1') {
            return null;
        }
        ByteBuffer bb = ByteBuffer.wrap(data).order(ByteOrder.LITTLE_ENDIAN);
        int zoneCount = bb.getInt(4);
        int yearCount = bb.getInt(8);
        int daysPerYear = bb.getInt(12);
        if (zoneCount != ZONES.length || yearCount != 2 || daysPerYear != 365) {
            return null;
        }
        int yearIndex = year - 2026;
        long index = (((long) yearIndex * zoneCount + zoneIndex) * daysPerYear + dayOfYear) * 6L;
        int offset = 16 + (int) (index * 2L);
        if (offset < 0 || offset + 12 > data.length) {
            return null;
        }
        int[] result = new int[6];
        for (int i = 0; i < 6; i++) {
            result[i] = bb.getShort(offset + i * 2) & 0xFFFF;
            if (result[i] >= 1440) {
                return null;
            }
        }
        return result;
    }

    private static int[] readCache(Context context, String zone, int year, int dayOfYear) {
        File file = cacheFile(context, zone, year);
        if (file == null || !file.isFile()) {
            return null;
        }
        FileInputStream in = null;
        try {
            long len = file.length();
            if (len < 12 || len > 1024 * 1024) {
                return null;
            }
            byte[] data = new byte[(int) len];
            in = new FileInputStream(file);
            int off = 0;
            while (off < data.length) {
                int n = in.read(data, off, data.length - off);
                if (n < 0) {
                    break;
                }
                off += n;
            }
            if (off != data.length) {
                return null;
            }
            if (data[0] != 'J' || data[1] != 'K' || data[2] != 'C' || data[3] != '1') {
                return null;
            }
            ByteBuffer bb = ByteBuffer.wrap(data).order(ByteOrder.LITTLE_ENDIAN);
            int cachedYear = bb.getInt(4);
            int dayCount = bb.getInt(8);
            if (cachedYear != year || dayCount < 365 || dayCount > 366 || dayOfYear < 0 || dayOfYear >= dayCount) {
                return null;
            }
            int offset = 12 + dayOfYear * 12;
            if (offset + 12 > data.length) {
                return null;
            }
            int[] result = new int[6];
            for (int i = 0; i < 6; i++) {
                result[i] = bb.getShort(offset + i * 2) & 0xFFFF;
                if (result[i] >= 1440) {
                    return null;
                }
            }
            return result;
        } catch (Throwable t) {
            return null;
        } finally {
            if (in != null) {
                try {
                    in.close();
                } catch (IOException ignored) {
                }
            }
        }
    }

    private static File cacheFile(Context context, String zone, int year) {
        try {
            File dir = new File(context.getApplicationContext().getFilesDir(), CACHE_DIR);
            return new File(dir, zone + "_" + year + ".bin");
        } catch (Throwable t) {
            return null;
        }
    }

    // ---------------------------------------------------------------------
    // Online e-Solat fetch/cache (for years not bundled)
    // ---------------------------------------------------------------------

    private static void requestFetch(final Context context, final String zone, final int year, final Object host) {
        final String key = zone + "_" + year;
        synchronized (LOCK) {
            if (FETCHING.contains(key)) {
                return;
            }
            Long retryAt = RETRY_AFTER.get(key);
            long now = System.currentTimeMillis();
            if (retryAt != null && now < retryAt.longValue()) {
                return;
            }
            FETCHING.add(key);
        }
        final Context appContext = context.getApplicationContext();
        Thread thread = new Thread(new Runnable() {
            @Override
            public void run() {
                boolean ok = false;
                try {
                    byte[] data = downloadYear(zone, year);
                    if (data != null) {
                        ok = writeCache(appContext, zone, year, data);
                    }
                } catch (Throwable t) {
                    Log.w(TAG, "e-Solat fetch failed for " + key, t);
                } finally {
                    synchronized (LOCK) {
                        FETCHING.remove(key);
                        if (!ok) {
                            RETRY_AFTER.put(key, Long.valueOf(System.currentTimeMillis() + RETRY_DELAY_MS));
                        } else {
                            RETRY_AFTER.remove(key);
                        }
                    }
                }
                if (ok) {
                    refreshHost(host);
                }
            }
        }, "JakimFetch-" + key);
        thread.setDaemon(true);
        thread.start();
    }

    private static byte[] downloadYear(String zone, int year) throws Exception {
        HttpURLConnection conn = null;
        try {
            String encodedZone = URLEncoder.encode(zone, "UTF-8");
            URL url = new URL("https://www.e-solat.gov.my/index.php?r=esolatApi/takwimsolat&period=duration&zone=" + encodedZone);
            conn = (HttpURLConnection) url.openConnection();
            conn.setRequestMethod("POST");
            conn.setConnectTimeout(15000);
            conn.setReadTimeout(30000);
            conn.setDoOutput(true);
            conn.setRequestProperty("Content-Type", "application/x-www-form-urlencoded; charset=UTF-8");
            conn.setRequestProperty("User-Agent", "Mozilla/5.0");
            String body = "datestart=" + year + "-01-01&dateend=" + year + "-12-31";
            byte[] bodyBytes = body.getBytes(StandardCharsets.UTF_8);
            conn.setFixedLengthStreamingMode(bodyBytes.length);
            conn.getOutputStream().write(bodyBytes);
            conn.getOutputStream().flush();
            conn.getOutputStream().close();
            int code = conn.getResponseCode();
            if (code != 200) {
                Log.w(TAG, "e-Solat HTTP " + code + " for " + zone + " " + year);
                return null;
            }
            InputStream in = conn.getInputStream();
            StringBuilder sb = new StringBuilder(100000);
            BufferedReader reader = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8));
            char[] buf = new char[8192];
            int n;
            while ((n = reader.read(buf)) >= 0) {
                sb.append(buf, 0, n);
                if (sb.length() > 2 * 1024 * 1024) {
                    return null;
                }
            }
            reader.close();
            return parseYear(sb.toString(), year);
        } finally {
            if (conn != null) {
                conn.disconnect();
            }
        }
    }

    private static byte[] parseYear(String jsonText, int year) {
        try {
            JSONObject root = new JSONObject(jsonText);
            JSONArray rows = root.optJSONArray("prayerTime");
            if (rows == null || rows.length() < 365) {
                return null;
            }
            int dayCount = isLeapYear(year) ? 366 : 365;
            int[] flat = new int[dayCount * 6];
            Arrays.fill(flat, -1);
            boolean[] seen = new boolean[dayCount];
            int seenCount = 0;
            for (int i = 0; i < rows.length(); i++) {
                JSONObject row = rows.optJSONObject(i);
                if (row == null) {
                    continue;
                }
                int doy = dayOfYear(row.optString("date"), year, dayCount);
                if (doy < 0) {
                    continue;
                }
                int base = doy * 6;
                boolean validRow = true;
                int[] rowTimes = new int[6];
                for (int f = 0; f < 6; f++) {
                    int minutes = parseTime(row.optString(TIME_FIELDS[f]));
                    if (minutes < 0) {
                        validRow = false;
                        break;
                    }
                    rowTimes[f] = minutes;
                }
                if (!validRow) {
                    continue;
                }
                System.arraycopy(rowTimes, 0, flat, base, 6);
                if (!seen[doy]) {
                    seen[doy] = true;
                    seenCount++;
                }
            }
            if (seenCount < dayCount) {
                Log.w(TAG, "Incomplete e-Solat year " + year + ": " + seenCount + "/" + dayCount);
                return null;
            }
            for (int i = 0; i < flat.length; i++) {
                if (flat[i] < 0 || flat[i] >= 1440) {
                    return null;
                }
            }
            ByteBuffer out = ByteBuffer.allocate(12 + dayCount * 12).order(ByteOrder.LITTLE_ENDIAN);
            out.put((byte) 'J').put((byte) 'K').put((byte) 'C').put((byte) '1');
            out.putInt(year);
            out.putInt(dayCount);
            for (int i = 0; i < flat.length; i++) {
                out.putShort((short) flat[i]);
            }
            return out.array();
        } catch (Throwable t) {
            Log.w(TAG, "e-Solat parse failed for " + year, t);
            return null;
        }
    }

    private static boolean writeCache(Context context, String zone, int year, byte[] data) {
        File file = cacheFile(context, zone, year);
        if (file == null) {
            return false;
        }
        File dir = file.getParentFile();
        if (dir != null && !dir.isDirectory() && !dir.mkdirs()) {
            return false;
        }
        File temp = new File(dir, file.getName() + ".tmp");
        FileOutputStream out = null;
        try {
            out = new FileOutputStream(temp);
            out.write(data);
            out.flush();
            out.close();
            out = null;
            if (file.exists() && !file.delete()) {
                // Rename below may still replace on some filesystems.
            }
            if (!temp.renameTo(file)) {
                return false;
            }
            return true;
        } catch (Throwable t) {
            Log.w(TAG, "Unable to write cache " + file.getName(), t);
            return false;
        } finally {
            if (out != null) {
                try {
                    out.close();
                } catch (IOException ignored) {
                }
            }
            if (temp.exists()) {
                temp.delete();
            }
        }
    }

    private static boolean isLeapYear(int year) {
        return (year % 4 == 0 && year % 100 != 0) || (year % 400 == 0);
    }

    private static int dayOfYear(String date, int year, int dayCount) {
        if (date == null) {
            return -1;
        }
        String[] parts = date.split("-");
        if (parts.length != 3) {
            return -1;
        }
        try {
            int day = Integer.parseInt(parts[0].trim());
            Integer monthObj = MONTHS.get(parts[1].trim().toLowerCase(Locale.US));
            int parsedYear = Integer.parseInt(parts[2].trim());
            if (monthObj == null || parsedYear != year) {
                return -1;
            }
            int month = monthObj.intValue();
            if (month < 1 || month > 12 || day < 1 || day > 31) {
                return -1;
            }
            int doy = DAYS_BEFORE_MONTH[month] + day - 1 + ((isLeapYear(year) && month > 2) ? 1 : 0);
            if (doy < 0 || doy >= dayCount) {
                return -1;
            }
            return doy;
        } catch (Throwable t) {
            return -1;
        }
    }

    private static int parseTime(String value) {
        if (value == null) {
            return -1;
        }
        String s = value.trim();
        if (s.length() < 5) {
            return -1;
        }
        try {
            int colon = s.indexOf(':');
            if (colon <= 0) {
                return -1;
            }
            int h = Integer.parseInt(s.substring(0, colon));
            int m;
            int secondColon = s.indexOf(':', colon + 1);
            if (secondColon > colon) {
                m = Integer.parseInt(s.substring(colon + 1, secondColon));
            } else {
                m = Integer.parseInt(s.substring(colon + 1, colon + 3));
            }
            if (h < 0 || h > 23 || m < 0 || m > 59) {
                return -1;
            }
            return h * 60 + m;
        } catch (Throwable t) {
            return -1;
        }
    }

    private static void refreshHost(final Object host) {
        if (host == null) {
            return;
        }
        new Handler(Looper.getMainLooper()).post(new Runnable() {
            @Override
            public void run() {
                try {
                    Method isAdded = host.getClass().getMethod("isAdded");
                    Object added = isAdded.invoke(host);
                    if (Boolean.FALSE.equals(added)) {
                        return;
                    }
                } catch (Throwable ignored) {
                }
                try {
                    Method update = host.getClass().getDeclaredMethod("updatePray");
                    update.setAccessible(true);
                    update.invoke(host);
                } catch (Throwable t) {
                    Log.w(TAG, "Unable to refresh prayer screen after fetch", t);
                }
            }
        });
    }

    // ---------------------------------------------------------------------
    // Asset loading
    // ---------------------------------------------------------------------

    private static byte[] getGeoData(Context context) {
        byte[] data = geoData;
        if (data == null) {
            synchronized (LOCK) {
                data = geoData;
                if (data == null) {
                    try {
                        data = readAsset(context, GEO_ASSET);
                        geoData = data;
                    } catch (Throwable t) {
                        Log.w(TAG, "Unable to load " + GEO_ASSET, t);
                    }
                }
            }
        }
        return data;
    }

    private static byte[] getYearData(Context context) {
        byte[] data = yearData;
        if (data == null) {
            synchronized (LOCK) {
                data = yearData;
                if (data == null) {
                    try {
                        data = readAsset(context, TIME_ASSET);
                        yearData = data;
                    } catch (Throwable t) {
                        Log.w(TAG, "Unable to load " + TIME_ASSET, t);
                    }
                }
            }
        }
        return data;
    }

    private static byte[] readAsset(Context context, String name) throws IOException {
        InputStream in = null;
        try {
            in = context.getAssets().open(name);
            ByteArrayOutputStream out = new ByteArrayOutputStream(65536);
            byte[] buf = new byte[16384];
            int n;
            while ((n = in.read(buf)) >= 0) {
                out.write(buf, 0, n);
            }
            return out.toByteArray();
        } finally {
            if (in != null) {
                try {
                    in.close();
                } catch (IOException ignored) {
                }
            }
        }
    }
}
