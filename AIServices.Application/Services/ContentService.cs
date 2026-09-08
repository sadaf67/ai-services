// این فایل «منطق اصلی» تمام سرویس‌های AI رو داره
// Application Layer = لایه‌ای که میگه «چی باید بشه» — نه «چطور»
// این کلاس مثل یه مدیر میانی عمل می‌کنه:
//   ۱. درخواست رو از Controller می‌گیره
//   ۲. به AI میده (از طریق IAIService)
//   ۳. نتیجه رو ذخیره می‌کنه (از طریق IServiceRequestRepository)
//   ۴. نتیجه رو به Controller برمیگردونه

using AIServices.Application.Interfaces;
using AIServices.Domain.Entities;
using AIServices.Domain.Enums;

namespace AIServices.Application.Services;

// Primary Constructor — وابستگی‌ها رو مستقیم توی پرانتز کلاس تعریف می‌کنیم
// این کار خلاصه‌تر از نوشتن constructor جداگانه‌ست
public class ContentService(IAIService aiService, IServiceRequestRepository repository)
{
    // ───── تولید محتوا ─────────────────────────────────────────────────────
    // prompt = موضوع، tone = لحن، userId = کی داره این درخواست رو میفرسته
    public async Task<ServiceRequest> GenerateContentAsync(string prompt, string tone, string? userId)
    {
        // اول از AI می‌خوایم محتوا بسازه
        var result = await aiService.GenerateContentAsync(prompt, tone);

        // یه رکورد برای ذخیره توی دیتابیس می‌سازیم
        var request = new ServiceRequest
        {
            ServiceType     = ServiceType.ContentGeneration, // نوع سرویس
            UserPrompt      = prompt,                        // چی خواسته بود
            GeneratedResult = result,                        // چی گرفت
            IsCompleted     = true,                          // کار تموم شده
            UserId          = userId                         // چه کسی
        };

        // توی دیتابیس ذخیره کن و نتیجه رو برگردون
        return await repository.AddAsync(request);
    }

    // ───── طراحی لوگو ──────────────────────────────────────────────────────
    public async Task<ServiceRequest> GenerateLogoAsync(
        string brandName, string industry, string style, string? userId)
    {
        // AI کانسپت لوگو رو توضیح میده (متن، نه تصویر)
        var result = await aiService.GenerateLogoPromptAsync(brandName, industry, style);

        var request = new ServiceRequest
        {
            ServiceType     = ServiceType.LogoDesign,
            // اطلاعات ورودی رو با | جدا کردیم تا بعداً بشه parse کرد
            UserPrompt      = $"{brandName} | {industry} | {style}",
            GeneratedResult = result,
            IsCompleted     = true,
            UserId          = userId
        };

        return await repository.AddAsync(request);
    }

    // ───── ساخت رزومه ──────────────────────────────────────────────────────
    // input یه شیء کامل با همه اطلاعات رزومه‌ست
    public async Task<ServiceRequest> GenerateResumeAsync(ResumeInputDto input, string? userId)
    {
        var result = await aiService.GenerateResumeAsync(input);

        var request = new ServiceRequest
        {
            ServiceType     = ServiceType.ResumeBuilder,
            UserPrompt      = input.FullName, // فقط اسم رو ذخیره می‌کنیم به عنوان شناسه
            GeneratedResult = result,
            IsCompleted     = true,
            UserId          = userId
        };

        return await repository.AddAsync(request);
    }

    // ───── پست اینستاگرام ──────────────────────────────────────────────────
    public async Task<ServiceRequest> GenerateInstagramPostAsync(
        string topic, string hashtags, string tone, string? userId)
    {
        var result = await aiService.GenerateInstagramPostAsync(topic, hashtags, tone);

        var request = new ServiceRequest
        {
            ServiceType     = ServiceType.InstagramPost,
            UserPrompt      = topic,
            GeneratedResult = result,
            IsCompleted     = true,
            UserId          = userId
        };

        return await repository.AddAsync(request);
    }

    // ───── اسکریپت ویدیو ───────────────────────────────────────────────────
    // duration = مدت ویدیو به ثانیه
    public async Task<ServiceRequest> GenerateVideoScriptAsync(
        string topic, int duration, string? userId)
    {
        var result = await aiService.GenerateVideoScriptAsync(topic, duration);

        var request = new ServiceRequest
        {
            ServiceType     = ServiceType.VideoCreation,
            UserPrompt      = topic,
            GeneratedResult = result,
            IsCompleted     = true,
            UserId          = userId
        };

        return await repository.AddAsync(request);
    }
}
