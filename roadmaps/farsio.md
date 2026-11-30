# ROADMAP — فارسیو (farsio.ir)

> به‌روزرسانی: ۲۰۲۶-۱۱-۳۰ · وضعیت سایت: ✅ آنلاین (Cloudflare) · ممیزی کامل: `docs/seo-geo-audit-2026-11-30.md`

## وضعیت فعلی
- سایت سالم، متادیتای بهترین گروه (title/description/canonical/OG کامل)، JSON-LD با ۷ نوع، `llms.txt` موجود، sitemap ۶۰ URL با hreflang fa/en.
- 🔴 مشکل اصلی: **SPA خالص** — HTML خام صفر H1، صفر لینک، صفر متن دارد (`<div id="root">` خالی). خزنده بدون JS صفحه خالی می‌بیند؛ این یعنی بزرگ‌ترین نقطه‌ضعف SEO کل سبد محصولات.
- 🟡 HSTS و CSP تنظیم نشده‌اند.

## فاز ۱ — دیده‌شدن توسط خزنده‌ها (بالاترین اولویت)
- [ ] انتخاب راه‌حل SSR/پری‌رندر: مهاجرت لندینگ به Next.js (SSR) یا Pre-rendering لایه‌ای برای خزنده‌ها یا خروجی استاتیک از صفحات اصلی
- [ ] تأیید با «View source»: بعد از پیاده‌سازی، `curl https://farsio.ir/fa` باید متن واقعی صفحه را برگرداند
- [ ] Google Search Console: بررسی «Rendered view» و تکمیل ایندکس صفحات fa/en

## فاز ۲ — سخت‌سازی امنیتی
- [ ] HSTS با Cloudflare Transformation Rule (max-age=63072000; includeSubDomains)
- [ ] CSP حداقلی (report-only اول، سپس enforce)

## فاز ۳ — GEO (بهینه‌سازی برای دستیارهای AI)
- [ ] بازکردن بات‌های retrieval در robots.txt (GPTBot، ClaudeBot، PerplexityBot) — سیگنال فعلی `ai-train=no` مانع ارجاع است
- [ ] تکمیل `llms.txt` با لینک صفحات ابزار (نوشت‌یار، آوایار) و جمله تعریف یک‌خطی
- [ ] صفحه FAQ با JSON-LD `FAQPage` (۴–۶ سؤال واقعی کاربران)
- [ ] KPI ماهانه: پرسیدن «ابزار نوشتن فارسی با هوش مصنوعی؟» از ChatGPT/Perplexity و ثبت ذکرشدن فارسیو
