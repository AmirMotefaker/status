#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
مانیتور وضعیت وب‌سایت‌ها — فقط-خواندنی (READ-ONLY)

هر اجرا فقط درخواست GET عادی به هر سایت می‌زند (مثل یک بازدیدکننده معمولی)
و هیچ تغییری روی سایت‌ها یا زیرساخت آن‌ها ایجاد نمی‌کند.

بررسی‌ها در هر اجرا:
  ۱) GET مستقیم (از GitHub Actions — خارج از ایران): کد HTTP، زمان پاسخ، TTFB
  ۲) رکورد DNS (resolution)
  ۳) اعتبار گواهی SSL و روزهای باقی‌مانده تا انقضا
  ۴) بررسی «از داخل ایران» با check-host.net (نود تهران) — کش ۱۵ دقیقه‌ای
  ۵) بررسی محتوا: وجود کلمه کلیدی مورد انتظار در بدنه پاسخ

ورودی: sites.json
خروجی: data/latest.json  (وضعیت لحظه‌ای + آمار)
       data/history.json (سری زمانی برای نمودارها — پنجره ۴۸ ساعت + آمار روزانه ۳۰ روز)
       data/iran-cache.json (کش نتیجه چک از ایران)
فقط از کتابخانه استاندارد پایتون استفاده می‌کند؛ نیازی به pip نیست.
"""
import json
import os
import socket
import ssl
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "data")
os.makedirs(DATA_DIR, exist_ok=True)

HISTORY_FILE = os.path.join(DATA_DIR, "history.json")
LATEST_FILE = os.path.join(DATA_DIR, "latest.json")
IRAN_CACHE_FILE = os.path.join(DATA_DIR, "iran-cache.json")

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


def _http_get_json(url, timeout):
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def check_site(url, timeout, retries):
    """یک GET ساده با اندازه‌گیری زمان اولین بایت و کل پاسخ؛ بدنه تا 64KB خوانده می‌شود."""
    result = {"up": 0, "code": None, "ms": None, "ttfb": None, "error": None}
    body = ""
    last_err = None
    for attempt in range(retries + 1):
        t0 = time.perf_counter()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*"})
            with urllib.request.urlopen(req, timeout=timeout, context=_ssl_ctx_ok) as resp:
                body = resp.read(65536).decode("utf-8", "replace")  # فقط 64KB اول
                ttfb = round((time.perf_counter() - t0) * 1000)
                code = resp.status
            ms = round((time.perf_counter() - t0) * 1000)
            result.update({"up": 1, "code": code, "ms": ms, "ttfb": ttfb, "error": None})
            return result, body
        except urllib.error.HTTPError as e:
            # پاسخ HTTP گرفته شد ولی کد خارج از محدوده موفق است (مثل 402/503)
            try:
                body = e.read(65536).decode("utf-8", "replace")
            except Exception:
                body = ""
            result.update({"up": 0, "code": e.code, "ms": round((time.perf_counter() - t0) * 1000),
                           "error": f"HTTP {e.code}"})
            return result, body
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"
            time.sleep(2)  # قبل از تلاش مجدد کمی صبر
    result["error"] = last_err
    return result, body


def check_ssl(host, timeout=10):
    """گواهی SSL هاست را می‌گیرد و روزهای باقی‌مانده تا انقضا را برمی‌گرداند."""
    try:
        cert_pem = ssl.get_server_certificate((host, 443), timeout=timeout)
        fd, path = tempfile.mkstemp(suffix=".pem")
        with os.fdopen(fd, "w") as f:
            f.write(cert_pem)
        try:
            info = ssl._ssl._test_decode_cert(path)
        finally:
            os.unlink(path)
        exp = parsedate_to_datetime(info["notAfter"])
        days_left = (exp - datetime.now(timezone.utc)).days
        return {"ok": 1, "days_left": days_left, "expires": exp.strftime("%Y-%m-%d"), "error": None}
    except Exception as e:
        return {"ok": 0, "days_left": None, "expires": None, "error": f"{type(e).__name__}: {e}"}


def check_dns(host):
    try:
        return socket.gethostbyname(host)
    except Exception:
        return None


def iran_checks(urls, node, timeout=25):
    """دسترسی هر سایت «از داخل ایران» با check-host.net (نود تهران).

    خروجی: {url: {"ok": 0/1/None, "ms": int|None, "code": int|None, "msg": str|None}}
    None یعنی نتیجه‌ای گرفته نشد (محدودیت API یا timeout).
    """
    results = {u: None for u in urls}
    req_ids = {}
    for url in urls:
        try:
            api = ("https://check-host.net/check-http?host="
                   + urllib.parse.quote(url, safe=":/")
                   + f"&max_nodes=1&node={node}")
            d = _http_get_json(api, timeout)
            if d.get("ok") == 1 and d.get("request_id"):
                req_ids[d["request_id"]] = url
        except Exception:
            pass  # محدودیت یا خطا → این چک «نامشخص» می‌ماند
        time.sleep(0.35)  # احترام به نرخ مجاز API
    deadline = time.time() + 18
    pending = dict(req_ids)
    while pending and time.time() < deadline:
        time.sleep(3)
        for rid, url in list(pending.items()):
            try:
                d = _http_get_json(f"https://check-host.net/check-result/{rid}", 10)
                val = d.get(node)
                if val and isinstance(val, list) and val and isinstance(val[0], list):
                    entry = val[0]  # [ok, seconds, message, code, ip]
                    results[url] = {
                        "ok": int(bool(entry[0])),
                        "ms": round(float(entry[1]) * 1000),
                        "code": entry[3] if len(entry) > 3 else None,
                        "msg": entry[2] if len(entry) > 2 else None,
                    }
                    del pending[rid]
            except Exception:
                pass
    for url in results:
        if results[url] is None:
            results[url] = {"ok": None, "ms": None, "code": None, "msg": "نتیجه‌ای دریافت نشد"}
    return results


def main():
    cfg = load_json(os.path.join(BASE, "sites.json"), {"sites": [], "settings": {}})
    sites = cfg["sites"]
    st = cfg.get("settings", {})
    timeout = st.get("timeout_seconds", 20)
    retries = st.get("retries", 2)
    degraded_ms = st.get("degraded_ms", 3000)
    code_min = st.get("expected_status_min", 200)
    code_max = st.get("expected_status_max", 399)
    ssl_warn_days = st.get("ssl_warn_days", 21)
    iran_enabled = st.get("iran_check", True)
    iran_interval = st.get("iran_interval_min", 15) * 60
    iran_node = st.get("iran_node", "ir1.node.check-host.net")

    now = time.time()
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    history = load_json(HISTORY_FILE, {"updated": None, "sites": {}})
    hist_sites = history.setdefault("sites", {})

    # ---- چک از داخل ایران (با کش برای احترام به محدودیت check-host.net) ----
    iran_results = {}
    if iran_enabled and sites:
        cache = load_json(IRAN_CACHE_FILE, {"ts": 0, "results": {}})
        if now - cache.get("ts", 0) < iran_interval and cache.get("results"):
            iran_results = cache["results"]  # نتیجه تازه‌تر از اینتروال داریم
        else:
            urls = [s["url"] for s in sites]
            iran_results = iran_checks(urls, iran_node)
            save_json(IRAN_CACHE_FILE, {"ts": int(now), "updated": now_iso, "results": iran_results})

    results = {}
    for site in sites:
        sid = site["id"]
        r, body = check_site(site["url"], timeout, retries)
        # کد وضعیت باید در محدوده موفق باشد
        if r["up"] and not (code_min <= (r["code"] or 0) <= code_max):
            r["up"] = 0
            r["error"] = f"HTTP {r['code']}"
        results[sid] = r

        # DNS
        dns_ip = check_dns(urllib.parse.urlsplit(site["url"]).hostname or "")

        # SSL (فقط وقتی سایت بالا است معنا دارد)
        ssl_info = check_ssl(urllib.parse.urlsplit(site["url"]).hostname or "") if r["up"] else \
            {"ok": 0, "days_left": None, "expires": None, "error": "site down"}

        # بررسی محتوا (کلمه کلیدی مورد انتظار در بدنه)
        kw = site.get("keyword")
        content_ok = None if not kw else (1 if kw in body else 0)

        ir = iran_results.get(site["url"])

        rec = {"t": int(now), "up": r["up"], "code": r["code"], "ms": r["ms"],
               "ir": ir["ok"] if ir else None}
        hs = hist_sites.setdefault(sid, {"checks": [], "daily": {}})
        hs["checks"].append(rec)
        d = hs["daily"].setdefault(today, {"total": 0, "up": 0, "ms_sum": 0})
        d["total"] += 1
        d["up"] += r["up"]
        if r["up"] and r["ms"]:
            d["ms_sum"] += r["ms"]

        results[sid] = {"r": r, "dns": dns_ip, "ssl": ssl_info, "content": content_ok, "ir": ir}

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
        rr = results[sid]
        r = rr["r"]
        hs = hist_sites.get(sid, {"checks": [], "daily": {}})
        checks = hs["checks"]
        day_now = hs["daily"].get(today, {"total": 0, "up": 0, "ms_sum": 0})

        def uptime(days):
            cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
            total = sum(v["total"] for k, v in hs["daily"].items() if k >= cutoff)
            up = sum(v["up"] for k, v in hs["daily"].items() if k >= cutoff)
            return round(up / total * 100, 2) if total else None

        # وضعیت فعلی: up → سالم، up ولی کند → degraded، else down
        if r["up"] and r["ms"] and r["ms"] > degraded_ms:
            state = "degraded"
        elif r["up"]:
            state = "up"
        else:
            state = "down"

        out_sites[sid] = {
            "name": site["name"],
            "url": site["url"],
            "display_url": site.get("display_url", ""),
            "desc": site.get("desc", ""),
            "platform": site.get("platform", ""),
            "repo": site.get("repo"),
            "state": state,
            "up": r["up"],
            "code": r["code"],
            "ms": r["ms"],
            "ttfb": r["ttfb"],
            "error": r["error"],
            "dns": rr["dns"],
            "ssl": rr["ssl"],
            "content_ok": rr["content"],
            "ir": rr["ir"],
            "uptime_24h": uptime(1),
            "uptime_7d": uptime(7),
            "uptime_30d": uptime(30),
            "avg_ms_24h": round(day_now["ms_sum"] / day_now["up"]) if day_now["up"] else None,
            "series": [
                {"t": c["t"], "up": c["up"], "ms": c["ms"], "ir": c.get("ir")}
                for c in checks[-576:]  # حداکثر ۴۸ ساعت با فاصله ۵ دقیقه
            ],
        }

    down_sites = [s for s in out_sites.values() if s["state"] == "down"]
    all_up = not down_sites
    ssl_warning = [s["name"] for s in out_sites.values()
                   if s["ssl"]["ok"] and s["ssl"]["days_left"] is not None
                   and s["ssl"]["days_left"] <= ssl_warn_days]
    ir_fail = [s["name"] for s in out_sites.values()
               if s["ir"] and s["ir"]["ok"] == 0]
    latest = {
        "updated": now_iso,
        "updated_ts": int(now),
        "overall": "all_up" if all_up else ("partial" if len(down_sites) < len(out_sites) else "down"),
        "summary": {
            "total": len(out_sites),
            "up": sum(1 for s in out_sites.values() if s["state"] == "up"),
            "degraded": sum(1 for s in out_sites.values() if s["state"] == "degraded"),
            "down": len(down_sites),
            "ssl_warning": ssl_warning,
            "iran_blocked": ir_fail,
            "avg_ms": round(sum(s["ms"] for s in out_sites.values() if s["ms"]) /
                            max(1, sum(1 for s in out_sites.values() if s["ms"]))),
        },
        "products": cfg.get("products", []),
        "sites": out_sites,
    }

    save_json(LATEST_FILE, latest)
    history["updated"] = now_iso
    save_json(HISTORY_FILE, history)

    # خلاصه کنسول
    for sid, s in out_sites.items():
        mark = {"up": "✓", "degraded": "~", "down": "✗"}.get(s["state"], "?")
        ir = s["ir"]["ok"] if s["ir"] else "-"
        irs = {1: "✓", 0: "✗", None: "?"}.get(ir, "-")
        ssl_d = s["ssl"]["days_left"] if s["ssl"] and s["ssl"]["days_left"] is not None else "-"
        print(f"{mark} {sid:10s} code={s['code']} ms={s['ms']} iran={irs} ssl={ssl_d}d "
              f"dns={s['dns'] or '-'} uptime24h={s['uptime_24h']}")
    print(f"\noverall={latest['overall']} ssl_warning={ssl_warning} iran_blocked={ir_fail} at {now_iso}")

    # اگر سایتی دان باشد کد خروج ۱ می‌شود تا در لاگ Actions واضح باشد
    sys.exit(1 if down_sites else 0)


if __name__ == "__main__":
    main()
