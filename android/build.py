#!/usr/bin/env python3
"""Build the offline ARM64 or x86-64 app with official SDK/NDK tools and JDK 17.

No Gradle, original modules or audio files are involved. Builds resolve the
current community dictionary master; synthesis itself is offline.
The checked-in signing identity is public; keep it for continuity only.
"""
from pathlib import Path
import argparse
import os
import shutil
import subprocess
import sys
import zipfile
import re
import xml.etree.ElementTree as ET
from verify_apk import verify_apk,verify_upgrade,verify_previous_package,verify_permissions
from codegen import generate,build_epoch

# Preserve a caller-selected mapped drive on Windows. Resolving a mapped
# repository path can expand it back to a long path containing spaces, which
# breaks the native Makefile's generated target paths.
ROOT=Path(__file__).absolute().parents[1]
HERE=ROOT/"android"
# Android ABI -> (clang target prefix, file tag)
ABIS={"arm64-v8a":("aarch64-linux-android26","arm64"),
      "x86_64":("x86_64-linux-android26","x86_64")}

def android_version(manifest=HERE/"AndroidManifest.xml"):
    version=ET.parse(manifest).getroot().get("{http://schemas.android.com/apk/res/android}versionName")
    if not version or not re.fullmatch(r"\d+\.\d+\.\d+(?:-(?:dev|rc)\d+)?",version):
        raise ValueError(f"invalid Android version: {manifest}")
    return version

def android_output(tag,version):
    if tag not in {value[1] for value in ABIS.values()} or not re.fullmatch(
            r"\d+\.\d+\.\d+(?:-(?:dev|rc)\d+)?",version):
        raise ValueError("invalid Android package name")
    return ROOT/f"dist/reloq-c-android-{tag}-{version}.apk"


def run(*command, **kwargs):
    subprocess.run([str(x) for x in command],check=True,**kwargs)


def windows_tool(path):
    if not sys.platform.startswith("win"):return path
    for suffix in ("", ".exe", ".bat", ".cmd"):
        candidate=Path(str(path)+suffix)
        if candidate.is_file():return candidate
    return path


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk",type=Path,default=os.environ.get("ANDROID_SDK_ROOT"))
    parser.add_argument("--ndk",type=Path,default=os.environ.get("ANDROID_NDK_HOME"))
    parser.add_argument("--java-home",type=Path,default=os.environ.get("JAVA_HOME"))
    parser.add_argument("--build-tools",type=Path)
    parser.add_argument("--android-jar",type=Path)
    parser.add_argument("--jobs",type=int,default=4)
    parser.add_argument("--build-dir",type=Path,help="isolated Android build directory")
    parser.add_argument("--abi",choices=sorted(ABIS),default="arm64-v8a")
    parser.add_argument("--output",type=Path)
    parser.add_argument("--keystore",type=Path,default=HERE/"release-signing.p12")
    parser.add_argument("--verified-dictionaries",action="store_true",
        help="use locally verified data after separately resolving its current master commit")
    previous=parser.add_mutually_exclusive_group()
    previous.add_argument("--upgrade-from",type=Path,help="require an in-place update over this signed APK")
    previous.add_argument("--replace-from",type=Path,help="require the same signed app and a nondecreasing versionCode")
    previous.add_argument("--previous-package",type=Path,help="verify signing and report whether the previous APK is a separate app")
    args=parser.parse_args()
    if not args.sdk or not args.ndk or not args.java_home:
        parser.error("set --sdk, --ndk and --java-home (or their environment variables)")
    sdk,ndk,java=(x.resolve() for x in (args.sdk,args.ndk,args.java_home))
    tools=(args.build_tools or sdk/"build-tools/35.0.1").resolve()
    android_jar=(args.android_jar or sdk/"platforms/android-35/android.jar").resolve()
    triple,tag=ABIS[args.abi]
    if args.build_dir is None and args.abi!="arm64-v8a":args.build_dir=HERE/f"build-{tag}"
    if args.output is None:args.output=android_output(tag,android_version())
    prebuilt="windows-x86_64" if sys.platform.startswith("win") else {
        "linux":"linux-x86_64","darwin":"darwin-x86_64"}.get(sys.platform,"linux-x86_64")
    host=ndk/f"toolchains/llvm/prebuilt/{prebuilt}/bin"
    compiler=windows_tool(host/f"{triple}-clang")
    ar=windows_tool(host/"llvm-ar");strip=windows_tool(host/"llvm-strip")
    aapt2=windows_tool(tools/"aapt2");d8=windows_tool(tools/"d8")
    apksigner=windows_tool(tools/"apksigner");zipalign=windows_tool(tools/"zipalign")
    javac=windows_tool(java/"bin/javac")
    for path in (compiler,ar,android_jar,aapt2,d8,apksigner,javac,args.keystore):
        if not path.is_file(): parser.error(f"missing build input: {path}")
    build=(args.build_dir or HERE/"build").absolute();build.mkdir(parents=True,exist_ok=True)
    environment={**os.environ,"JAVA_HOME":str(java),"PATH":str(java/"bin")+os.pathsep+os.environ["PATH"]}
    # The linked library has one path for every ABI; relink it each time.
    (ROOT/"eci/libreloq_android.so").unlink(missing_ok=True)
    run("make","-C","eci",f"-j{args.jobs}","libreloq_android.so",
        f"ANDROID_CC={compiler}",f"ANDROID_AR={ar}",
        f"ANDROID_BUILD=../{os.path.relpath(build/'native-eci',ROOT)}",
        f"RULES61_ANDROID=../{os.path.relpath(build/'native-rules/libreloq61.a',ROOT)}",cwd=ROOT)
    # An isolated build includes its C objects and archive, not just Java.
    # Refuse a stale archive whose bridge differs from the current object.
    archived=subprocess.check_output([str(ar),"p",str(build/'native-rules/libreloq61.a'),"reloq61_bridge.o"])
    if archived!=(build/'native-rules/src/reloq61_bridge.o').read_bytes():
        raise RuntimeError("Native archive contains a stale bridge object")
    generated=build/"generated";generated.mkdir(exist_ok=True)
    assets=build/"assets";assets.mkdir(exist_ok=True)
    sys.path.insert(0,str(ROOT/"addon"))
    from build_synth import refresh_community_dictionaries
    if not args.verified_dictionaries:refresh_community_dictionaries()
    (assets/"german.rlex").unlink(missing_ok=True)
    generate(generated,tag)
    (assets/'reloq-build-epoch.txt').write_text(str(build_epoch())+'\n',encoding='ascii')
    from _reloq_dictionaries import FILES,validate_snapshot
    validate_snapshot(ROOT/"data/community")
    community=assets/"community";community.mkdir(exist_ok=True)
    for name in (*FILES,"manifest.json"):shutil.copyfile(ROOT/"data/community"/name,community/name)
    licenses={"ReLoq-C-LICENSE.txt":ROOT/"LICENSE",
              "ReLoq-C-NOTICE.txt":ROOT/"NOTICE",
              "Dictionaries-CC0.txt":ROOT/"data/community/LICENSE.md",
              "OpenEVV-LICENSE.txt":ROOT/"vendor/openevv61/LICENSE",
              "FestCat-LICENSE.txt":ROOT/"vendor/openevv61/FestCat-LICENSE.txt",
              "OpenEVV-NOTICE.txt":ROOT/"vendor/openevv61/NOTICE",
              "OpenEVV-wordseg-LICENSE.txt":ROOT/"nvda/wordseg-data/LICENSE",
              "OpenEVV-wordseg-NOTICE.txt":ROOT/"nvda/wordseg-data/NOTICE",
              "Unicode-LICENSE.txt":ROOT/"reference-apple/behavior-0.2.82/unicode-input/LICENSE.txt",
              "SCOWL-Copyright.txt":ROOT/"reference-apple/behavior-0.2.83/input/SCOWL-Copyright.txt"}
    for name,source in licenses.items(): shutil.copyfile(source,assets/name)
    run(aapt2,"compile","--dir",HERE/"res","-o",build/"resources.zip")
    run(aapt2,"link","-o",build/"resources.apk","-I",android_jar,
        "--manifest",HERE/"AndroidManifest.xml","--java",generated,"-A",assets,build/"resources.zip")
    classes=build/"classes";shutil.rmtree(classes,ignore_errors=True);classes.mkdir()
    sources=sorted((HERE/"java").rglob("*.java"))+sorted(generated.rglob("*.java"))
    run(javac,"-encoding","UTF-8","-source","8","-target","8","-Xlint:-options","-parameters",
        "-bootclasspath",str(android_jar)+os.pathsep+str(tools/"core-lambda-stubs.jar"),"-d",classes,*sources)
    run(java/"bin/jar","cf",build/"classes.jar","-C",classes,".")
    dex=build/"dex";dex.mkdir(exist_ok=True)
    run(d8,"--release","--min-api","26","--lib",android_jar,
        "--output",dex,build/"classes.jar",env=environment)
    native=build/"libreloq_android.so";shutil.copyfile(ROOT/"eci/libreloq_android.so",native)
    run(strip,"--strip-unneeded",native)
    with zipfile.ZipFile(build/"resources.apk") as resources, zipfile.ZipFile(
            build/"unsigned.apk","w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as apk:
        # Keep aapt2's storage method, especially uncompressed resources.arsc.
        # Using only the name here silently applied ZIP_DEFLATED to it and
        # made target-30+ APKs uninstallable despite valid signatures.
        for entry in resources.infolist(): apk.writestr(entry,resources.read(entry),compresslevel=9)
        apk.write(dex/"classes.dex","classes.dex")
        apk.write(native,f"lib/{args.abi}/libreloq_android.so")
    run(zipalign,"-P","16","-f","4",build/"unsigned.apk",build/"aligned.apk")
    output=args.output.resolve();output.parent.mkdir(parents=True,exist_ok=True)
    signed=build/"signed.apk"
    run(apksigner,"sign","--ks",args.keystore.resolve(),"--ks-key-alias","androiddebugkey",
        "--ks-pass","pass:android","--key-pass","pass:android","--out",signed,build/"aligned.apk",env=environment)
    run(apksigner,"verify","--verbose",signed,env=environment)
    run(zipalign,"-c","-P","16","4",signed)
    verify_apk(signed,args.abi)
    verify_permissions(signed,aapt2)
    if args.upgrade_from:verify_upgrade(signed,args.upgrade_from.resolve(),aapt2,apksigner,environment)
    if args.replace_from and verify_previous_package(signed,args.replace_from.resolve(),tools/"aapt2",tools/"apksigner",environment)["separate"]:
        raise ValueError("Replacement APK must retain the same app identity")
    if args.previous_package:verify_previous_package(signed,args.previous_package.resolve(),aapt2,apksigner,environment)
    # Publish only a closed, fully verified APK. Readers never see a partly
    # written signing output, and a failed rebuild leaves the old APK intact.
    pending=output.with_suffix(output.suffix+".tmp")
    with pending.open("wb") as target:
        target.write(signed.read_bytes());target.flush();os.fsync(target.fileno())
    os.replace(pending,output)
    print(output)


if __name__=="__main__": main()
