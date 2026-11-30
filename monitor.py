#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
مانیتور وضعیت وب‌سایت‌ها — فقط-خواندنی (READ-ONLY)

هر اجرا فقط یک درخواست GET عادی به هر سایت می‌زند (مثل یک بازدیدکننده معمولی)
و هیچ تغییری روی سایت‌ها یا زیرساخت آن‌ها ایجاد نمی‌کند.

ورودی: sites.json
خروجی: data/latest.json  (وضعیت لحظه‌ای + آمار)
       data/history.json (سری زمانی برای نمودارها — پنجره ۴۸ ساعت + آمار روزانه ۳۰ روز)
فقط از کتابخانه استاندارد پایتون استفاده می‌کند؛ نیازی به pip نیست.
"""
import json
import os
import ssl
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "data")
os.makedirs(DATA_DIR, exist_ok=True)

HISTORY_FILE = os.path.join(DATA_DIR, "history.json")
LATEST_FILE = os.path.join(DATA_DIR, "latest.json")

# پنجره نگهداری نمونه‌های خام (ساعت) — برای نوار آپتایم و نمودار پاسخ
RAW_WINDOW_HOURS = 48
# پنجره نگهداری آمار روزانه (روز) — برای آپتایم ۷/۳۰ روزه
DAILY_WINDOW_DAYS = 30
UA = "Mozilla/5.0 (compatible; StatusBot/1.0; +read-only-uptime-check)"
# SSL را با گواهی پیش‌فرض اعتبارسنجی می‌کنیم؛ اگر محیط runner گواهی نداشت fallback
_ssl_ctx_ok = ssl.create_default_context()


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)


def check_site(url, timeout, retries):
    """یک GET ساده با اندازه‌گیری زمان اولین بایت و کل پاسخ."""
    result = {"up": 0, "code": None, "ms": None, "ttfb": None, "error": None}
    last_err = None
    for attempt in range(retries + 1):
        t0 = time.perf_counter()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*"})
            with urllib.request.urlopen(req, timeout=timeout, context=_ssl_ctx_ok) as resp:
                resp.read(65536)  # فقط 64KB اول برای سبک ماندن چک
                ttfb = round((time.perf_counter() - t0) * 1000)
                code = resp.status
            ms = round((time.perf_counter() - t0) * 1000)
            result.update({"up": 1, "code": code, "ms": ms, "ttfb": ttfb, "error": None})
            return result
        except urllib.error.HTTPError as e:
            # پاسخ HTTP گرفته شد ولی کد خارج از محدوده موفق است (مثل 402/503)
            result.update({"up": 0, "code": e.code, "ms": round((time.perf_counter() - t0) * 1000), "error": f"HTTP {e.code}"})
            return result
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"
            time.sleep(2)  # قبل از تلاش مجدد کمی صبر
    result["error"] = last_err
    return result


def main():
    cfg = load_json(os.path.join(BASE, "sites.json"), {"sites": [], "settings": {}})
    sites = cfg["sites"]
    st = cfg.get("settings", {})
    timeout = st.get("timeout_seconds", 20)
    retries = st.get("retries", 2)
    degraded_ms = st.get("degraded_ms", 3000)
    code_min = st.get("expected_status_min", 200)
    code_max = st.get("expected_status_max", 399)

    now = time.time()
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    history = load_json(HISTORY_FILE, {"updated": None, "sites": {}})
    hist_sites = history.setdefault("sites", {})

    results = {}
    for site in sites:
        sid = site["id"]
        r = check_site(site["url"], timeout, retries)
        # کد وضعیت باید در محدوده موفق باشد
        if r["up"] and not (code_min <= (r["code"] or 0) <= code_max):
            r["up"] = 0
            r["error"] = f"HTTP {r['code']}"
        results[sid] = r
        rec = {"t": int(now), "up": r["up"], "code": r["code"], "ms": r["ms"]}
        hs = hist_sites.setdefault(sid, {"checks": [], "daily": {}})
        hs["checks"].append(rec)
        d = hs["daily"].setdefault(today, {"total": 0, "up": 0, "ms_sum": 0})
        d["total"] += 1
        d["up"] += r["up"]
        if r["up"] and r["ms"]:
            d["ms_sum"] += r["ms"]

    # پاک‌سازی پنجره‌های زمانی
    raw_cutoff = now - RAW_WINDOW_HOURS * 3600
    daily_cutoff = (datetime.now(timezone.utc) - timedelta(days=DAILY_WINDOW_DAYS)).strftime("%Y-%m-%d")
    for sid, hs in hist_sites.items():
        hs["checks"] = [c for c in hs["checks"] if c["t"] >= raw_cutoff]
        hs["daily"] = {k: v for k, v in hs["daily"].items() if k >= daily_cutoff}

    # محاسبه آمار و ساخت خروجی
    out_sites = {}
    for site in sites:
        sid = site["id"]
        r = results[sid]
        hs = hist_sites.get(sid, {"checks": [], "daily": {}})
        checks = hs["checks"]
        day_now = hs["daily"].get(today, {"total": 0, "up": 0, "ms_sum": 0})

        def uptime(days):
            cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
            total = sum(v["total"] for k, v in hs["daily"].items() if k >= cutoff)
            up = sum(v["up"] for k, v in hs["daily"].items() if k >= cutoff)
            return round(up / total * 100, 2) if total else None

        ms_vals = [c["ms"] for c in checks if c["up"] and c["ms"]]
        # وضعیت فعلی: up → سالم، up ولی کند (بر اساس آخرین چک) → degraded، else down
        if r["up"] and r["ms"] and r["ms"] > degraded_ms:
            state = "degraded"
        elif r["up"]:
            state = "up"
        else:
            state = "down"

        out_sites[sid] = {
            "name": site["name"],
            "url": site["url"],
            "desc": site.get("desc", ""),
            "state": state,
            "up": r["up"],
            "code": r["code"],
            "ms": r["ms"],
            "ttfb": r["ttfb"],
            "error": r["error"],
            "uptime_24h": uptime(1),
            "uptime_7d": uptime(7),
            "uptime_30d": uptime(30),
            "avg_ms_24h": round(day_now["ms_sum"] / day_now["up"]) if day_now["up"] else None,
            "series": [
                {"t": c["t"], "up": c["up"], "ms": c["ms"]}
                for c in checks[-576:]  # حداکثر ۴۸ ساعت با فاصله ۵ دقیقه
            ],
        }

    all_up = all(s["state"] != "down" for s in out_sites.values())
    any_down = any(s["state"] == "down" for s in out_sites.values())
    latest = {
        "updated": now_iso,
        "updated_ts": int(now),
        "overall": "all_up" if all_up else ("partial" if not any_down else "down"),
        "sites": out_sites,
    }

    save_json(LATEST_FILE, latest)
    history["updated"] = now_iso
    save_json(HISTORY_FILE, history)

    # خلاصه کنسول
    for sid, s in out_sites.items():
        mark = {"up": "✓", "degraded": "~", "down": "✗"}.get(s["state"], "?")
        print(f"{mark} {sid:10s} code={s['code']} ms={s['ms']} uptime24h={s['uptime_24h']}")
    print(f"\noverall={latest['overall']} at {now_iso}")

    # اگر سایت‌ای دان باشد کد خروج ۱ می‌شود تا در لاگ Actions واضح باشد
    sys.exit(1 if any_down else 0)


if __name__ == "__main__":
    main()
