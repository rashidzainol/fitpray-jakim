package com.lhzl.fitpray.function.prayer;

import java.lang.reflect.Field;
import java.lang.reflect.Method;

/**
 * Helpers for the extra calculation methods added by the JAKIM mod:
 * JAKIM e-Solat, Indonesia (Kemenag) and Singapore (MUIS).
 *
 * The names here must match the strings algorithm_jakim, algorithm_indonesia
 * and algorithm_singapore in res/values/strings.xml. They are compared with
 * PrayerSetBean.getAlgorithmName(), which is what PrayFragment uses to pick
 * the calculation method. Reflection keeps this helper independent of the
 * app's obfuscated bean classes and lets the JVM tests reuse it with plain
 * Java stand-ins.
 */
public final class PrayerAlgorithmExtras {
    public static final String NAME_JAKIM = "JAKIM e-Solat";
    public static final String NAME_INDONESIA = "Indonesia (Kemenag)";
    public static final String NAME_SINGAPORE = "Singapore (MUIS)";

    private static final int FAJR = 0;
    private static final int SUNRISE = 1;
    private static final int DHUHR = 2;
    private static final int ASR = 3;
    private static final int SUNSET = 4;
    private static final int MAGHRIB = 5;
    private static final int ISHA = 6;

    private PrayerAlgorithmExtras() {
    }

    /**
     * Returns the algorithm name currently selected on the host PrayFragment,
     * or null when it cannot be resolved.
     */
    public static String selectedAlgorithm(Object host) {
        if (host == null) {
            return null;
        }
        Object setBean = readField(host, "prayerSetBean");
        if (setBean == null) {
            return null;
        }
        String name = invokeString(setBean, "getAlgorithmName");
        if (name != null && name.length() > 0) {
            return name;
        }
        Object algorithmBean = invokeObject(setBean, "getAlgorithmBean");
        if (algorithmBean != null) {
            return invokeString(algorithmBean, "getName");
        }
        return null;
    }

    public static boolean isJakimSelected(Object host) {
        return NAME_JAKIM.equals(selectedAlgorithm(host));
    }

    /**
     * Applies method-specific prayer-time adjustments on top of the user's
     * Dhuhr offset. The array is the 7-entry tune() array used by PrayTime:
     * [Fajr, Sunrise, Dhuhr, Asr, Sunset, Maghrib, Isha].
     */
    public static void applyMethodOffsets(Object host, int[] offsets) {
        if (offsets == null || offsets.length < 7) {
            return;
        }
        String name = selectedAlgorithm(host);
        if (NAME_INDONESIA.equals(name)) {
            // Kemenag ihtiyat: +2 minutes on every prayer, with sunrise
            // brought forward by 2 minutes so the precaution stays safe.
            offsets[FAJR] += 2;
            offsets[SUNRISE] -= 2;
            offsets[DHUHR] += 2;
            offsets[ASR] += 2;
            offsets[SUNSET] += 2;
            offsets[MAGHRIB] += 2;
            offsets[ISHA] += 2;
        } else if (NAME_SINGAPORE.equals(name)) {
            // MUIS Singapore uses a +1 minute Dhuhr adjustment.
            offsets[DHUHR] += 1;
        }
    }

    private static Object readField(Object target, String name) {
        Class<?> type = target.getClass();
        while (type != null) {
            try {
                Field field = type.getDeclaredField(name);
                field.setAccessible(true);
                return field.get(target);
            } catch (NoSuchFieldException e) {
                type = type.getSuperclass();
            } catch (Throwable t) {
                return null;
            }
        }
        return null;
    }

    private static Object invokeObject(Object target, String methodName) {
        try {
            Method method = target.getClass().getMethod(methodName);
            return method.invoke(target);
        } catch (Throwable t) {
            return null;
        }
    }

    private static String invokeString(Object target, String methodName) {
        Object value = invokeObject(target, methodName);
        return value instanceof String ? (String) value : null;
    }
}
