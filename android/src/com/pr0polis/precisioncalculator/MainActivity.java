package com.pr0polis.precisioncalculator;

import android.app.Activity;
import android.graphics.Color;
import android.graphics.Insets;
import android.os.Build;
import android.os.Bundle;
import android.util.Log;
import android.view.View;
import android.view.Window;
import android.view.WindowInsets;
import android.webkit.ConsoleMessage;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/**
 * Android wrapper around the local HTML/JS calculator.
 * Minimum SDK 21 (Android 5.0); tested on Pixel 9 Pro XL / Android 17 / GrapheneOS.
 */
public class MainActivity extends Activity {

    private static final String TAG = "PrecisionCalculator";
    private WebView webView;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        Window window = getWindow();
        if (Build.VERSION.SDK_INT >= 21) {
            window.setStatusBarColor(Color.parseColor("#0b1220"));
            window.setNavigationBarColor(Color.parseColor("#0b1220"));
        }
        if (Build.VERSION.SDK_INT >= 23) {
            View decor = window.getDecorView();
            int flags = decor.getSystemUiVisibility();
            flags &= ~View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
            if (Build.VERSION.SDK_INT >= 26) {
                flags &= ~View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
            }
            decor.setSystemUiVisibility(flags);
        }

        webView = new WebView(this);
        webView.setBackgroundColor(Color.parseColor("#0b1220"));
        webView.setOverScrollMode(View.OVER_SCROLL_NEVER);
        webView.setVerticalScrollBarEnabled(false);
        webView.setHorizontalScrollBarEnabled(false);

        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setAllowContentAccess(false);
        settings.setBuiltInZoomControls(false);
        settings.setDisplayZoomControls(false);
        settings.setSupportZoom(false);

        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onConsoleMessage(ConsoleMessage message) {
                Log.d(TAG, "JS console: " + message.message() + " (" + message.sourceId() + ":" + message.lineNumber() + ")");
                return true;
            }
        });

        webView.setWebViewClient(new WebViewClient());

        boolean selftest = false;
        if (getIntent() != null) {
            selftest = getIntent().getBooleanExtra("selftest", false);
            if (!selftest) {
                String stringExtra = getIntent().getStringExtra("selftest");
                selftest = "true".equalsIgnoreCase(stringExtra) || "1".equals(stringExtra);
            }
        }

        String url = "file:///android_asset/index.html";
        if (selftest) {
            url += "?selftest=1";
        }
        webView.loadUrl(url);
        setContentView(webView);

        // Keep content clear of status/navigation bars, including Android 15+
        // edge-to-edge enforcement. The deprecated inset getters are API 21+
        // and also work on newer releases.
        webView.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
            @Override
            public WindowInsets onApplyWindowInsets(View view, WindowInsets insets) {
                int left;
                int top;
                int right;
                int bottom;
                if (Build.VERSION.SDK_INT >= 30) {
                    Insets bars = insets.getInsets(WindowInsets.Type.systemBars());
                    left = bars.left;
                    top = bars.top;
                    right = bars.right;
                    bottom = bars.bottom;
                } else {
                    // API 21-29 fallback; deprecated getters are still available there.
                    left = insets.getSystemWindowInsetLeft();
                    top = insets.getSystemWindowInsetTop();
                    right = insets.getSystemWindowInsetRight();
                    bottom = insets.getSystemWindowInsetBottom();
                }
                view.setPadding(left, top, right, bottom);
                return insets;
            }
        });
        webView.requestApplyInsets();
    }

    @Override
    public void onBackPressed() {
        if (webView != null) {
            webView.evaluateJavascript("(window.__calcBack ? window.__calcBack() : false)", new ValueCallback<String>() {
                @Override
                public void onReceiveValue(String result) {
                    if (!"true".equals(result)) {
                        MainActivity.this.finish();
                    }
                }
            });
        } else {
            super.onBackPressed();
        }
    }
}
