#!/bin/zsh
# JMAK4 for macOS — build the native app bundle
#
#   ./build_mac.sh                 # dist/JMAK4.app  (double-clickable, no terminal)
#
# Output:
#   dist/JMAK4.app                  native macOS app (own WKWebView window, icon,
#                                  ad-hoc signed, TCC usage strings in Info.plist)
#
# The bundle runs `jmak_launcher.py` → `app.main()`.  While frozen the app is
# windowed (console=False): stdout/stderr go to ~/Library/Logs/JMAK4/jmak.log.
set -e
cd "$(dirname "$0")"

echo "── 1/3  selftest (source)"
python3 app.py --selftest > /tmp/jmak3_selftest.log 2>&1 || { tail -20 /tmp/jmak3_selftest.log; exit 1; }
tail -1 /tmp/jmak3_selftest.log

echo "── 2/3  PyInstaller → dist/JMAK4.app"
rm -rf build dist
pyinstaller --noconfirm --clean JMAK.spec > /tmp/jmak3_build.log 2>&1 || { tail -30 /tmp/jmak3_build.log; exit 1; }
codesign --verify --deep --strict dist/JMAK4.app && echo "    codesign: valid (adhoc)"

echo "── 3/3  check the bundle"
BIN="dist/JMAK4.app/Contents/MacOS/JMAK4"
test -x "$BIN" || { echo "  ✗ no executable at $BIN"; exit 1; }
file "$BIN"
plutil -lint dist/JMAK4.app/Contents/Info.plist
/usr/libexec/PlistBuddy -c "Print :CFBundleIdentifier" \
                        -c "Print :CFBundleIconFile" \
                        -c "Print :NSMicrophoneUsageDescription" \
                        -c "Print :LSUIElement" \
                        dist/JMAK4.app/Contents/Info.plist 2>/dev/null || true
du -sh dist/JMAK4.app
echo "done — dist/JMAK4.app"
