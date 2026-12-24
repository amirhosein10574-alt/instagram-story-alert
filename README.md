# Instagram Story Alert Telegram Bot

ربات تلگرام برای بررسی استوری پیج‌های عمومی اینستاگرام و ارسال هشدار.

## راه‌اندازی امن

در مخزن GitHub به مسیر **Settings → Secrets and variables → Actions → New repository secret** برو و این سه secret را جداگانه اضافه کن:

- `TELEGRAM_BOT_TOKEN`: توکن ربات تلگرام از BotFather
- `IGRAMAPI_KEY`: کلید API از داشبورد IGramAPI
- `GH_PAT`: یک Fine-grained Personal Access Token از GitHub با دسترسی Contents: Read and write به همین مخزن

در تنظیمات **Settings → Actions → General → Workflow permissions** گزینه **Read and write permissions** را هم فعال کن.

توکن تلگرام، کلید IGramAPI و توکن GitHub را در چت یا فایل‌های مخزن قرار نده.

## شروع

1. در تلگرام به ربات خودت برو و `/start` بفرست.
2. در GitHub وارد **Actions** شو و workflow با نام **Telegram story alert bot** را فعال کن.
3. از همان صفحه یک بار **Run workflow** را اجرا کن.

پیج `@poursamadi` به‌صورت پیش‌فرض پس از اولین /start اضافه می‌شود.

## دستورات تلگرام

- `/add username` افزودن پیج عمومی
- `/remove username` حذف پیج
- `/list` نمایش فهرست
- `/help` راهنما

## سهمیه و زمان‌بندی

پلن رایگان IGramAPI طبق مستندات فعلی ۱۰۰ اعتبار ماهانه دارد و هر درخواست Stories دو اعتبار مصرف می‌کند. این workflow هر ۱۲ ساعت اجرا می‌شود، اما برای هر پیج در هر روز فقط یک بار درخواست استوری می‌فرستد؛ بنابراین یک پیج حدود ۶۰ اعتبار در ماه مصرف می‌کند. پیج‌های بیشتر می‌توانند سهمیه را تمام کنند. در صورت اتمام سهمیه، بررسی تا تمدید اعتبار متوقف می‌شود.

به دلیل بررسی روزانه، ممکن است استوری‌هایی که بین دو بررسی منتشر و حذف می‌شوند دیده نشوند. فقط پیج‌های عمومی قابل بررسی هستند. IGramAPI سرویس مستقل و غیررسمی است و دسترسی/قیمت/سهمیه آن ممکن است تغییر کند.
