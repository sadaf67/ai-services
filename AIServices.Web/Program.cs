// این فایل «نقطه شروع» برنامه‌ست — اولین کدی که اجرا میشه
// مثل main() در زبان‌های دیگه، ولی در ASP.NET Core اینجاست
// دو کار اصلی داره:
//   ۱. تنظیم و ثبت سرویس‌ها (بخش Builder)
//   ۲. تنظیم pipeline درخواست‌های HTTP (بخش App)

using AIServices.Infrastructure;

// ── بخش اول: ساخت Builder و ثبت سرویس‌ها ────────────────────────────────
var builder = WebApplication.CreateBuilder(args);

// MVC رو اضافه کن — یعنی Controller و View و Model فعال بشن
builder.Services.AddControllersWithViews();

// سرویس‌های Infrastructure رو اضافه کن (دیتابیس، AI، Repository‌ها)
// این متد رو ما توی DependencyInjection.cs نوشتیم
builder.Services.AddInfrastructure(builder.Configuration);

// ── بخش دوم: ساخت App و تنظیم Pipeline ──────────────────────────────────
var app = builder.Build();

// اگه محیط Production بود (نه Development)، خطاها رو مخفی کن
// فقط یه صفحه خطای کلی نشون بده (نه stack trace کامل)
if (!app.Environment.IsDevelopment())
{
    app.UseExceptionHandler("/Home/Error");
    // HSTS = مرورگر رو مجبور کن همیشه از HTTPS استفاده کنه (۳۰ روز)
    app.UseHsts();
}

// همه درخواست‌های HTTP رو به HTTPS ریدایرکت کن
app.UseHttpsRedirection();

// فایل‌های استاتیک (CSS، JS، تصویر) رو سرو کن از پوشه wwwroot
app.UseStaticFiles();

// سیستم routing رو فعال کن — بفهمه کدوم URL به کدوم Controller میره
app.UseRouting();

// سیستم احراز هویت و مجوز رو فعال کن (فعلاً خالیه ولی جاش اینجاست)
app.UseAuthorization();

// مسیر پیش‌فرض URL رو تعریف کن:
// مثلاً /AI/Content → Controller=AI, Action=Content
// پیش‌فرض: / → Controller=Home, Action=Index
app.MapControllerRoute(
    name: "default",
    pattern: "{controller=Home}/{action=Index}/{id?}");
//          ↑ اگه چیزی نبود   ↑ اگه action نبود   ↑ پارامتر اختیاری

// برنامه رو اجرا کن و منتظر درخواست بمون
app.Run();
