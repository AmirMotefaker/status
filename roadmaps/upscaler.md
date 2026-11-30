# ROADMAP — Persian-Doc-Image-Upscaler

> نسخه کامل با جزئیات در ریپوی محصول: `Persian-Doc-Image-Upscaler/ROADMAP.md`.
> به‌روزرسانی: ۲۰۲۶-۱۱-۳۰ · وضعیت: هسته کار می‌کند؛ LICENSE اضافه شد؛ فایل‌های HF Space آماده است.

## گام‌های بعدی (ترتیب اجرا)
1. 🔴 **انتشار HF Space** — پوشه `huggingface-space/` آماده است؛ راهنمای ۱۰ دقیقه‌ای: `docs/hf-space-guide.md` در ریپوی محصول
2. 🔴 README با تصویر «قبل/بعد» واقعی از یک سند فارسی
3. 🟡 merge PR #2 (بازسازی پلتفرم + تست‌ها) و رفع مشکل شناخته‌شده `basicsr/torchvision`
4. 🟡 merge PR #5 (دقت OCR فارسی V2) + بنچمارک دقت با عدد در README
5. 🟡 merge PR #7 (restoration + safety gates)
6. 🟢 v1.0: PDF قابل‌جست‌وجو، پردازش دسته‌ای، ONNX/WebGPU، انتشار با tag

## قواعد ثابت
- CPU-first (Space رایگان ۲ vCPU / 16GB باید کافی باشد)
- متن سند مقدس است: ارتقا فقط وضوح اضافه کند، نه محتوا
