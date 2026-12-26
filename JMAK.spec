# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for **JMAK4.app** (macOS)

    pyinstaller --noconfirm --clean JMAK.spec

Produces  dist/JMAK4.app  — a double-clickable native macOS app that

  * opens JMAK4 in its own window (pywebview / WKWebView) — no browser tab,
  * shows no terminal (windowed bundle),
  * carries the TCC usage strings it needs (microphone + speech recognition +
    Apple Events for the automation tools),
  * bundles pyobjc (Quartz / AppKit / Vision / Speech / AVFoundation), pywebview
    and pynput so the hold-to-talk key and the native speech recognition work.
"""
import os

from PyInstaller.utils.hooks import collect_all

PROJECT = os.path.abspath(".")

# ── pywebview: its JS + localization data files and platform backends ──
wv_datas, wv_binaries, wv_hidden = collect_all("webview")

# ── lazily imported modules the bundler cannot see by scanning ──
hidden = [
    # the app's own modules (imported by app.py, listed for safety)
    "tools", "brain", "voice", "strategy", "desk", "mt5auto", "mt5locate", "ptt",
    # JMAK4 2.3.0 upgrades — Traders Bot, user profiles, self diagnosis & repair
    "tradersbot", "botscript", "profiles", "selfrepair",
    # pyobjc frameworks used through lazy imports in tools.py / ptt.py
    "objc", "Foundation", "AppKit", "Cocoa", "WebKit", "Quartz",
    "ApplicationServices", "Vision", "Speech", "AVFoundation",
    "CoreFoundation", "CoreServices", "PyObjCTools",
    "PyObjCTools.AppHelper", "PyObjCTools.MachSignals",
    # global push-to-talk key (fallback backend)
    "pynput", "pynput.keyboard", "pynput.keyboard._darwin",
    "pynput.mouse", "pynput.mouse._darwin", "pynput._util", "pynput._util.darwin",
    # hold-to-talk Whisper fallback
    "sounddevice", "numpy",
    # webview dependencies
    "bottle", "proxy_tools", "typing_extensions",
    # misc
    "requests", "PIL", "PIL.Image",
] + list(wv_hidden)

a = Analysis(
    ["jmak_launcher.py"],
    pathex=[PROJECT],
    binaries=list(wv_binaries),
    datas=list(wv_datas),
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "PyQt5", "PyQt6", "PySide2", "PySide6", "wx", "gi"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="JMAK4",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,               # ← no terminal window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="JMAK4",
)

INFO_PLIST = {
    "CFBundleName": "JMAK4",
    "CFBundleDisplayName": "JMAK4",
    "CFBundleShortVersionString": "2.3.0",
    "CFBundleVersion": "2.3.0",
    "NSHumanReadableCopyright": "JMAK4 — JMAK4 for macOS",
    "NSHighResolutionCapable": True,
    "LSMinimumSystemVersion": "12.0",
    "LSApplicationCategoryType": "public.app-category.productivity",
    "NSPrincipalClass": "NSApplication",
    # TCC usage strings — without these macOS kills the app on first use
    "NSMicrophoneUsageDescription":
        "JMAK4 uses the microphone for hold-to-talk voice input.",
    "NSSpeechRecognitionUsageDescription":
        "JMAK4 turns your hold-to-talk speech into text with Apple’s speech recognition.",
    "NSAppleEventsUsageDescription":
        "JMAK4 controls other apps on this Mac (clicking, typing, opening apps) through Apple Events.",
    "NSContactsUsageDescription": "JMAK4 can look up a contact when you ask it to message someone.",
    "NSCalendarsUsageDescription": "JMAK4 can read your calendar when you ask about your schedule.",
    "NSRemindersUsageDescription": "JMAK4 can read your reminders when you ask about them.",
    "NSAppleMusicUsageDescription": "JMAK4 can control Music when you ask it to.",
    "NSDocumentsFolderUsageDescription": "JMAK4 reads files you point it at.",
    "NSDownloadsFolderUsageDescription": "JMAK4 reads files you point it at.",
    "NSDesktopFolderUsageDescription": "JMAK4 reads files you point it at.",
    # WKWebView loads the UI from http://127.0.0.1 — allow local networking
    "NSAppTransportSecurity": {
        "NSAllowsLocalNetworking": True,
        "NSAllowsArbitraryLoads": True,
    },
}

_icon = os.path.join(PROJECT, "jmak_icon.icns")
app = BUNDLE(
    coll,
    name="JMAK4.app",
    icon=_icon if os.path.exists(_icon) else None,
    bundle_identifier="com.jmak.app",
    version="2.3.0",
    info_plist=INFO_PLIST,
)
