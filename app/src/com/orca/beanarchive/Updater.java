package com.orca.beanarchive;

import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInstaller;
import android.os.Build;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;

/**
 * 앱 안에서 새 버전을 받아 덮어 깐다. 주소는 앱에 적힌 서버 한 곳뿐이고, 안드로이드가 같은 이름과 같은 서명 키인지 확인한다.
 * 다르면 설치되지 않는다. 덮어 까는 것이라 저장한 것은 그대로 남는다. 설치는 안드로이드의 확인 창이 묻는다.
 */
public class Updater extends BroadcastReceiver {
    interface Told { void tell(String state); }   // ready 사용자가 그만둠, failed 안 됨
    static volatile Told told = s -> { };
    private static volatile boolean busy;
    private static final int MOST = 50_000_000;

    static void start(Context c) {
        if (busy) return;
        busy = true;
        Context app = c.getApplicationContext();
        new Thread(() -> {
            PackageInstaller all = app.getPackageManager().getPackageInstaller();
            int id = -1;
            try {
                PackageInstaller.SessionParams p = new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
                p.setAppPackageName(app.getPackageName());
                id = all.createSession(p);
                try (PackageInstaller.Session s = all.openSession(id)) {
                    fetch(s);
                    Intent back = new Intent(app, Updater.class).setPackage(app.getPackageName());
                    int flags = PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0);   // 설치 관리자가 결과를 채워 넣는다
                    s.commit(PendingIntent.getBroadcast(app, id, back, flags).getIntentSender());
                }
            } catch (IOException | RuntimeException e) {
                if (id >= 0) try { all.abandonSession(id); } catch (RuntimeException ignored) { }
                end("failed");
            }
        }).start();
    }

    private static void fetch(PackageInstaller.Session s) throws IOException {
        HttpURLConnection h = (HttpURLConnection) new URL(BuildConfig.SERVER + "/app/bean-archive.apk").openConnection();
        h.setConnectTimeout(15_000);
        h.setReadTimeout(30_000);
        h.setInstanceFollowRedirects(false);
        try {
            if (h.getResponseCode() != 200) throw new IOException("HTTP " + h.getResponseCode());
            try (InputStream in = h.getInputStream(); OutputStream out = s.openWrite("app", 0, -1)) {
                byte[] b = new byte[65536];
                int all = 0;
                for (int n; (n = in.read(b)) > 0; out.write(b, 0, n)) if ((all += n) > MOST) throw new IOException("too big");
                s.fsync(out);
            }
        } finally { h.disconnect(); }
    }

    private static void end(String state) { busy = false; told.tell(state); }

    @Override public void onReceive(Context c, Intent i) {
        int st = i.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE);
        if (st == PackageInstaller.STATUS_PENDING_USER_ACTION) {
            Intent ask = i.getParcelableExtra(Intent.EXTRA_INTENT);
            if (ask == null) { end("failed"); return; }
            c.startActivity(ask.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        } else end(st == PackageInstaller.STATUS_SUCCESS ? "" : st == PackageInstaller.STATUS_FAILURE_ABORTED ? "ready" : "failed");
    }
}
