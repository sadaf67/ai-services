// این فایل Controller صفحه اصلی سایت هست
// ساده‌ترین Controller پروژه — فقط View رو نشون میده، هیچ پردازشی نمیکنه

using System.Diagnostics;
using Microsoft.AspNetCore.Mvc;
using AIServices.Web.Models;

namespace AIServices.Web.Controllers;

public class HomeController : Controller
{
    // GET / یا GET /Home/Index — صفحه اصلی سایت
    public IActionResult Index() => View();

    // GET /Home/Error — صفحه خطا (وقتی یه چیزی خراب شده نشون داده میشه)
    [ResponseCache(Duration = 0, Location = ResponseCacheLocation.None, NoStore = true)]
    // ResponseCache با این تنظیمات میگه: صفحه خطا رو cache نکن
    // چون خطا ممکنه هر بار فرق داشته باشه
    public IActionResult Error()
    {
        // RequestId برای debugging استفاده میشه — میشه باهاش لاگ رو پیدا کرد
        return View(new ErrorViewModel
        {
            RequestId = Activity.Current?.Id ?? HttpContext.TraceIdentifier
        });
    }
}
