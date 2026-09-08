// این فایل مدل «کاربر» سایت رو تعریف می‌کنه
// هر نفری که ثبت‌نام کنه، یه رکورد اینجا داره

using AIServices.Domain.Common;

namespace AIServices.Domain.Entities;

// از BaseEntity ارث می‌بره — یعنی Id و تاریخ‌ها رو هم داره
public class AppUser : BaseEntity
{
    // نام و نام خانوادگی کاربر
    public string FullName { get; set; } = string.Empty;

    // ایمیل — برای ورود و تماس استفاده میشه (باید یکتا باشه)
    public string Email { get; set; } = string.Empty;

    // رمز عبور هش‌شده — رمز واقعی هیچوقت ذخیره نمیشه، فقط نسخه رمزنگاری‌شده‌اش
    public string PasswordHash { get; set; } = string.Empty;

    // اعتبار کاربر — هر بار که از سرویس استفاده کنه یه اعتبار کم میشه
    // مقدار اولیه ۱۰ تاست (۱۰ درخواست رایگان برای تازه‌واردها)
    public int Credits { get; set; } = 10;

    // لیست تمام درخواست‌هایی که این کاربر داده
    // [] یعنی لیست خالی — وقتی کاربر جدید ثبت‌نام می‌کنه هنوز درخواستی نداره
    public ICollection<ServiceRequest> Requests { get; set; } = [];
}
