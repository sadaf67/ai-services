// این فایل «پل ارتباطی» بین کد C# و دیتابیس SQL Server هست
// DbContext = کلاس اصلی Entity Framework که همه کارهای دیتابیس از طریقش انجام میشه
// EF Core کدهای C# رو به دستورات SQL ترجمه می‌کنه — ما دیگه SQL نمینویسیم!

using AIServices.Domain.Entities;
using Microsoft.EntityFrameworkCore;

namespace AIServices.Infrastructure.Data;

// از DbContext ارث می‌بره — این کلاس اصلی EF Core هست
// Primary Constructor: options = تنظیمات اتصال (connection string و...)
public class AppDbContext(DbContextOptions<AppDbContext> options) : DbContext(options)
{
    // هر DbSet یه جدول توی دیتابیس هست
    // Set<ServiceRequest>() = بگو EF Core جدول رو از این Entity بساز
    public DbSet<ServiceRequest> ServiceRequests => Set<ServiceRequest>();
    public DbSet<AppUser> Users => Set<AppUser>();

    // این متد تنظیمات جداول دیتابیس رو مشخص می‌کنه
    // Fluent API = روش زیبا برای تعریف ساختار جداول با کد
    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        // ─── تنظیمات جدول ServiceRequests ───────────────────────────────
        modelBuilder.Entity<ServiceRequest>(entity =>
        {
            // کلید اصلی جدول = ستون Id
            entity.HasKey(x => x.Id);

            // ستون UserPrompt حداکثر ۲۰۰۰ کاراکتر داره
            entity.Property(x => x.UserPrompt).HasMaxLength(2000);

            // ستون GeneratedResult میتونه خیلی طولانی باشه — nvarchar(max) در SQL
            entity.Property(x => x.GeneratedResult).HasColumnType("nvarchar(max)");
        });

        // ─── تنظیمات جدول Users ──────────────────────────────────────────
        modelBuilder.Entity<AppUser>(entity =>
        {
            entity.HasKey(x => x.Id);

            // ایمیل باید یکتا باشه — دو کاربر نمیتونن یه ایمیل داشته باشن
            entity.HasIndex(x => x.Email).IsUnique();

            // رابطه یک-به-چند: یه کاربر → چند درخواست
            // WithOne() = طرف دیگه رابطه (ServiceRequest) فقط یه کاربر داره
            // HasForeignKey = کلید خارجی توی جدول ServiceRequests
            // IsRequired(false) = کاربر می‌تونه null باشه (مهمان‌ها هم میتونن درخواست بدن)
            entity.HasMany(x => x.Requests)
                  .WithOne()
                  .HasForeignKey(r => r.UserId)
                  .IsRequired(false);
        });
    }
}
