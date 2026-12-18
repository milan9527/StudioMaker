"""Write frontend/android-qr.svg: a QR code for the Android APK download link.

usage: .venv/bin/python scripts/make_android_qr.py [https://<cloudfront-domain>]
Re-run if the CloudFront domain changes.
"""
import sys
from pathlib import Path

import segno

base = (sys.argv[1] if len(sys.argv) > 1 else "https://d12x9011numl75.cloudfront.net").rstrip("/")
out = Path(__file__).resolve().parent.parent / "frontend" / "android-qr.svg"
segno.make(f"{base}/media/app/StudioMaker.apk", error="m").save(
    out, kind="svg", scale=1, border=4, dark="#18202B", light="#FFFFFF",
    svgclass="qr", xmldecl=False, svgns=True, omitsize=True, title="StudioMaker Android 下载二维码")
print(out, out.stat().st_size, "bytes")
