// این فایل پیاده‌سازی واقعی کارهای دیتابیس برای جدول ServiceRequests هست
// Repository = یه کلاس که همه query های دیتابیس مربوط به یه Entity رو داخل خودشه
// مزیت: اگه فردا بخوایم query رو عوض کنیم، فقط اینجا رو تغییر میدیم

using AIServices.Application.Interfaces;
using AIServices.Domain.Entities;
using AIServices.Domain.Enums;
using AIServices.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace AIServices.Infrastructure.Repositories;

// Primary Constructor: db = همون AppDbContext که از طریق DI تزریق میشه
public class ServiceRequestRepository(AppDbContext db) : IServiceRequestRepository
{
    // ── اضافه کردن یه درخواست جدید ──────────────────────────────────────────
    public async Task<ServiceRequest> AddAsync(ServiceRequest request)
    {
        db.ServiceRequests.Add(request);   // به EF بگو این رو به جدول اضافه کن
        await db.SaveChangesAsync();       // تغییرات رو توی دیتابیس ذخیره کن (INSERT)
        return request;                   // همون شیء رو برگردون (حالا Id داره)
    }

    // ── پیدا کردن با Id ──────────────────────────────────────────────────────
    // FindAsync سریع‌ترین روش پیدا کردن با کلید اصلیه (از cache EF استفاده می‌کنه)
    // AsTask() چون FindAsync یه ValueTask برمیگردونه که باید به Task تبدیل بشه
    public Task<ServiceRequest?> GetByIdAsync(int id) =>
        db.ServiceRequests.FindAsync(id).AsTask();

    // ── گرفتن همه درخواست‌های یه کاربر ──────────────────────────────────────
    // Where = فیلتر کردن (مثل WHERE در SQL)
    // OrderByDescending = مرتب‌سازی نزولی (جدیدترین اول)
    // ToListAsync = اجرای query و گرفتن نتیجه به صورت لیست
    public async Task<IEnumerable<ServiceRequest>> GetByUserIdAsync(string userId) =>
        await db.ServiceRequests
                .Where(r => r.UserId == userId)
                .OrderByDescending(r => r.CreatedAt)
                .ToListAsync();

    // ── گرفتن همه درخواست‌های یه نوع سرویس ──────────────────────────────────
    public async Task<IEnumerable<ServiceRequest>> GetByTypeAsync(ServiceType type) =>
        await db.ServiceRequests
                .Where(r => r.ServiceType == type)
                .OrderByDescending(r => r.CreatedAt)
                .ToListAsync();

    // ── به‌روزرسانی یه درخواست موجود ──────────────────────────────────────────
    public async Task UpdateAsync(ServiceRequest request)
    {
        // تاریخ آخرین ویرایش رو به حالا تنظیم کن
        request.UpdatedAt = DateTime.UtcNow;

        // به EF بگو این رکورد تغییر کرده
        db.ServiceRequests.Update(request);

        // تغییرات رو توی دیتابیس اعمال کن (UPDATE)
        await db.SaveChangesAsync();
    }
}
