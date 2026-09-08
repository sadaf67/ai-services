# هوش مصنوعی ایران — AI Services Platform

## معماری پروژه (Clean Architecture)

```
AIServices.Domain          ← Entities, Enums, Common
AIServices.Application     ← Interfaces, DTOs, Services  
AIServices.Infrastructure  ← AI (Claude), EF Core, Repositories
AIServices.Web             ← MVC Controllers, Views, CSS
```

## سرویس‌ها
| سرویس | مسیر |
|-------|------|
| تولید محتوا | `/AI/Content` |
| طراحی لوگو | `/AI/Logo` |
| رزومه‌ساز | `/AI/Resume` |
| پست اینستاگرام | `/AI/Instagram` |
| اسکریپت ویدیو | `/AI/Video` |

## راه‌اندازی

### ۱. API Key
در `AIServices.Web/appsettings.json` مقدار `Anthropic:ApiKey` را وارد کنید:
```json
"Anthropic": {
  "ApiKey": "sk-ant-api03-..."
}
```

### ۲. دیتابیس
```bash
cd AIServices.Web
dotnet ef migrations add Init --project ../AIServices.Infrastructure
dotnet ef database update
```

### ۳. اجرا
```bash
dotnet run --project AIServices.Web
```

## تکنولوژی‌ها
- **Backend:** ASP.NET Core 9 MVC
- **AI:** Anthropic Claude (claude-sonnet-4-6)
- **Database:** SQL Server + EF Core 9
- **Frontend:** Bootstrap 5 RTL + Font Awesome + Vazirmatn
