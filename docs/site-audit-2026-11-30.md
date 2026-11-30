# ممیزی سلامت وب‌سایت‌های محصولات

**تاریخ بررسی:** ۱۴۰۵/۰۹/۰۹ (2026-11-30) · **ابزار:** اسکریپت read-only (HTTP، DNS، SSL، زمان‌سنجی)

## خلاصه یک‌نگاه

| # | سایت | وضعیت | کد HTTP | TTFB | میزبانی | مشکل اصلی |
|---|------|-------|---------|------|---------|-----------|
| 1 | farsio.ir | ✅ سالم | 200 (از /fa) | ~500ms | Cloudflare | هدرهای امنیتی ناقص |
| 2 | fahmio.ir | ❌ **قطع** | **402** | — | Vercel | `DEPLOYMENT_DISABLED` |
| 3 | zobdino.ir | ✅ سالم | 200 | ~270ms | GitHub Pages | آخرین انتشار ۱۸ سپتامبر |
| 4 | idehjo.ir | ❌ **قطع** | **402** | — | Vercel | `DEPLOYMENT_DISABLED` |
| 5 | tasvin.ir | ❌ **قطع** | **402** | — | Vercel | `DEPLOYMENT_DISABLED` |
| 6 | vairan.ir | ✅ سالم | 200 | ~490ms | Cloudflare | CF-Cache-Status: BYPASS (کش نمی‌شود) |
| 7 | darmic.ir | ✅ سالم | 200 (/fa) | ~650–1300ms | Cloudflare | بهترین هدرهای امنیتی بین همه |
| 8 | filmtrack.ir | ✅ سالم | 200 | ~230–520ms (اولین درخواست تا ۱۰s) | Cloudflare | cold start در اولین درخواست |
| — | zehnlabyrinth (بازی) | ✅ سالم | 200 | ~330ms | GitHub Pages | در فاز مهاجرت Godot |

## مشکل فوری: سه سایت روی Vercel قطع هستند

**فهمیو، ایده‌جو و تسوین** هر سه این پاسخ را می‌دهند:

```
HTTP/2 402
Server: Vercel
X-Vercel-Error: DEPLOYMENT_DISABLED
```

این خطا یعنی **دیپلوی از سمت Vercel غیرفعال شده** — به‌دلیل معلق شدن حساب Hobby (رایگان) به‌علت مصرف، تشخیص تخلف، یا غیرفعال‌سازی دستی. سایت، DNS و گواهی SSL سالم‌اند؛ فقط اپلیکیشن خاموش است.

**مراحل رفع (به ترتیب):**
1. ورود به داشبورد Vercel → بررسی اعلان‌ها (Notifications) و وضعیت حساب در هر سه پروژه.
2. اگر حساب معلق شده: پیگیری تیکت پشتیبانی Vercel یا فعال‌سازی مجدد.
3. اگر دیپلوی disabled شده: `Settings → General → Deployment Protection` و ری‌دیپلوی آخرین production commit.
4. **راه‌حل پایدارتر:** انتقال این سه سایت به GitHub Pages (مثل زبدینو) یا Cloudflare Pages/Workers — تا ریسک قطعی بر اثر محدودیت پلن رایگان Vercel از بین برود.
5. ⚠️ نکته: کد فهمیو و تسوین در ریپوی **خصوصی** است (سازمان FahmioIR و TasvinIR فقط `.github` عمومی دارند)؛ قبل از هر مهاجرتی اطمینان از وجود سورس محلی/خصوصی.

## تحلیل تک‌تک سایت‌ها

### 1. فارسیو — farsio.ir ✅
- ریدایرکت `/` → `/fa` با 301؛ صفحات نهایی 200.
- روی Cloudflare است؛ گواهی SSL معتبر (Google Trust Services، تا ژانویه 2027).
- **بهبود:** هدرهای `strict-transport-security`، `x-frame-options` و `content-security-policy` در پاسخ ابتدایی دیده نمی‌شود — روی Cloudflare یک Transform Rule یا تنظیم در اپ اضافه شود.

### 2. فهمیو — fahmio.ir ❌ (۴۰۲)
- بالا را ببینید. DNS → Vercel (216.198.79.1). SSL سالم (Let's Encrypt).

### 3. زبدینو — zobdino.ir ✅
- میزبانی: **GitHub Pages** (185.199.x) — سریع‌ترین پاسخ بین همه (~270ms).
- عنوان صفحه درست: «Zobdino | خلاصه، شواهد و صوت فارسی».
- **نکته:** `Last-Modified` نشان می‌دهد آخرین انتشار ۱۸ سپتامبر 2026 بوده — یعنی دو ماه هیچ دیپلوی جدیدی منتشر نشده. ریپوی Zobdino دارای ۱۳ issue و ۲ PR باز است.

### 4. ایده‌جو — idehjo.ir ❌ (۴۰۲)
- بالا را ببینید. کد محصول در ریپوی عمومی `IdehJo/idehjo` موجود است (TypeScript/Next.js/Bun) و برخلاف فهمیو، مهاجرت به GitHub Pages با محدودیت SSR مواجه است (اپ نیاز به سمت‌سرور دارد → مقصد پیشنهادی: Cloudflare Pages/Workers یا Vercel سالم‌شده).

### 5. تسوین — tasvin.ir ❌ (۴۰۲)
- بالا را ببینید. سازمان TasvinIR **هیچ ریپوی عمومی ندارد** — سورس فقط خصوصی است.

### 6. وایران — vairan.ir ✅
- Next.js روی Cloudflare (cfWorker)؛ پاسخ ~500ms؛ SSL سالم.
- **بهبود:** `CF-Cache-Status: BYPASS` + `Cache-Control: no-store` یعنی هیچ کشی اتفاق نمی‌افتد. برای صفحات عمومی (لندینگ) کش تعریف شود تا TTFB به زیر 100ms برسد.

### 7. دارمیک — darmic.ir ✅
- بهترین وضعیت امنیتی بین همه: `x-frame-options: DENY`، `permissions-policy`، `cross-origin-opener-policy`، `x-content-type-options`.
- Next.js روی Cloudflare Workers با prerender.
- **بهبود کوچک:** TTFB اولین درخواست بالا (~1.3s) — cache نسخه‌های prerender فعال شود.

### 8. فیلم‌ترک — filmtrack.ir ✅
- پاسخ‌های عادی ~230–520ms؛ ولی **اولین درخواست بعد از دوره بی‌ترافیکی تا ۱۰ ثانیه** طول کشید (cold start Worker/Function).
- **بهبود:** فعال‌کردن کش برای assetهای استاتیک و بررسی min instances اگر پلتفرم اجازه دهد.

## اقدامات پیشنهادی اولویت‌بندی‌شده

1. **همین امروز:** فعال‌سازی مجدد سه دیپلوی Vercel (فهمیو، ایده‌جو، تسوین).
2. **این هفته:** تصمیم مهاجرت این سه سایت به میزبانی پایدارتر (Cloudflare Pages یا GitHub Pages برای بخش‌های استاتیک).
3. **این هفته:** راه‌اندازی ریپوی داشبورد وضعیت (پوشه‌ی بالادستی همین سند) تا قطعی‌ها فوراً دیده شوند.
4. **دو هفته آینده:** افزودن هدرهای امنیتی به فارسیو، کش برای وایران/فیلم‌ترک.
5. **ماه آینده:** ارزیابی مهاجرت DNS/CDN به آروان‌کلود (سند `arvancloud-migration.md`) با رویکرد zero-downtime.
