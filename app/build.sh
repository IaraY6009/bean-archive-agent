#!/usr/bin/env bash
# 안드로이드 앱을 만든다. Gradle 없이 Android SDK 도구를 직접 부른다. (Git Bash에서 실행)
#   ./build.sh            -> build/bean-archive.apk
#   ./build.sh install    -> 만든 뒤 Orca 에뮬레이터에 설치하고 연다
#   SERVER=https://주소 ./build.sh   -> 배포한 서버를 쓰는 앱. 적지 않으면 이 PC의 서버(127.0.0.1:8100)
#   SERVER=http://PC주소:8100 ./build.sh   -> 같은 와이파이의 실제 휴대폰용. 서버는 HOST=0.0.0.0으로 켠다
set -euo pipefail
cd "$(dirname "$0")"

SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$LOCALAPPDATA/Android/Sdk}}"
PLATFORM="${PLATFORM:-$(ls "$SDK/platforms" | sort -V | tail -1)}"
BUILD_TOOLS="${BUILD_TOOLS:-$(ls "$SDK/build-tools" | sort -V | tail -1)}"
JAVA_HOME="${JAVA_HOME:-/c/Program Files/Android/Android Studio/jbr}"; export JAVA_HOME
SERVER="${SERVER:-http://127.0.0.1:8100}"; SERVER="${SERVER%/}"
JAR="$SDK/platforms/$PLATFORM/android.jar"; BT="$SDK/build-tools/$BUILD_TOOLS"
EXE=""; BAT=""
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) EXE=".exe"; BAT=".bat" ;; esac

echo "▶ 웹 화면"
(cd ../web && { [ -d node_modules ] || npm ci; } && npm run build >/dev/null)
rm -rf build && mkdir -p build/res build/gen/com/orca/beanarchive build/classes build/apk/assets
cp -r ../web/dist build/apk/assets/web
rm -f build/apk/assets/web/sw.js build/apk/assets/web/assets/*.woff   # 앱은 화면 파일을 이미 갖고 있고, 웹뷰는 woff2를 읽는다
printf 'package com.orca.beanarchive;\nfinal class BuildConfig { static final String SERVER = "%s"; }\n' "$SERVER" > build/gen/com/orca/beanarchive/BuildConfig.java

echo "▶ 앱 ($PLATFORM, build-tools $BUILD_TOOLS, 서버 $SERVER)"
cp -r res build/res-src
case "$SERVER" in http://*) H="${SERVER#http://}"; sed -i "s|<domain>127.0.0.1</domain>|<domain>${H%%:*}</domain>|" build/res-src/xml/network_security.xml ;; esac   # http는 고른 서버 한 곳에만 허용한다
"$BT/aapt2$EXE" compile --dir build/res-src -o build/res/compiled.zip
"$BT/aapt2$EXE" link -o build/base.apk -I "$JAR" --manifest AndroidManifest.xml --min-sdk-version 30 --target-sdk-version 35 \
  --java build/gen build/res/compiled.zip
"$JAVA_HOME/bin/javac$EXE" -encoding UTF-8 --release 11 -Xlint:-options -classpath "$JAR" -d build/classes $(find src build/gen -name '*.java')
"$BT/d8$BAT" --release --min-api 30 --lib "$JAR" --output build/apk $(find build/classes -name '*.class')
(cd build/apk && "$JAVA_HOME/bin/jar$EXE" uMf ../base.apk classes.dex assets)   # Windows의 aapt2 -A는 폴더 구분을 \\로 넣어 앱이 파일을 찾지 못한다
"$BT/zipalign$EXE" -f -p 4 build/base.apk build/aligned.apk

KS="$HOME/.android/debug.keystore"
[ -f "$KS" ] || { mkdir -p "$(dirname "$KS")"; "$JAVA_HOME/bin/keytool$EXE" -genkeypair -keystore "$KS" -storepass android -keypass android \
  -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Android Debug,O=Android,C=US"; }
"$BT/apksigner$BAT" sign --ks "$KS" --ks-pass pass:android --key-pass pass:android --out build/bean-archive.apk build/aligned.apk
echo "완성: app/build/bean-archive.apk"

if [ "${1:-}" = "install" ]; then
  case "$SERVER" in http://127.0.0.1:*) P="${SERVER##*:}"; D="$("$SDK/platform-tools/adb$EXE" devices | awk '$1 ~ /^emulator-/ && $2 == "device" {print $1; exit}')"
    "$SDK/platform-tools/adb$EXE" -s "${D:?켜진 에뮬레이터가 없습니다}" reverse "tcp:$P" "tcp:$P" ;; esac   # 앱의 127.0.0.1을 이 PC로 잇는다. 꺼진 기기가 함께 잡혀도 켜진 에뮬레이터를 고른다
  orca emulator install build/bean-archive.apk --reinstall --json
  orca emulator launch com.orca.beanarchive --activity .MainActivity --json
fi
