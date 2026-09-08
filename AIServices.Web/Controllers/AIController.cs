// این فایل Controller اصلی سرویس‌های AI هست
// Controller = کلاسی که درخواست‌های HTTP رو می‌گیره، پردازش می‌کنه و View رو نشون میده
// هر متد = یه صفحه یا عملیات مجزا
//
// جریان کار:
// کاربر فرم رو پر می‌کنه → POST به این Controller → ContentService صدا زده میشه
// → AI جواب میده → نتیجه توی ViewBag گذاشته میشه → View نتیجه رو نشون میده

using AIServices.Application.Interfaces;
using AIServices.Application.Services;
using Microsoft.AspNetCore.Mvc;

namespace AIServices.Web.Controllers;

// Primary Constructor: contentService از طریق DI بهمون داده میشه
public class AIController(ContentService contentService) : Controller
{
    // ════════════════════════════════════════════════════════
    //  تولید محتوا
    // ════════════════════════════════════════════════════════

    // GET /AI/Content — صفحه فرم رو نشون بده (فقط نمایش، بدون پردازش)
    public IActionResult Content() => View();

    // POST /AI/Content — وقتی کاربر فرم رو submit کرد اینجا میاد
    [HttpPost]
    [ActionName("Content")] // اسم action رو Content نگه دار (چون متد Content نام‌تداخل داره)
    public async Task<IActionResult> ContentPost(string prompt, string tone)
    {
        // اگه کاربر چیزی ننوشته، خطا بده و دوباره فرم رو نشون بده
        if (string.IsNullOrWhiteSpace(prompt))
        {
            ModelState.AddModelError("", "لطفاً موضوع را وارد کنید.");
            return View();
        }

        // ContentService رو صدا بزن تا AI محتوا بسازه
        // null = کاربر لاگین نکرده (مهمان)
        var result = await contentService.GenerateContentAsync(prompt, tone ?? "professional", null);

        // نتیجه رو توی ViewBag بذار تا View بتونه نمایش بده
        // ViewBag یه دیکشنری داینامیکه — هر اسمی بخوایم بهش میدیم
        ViewBag.Result = result.GeneratedResult;
        ViewBag.Prompt = prompt; // prompt رو هم نگه دار تا توی فرم نشون بده

        return View();
    }

    // ════════════════════════════════════════════════════════
    //  طراحی لوگو
    // ════════════════════════════════════════════════════════

    // GET /AI/Logo
    public IActionResult Logo() => View();

    // POST /AI/Logo
    [HttpPost]
    public async Task<IActionResult> Logo(string brandName, string industry, string style)
    {
        if (string.IsNullOrWhiteSpace(brandName))
        {
            ModelState.AddModelError("", "نام برند الزامی است.");
            return View();
        }

        // اگه industry یا style انتخاب نشده بود، مقدار پیش‌فرض بذار
        var result = await contentService.GenerateLogoAsync(
            brandName,
            industry ?? "general",
            style    ?? "modern",
            null);

        ViewBag.Result    = result.GeneratedResult;
        ViewBag.BrandName = brandName;
        return View();
    }

    // ════════════════════════════════════════════════════════
    //  رزومه‌ساز
    // ════════════════════════════════════════════════════════

    // GET /AI/Resume
    public IActionResult Resume() => View();

    // POST /AI/Resume — model binding: ASP.NET خودش فرم رو به ResumeInputDto تبدیل می‌کنه
    [HttpPost]
    public async Task<IActionResult> Resume(ResumeInputDto model)
    {
        // ModelState.IsValid چک می‌کنه که همه فیلدهای Required پر شده باشن
        if (!ModelState.IsValid) return View(model);

        var result = await contentService.GenerateResumeAsync(model, null);
        ViewBag.Result = result.GeneratedResult;

        // model رو هم به View پاس بده تا مقادیر فرم حفظ بشن
        return View(model);
    }

    // ════════════════════════════════════════════════════════
    //  پست اینستاگرام
    // ════════════════════════════════════════════════════════

    // GET /AI/Instagram
    public IActionResult Instagram() => View();

    // POST /AI/Instagram
    [HttpPost]
    public async Task<IActionResult> Instagram(string topic, string hashtags, string tone)
    {
        if (string.IsNullOrWhiteSpace(topic))
        {
            ModelState.AddModelError("", "موضوع پست را وارد کنید.");
            return View();
        }

        var result = await contentService.GenerateInstagramPostAsync(
            topic,
            hashtags ?? "", // هشتگ اختیاریه — اگه نبود، رشته خالی بده
            tone     ?? "casual",
            null);

        ViewBag.Result = result.GeneratedResult;
        ViewBag.Topic  = topic;
        return View();
    }

    // ════════════════════════════════════════════════════════
    //  اسکریپت ویدیو
    // ════════════════════════════════════════════════════════

    // GET /AI/Video
    public IActionResult Video() => View();

    // POST /AI/Video
    [HttpPost]
    public async Task<IActionResult> Video(string topic, int duration)
    {
        if (string.IsNullOrWhiteSpace(topic))
        {
            ModelState.AddModelError("", "موضوع ویدیو را وارد کنید.");
            return View();
        }

        // اگه duration صفر یا منفی بود (کاربر چیزی انتخاب نکرده)، 60 ثانیه پیش‌فرض بذار
        var result = await contentService.GenerateVideoScriptAsync(
            topic,
            duration > 0 ? duration : 60,
            null);

        ViewBag.Result = result.GeneratedResult;
        ViewBag.Topic  = topic;
        return View();
    }
}
