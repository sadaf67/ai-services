// این فایل «بسته اطلاعاتی» ساخت رزومه رو تعریف می‌کنه
// DTO = Data Transfer Object — یه جعبه که اطلاعات رو بین لایه‌ها جابجا می‌کنه
// کاربر فرم رو پر می‌کنه → اطلاعات داخل این DTO میاد → میره سمت AI

namespace AIServices.Application.Interfaces;

// اطلاعات اصلی رزومه
public class ResumeInputDto
{
    // نام و نام خانوادگی
    public string FullName { get; set; } = string.Empty;

    // عنوان شغلی (مثلاً: توسعه‌دهنده فول‌استک، طراح گرافیک و...)
    public string JobTitle { get; set; } = string.Empty;

    // خلاصه حرفه‌ای — چند جمله درباره خودت
    public string Summary { get; set; } = string.Empty;

    // لیست مهارت‌ها — مثلاً ["C#", "React", "SQL Server"]
    public List<string> Skills { get; set; } = [];

    // لیست تجربه‌های کاری — هر تجربه یه شیء WorkExperienceDto هست
    public List<WorkExperienceDto> Experiences { get; set; } = [];

    // لیست تحصیلات
    public List<EducationDto> Educations { get; set; } = [];

    // زبان رزومه — "fa" برای فارسی، "en" برای انگلیسی
    public string Language { get; set; } = "fa";
}

// اطلاعات یه تجربه کاری
public class WorkExperienceDto
{
    // نام شرکت
    public string Company { get; set; } = string.Empty;

    // سمت / عنوان شغلی در اون شرکت
    public string Role { get; set; } = string.Empty;

    // مدت زمان کار (مثلاً: ۱۴۰۰ تا ۱۴۰۳)
    public string Duration { get; set; } = string.Empty;

    // توضیح کوتاه از وظایف و دستاوردها
    public string Description { get; set; } = string.Empty;
}

// اطلاعات یه مدرک تحصیلی
public class EducationDto
{
    // نام دانشگاه یا موسسه آموزشی
    public string University { get; set; } = string.Empty;

    // مقطع تحصیلی (لیسانس، فوق‌لیسانس، دکترا و...)
    public string Degree { get; set; } = string.Empty;

    // رشته تحصیلی (مثلاً: مهندسی کامپیوتر)
    public string Field { get; set; } = string.Empty;

    // سال فارغ‌التحصیلی
    public int GraduationYear { get; set; }
}
