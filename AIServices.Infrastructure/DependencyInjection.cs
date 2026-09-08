// این فایل همه «وابستگی‌ها» رو به برنامه معرفی می‌کنه
// Dependency Injection (DI) = یه سیستم که وقتی یه کلاس چیزی نیاز داره،
// خودش اون چیز رو میسازه و بهش میده — ما نباید دستی new بزنیم
//
// مثال ساده: وقتی AIController به ContentService نیاز داره،
// ASP.NET خودش ContentService رو میسازه و بهش میده

using AIServices.Application.Interfaces;
using AIServices.Application.Services;
using AIServices.Infrastructure.AI;
using AIServices.Infrastructure.Data;
using AIServices.Infrastructure.Repositories;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace AIServices.Infrastructure;

// این کلاس static یعنی نمیشه ازش شیء ساخت — فقط متدش رو صدا می‌زنیم
public static class DependencyInjection
{
    // این یه Extension Method هست — یعنی به IServiceCollection یه متد جدید اضافه کردیم
    // حالا توی Program.cs میتونیم بنویسیم: builder.Services.AddInfrastructure(config)
    public static IServiceCollection AddInfrastructure(
        this IServiceCollection services,
        IConfiguration config)
    {
        // ── اتصال به دیتابیس ──────────────────────────────────────────────
        // به EF Core میگیم از SQL Server استفاده کن
        // Connection String از فایل appsettings.json خونده میشه
        services.AddDbContext<AppDbContext>(opts =>
            opts.UseSqlServer(config.GetConnectionString("DefaultConnection")));

        // ── ثبت سرویس‌ها ──────────────────────────────────────────────────
        // AddScoped یعنی «برای هر درخواست HTTP یه نمونه جدید بساز»
        // (نه Singleton که همه share می‌کنن، نه Transient که هر بار جدیده)

        // هروقت کسی IAIService خواست، بهش ClaudeAIService بده
        services.AddScoped<IAIService, ClaudeAIService>();

        // هروقت کسی IServiceRequestRepository خواست، بهش ServiceRequestRepository بده
        services.AddScoped<IServiceRequestRepository, ServiceRequestRepository>();

        // ContentService رو هم ثبت کن (این یکی Interface نداره، مستقیم ثبت میشه)
        services.AddScoped<ContentService>();

        // در آخر همون services رو برگردون تا بشه زنجیره‌وار صدا زد
        return services;
    }
}
