// این فایل مدل «درخواست سرویس» رو تعریف می‌کنه
// هر بار که کاربر از یکی از سرویس‌های AI استفاده می‌کنه، یه رکورد اینجا ذخیره میشه

using AIServices.Domain.Common;
using AIServices.Domain.Enums;

namespace AIServices.Domain.Entities;

// از BaseEntity ارث می‌بره یعنی Id، CreatedAt و UpdatedAt رو هم داره
public class ServiceRequest : BaseEntity
{
    // نوع سرویس — کاربر کدوم سرویس رو استفاده کرده؟ (تولید محتوا، لوگو، رزومه و...)
    public ServiceType ServiceType { get; set; }

    // متن درخواست کاربر — کاربر چی نوشته؟
    public string UserPrompt { get; set; } = string.Empty;

    // نتیجه‌ای که AI تولید کرده — ممکنه هنوز آماده نشده باشه (null)
    public string? GeneratedResult { get; set; }

    // آدرس فایل خروجی (مثلاً اگه تصویر لوگو بسازیم) — فعلاً استفاده نمیشه
    public string? ResultUrl { get; set; }

    // آیا پردازش تموم شده؟ true = آره، false = نه (هنوز در حال پردازشه)
    public bool IsCompleted { get; set; }

    // شناسه کاربری که این درخواست رو داده — میتونه خالی باشه (کاربر مهمان)
    public string? UserId { get; set; }

    // اطلاعات اضافی به صورت JSON — مثلاً تنظیمات خاص هر سرویس
    public string? Metadata { get; set; }
}
