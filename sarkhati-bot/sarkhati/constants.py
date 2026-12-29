"""مقادیر ثابت ایمنی. عمداً در کد ثابت‌اند و از UI یا فایل تنظیم قابل بالا بردن نیستند."""

MAX_REQUESTS = 10          # سقف تعداد درخواست پشت سر هم
MIN_INTERVAL_MS = 300      # حداقل فاصله‌ی بین درخواست‌ها
MAX_INTERVAL_MS = 60_000
MAX_LEAD_MS = 2_000        # بیشترین جلو انداختن مجاز
MIN_ARM_LEAD_S = 5.0       # حداقل فاصله‌ی «شروع» تا ساعت ارسال
MAX_LATE_MS = 200          # اگر زمان‌بندی بیش از این دیر شود، آن درخواست ارسال نمی‌شود
SPIN_MS = 50               # مرحله‌ی busy-wait در آخرین میلی‌ثانیه‌ها
RESPONSE_TIMEOUT_S = 15.0  # مهلت انتظار برای پاسخ؛ بعد از آن تکرار نمی‌کنیم
CLOCK_MAX_AGE_S = 120.0    # اگر همگام‌سازی قدیمی‌تر باشد قبل از شروع تکرار می‌شود

TEHRAN_TZ = "Asia/Tehran"

NTP_SERVERS = (
    "time.cloudflare.com",
    "time.google.com",
    "pool.ntp.org",
    "time.windows.com",
    "ir.pool.ntp.org",
)
NTP_SAMPLES = 4
NTP_TIMEOUT_S = 1.5
NTP_MIN_SERVERS_LIVE = 2   # برای حالت واقعی حداقل دو سرور NTP لازم است
NTP_MAX_SPREAD_MS = 100.0  # اختلاف بیش‌ازحد سرورها = همگام‌سازی غیرقابل‌اعتماد

LIVE_CONFIRM_WORD = "تایید"
