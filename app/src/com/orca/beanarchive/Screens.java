package com.orca.beanarchive;

import android.content.Context;
import android.content.SharedPreferences;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Iterator;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * 화면 파일. APK에 넣어 둔 것이 기본이고, 서버에 새 화면이 있으면 받아서 그것을 쓴다. 앱을 다시 까는 것이 아니라 설치 창이 뜨지 않는다.
 * 앱에 적힌 서버에서만 받고, 서버가 알려 준 값(sha256)과 모두 같을 때만 한꺼번에 바꾼다. 받은 화면이 열리지 않으면 다음에 켤 때 APK의 것으로 돌아간다.
 */
class Screens {
    private static final int MOST = 20_000_000;
    private final Context app;
    private final SharedPreferences kept;
    private volatile File dir;        // null이면 APK 안의 화면
    private volatile boolean busy;

    Screens(Context c) {
        app = c.getApplicationContext();
        kept = app.getSharedPreferences("screens", Context.MODE_PRIVATE);
        File d = new File(app.getFilesDir(), "web");
        boolean mine = kept.getInt("code", 0) == BuildConfig.CODE;   // 앱을 새로 깔았으면 그 안의 화면이 더 새것이다
        if (d.isDirectory() && mine && !kept.getBoolean("trying", false)) { dir = d; kept.edit().putBoolean("trying", true).commit(); }
        else { wipe(d); kept.edit().clear().commit(); }
    }

    /** 화면이 끝까지 열렸다고 웹이 알려 준다. */
    void ready() { kept.edit().putBoolean("trying", false).apply(); }

    InputStream open(String path) throws IOException {
        File d = dir;
        return d != null ? new java.io.FileInputStream(new File(d, path)) : app.getAssets().open("web" + path);
    }

    /** 새 화면을 받는다. 끝나면 reload, 안 되면 failed. */
    void refresh(Updater.Told told) {
        if (busy) return;
        busy = true;
        new Thread(() -> {
            File next = new File(app.getFilesDir(), "web-next"), now = new File(app.getFilesDir(), "web");
            try {
                wipe(next);
                JSONObject files = new JSONObject(new String(get("/api/app"), StandardCharsets.UTF_8)).getJSONObject("files");
                if (!files.has("index.html")) throw new IOException("no index");
                for (Iterator<String> i = files.keys(); i.hasNext(); ) {
                    String f = i.next();
                    if (!f.matches("(assets/)?[\\w-][\\w.-]*")) throw new IOException("bad name");
                    byte[] b = get("/" + f);
                    if (!files.getString(f).equals(hash(b))) throw new IOException("changed " + f);
                    File to = new File(next, f);
                    to.getParentFile().mkdirs();
                    try (FileOutputStream out = new FileOutputStream(to)) { out.write(b); out.getFD().sync(); }
                }
                dir = null;
                wipe(now);
                if (!next.renameTo(now)) throw new IOException("rename");
                kept.edit().putInt("code", BuildConfig.CODE).putBoolean("trying", true).commit();
                dir = now;
                told.tell("reload");
            } catch (IOException | JSONException | GeneralSecurityException | RuntimeException e) {
                wipe(next);
                told.tell("failed");
            } finally { busy = false; }
        }).start();
    }

    private static byte[] get(String path) throws IOException {
        HttpURLConnection h = (HttpURLConnection) new URL(BuildConfig.SERVER + path).openConnection();
        h.setConnectTimeout(15_000);
        h.setReadTimeout(30_000);
        h.setInstanceFollowRedirects(false);
        h.setUseCaches(false);
        try {
            if (h.getResponseCode() != 200) throw new IOException("HTTP " + h.getResponseCode());
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            try (InputStream in = h.getInputStream()) {
                byte[] b = new byte[65536];
                for (int n; (n = in.read(b)) > 0; out.write(b, 0, n)) if (out.size() + n > MOST) throw new IOException("too big");
            }
            return out.toByteArray();
        } finally { h.disconnect(); }
    }

    private static String hash(byte[] b) throws GeneralSecurityException {
        StringBuilder s = new StringBuilder();
        for (byte x : MessageDigest.getInstance("SHA-256").digest(b)) s.append(String.format("%02x", x));
        return s.toString();
    }

    private static void wipe(File f) {
        File[] in = f.listFiles();
        if (in != null) for (File x : in) wipe(x);
        f.delete();
    }
}
