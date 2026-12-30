package com.orca.beanarchive;

import android.app.Activity;
import android.app.PictureInPictureParams;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.graphics.Color;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.MediaStore;
import android.speech.tts.TextToSpeech;
import android.speech.tts.Voice;
import android.util.Rational;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.LinearLayout;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.util.Locale;
import java.util.Map;

/**
 * 웹 화면(web/dist)을 APK 안에 넣어 보여 주는 앱. 화면 파일은 앱에서(새 화면이 나오면 받아 둔 것에서. Screens), /api 요청만 서버에서 받는다.
 * 그래서 서버나 인터넷이 끊겨도 저장한 원두와 추출 타이머가 열린다.
 * 웹뷰가 못 하는 것(음성, 화면 켜 두기, 카메라, 뒤로 가기, 업데이트)만 여기서 한다.
 */
public class MainActivity extends Activity {
    private static final int PHOTO = 1;
    private static final Map<String, String> TYPES = Map.of("html", "text/html", "js", "text/javascript", "css", "text/css",
            "svg", "image/svg+xml", "webp", "image/webp", "woff2", "font/woff2");

    private Uri server;
    private View above, below;   // 상태 표시줄과 제스처 막대 뒤
    private WebView web;
    private TextToSpeech tts;
    private Screens screens;
    private volatile boolean ready, voice;
    private volatile Locale said;
    private boolean brewing;
    private ValueCallback<Uri[]> picking;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        server = Uri.parse(BuildConfig.SERVER);
        screens = new Screens(this);
        PhotoProvider.file(this).delete();
        tts = new TextToSpeech(this, ok -> { ready = ok == TextToSpeech.SUCCESS; voice = ready && speak(Locale.KOREAN); });

        web = new WebView(this);
        web.setBackgroundColor(getColor(R.color.paper));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        web.setWebViewClient(new Client());
        web.setWebChromeClient(new Chrome());
        web.addJavascriptInterface(new Bridge(), "BeanApp");

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.addView(above = new View(this), LinearLayout.LayoutParams.MATCH_PARENT, 0);
        root.addView(web, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1));
        root.addView(below = new View(this), LinearLayout.LayoutParams.MATCH_PARENT, 0);
        root.setBackgroundColor(getColor(R.color.paper));
        setContentView(root);
        root.setOnApplyWindowInsetsListener((v, in) -> {   // 상태 표시줄과 키보드에 가리지 않게 한다
            Insets i = in.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
            v.setPadding(i.left, 0, i.right, 0);
            tall(above, i.top);
            tall(below, i.bottom);
            return WindowInsets.CONSUMED;
        });
        Updater.told = how -> runOnUiThread(() -> web.evaluateJavascript("window.beanUpdate && beanUpdate('" + how + "')", null));
        web.loadUrl(server + "/");
    }

    /** 휴대폰에 깔린 그 언어의 목소리 중 품질이 가장 좋은 것을 쓴다. 인터넷이 있어야 하는 목소리는 끊기면 소리가 나지 않아 뺀다. 그 언어로 말할 수 없으면 false다. */
    private boolean speak(Locale to) {
        said = to;
        if (tts.setLanguage(to) < TextToSpeech.LANG_AVAILABLE) return false;
        try {
            Voice top = tts.getVoice();
            for (Voice v : tts.getVoices())
                if (to.getLanguage().equals(v.getLocale().getLanguage()) && !v.isNetworkConnectionRequired() && !v.getFeatures().contains(TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED)
                        && (top == null || top.isNetworkConnectionRequired() || v.getQuality() > top.getQuality())) top = v;
            if (top != null) tts.setVoice(top);
        } catch (RuntimeException ignored) { }   // 목소리 목록을 주지 않는 엔진에서는 기본 목소리로 말한다
        return true;
    }

    private static void tall(View v, int h) { v.getLayoutParams().height = h; v.requestLayout(); }

    @Override protected void onDestroy() {
        Updater.told = s -> { };
        tts.shutdown();
        web.destroy();
        super.onDestroy();
    }

    /** 뒤로 가기는 웹 화면이 먼저 처리한다(추출 화면 닫기, 원두함으로). 처리할 것이 없으면 홈으로 나간다. */
    @Override public void onBackPressed() {
        web.evaluateJavascript("!!(window.beanBack && window.beanBack())", done -> { if (!"true".equals(done)) moveTaskToBack(true); });   // 끝내지 않고 뒤로 보내야 방금 지운 것이 서버로 간다
    }

    /** 내리는 중에 다른 앱으로 나가면 작은 창으로 떠 있게 한다. 안드로이드 12부터는 미리 정해 두면 저절로 되고, 11에서는 나가는 순간에 바꾼다. */
    private void brewing(boolean on) {
        if (!getPackageManager().hasSystemFeature(PackageManager.FEATURE_PICTURE_IN_PICTURE)) return;
        brewing = on;
        if (Build.VERSION.SDK_INT >= 31) try { setPictureInPictureParams(small().setAutoEnterEnabled(on).setSeamlessResizeEnabled(false).build()); } catch (RuntimeException ignored) { }   // 작은 창을 막아 둔 기기
    }

    private static PictureInPictureParams.Builder small() { return new PictureInPictureParams.Builder().setAspectRatio(new Rational(1, 1)); }

    @Override protected void onUserLeaveHint() {
        super.onUserLeaveHint();
        if (brewing && Build.VERSION.SDK_INT < 31) try { enterPictureInPictureMode(small().build()); } catch (RuntimeException ignored) { }
    }

    @Override public void onPictureInPictureModeChanged(boolean in, Configuration c) {
        super.onPictureInPictureModeChanged(in, c);
        web.evaluateJavascript("window.beanTiny && beanTiny(" + in + ")", null);
    }

    private boolean ours(Uri u) { return server.getScheme().equals(u.getScheme()) && server.getAuthority().equals(u.getAuthority()); }

    private class Client extends WebViewClient {
        @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
            Uri u = r.getUrl();
            String path = u.getPath() == null ? "/" : u.getPath();
            if (!ours(u) || path.startsWith("/api/")) return null;
            if (path.equals("/")) path = "/index.html";
            try {
                String type = TYPES.getOrDefault(path.substring(path.lastIndexOf('.') + 1), "application/octet-stream");
                return new WebResourceResponse(type, "utf-8", screens.open(path));
            } catch (IOException e) {
                return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", Map.of(), new ByteArrayInputStream(new byte[0]));
            }
        }

        /** 판매처 링크는 브라우저로 연다. 앱 안에는 우리 화면만 띄운다. */
        @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
            if (ours(r.getUrl())) return false;
            if ("https".equals(r.getUrl().getScheme())) try { startActivity(new Intent(Intent.ACTION_VIEW, r.getUrl())); } catch (ActivityNotFoundException ignored) { }
            return true;
        }
    }

    private class Chrome extends WebChromeClient {
        @Override public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> done, FileChooserParams p) {
            if (picking != null) picking.onReceiveValue(null);
            picking = done;
            PhotoProvider.file(MainActivity.this).delete();
            Intent shoot = new Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT, PhotoProvider.PHOTO);
            shoot.setClipData(ClipData.newRawUri(null, PhotoProvider.PHOTO));
            shoot.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
            Intent album = new Intent(Intent.ACTION_GET_CONTENT).setType("image/*").addCategory(Intent.CATEGORY_OPENABLE);
            startActivityForResult(Intent.createChooser(album, getString(R.string.pick_photo)).putExtra(Intent.EXTRA_INITIAL_INTENTS, new Intent[] {shoot}), PHOTO);
            return true;
        }
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        if (request != PHOTO || picking == null) return;
        Uri got = result != RESULT_OK ? null : data != null && data.getData() != null ? data.getData() : PhotoProvider.file(this).length() > 0 ? PhotoProvider.PHOTO : null;
        picking.onReceiveValue(got == null ? null : new Uri[] {got});
        picking = null;
    }

    /** 웹 화면이 window.BeanApp으로 부르는 것들. */
    private class Bridge {
        private final SharedPreferences kept = getSharedPreferences("bean", MODE_PRIVATE);
        /** 원두함 코드와 장비. 웹 저장소가 비워져도 남고 구글 계정에 백업된다(res/xml/backup.xml). */
        @JavascriptInterface public String get(String k) { return kept.getString(k, null); }
        @JavascriptInterface public void put(String k, String v) { kept.edit().putString(k, v).apply(); }   // null이면 지운다
        @JavascriptInterface public int version() { return BuildConfig.CODE; }
        @JavascriptInterface public void update() { Updater.start(MainActivity.this); }
        @JavascriptInterface public void refresh() { screens.refresh(how -> Updater.told.tell(how)); }
        @JavascriptInterface public void ready() { screens.ready(); }
        @JavascriptInterface public void say(String text) { Locale to = text.matches("(?s).*[가-힣].*") ? Locale.KOREAN : Locale.US; if (ready && !to.equals(said)) voice = speak(to); if (voice) tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "bean"); }
        @JavascriptInterface public void hush() { tts.stop(); }
        @JavascriptInterface public void brewing(boolean on) { runOnUiThread(() -> MainActivity.this.brewing(on)); }
        /** 상태 표시줄과 제스처 막대 뒤를 화면 위, 아래와 같은 색으로 칠한다. */
        @JavascriptInterface public void tint(String top, String bottom) {
            runOnUiThread(() -> {
                int a = Color.parseColor(top), b = Color.parseColor(bottom), bars = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
                above.setBackgroundColor(a);
                below.setBackgroundColor(b);
                if (getWindow().getInsetsController() != null) getWindow().getInsetsController().setSystemBarsAppearance(Color.luminance(a) > 0.5 ? bars : 0, bars);   // 어두운 화면에서는 시계와 배터리를 흰색으로
            });
        }
        @JavascriptInterface public void awake(boolean on) {
            runOnUiThread(() -> { if (on) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON); else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON); });
        }
    }
}
