// این فایل «قرارداد» دیتابیس برای جدول درخواست‌ها رو تعریف می‌کنه
// Repository Pattern یعنی همه کارهای دیتابیس رو از کدهای اصلی جدا می‌کنیم
// مزیت: اگه فردا بخوایم از SQL Server بریم روی MongoDB، فقط اینجا رو عوض می‌کنیم

using AIServices.Domain.Entities;
using AIServices.Domain.Enums;

namespace AIServices.Application.Interfaces;

public interface IServiceRequestRepository
{
    // اضافه کردن یه درخواست جدید به دیتابیس و برگردوندن همون درخواست (با Id پر شده)
    Task<ServiceRequest> AddAsync(ServiceRequest request);

    // پیدا کردن یه درخواست با شناسه‌اش — اگه پیدا نشد null برمیگردونه (علامت ?)
    Task<ServiceRequest?> GetByIdAsync(int id);

    // گرفتن همه درخواست‌های یه کاربر خاص (با شناسه کاربری)
    Task<IEnumerable<ServiceRequest>> GetByUserIdAsync(string userId);

    // گرفتن همه درخواست‌های یه نوع سرویس خاص (مثلاً همه درخواست‌های لوگو)
    Task<IEnumerable<ServiceRequest>> GetByTypeAsync(ServiceType type);

    // به‌روزرسانی یه درخواست موجود (مثلاً وقتی نتیجه AI آماده شد)
    Task UpdateAsync(ServiceRequest request);
}
