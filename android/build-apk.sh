#!/usr/bin/env bash
# Build & sign native Android APK (minSdk 26, targetSdk 35) without Gradle bloat.
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
ANDROID_DIR="$ROOT_DIR/android"
SDK_DIR="${ANDROID_HOME:-$HOME/Android/Sdk}"
BUILD_TOOLS="$SDK_DIR/build-tools/35.0.0"
PLATFORM_JAR="$SDK_DIR/platforms/android-35/android.jar"

BUILD_DIR="$ANDROID_DIR/build"
OUT_DIR="$ROOT_DIR/dist/android"
OUT_APK="$OUT_DIR/oraimo-spacebuds-z.apk"
KEYSTORE="$ANDROID_DIR/spacebuds-release.jks"

rm -rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR/compiled_res" "$BUILD_DIR/gen" "$BUILD_DIR/classes" "$BUILD_DIR/dex" "$OUT_DIR" "$ANDROID_DIR/assets/www"

# Sync latest shared OLED Web UI into Android assets/www
rm -rf "$ANDROID_DIR/assets/www"/*
cp "$ROOT_DIR/src/spacebuds_z/web/"* "$ANDROID_DIR/assets/www/"

# 1. Compile Android resources with aapt2
"$BUILD_TOOLS/aapt2" compile --dir "$ANDROID_DIR/res" -o "$BUILD_DIR/res.zip"

# 2. Link resources + manifest + assets -> base APK + R.java
"$BUILD_TOOLS/aapt2" link \
  -o "$BUILD_DIR/unaligned.apk" \
  -I "$PLATFORM_JAR" \
  --manifest "$ANDROID_DIR/AndroidManifest.xml" \
  -A "$ANDROID_DIR/assets" \
  --java "$BUILD_DIR/gen" \
  --min-sdk-version 26 \
  --target-sdk-version 35 \
  --auto-add-overlay \
  "$BUILD_DIR/res.zip"

# 3. Compile Java sources (target bytecode 11 for Android 8-15 compatibility)
find "$ANDROID_DIR/src" "$BUILD_DIR/gen" -name "*.java" > "$BUILD_DIR/sources.txt"
javac --release 11 \
  -classpath "$PLATFORM_JAR" \
  -d "$BUILD_DIR/classes" \
  @"$BUILD_DIR/sources.txt"

# 4. Convert .class files to Dalvik bytecode (classes.dex) with d8
find "$BUILD_DIR/classes" -name "*.class" > "$BUILD_DIR/classes.txt"
"$BUILD_TOOLS/d8" \
  --min-api 26 \
  --lib "$PLATFORM_JAR" \
  --output "$BUILD_DIR/dex" \
  $(cat "$BUILD_DIR/classes.txt")

# 5. Add classes.dex into APK
(cd "$BUILD_DIR/dex" && zip -q -u "$BUILD_DIR/unaligned.apk" classes.dex)

# 6. Align APK for Android 15 (4-byte alignment)
"$BUILD_TOOLS/zipalign" -f -p 4 "$BUILD_DIR/unaligned.apk" "$BUILD_DIR/aligned.apk"

# 7. Create persistent release keystore if missing and sign (v1 + v2 + v3)
KS_PASS="${SPACEBUDS_KS_PASS:-spacebudsz123}"
if [ ! -f "$KEYSTORE" ]; then
  keytool -genkeypair -v \
    -keystore "$KEYSTORE" \
    -storepass "$KS_PASS" \
    -keypass "$KS_PASS" \
    -alias "spacebudsz" \
    -keyalg RSA -keysize 2048 -validity 10000 \
    -dname "CN=SpaceBuds Z Control, OU=Personal, O=SpaceBudsZ, L=Local, S=Local, C=US" \
    >/dev/null 2>&1
fi

"$BUILD_TOOLS/apksigner" sign \
  --ks "$KEYSTORE" \
  --ks-pass "pass:$KS_PASS" \
  --key-pass "pass:$KS_PASS" \
  --ks-key-alias "spacebudsz" \
  --out "$OUT_APK" \
  "$BUILD_DIR/aligned.apk"

"$BUILD_TOOLS/apksigner" verify --print-certs "$OUT_APK"
ls -lh "$OUT_APK"
