// این فایل یه «قالب پایه» برای همه جدول‌های دیتابیس ماست
// یعنی هر چیزی که بخوایم توی دیتابیس ذخیره کنیم، باید این خصوصیت‌ها رو داشته باشه

namespace AIServices.Domain.Common;

// این کلاس abstract یعنی نمیشه مستقیم ازش شیء ساخت
// فقط کلاس‌های دیگه میتونن ازش ارث ببرن (مثل BaseEntity در اکثر پروژه‌ها)
public abstract class BaseEntity
{
    // شناسه یکتا — هر رکورد یه عدد منحصربه‌فرد داره (مثل شماره ملی)
    public int Id { get; set; }

    // تاریخ و ساعت ساخته شدن رکورد — به صورت UTC ذخیره میشه (وقت جهانی)
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    // تاریخ آخرین ویرایش — اگه رکورد هنوز ویرایش نشده، null هست
    // علامت ? یعنی این فیلد میتونه خالی (null) باشه
    public DateTime? UpdatedAt { get; set; }
}
