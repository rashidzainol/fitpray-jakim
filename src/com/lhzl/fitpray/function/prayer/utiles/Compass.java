package com.lhzl.fitpray.function.prayer.utiles;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.DialogInterface;
import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;

/**
 * Compass helper used by the Qibla screen.
 *
 * Keeps the original public API and listener contract, but:
 *  - prefers the system rotation-vector sensor (same fused orientation used by
 *    OEM compass apps), which is more reliable on MagicOS/Android 15 devices;
 *  - falls back to accelerometer + magnetic field with the original filtering
 *    when rotation-vector is unavailable;
 *  - checks the actual sensors instead of PackageManager feature flags, which
 *    some OEM ROMs report incorrectly;
 *  - warns once when no sensor events arrive (for example when MagicOS 8/9
 *    blocks sensors until "Device movement and orientation" is allowed).
 */
public class Compass implements SensorEventListener {
    public interface CompassListener {
        void onNewAzimuth(float azimuth);
    }

    private static final String TAG = "Compass";

    // Resource ids from the base FITPRAY 2.1.11 resources.
    private static final int STRING_DIALOG_TITLE = 0x7f1300e7;
    private static final int STRING_SENSOR_NOT_EXIST = 0x7f1300e3;

    private final SensorManager sensorManager;
    private final Sensor asensor;
    private final Sensor msensor;
    private final Sensor rsensor;
    private final float[] aData = new float[3];
    private final float[] mData = new float[3];
    private final float[] R = new float[9];
    private final float[] I = new float[9];
    private final float[] orientation = new float[3];
    private final Handler handler = new Handler(Looper.getMainLooper());

    private CompassListener listener;
    private float azimuthFix;
    private boolean useRotationVector;
    private boolean started;
    private boolean gotAccel;
    private boolean gotMag;
    private boolean gotAny;
    private boolean hintShown;
    private Runnable noDataRunnable;

    public Compass(Context context) {
        SensorManager manager = null;
        Sensor accel = null;
        Sensor mag = null;
        Sensor rotation = null;
        try {
            manager = (SensorManager) context.getSystemService(Context.SENSOR_SERVICE);
            if (manager != null) {
                accel = manager.getDefaultSensor(Sensor.TYPE_ACCELEROMETER);
                mag = manager.getDefaultSensor(Sensor.TYPE_MAGNETIC_FIELD);
                rotation = manager.getDefaultSensor(Sensor.TYPE_ROTATION_VECTOR);
            }
        } catch (Throwable t) {
            Log.e(TAG, "Unable to query sensors", t);
        }
        sensorManager = manager;
        asensor = accel;
        msensor = mag;
        rsensor = rotation;
    }

    public void start(final Context context) {
        if (started || sensorManager == null) {
            if (sensorManager == null) {
                Log.e(TAG, "Device don't have enough sensors");
                dialogError(context);
            }
            return;
        }

        boolean ok = false;
        if (rsensor != null) {
            useRotationVector = true;
            try {
                ok = sensorManager.registerListener(this, rsensor, SensorManager.SENSOR_DELAY_UI);
            } catch (Throwable t) {
                Log.e(TAG, "Rotation vector registration failed", t);
                ok = false;
            }
        }

        if (!ok) {
            useRotationVector = false;
            if (asensor != null && msensor != null) {
                boolean a = false;
                boolean m = false;
                try {
                    a = sensorManager.registerListener(this, asensor, SensorManager.SENSOR_DELAY_UI);
                    m = sensorManager.registerListener(this, msensor, SensorManager.SENSOR_DELAY_UI);
                } catch (Throwable t) {
                    Log.e(TAG, "Accelerometer/magnetometer registration failed", t);
                }
                ok = a && m;
                if (!ok) {
                    try {
                        sensorManager.unregisterListener(this);
                    } catch (Throwable ignored) {
                    }
                }
            }
        }

        if (!ok) {
            Log.e(TAG, "Device don't have enough sensors");
            dialogError(context);
            return;
        }

        started = true;
        gotAccel = false;
        gotMag = false;
        gotAny = false;

        if (!hintShown) {
            noDataRunnable = new Runnable() {
                @Override
                public void run() {
                    boolean missing;
                    synchronized (Compass.this) {
                        missing = started && !gotAny;
                        if (missing) {
                            hintShown = true;
                        }
                    }
                    if (missing) {
                        showNoDataHint(context);
                    }
                }
            };
            handler.postDelayed(noDataRunnable, 3500L);
        }
    }

    public void stop() {
        if (noDataRunnable != null) {
            handler.removeCallbacks(noDataRunnable);
            noDataRunnable = null;
        }
        if (sensorManager != null) {
            try {
                sensorManager.unregisterListener(this);
            } catch (Throwable ignored) {
            }
        }
        started = false;
    }

    public void setListener(CompassListener listener) {
        this.listener = listener;
    }

    public void setAzimuthFix(float fix) {
        this.azimuthFix = fix;
    }

    public void resetAzimuthFix() {
        setAzimuthFix(0f);
    }

    @Override
    public void onAccuracyChanged(Sensor sensor, int accuracy) {
    }

    @Override
    public void onSensorChanged(SensorEvent event) {
        synchronized (this) {
            if (event == null || event.sensor == null || event.values == null) {
                return;
            }
            int type = event.sensor.getType();
            float[] values = event.values;

            if (useRotationVector) {
                if (type != Sensor.TYPE_ROTATION_VECTOR || values.length < 4) {
                    return;
                }
                try {
                    SensorManager.getRotationMatrixFromVector(R, values);
                    SensorManager.getOrientation(R, orientation);
                } catch (Throwable t) {
                    return;
                }
                gotAny = true;
                cancelHintLocked();
                notifyListenerLocked(orientation[0]);
                return;
            }

            if (type == Sensor.TYPE_ACCELEROMETER) {
                for (int i = 0; i < 3; i++) {
                    aData[i] = aData[i] * 0.97f + values[i] * 0.03f;
                }
                gotAccel = true;
            } else if (type == Sensor.TYPE_MAGNETIC_FIELD) {
                for (int i = 0; i < 3; i++) {
                    mData[i] = mData[i] * 0.97f + values[i] * 0.03f;
                }
                gotMag = true;
            } else {
                return;
            }

            if (!gotAccel || !gotMag) {
                return;
            }
            if (!SensorManager.getRotationMatrix(R, I, aData, mData)) {
                return;
            }
            SensorManager.getOrientation(R, orientation);
            gotAny = true;
            cancelHintLocked();
            notifyListenerLocked(orientation[0]);
        }
    }

    private void cancelHintLocked() {
        if (noDataRunnable != null) {
            handler.removeCallbacks(noDataRunnable);
            noDataRunnable = null;
        }
    }

    private void notifyListenerLocked(float azimuthRadians) {
        CompassListener current = listener;
        if (current == null) {
            return;
        }
        float degrees = (float) Math.toDegrees(azimuthRadians);
        float normalized = (degrees + azimuthFix + 360f) % 360f;
        current.onNewAzimuth(normalized);
    }

    private void dialogError(Context context) {
        AlertDialog.Builder builder = new AlertDialog.Builder(context);
        builder.setTitle(context.getString(STRING_DIALOG_TITLE));
        builder.setCancelable(false);
        builder.setIcon(android.R.drawable.ic_dialog_alert);
        builder.setMessage(context.getString(STRING_SENSOR_NOT_EXIST));
        builder.setNegativeButton("OK", new DialogInterface.OnClickListener() {
            @Override
            public void onClick(DialogInterface dialog, int which) {
                dialog.dismiss();
                if (context instanceof Activity) {
                    ((Activity) context).finish();
                }
            }
        });
        builder.create().show();
    }

    private void showNoDataHint(Context context) {
        if (!(context instanceof Activity)) {
            return;
        }
        Activity activity = (Activity) context;
        if (activity.isFinishing() || activity.isDestroyed()) {
            return;
        }
        String message =
                "No sensor data is reaching FITPRAY.\n\n"
                        + "On Honor/Huawei (MagicOS 8/9), allow \"Device movement and orientation\" "
                        + "for FITPRAY in Settings > Apps > Permission manager, then close and reopen FITPRAY.\n\n"
                        + "Tiada data sensor diterima. Pada Honor (MagicOS), benarkan "
                        + "\"Device movement and orientation\" untuk FITPRAY di "
                        + "Settings > Apps > Permission manager, kemudian tutup dan buka semula FITPRAY.";
        try {
            new AlertDialog.Builder(activity)
                    .setTitle("Compass")
                    .setMessage(message)
                    .setPositiveButton("OK", null)
                    .show();
        } catch (Throwable t) {
            Log.e(TAG, "Unable to show sensor hint", t);
        }
    }
}
