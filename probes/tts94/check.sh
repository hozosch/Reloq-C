#!/bin/bash
set -euo pipefail
probe=$(cd "$(dirname "$0")" && pwd)
candidate=$(realpath "$1")
work=$(mktemp -d)
cd "$work"
tools="$ANDROID_HOME/build-tools/35.0.1"
api="$ANDROID_HOME/platforms/android-35/android.jar"
mkdir classes dex
javac -source 8 -target 8 -Xlint:-options -bootclasspath "$api:$tools/core-lambda-stubs.jar" -d classes "$probe/Client.java"
jar cf classes.jar -C classes .
"$tools/d8" --min-api 26 --lib "$api" --output dex classes.jar
"$tools/aapt2" link -I "$api" --manifest "$probe/AndroidManifest.xml" -o base.apk
(cd dex && zip -q ../base.apk classes.dex)
"$tools/zipalign" -f 4 base.apk aligned.apk
keytool -genkeypair -keystore probe.p12 -storepass android -alias probe -keyalg RSA -keysize 2048 -validity 10 -dname "CN=Emulator"
"$tools/apksigner" sign --ks probe.p12 --ks-pass pass:android --out probe.apk aligned.apk

export PATH="$ANDROID_HOME/emulator:$ANDROID_HOME/platform-tools:$PATH"
echo no | avdmanager create avd -n test94 -k 'system-images;android-36;google_apis;x86_64' -f
emulator -avd test94 -no-snapshot -no-window -no-boot-anim -no-audio -gpu swiftshader_indirect -cores 2 -memory 3072 >emulator.log 2>&1 &
pid=$!
cleanup() {
  if [ "$?" != 0 ]; then
    tail -40 emulator.log
    timeout 10 adb logcat -d -s ReLoqProbe ReLoq AndroidRuntime TextToSpeech | tail -100 || true
  fi
  kill "$pid" || true
}
trap cleanup EXIT
timeout 180 adb wait-for-device
for i in {1..120}; do
  if [[ "$(adb shell getprop sys.boot_completed | tr -d '\r')" == 1 ]]; then break; fi
  sleep 2
done
adb shell getprop ro.build.version.sdk
adb shell input keyevent 82
adb install -g "$candidate"
adb install probe.apk
adb logcat -c
adb shell am start -W -n org.reloq.probe/.Client
wait_result() {
  local data
  for i in {1..100}; do
    data=$(adb logcat -d -s ReLoqProbe)
    if grep -q FAILED <<<"$data"; then return 1; fi
    if grep -q "$1" <<<"$data"; then echo "$data";return 0;fi
    sleep 1
  done
  return 1
}
wait_result READY
adb shell am start -W -n org.reloq.tts/.SettingsActivity
sleep 3
adb shell dumpsys activity recents >before.txt
grep -E 'Recent #.*org.reloq.tts' before.txt
adb shell input keyevent KEYCODE_APP_SWITCH
sleep 2
size=$(adb shell wm size | tail -1 | tr -d '\r' | awk '{print $NF}')
x=$(("${size%x*}" / 2))
y=$(("${size#*x}" / 2))
adb shell input swipe "$x" "$y" "$x" 10 180
sleep 3
adb shell dumpsys activity recents >after.txt
adb shell run-as org.reloq.probe touch files/resume
wait_result PASSED
if grep -E 'Recent #.*org.reloq.tts' after.txt; then
  echo 'Settings task still present' >&2
  exit 1
fi
echo 'Settings task removed, both connections returned non-silent PCM.'
