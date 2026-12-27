package org.projectholon.eidos;

import android.content.Context;
import android.content.SharedPreferences;
import android.util.Log;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/** The mods an APK brings (android/build.py --mod), copied into the Black profile once for each version of them. */
final class BundledMods {
    private static final String TAG = "eidos";
    private static final String MANIFEST = "eidos_mod.txt";

    private BundledMods() {
    }

    /**
     * Copies the mods this APK brings that were not copied yet. A failure is logged and tried again at the next start.
     *
     * @param user the player's folder on the shared storage, or null without access to it
     */
    static void install(Context context, File user) {
        SharedPreferences done = context.getSharedPreferences("bundled_mods", Context.MODE_PRIVATE);

        try {
            String[] names = context.getAssets().list("mods");

            for (String name : names == null ? new String[0] : names) {
                String asset = "mods/" + name;
                String version = digest(context, asset);

                if (!version.equals(done.getString(name, null))) {
                    extract(context, asset, profile(context.getFilesDir(), user));
                    done.edit().putString(name, version).apply();
                }
            }
        } catch (IOException e) {
            Log.e(TAG, "a mod of this APK could not be copied into the profile", e);
        }
    }

    /**
     * The Black profile the game is about to use.  One still waiting in the app's folder gets the mod there: a profile
     * folder made on the shared storage first would stop its saves from moving (host/main.c, migrate_profiles).
     */
    private static File profile(File own, File user) {
        File old = new File(own, "profiles/Black");
        File shared = user == null ? old : new File(user, "profiles/Black");

        return !shared.exists() && old.isDirectory() ? old : shared;
    }

    private static String digest(Context context, String asset) throws IOException {
        try (InputStream in = context.getAssets().open(asset)) {
            MessageDigest sha = MessageDigest.getInstance("SHA-256");
            StringBuilder hex = new StringBuilder();
            byte[] part = new byte[65536];

            for (int n = in.read(part); n > 0; n = in.read(part)) {
                sha.update(part, 0, n);
            }
            for (byte b : sha.digest()) {
                hex.append(String.format("%02x", b));
            }
            return hex.toString();
        } catch (NoSuchAlgorithmException e) {
            throw new IOException(e);
        }
    }

    /** Writes the manifest last: without it the game does not take a half-copied folder for a mod. */
    private static void extract(Context context, String asset, File profile) throws IOException {
        String mods = new File(profile, "mods").getCanonicalPath() + File.separator;
        File manifest = null;
        byte[] manifestText = null;

        try (ZipInputStream zip = new ZipInputStream(context.getAssets().open(asset))) {
            for (ZipEntry entry = zip.getNextEntry(); entry != null; entry = zip.getNextEntry()) {
                File to = new File(mods, entry.getName()).getCanonicalFile();
                String folder = entry.getName().split("/", 2)[0];

                if (!to.getPath().startsWith(mods)) {
                    throw new IOException(asset + ": " + entry.getName() + " leaves the mods folder");
                }
                if (entry.isDirectory() || new File(profile, "mods-disabled/" + folder).exists()) {
                    continue;
                }
                if (entry.getName().equals(folder + "/" + MANIFEST)) {
                    manifest = to;
                    manifestText = readAll(zip);
                } else {
                    write(to, readAll(zip));
                }
            }
        }
        if (manifest != null) {
            write(manifest, manifestText);
        }
    }

    private static byte[] readAll(InputStream in) throws IOException {
        ByteArrayOutputStream all = new ByteArrayOutputStream();
        byte[] part = new byte[65536];

        for (int n = in.read(part); n > 0; n = in.read(part)) {
            all.write(part, 0, n);
        }
        return all.toByteArray();
    }

    private static void write(File to, byte[] bytes) throws IOException {
        File folder = to.getParentFile();

        if (!folder.isDirectory() && !folder.mkdirs()) {
            throw new IOException("cannot make " + folder);
        }
        try (OutputStream out = new FileOutputStream(to)) {
            out.write(bytes);
        }
    }
}
