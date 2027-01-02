package tv.danmaku.bilibilihd.ui;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.util.AttributeSet;
import android.util.TypedValue;
import android.view.MotionEvent;
import android.view.View;

/**
 * hdUi38StoryMode: portrait story-mode entry shown inside the native half-screen player control
 * bar (between the right option group and the expand button), styled after the mobile app icon:
 * a vertical viewfinder made of four rounded corner brackets with a small "竖屏" pill above it.
 */
public class HDStoryEntryView extends View {

    private final Paint mStroke = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint mFill = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint mText = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF mRect = new RectF();
    private final Path mPath = new Path();
    private final float mDensity;
    private boolean mPressed;

    public HDStoryEntryView(Context context) {
        this(context, null);
    }

    public HDStoryEntryView(Context context, AttributeSet attrs) {
        this(context, attrs, 0);
    }

    public HDStoryEntryView(Context context, AttributeSet attrs, int defStyleAttr) {
        super(context, attrs, defStyleAttr);
        mDensity = context.getResources().getDisplayMetrics().density;
        mStroke.setColor(0xFFFFFFFF);
        mStroke.setStyle(Paint.Style.STROKE);
        mStroke.setStrokeWidth(dp(1.8f));
        mStroke.setStrokeCap(Paint.Cap.ROUND);
        mStroke.setStrokeJoin(Paint.Join.ROUND);
        mFill.setColor(0x99000000);
        mFill.setStyle(Paint.Style.FILL);
        mText.setColor(0xFFFFFFFF);
        mText.setTextAlign(Paint.Align.CENTER);
        mText.setTypeface(Typeface.DEFAULT_BOLD);
        mText.setTextSize(sp(8.5f));
        setClickable(true);
        setFocusable(true);
        setContentDescription("竖屏模式");
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_YES);
    }

    private float dp(float v) {
        return v * mDensity;
    }

    private float sp(float v) {
        return TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, v, getResources().getDisplayMetrics());
    }

    @Override
    protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        try {
            boolean ok = HDStoryModeHelper.isEntryEligible(getContext());
            int want = ok ? VISIBLE : GONE;
            if (getVisibility() != want) {
                setVisibility(want);
            }
        } catch (Throwable ignored) {
        }
    }

    @Override
    protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        int w = getWidth();
        int h = getHeight();
        if (w <= 0 || h <= 0) {
            return;
        }
        float cx = w / 2f;
        float alpha = mPressed ? 0.55f : 1f;

        // "竖屏" pill label above the viewfinder icon
        String label = "竖屏";
        float tw = mText.measureText(label);
        float padH = dp(4.5f);
        float pillH = dp(13f);
        float pillW = tw + padH * 2f;
        float pillTop = dp(1.5f);
        mRect.set(cx - pillW / 2f, pillTop, cx + pillW / 2f, pillTop + pillH);
        mFill.setAlpha((int) (0x99 * alpha));
        canvas.drawRoundRect(mRect, dp(6.5f), dp(6.5f), mFill);
        mText.setAlpha((int) (255 * alpha));
        Paint.FontMetrics fm = mText.getFontMetrics();
        float baseline = mRect.centerY() - (fm.ascent + fm.descent) / 2f;
        canvas.drawText(label, cx, baseline, mText);

        // vertical viewfinder: four rounded corner brackets
        float fw = dp(15f);
        float fh = dp(19f);
        float top = pillTop + pillH + dp(2.5f);
        if (top + fh > h - dp(1f)) {
            fh = Math.max(dp(8f), h - dp(1f) - top);
        }
        float left = cx - fw / 2f;
        float right = cx + fw / 2f;
        float bottom = top + fh;
        float arm = dp(5f);
        float r = dp(2f);
        mStroke.setAlpha((int) (255 * alpha));
        mPath.reset();
        // top-left
        mPath.moveTo(left, top + arm);
        mPath.lineTo(left, top + r);
        mPath.quadTo(left, top, left + r, top);
        mPath.lineTo(left + arm, top);
        // top-right
        mPath.moveTo(right - arm, top);
        mPath.lineTo(right - r, top);
        mPath.quadTo(right, top, right, top + r);
        mPath.lineTo(right, top + arm);
        // bottom-left
        mPath.moveTo(left, bottom - arm);
        mPath.lineTo(left, bottom - r);
        mPath.quadTo(left, bottom, left + r, bottom);
        mPath.lineTo(left + arm, bottom);
        // bottom-right
        mPath.moveTo(right - arm, bottom);
        mPath.lineTo(right - r, bottom);
        mPath.quadTo(right, bottom, right, bottom - r);
        mPath.lineTo(right, bottom - arm);
        canvas.drawPath(mPath, mStroke);
    }

    @Override
    public boolean onTouchEvent(MotionEvent event) {
        int action = event.getActionMasked();
        if (action == MotionEvent.ACTION_DOWN) {
            mPressed = true;
            invalidate();
            return true;
        }
        if (action == MotionEvent.ACTION_UP) {
            boolean was = mPressed;
            mPressed = false;
            invalidate();
            if (was && event.getX() >= 0 && event.getY() >= 0
                    && event.getX() < getWidth() && event.getY() < getHeight()) {
                performClick();
            }
            return true;
        }
        if (action == MotionEvent.ACTION_CANCEL) {
            mPressed = false;
            invalidate();
            return true;
        }
        return true;
    }

    @Override
    public boolean performClick() {
        super.performClick();
        try {
            HDStoryModeHelper.onEntryClicked(getContext());
        } catch (Throwable ignored) {
        }
        return true;
    }
}
