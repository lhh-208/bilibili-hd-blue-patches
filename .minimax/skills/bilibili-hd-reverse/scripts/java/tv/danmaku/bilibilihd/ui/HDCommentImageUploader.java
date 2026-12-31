package tv.danmaku.bilibilihd.ui;

import android.content.Context;
import android.graphics.BitmapFactory;
import android.net.Uri;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.HashMap;
import java.util.Map;

/**
 * ui15: fallback implementation of the image uploader service used by the comment light publish
 * picture flow.
 *
 * Background: CommentSubmitReducerKt.uploadImages() resolves the uploader through
 * BLRouter.get(com.bilibili.following.e.class, "following"). The HD package does not ship any
 * implementation/registration of com.bilibili.following.e (the phone app's following module
 * provides it), so the lookup returns null, uploadImages() returns null and the selected pictures
 * are silently dropped: the comment is published as text only.
 *
 * This helper installs a dynamic proxy for com.bilibili.following.e when the router returns null:
 *  - a(r, context, ignoreWatermark, cont): resolves the picked image URI (content:// / file:// /
 *    plain path) to a local cache file that can be uploaded.
 *  - b(file, context, index, ignoreWatermark, cont): uploads the file through the app's own
 *    following-card BFS upload API (com.bilibili.bplus.followingcard.net.c.W ->
 *    /x/dynamic/feed/draw/upload_bfs, same params as the in-app draw uploader: biz=draw,
 *    category=daily, pos=index, access_key) and wraps the response into com.bilibili.following.r
 *    (url, width, height, size, mime).
 *
 * All app types are accessed via reflection so this class only depends on the Android SDK.
 */
public final class HDCommentImageUploader {

    private static final String CLS_IFACE = "com.bilibili.following.e";
    private static final String CLS_RESULT = "com.bilibili.following.r";
    private static final String CLS_NET_C = "com.bilibili.bplus.followingcard.net.c";
    private static final String CLS_ACCOUNTS = "com.bilibili.lib.accounts.BiliAccounts";

    private HDCommentImageUploader() {
    }

    /** Returns the router service, or a fallback proxy implementing com.bilibili.following.e. */
    public static Object ensure(Object service) {
        if (service != null) {
            return service;
        }
        try {
            ClassLoader cl = HDCommentImageUploader.class.getClassLoader();
            Class<?> iface = Class.forName(CLS_IFACE, false, cl);
            Object proxy = Proxy.newProxyInstance(cl, new Class<?>[] { iface }, new Handler());
            HDResponsiveUi.dbg("image uploader: fallback proxy installed");
            return proxy;
        } catch (Throwable t) {
            HDResponsiveUi.dbg("image uploader: proxy failed " + t);
            return null;
        }
    }

    private static final class Handler implements InvocationHandler {
        @Override
        public Object invoke(Object proxy, Method method, Object[] args) {
            String name = method.getName();
            if (method.getDeclaringClass() == Object.class) {
                if ("toString".equals(name)) {
                    return "HDCommentImageUploader";
                }
                if ("hashCode".equals(name)) {
                    return Integer.valueOf(System.identityHashCode(proxy));
                }
                if ("equals".equals(name)) {
                    return Boolean.valueOf(args != null && args.length > 0 && args[0] == proxy);
                }
                return null;
            }
            int n = args == null ? 0 : args.length;
            if ("a".equals(name) && n >= 2) {
                try {
                    return prepare(args[0], args[1] instanceof Context ? (Context) args[1] : null);
                } catch (Throwable t) {
                    HDResponsiveUi.dbg("image uploader: prepare failed " + t);
                    return null;
                }
            }
            if ("b".equals(name) && n >= 4) {
                try {
                    return upload(args[0] instanceof File ? (File) args[0] : null,
                            args[1] instanceof Context ? (Context) args[1] : null,
                            args[2], args[3]);
                } catch (Throwable t) {
                    HDResponsiveUi.dbg("image uploader: upload failed " + t);
                    return null;
                }
            }
            return null;
        }
    }

    // ------------------------------------------------------------------ prepare (URI -> File)

    private static Object prepare(Object r, Context ctx) {
        if (r == null || ctx == null) {
            return null;
        }
        String uriStr = null;
        try {
            Method getter = r.getClass().getMethod("a");
            Object v = getter.invoke(r);
            if (v instanceof String) {
                uriStr = (String) v;
            }
        } catch (Throwable ignored) {
        }
        if (uriStr == null || uriStr.length() == 0) {
            return null;
        }
        HDResponsiveUi.dbg("image uploader: prepare " + uriStr);

        File direct = null;
        if (uriStr.startsWith("file://")) {
            try {
                String p = Uri.parse(uriStr).getPath();
                if (p != null && p.length() > 0) {
                    direct = new File(p);
                }
            } catch (Throwable ignored) {
            }
        } else if (!uriStr.contains("://")) {
            direct = new File(uriStr);
        }
        if (direct != null && direct.isFile() && direct.length() > 0) {
            return direct;
        }
        if (uriStr.startsWith("http://") || uriStr.startsWith("https://")) {
            return null;
        }

        InputStream in = null;
        FileOutputStream out = null;
        try {
            Uri uri = Uri.parse(uriStr);
            String mime = null;
            try {
                mime = ctx.getContentResolver().getType(uri);
            } catch (Throwable ignored) {
            }
            String ext = ".jpg";
            if (mime != null) {
                if (mime.contains("png")) {
                    ext = ".png";
                } else if (mime.contains("gif")) {
                    ext = ".gif";
                } else if (mime.contains("webp")) {
                    ext = ".webp";
                }
            }
            File dir = new File(ctx.getCacheDir(), "hd_comment_upload");
            if (!dir.exists()) {
                dir.mkdirs();
            }
            File dst = new File(dir, "up_" + System.currentTimeMillis() + "_" + Math.abs(uriStr.hashCode()) + ext);
            in = ctx.getContentResolver().openInputStream(uri);
            if (in == null) {
                HDResponsiveUi.dbg("image uploader: no stream for " + uriStr);
                return null;
            }
            out = new FileOutputStream(dst);
            byte[] buf = new byte[16384];
            int len;
            while ((len = in.read(buf)) > 0) {
                out.write(buf, 0, len);
            }
            out.flush();
            return (dst.isFile() && dst.length() > 0) ? dst : null;
        } catch (Throwable t) {
            HDResponsiveUi.dbg("image uploader: copy failed " + t);
            return null;
        } finally {
            if (in != null) {
                try {
                    in.close();
                } catch (Throwable ignored) {
                }
            }
            if (out != null) {
                try {
                    out.close();
                } catch (Throwable ignored) {
                }
            }
        }
    }

    // ------------------------------------------------------------------ upload (File -> r)

    private static Object upload(final File file, final Context ctx, Object indexObj, Object ignoreObj) {
        if (file == null || ctx == null || !file.isFile() || file.length() <= 0) {
            HDResponsiveUi.dbg("image uploader: invalid file");
            return null;
        }
        final int index = indexObj instanceof Integer ? ((Integer) indexObj).intValue() : 0;
        final boolean ignoreWatermark = ignoreObj instanceof Boolean && ((Boolean) ignoreObj).booleanValue();
        final String mime = guessMime(file);
        final String accessKey = accessKey(ctx);
        HDResponsiveUi.dbg("image uploader: uploading " + file.getName() + " size=" + file.length()
                + " index=" + index + " mime=" + mime + " wm=" + ignoreWatermark);

        final Object[] result = new Object[1];
        final Throwable[] error = new Throwable[1];
        Thread worker = new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    result[0] = doUpload(file, ctx, index, accessKey, mime);
                } catch (Throwable t) {
                    error[0] = t;
                }
            }
        }, "hd-img-upload");
        worker.start();
        try {
            worker.join(120000L);
        } catch (InterruptedException ignored) {
        }
        if (error[0] != null) {
            HDResponsiveUi.dbg("image uploader: error " + error[0]);
            return null;
        }
        if (result[0] == null) {
            HDResponsiveUi.dbg("image uploader: empty result");
        } else {
            HDResponsiveUi.dbg("image uploader: ok " + result[0]);
        }
        return result[0];
    }

    private static Object doUpload(File file, Context ctx, int index, String accessKey, String mime)
            throws Exception {
        Map<String, String> params = new HashMap<String, String>();
        params.put("biz", "draw");
        params.put("category", "daily");
        params.put("pos", String.valueOf(index));
        params.put("access_key", accessKey == null ? "" : accessKey);

        Class<?> netC = Class.forName(CLS_NET_C);
        Method upload = netC.getMethod("W", File.class, String.class, Map.class);
        Object resp;
        try {
            resp = upload.invoke(null, file, "file_up", params);
        } catch (InvocationTargetException ite) {
            Throwable cause = ite.getCause();
            HDResponsiveUi.dbg("image uploader: api threw " + (cause == null ? ite : cause));
            return null;
        }
        if (resp == null) {
            return null;
        }
        String url = strField(resp, "imageUrl");
        if (url == null || url.length() == 0) {
            HDResponsiveUi.dbg("image uploader: empty imageUrl resp=" + resp);
            return null;
        }
        if (url.startsWith("//")) {
            url = "https:" + url;
        }
        Integer width = intField(strField(resp, "imageWidth"));
        Integer height = intField(strField(resp, "imageHeight"));
        float size = floatField(resp, "imageSize");
        if (size <= 0f) {
            size = file.length() / 1024f;
        }
        if (width == null || height == null) {
            BitmapFactory.Options opts = new BitmapFactory.Options();
            opts.inJustDecodeBounds = true;
            try {
                BitmapFactory.decodeFile(file.getAbsolutePath(), opts);
            } catch (Throwable ignored) {
            }
            if (width == null && opts.outWidth > 0) {
                width = Integer.valueOf(opts.outWidth);
            }
            if (height == null && opts.outHeight > 0) {
                height = Integer.valueOf(opts.outHeight);
            }
        }
        if (width == null) {
            width = Integer.valueOf(0);
        }
        if (height == null) {
            height = Integer.valueOf(0);
        }
        return newResult(url, width, height, Float.valueOf(size), mime);
    }

    private static Object newResult(String url, Integer width, Integer height, Float size, String mime) {
        try {
            Class<?> rc = Class.forName(CLS_RESULT);
            Constructor<?> ctor = rc.getConstructor(boolean.class, String.class, Integer.class,
                    Integer.class, Float.class, String.class);
            return ctor.newInstance(Boolean.TRUE, url, width, height, size, mime);
        } catch (Throwable t) {
            HDResponsiveUi.dbg("image uploader: result build failed " + t);
            return null;
        }
    }

    private static String accessKey(Context ctx) {
        try {
            Class<?> acc = Class.forName(CLS_ACCOUNTS);
            Object inst = acc.getMethod("get", Context.class).invoke(null, ctx);
            if (inst == null) {
                return null;
            }
            Object key = inst.getClass().getMethod("getAccessKey").invoke(inst);
            return key instanceof String ? (String) key : null;
        } catch (Throwable t) {
            HDResponsiveUi.dbg("image uploader: accessKey failed " + t);
            return null;
        }
    }

    private static String guessMime(File file) {
        String name = file.getName().toLowerCase();
        if (name.endsWith(".png")) {
            return "image/png";
        }
        if (name.endsWith(".gif")) {
            return "image/gif";
        }
        if (name.endsWith(".webp")) {
            return "image/webp";
        }
        return "image/jpeg";
    }

    private static String strField(Object obj, String name) {
        try {
            Field f = obj.getClass().getField(name);
            Object v = f.get(obj);
            return v instanceof String ? (String) v : null;
        } catch (Throwable ignored) {
            return null;
        }
    }

    private static float floatField(Object obj, String name) {
        try {
            Field f = obj.getClass().getField(name);
            Object v = f.get(obj);
            if (v instanceof Number) {
                return ((Number) v).floatValue();
            }
        } catch (Throwable ignored) {
        }
        return 0f;
    }

    private static Integer intField(String s) {
        if (s == null || s.length() == 0) {
            return null;
        }
        try {
            return Integer.valueOf(Integer.parseInt(s.trim()));
        } catch (Throwable ignored) {
            return null;
        }
    }
}
