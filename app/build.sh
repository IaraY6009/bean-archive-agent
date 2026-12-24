#!/usr/bin/env bash
# 안드로이드 앱을 만든다. Gradle 없이 Android SDK 도구를 직접 부른다. (Git Bash에서 실행)
#   ./build.sh            -> build/bean-archive.apk
#   ./build.sh install    -> 만든 뒤 Orca 에뮬레이터에 설치하고 연다
#   SERVER=https://주소 ./build.sh   -> 배포한 서버를 쓰는 앱. 적지 않으면 이 PC의 서버(127.0.0.1:8100)
#   ./build.sh release    -> 나눠 줄 앱. 배포한 서버를 쓰고 정식 키로 서명해 web/public/app에 넣는다. 이어서 vercel deploy --prod를 하면
#                            이미 설치한 앱에 업데이트가 뜬다. 정식 키는 ~/.bean-archive에 있고, 잃어버리면 다시는 업데이트할 수 없다
#   SERVER=http://PC주소:8100 ./build.sh   -> 같은 와이파이의 실제 휴대폰용. 서버는 HOST=0.0.0.0으로 켠다
set -euo pipefail
cd "$(dirname "$0")"

SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$LOCALAPPDATA/Android/Sdk}}"
PLATFORM="${PLATFORM:-$(ls "$SDK/platforms" | sort -V | tail -1)}"
BUILD_TOOLS="${BUILD_TOOLS:-$(ls "$SDK/build-tools" | sort -V | tail -1)}"
JAVA_HOME="${JAVA_HOME:-/c/Program Files/Android/Android Studio/jbr}"; export JAVA_HOME
RELEASE=""; [ "${1:-}" = "release" ] && { RELEASE=1; SERVER="${SERVER:-https://bean-archive-beta.vercel.app}"; }
# 앱 번호. 안드로이드 쪽(src, res, AndroidManifest.xml)이 바뀐 때만 release가 하나 올려 version.txt에 적는다. 화면만 바뀌었으면 번호가 그대로여서
# 이미 설치한 앱은 새 화면 파일만 받고 다시 깔지 않는다. version.txt는 깃에 함께 올린다
read -r LAST SUM NAMED < version.txt
NOW="$(find src res AndroidManifest.xml -type f | LC_ALL=C sort | xargs cat | tr -d '\r' | sha256sum | cut -c1-16)"
if [ -n "$RELEASE" ] && [ -z "${CODE:-}" ] && [ "$NOW" != "$SUM" ]; then LAST=$((LAST + 1)); NAMED="$(date +%Y.%m.%d)"; echo "$LAST $NOW $NAMED" > version.txt; echo "▶ 안드로이드 쪽이 바뀌어 앱 번호를 $LAST로 올립니다"; fi
CODE="${CODE:-$LAST}"; NAME="${NAME:-$NAMED}"
SERVER="${SERVER:-http://127.0.0.1:8100}"; SERVER="${SERVER%/}"
JAR="$SDK/platforms/$PLATFORM/android.jar"; BT="$SDK/build-tools/$BUILD_TOOLS"
EXE=""; BAT=""
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) EXE=".exe"; BAT=".bat" ;; esac

echo "▶ 웹 화면"
(cd ../web && { [ -d node_modules ] || npm ci; } && npm run build >/dev/null)
rm -rf build && mkdir -p build/res build/gen/com/orca/beanarchive build/classes build/apk/assets
cp -r ../web/dist build/apk/assets/web; rm -rf build/apk/assets/web/app
rm -f build/apk/assets/web/sw.js build/apk/assets/web/assets/*.woff build/apk/assets/web/icon-*.png build/apk/assets/web/app.webmanifest   # 앱은 화면 파일을 이미 갖고 있고, 웹뷰는 woff2를 읽는다
printf 'package com.orca.beanarchive;\nfinal class BuildConfig { static final String SERVER = "%s"; static final int CODE = %s; }\n' "$SERVER" "$CODE" > build/gen/com/orca/beanarchive/BuildConfig.java

echo "▶ 앱 ($PLATFORM, build-tools $BUILD_TOOLS, 서버 $SERVER)"
cp -r res build/res-src
case "$SERVER" in http://*) H="${SERVER#http://}"; sed -i "s|<domain>127.0.0.1</domain>|<domain>${H%%:*}</domain>|" build/res-src/xml/network_security.xml ;; esac   # http는 고른 서버 한 곳에만 허용한다
"$BT/aapt2$EXE" compile --dir build/res-src -o build/res/compiled.zip
"$BT/aapt2$EXE" link -o build/base.apk -I "$JAR" --manifest AndroidManifest.xml --min-sdk-version 30 --target-sdk-version 35 --version-code "$CODE" --version-name "$NAME" \
  --java build/gen build/res/compiled.zip
"$JAVA_HOME/bin/javac$EXE" -encoding UTF-8 --release 11 -Xlint:-options -classpath "$JAR" -d build/classes $(find src build/gen -name '*.java')
"$BT/d8$BAT" --release --min-api 30 --lib "$JAR" --output build/apk $(find build/classes -name '*.class')
(cd build/apk && "$JAVA_HOME/bin/jar$EXE" uMf ../base.apk classes.dex assets)   # Windows의 aapt2 -A는 폴더 구분을 \\로 넣어 앱이 파일을 찾지 못한다
"$BT/zipalign$EXE" -f -p 4 build/base.apk build/aligned.apk

KS="$HOME/.android/debug.keystore"; PASS="pass:android"
if [ -n "$RELEASE" ]; then
  KS="$HOME/.bean-archive/release.p12"; PASS="$HOME/.bean-archive/password.txt"; [ -n "$BAT" ] && PASS="$(cygpath -m "$PASS")"; PASS="file:$PASS"   # apksigner는 윈도우식 경로만 읽는다
  [ -f "$KS" ] || { echo "정식 키가 없습니다: $KS. 백업해 둔 .bean-archive 폴더를 되돌려 주세요. 새 키로 만든 앱은 이미 설치한 앱을 업데이트할 수 없습니다"; exit 1; }
fi
[ -f "$KS" ] || { mkdir -p "$(dirname "$KS")"; "$JAVA_HOME/bin/keytool$EXE" -genkeypair -keystore "$KS" -storepass android -keypass android \
  -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Android Debug,O=Android,C=US"; }
"$BT/apksigner$BAT" sign --ks "$KS" --ks-pass "$PASS" --out build/bean-archive.apk build/aligned.apk
echo "완성: app/build/bean-archive.apk ($NAME, $CODE)"
if [ -n "$RELEASE" ]; then
  for D in ../web/public/app ../web/dist/app; do mkdir -p $D; cp build/bean-archive.apk $D/; printf '{ "code": %s, "name": "%s" }\n' "$CODE" "$NAME" > $D/latest.json; done   # public에 두어 웹을 다시 빌드해도 남는다
  echo "bean-archive 폴더에서 vercel deploy --prod를 하면 나갑니다"
fi

if [ "${1:-}" = "install" ]; then
  case "$SERVER" in http://127.0.0.1:*) P="${SERVER##*:}"; D="$("$SDK/platform-tools/adb$EXE" devices | awk '$1 ~ /^emulator-/ && $2 == "device" {print $1; exit}')"
    "$SDK/platform-tools/adb$EXE" -s "${D:?켜진 에뮬레이터가 없습니다}" reverse "tcp:$P" "tcp:$P" ;; esac   # 앱의 127.0.0.1을 이 PC로 잇는다. 꺼진 기기가 함께 잡혀도 켜진 에뮬레이터를 고른다
  orca emulator install build/bean-archive.apk --reinstall --json
  orca emulator launch com.orca.beanarchive --activity .MainActivity --json
fi
