// این فایل «قرارداد» سرویس هوش مصنوعی رو تعریف می‌کنه
// Interface یعنی فقط میگیم «چه کارهایی باید انجام بشه» ولی «چطور» رو نمیگیم
// این کار باعث میشه بعداً بتونیم به جای Claude، از OpenAI یا هر AI دیگه‌ای استفاده کنیم
// بدون اینکه بقیه کدها رو عوض کنیم

namespace AIServices.Application.Interfaces;

// این record یه پیام چت رو نشون میده — Role میگه چه کسی فرستاده (user یا assistant)
public record ChatMessage(string Role, string Content);

public interface IAIService
{
    // ───── تولید محتوا ─────────────────────────────────────────────────────
    // prompt = موضوع یا دستور کاربر
    // tone   = لحن نوشتار (حرفه‌ای، دوستانه، رسمی و...)
    Task<string> GenerateContentAsync(string prompt, string tone = "professional");

    // ───── طراحی لوگو ──────────────────────────────────────────────────────
    // brandName = نام برند
    // industry  = حوزه فعالیت (فناوری، غذا، مد و...)
    // style     = سبک طراحی (مینیمال، لوکس، رترو و...)
    Task<string> GenerateLogoPromptAsync(string brandName, string industry, string style);

    // ───── ساخت رزومه ──────────────────────────────────────────────────────
    // input = یه شیء که تمام اطلاعات رزومه رو داخلشه (اسم، تجربه، مهارت و...)
    Task<string> GenerateResumeAsync(ResumeInputDto input);

    // ───── پست اینستاگرام ──────────────────────────────────────────────────
    // topic    = موضوع پست
    // hashtags = هشتگ‌هایی که کاربر پیشنهاد داده
    // tone     = لحن پست (انگیزشی، طنز، تبلیغاتی و...)
    Task<string> GenerateInstagramPostAsync(string topic, string hashtags, string tone);

    // ───── اسکریپت ویدیو ───────────────────────────────────────────────────
    // topic           = موضوع ویدیو
    // durationSeconds = مدت زمان ویدیو به ثانیه (مثلاً 300 = 5 دقیقه)
    Task<string> GenerateVideoScriptAsync(string topic, int durationSeconds);

    // ───── چت استریمینگ ────────────────────────────────────────────────────
    // این متد با بقیه فرق داره — به جای اینکه منتظر بمونه همه متن آماده بشه
    // کلمه به کلمه (توکن به توکن) جواب میفرسته — درست مثل ChatGPT
    // IAsyncEnumerable یعنی «یه دنباله که آیتم‌هاش یکی یکی و async میان»
    // history      = تاریخچه مکالمه تا الان
    // systemPrompt = دستورالعمل اولیه برای AI (مثلاً «تو یه دستیار مفیدی»)
    // ct           = CancellationToken — اگه کاربر دکمه Stop رو زد، بهش میگیم قطع کن
    IAsyncEnumerable<string> StreamChatAsync(
        IEnumerable<ChatMessage> history,
        string systemPrompt,
        CancellationToken ct = default);
}
