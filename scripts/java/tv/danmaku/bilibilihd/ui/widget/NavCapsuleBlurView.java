package tv.danmaku.bilibilihd.ui.widget;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Path;
import android.graphics.RecordingCanvas;
import android.graphics.RenderEffect;
import android.graphics.RenderNode;
import android.graphics.Shader;
import android.os.Build;
import android.util.AttributeSet;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewTreeObserver;

/**
 * Frosted-glass backdrop for the floating bottom navigation capsule.
 *
 * Records the homepage content view (@id/content = 0x7f090925) into a small RenderNode
 * (downsampled) and draws it with a RenderEffect blur, clipped to the capsule's rounded
 * rectangle. Drawn underneath the translucent capsule background (TabHost) inside @id/bottom_fl.
 * Requires API 31+ for RenderEffect; on older releases it draws nothing (the capsule background
 * stays translucent).
 *
 * The recording is refreshed on layout changes, on scroll events and from a slow (300 ms) ticker,
 * never from a per-frame self-invalidation. Refreshing only on layout/scroll left the blur empty or
 * frozen in most states; invalidating every frame pinned the whole window at 60 fps. The slow
 * ticker keeps the backdrop reasonably live at roughly 3 refreshes per second.
 */
public class NavCapsuleBlurView extends View {
    private static final int CONTENT_ID = 0x7f090925; // @id/content in bili_app_fragment_main_hd.xml
    private static final float CORNER_RADIUS_DP = 26f;
    private static final float BLUR_RADIUS_DP = 20f; // visual blur sigma (dp)
    private static final float RECORD_SCALE = 0.35f; // downsample factor for the recorded content
    private static final long REFRESH_MS = 300L;

    private final Path clipPath = new Path();
    private final int[] selfLocation = new int[2];
    private final int[] contentLocation = new int[2];
    private View content;
    private ViewTreeObserver observedVto;
    private ViewTreeObserver.OnGlobalLayoutListener layoutListener;
    private ViewTreeObserver.OnScrollChangedListener scrollListener;
    private RenderNode renderNode;
    private int nodeWidth;
    private int nodeHeight;

    private final Runnable ticker = new Runnable() {
        @Override
        public void run() {
            if (isAttachedToWindow() && isShown() && !hasVisibleWebView(content)) {
                invalidate();
            }
            postDelayed(this, REFRESH_MS);
        }
    };

    public NavCapsuleBlurView(Context context) {
        this(context, null);
    }

    public NavCapsuleBlurView(Context context, AttributeSet attrs) {
        this(context, attrs, 0);
    }

    public NavCapsuleBlurView(Context context, AttributeSet attrs, int defStyleAttr) {
        super(context, attrs, defStyleAttr);
        setWillNotDraw(false);
    }

    @Override
    protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        resolveContent();
        if (layoutListener == null) {
            layoutListener = new ViewTreeObserver.OnGlobalLayoutListener() {
                @Override
                public void onGlobalLayout() {
                    if (!isAttachedToWindow() || !isShown()) {
                        return;
                    }
                    resolveContent();
                    invalidate();
                }
            };
        }
        if (scrollListener == null) {
            scrollListener = new ViewTreeObserver.OnScrollChangedListener() {
                @Override
                public void onScrollChanged() {
                    if (isAttachedToWindow() && isShown()) {
                        invalidate();
                    }
                }
            };
        }
        observedVto = getViewTreeObserver();
        if (observedVto != null && observedVto.isAlive()) {
            observedVto.addOnGlobalLayoutListener(layoutListener);
            observedVto.addOnScrollChangedListener(scrollListener);
        }
        removeCallbacks(ticker);
        postDelayed(ticker, REFRESH_MS);
        invalidate();
    }

    @Override
    protected void onDetachedFromWindow() {
        removeCallbacks(ticker);
        if (observedVto != null) {
            if (observedVto.isAlive()) {
                if (layoutListener != null) {
                    observedVto.removeOnGlobalLayoutListener(layoutListener);
                }
                if (scrollListener != null) {
                    observedVto.removeOnScrollChangedListener(scrollListener);
                }
            }
            observedVto = null;
        }
        if (renderNode != null) {
            renderNode.discardDisplayList();
            renderNode = null;
        }
        nodeWidth = 0;
        nodeHeight = 0;
        content = null;
        super.onDetachedFromWindow();
    }

    private void resolveContent() {
        View root = getRootView();
        if (root != null) {
            content = root.findViewById(CONTENT_ID);
        }
    }

    /** True for the system WebView, Tencent X5 WebView or any app subclass of either. */
    private static boolean isWebViewClass(Class<?> cls) {
        for (Class<?> c = cls; c != null; c = c.getSuperclass()) {
            String n = c.getName();
            if ("android.webkit.WebView".equals(n) || "com.tencent.smtt.sdk.WebView".equals(n)) {
                return true;
            }
        }
        return false;
    }

    /** Visible WebView anywhere under {@code v} (BiliWebView wraps a NativeWebView / X5WebView). */
    private static boolean hasVisibleWebView(View v) {
        if (v == null || !v.isShown()) {
            return false;
        }
        if (isWebViewClass(v.getClass())) {
            return true;
        }
        if (v instanceof ViewGroup) {
            ViewGroup g = (ViewGroup) v;
            for (int i = 0, n = g.getChildCount(); i < n; i++) {
                if (hasVisibleWebView(g.getChildAt(i))) {
                    return true;
                }
            }
        }
        return false;
    }

    @Override
    protected void onDraw(Canvas canvas) {
        if (Build.VERSION.SDK_INT < 31 || !canvas.isHardwareAccelerated()) {
            return;
        }
        int width = getWidth();
        int height = getHeight();
        if (width <= 0 || height <= 0) {
            return;
        }
        if (content == null || content.getParent() == null) {
            resolveContent();
            if (content == null) {
                return;
            }
        }
        // Web pages (e.g. 我的关注 / 我的客服) host a Chromium WebView. Recording the content tree at
        // RECORD_SCALE while a WebView is visible forces the renderer to rasterise its tiles at a
        // second scale on every tick; the tile memory budget overflows ("tile memory limits exceeded,
        // some content may not draw") and the page alternates between content and blank (flicker).
        // Skip the backdrop there so the capsule falls back to its plain translucent background.
        if (hasVisibleWebView(content)) {
            return;
        }
        float density = getResources().getDisplayMetrics().density;
        float corner = CORNER_RADIUS_DP * density;
        clipPath.reset();
        clipPath.addRoundRect(0f, 0f, (float) width, (float) height, corner, corner, Path.Direction.CW);

        int nw = Math.max(1, Math.round(width * RECORD_SCALE));
        int nh = Math.max(1, Math.round(height * RECORD_SCALE));
        if (renderNode == null || nodeWidth != nw || nodeHeight != nh) {
            if (renderNode != null) {
                renderNode.discardDisplayList();
            }
            renderNode = new RenderNode("bili_nav_blur");
            renderNode.setPosition(0, 0, nw, nh);
            float radiusNode = BLUR_RADIUS_DP * density * RECORD_SCALE;
            renderNode.setRenderEffect(RenderEffect.createBlurEffect(radiusNode, radiusNode, Shader.TileMode.CLAMP));
            nodeWidth = nw;
            nodeHeight = nh;
        }

        getLocationInWindow(selfLocation);
        content.getLocationInWindow(contentLocation);
        float dx = contentLocation[0] - selfLocation[0];
        float dy = contentLocation[1] - selfLocation[1];

        RecordingCanvas recording = renderNode.beginRecording(nw, nh);
        recording.save();
        recording.scale(RECORD_SCALE, RECORD_SCALE);
        recording.translate(dx, dy);
        content.draw(recording);
        recording.restore();
        renderNode.endRecording();

        canvas.save();
        canvas.clipPath(clipPath);
        float inv = 1f / RECORD_SCALE;
        canvas.scale(inv, inv);
        canvas.drawRenderNode(renderNode);
        canvas.restore();
    }
}
