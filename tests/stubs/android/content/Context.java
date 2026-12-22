package android.content;

import android.content.res.AssetManager;
import java.io.File;

public class Context {
    public static final String SENSOR_SERVICE = "sensor";
    private final File base;
    private final AssetManager assets;
    public Context(File base) {
        this(base, new File(base, "assets"));
    }
    public Context(File base, File assetsBase) {
        this.base = base;
        this.assets = new AssetManager(assetsBase);
    }
    public Context getApplicationContext() { return this; }
    public Object getSystemService(String name) { return null; }
    public String getString(int resId) { return ""; }
    public AssetManager getAssets() { return assets; }
    public File getFilesDir() {
        File f = new File(base, "files");
        f.mkdirs();
        return f;
    }
}
