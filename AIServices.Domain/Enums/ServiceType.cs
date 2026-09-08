// این فایل انواع سرویس‌هایی که سایت ما ارائه میده رو تعریف می‌کنه
// Enum یعنی یه لیست ثابت از گزینه‌ها — مثل منوی غذا که گزینه‌هاش عوض نمیشن

namespace AIServices.Domain.Enums;

public enum ServiceType
{
    ContentGeneration = 1,  // تولید محتوا (مقاله، بلاگ و...)
    LogoDesign        = 2,  // طراحی لوگو (کانسپت و رنگ‌بندی)
    ResumeBuilder     = 3,  // ساخت رزومه هوشمند
    InstagramPost     = 4,  // تولید پست اینستاگرام
    VideoCreation     = 5   // نوشتن اسکریپت ویدیو
}
