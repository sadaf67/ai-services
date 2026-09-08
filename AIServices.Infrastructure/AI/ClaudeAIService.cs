// این فایل «پیاده‌سازی واقعی» ارتباط با Claude AI هست
// Infrastructure Layer = لایه‌ای که کارهای فنی و ارتباط با دنیای خارج رو انجام میده
// اینجا با Anthropic SDK صحبت می‌کنیم تا از Claude استفاده کنیم

using Anthropic.SDK;
using Anthropic.SDK.Messaging;
using AIServices.Application.Interfaces;
using Microsoft.Extensions.Configuration;
using System.Runtime.CompilerServices;

namespace AIServices.Infrastructure.AI;

// این کلاس IAIService رو پیاده‌سازی می‌کنه
// Primary Constructor: IConfiguration برای خوندن API Key از appsettings.json استفاده میشه
public class ClaudeAIService(IConfiguration config) : IAIService
{
    // ساخت کلاینت Anthropic با API Key از تنظیمات
    // اگه API Key تنظیم نشده باشه، برنامه با خطا متوقف میشه (throw)
    private readonly AnthropicClient _client = new(
        config["Anthropic:ApiKey"] ?? throw new InvalidOperationException("کلید API آنتروپیک تنظیم نشده!")
    );

    // ───── متد کمکی خصوصی ──────────────────────────────────────────────────
    // این متد یه سوال ساده (یه پیام) به Claude میفرسته و جواب رو میگیره
    // فقط داخل این کلاس قابل استفاده‌ست (private)
    private async Task<string> AskAsync(string systemPrompt, string userMessage)
    {
        // پارامترهای درخواست رو آماده می‌کنیم
        var request = new MessageParameters
        {
            Model     = "claude-sonnet-4-6",      // مدل Claude که استفاده میکنیم
            MaxTokens = 2048,                      // حداکثر طول جواب (یه توکن ≈ ۴ کاراکتر)
            System    = [new SystemMessage(systemPrompt)], // دستورالعمل اولیه به AI
            Messages  = [new Message(RoleType.User, userMessage)] // پیام کاربر
        };

        // درخواست رو میفرستیم و منتظر جواب کامل می‌مونیم (بدون streaming)
        var response = await _client.Messages.GetClaudeMessageAsync(request);

        // از داخل پاسخ، بخش متنی رو پیدا می‌کنیم و برمیگردونیم
        // اگه متنی نبود، رشته خالی برمیگردونیم
        return response.Content.OfType<TextContent>().FirstOrDefault()?.Text ?? string.Empty;
    }

    // ───── استریمینگ چت ────────────────────────────────────────────────────
    // این متد برای چت زنده هست — توکن به توکن جواب میده (مثل ChatGPT)
    // [EnumeratorCancellation] = اگه CancellationToken لغو شد، foreach هم متوقف میشه
    public async IAsyncEnumerable<string> StreamChatAsync(
        IEnumerable<ChatMessage> history,
        string systemPrompt,
        [EnumeratorCancellation] CancellationToken ct = default)
    {
        // تاریخچه مکالمه رو از فرمت خودمون به فرمت Anthropic SDK تبدیل می‌کنیم
        var messages = history.Select(m => new Message(
            m.Role == "user" ? RoleType.User : RoleType.Assistant, // نقش: کاربر یا AI
            m.Content // متن پیام
        )).ToList();

        // پارامترهای درخواست streaming رو آماده می‌کنیم
        var request = new MessageParameters
        {
            Model     = "claude-sonnet-4-6",
            MaxTokens = 4096,                                       // streaming نیاز به توکن بیشتری داره
            System    = [new SystemMessage(systemPrompt)],
            Messages  = messages,
            Stream    = true                                        // حتماً باید true باشه برای streaming
        };

        // foreach ناهمزمان — هر chunk که از API بیاد، پردازش می‌کنیم
        await foreach (var chunk in _client.Messages.StreamClaudeMessageAsync(request, ct))
        {
            // از هر chunk فقط بخش متنی Delta رو می‌خوایم
            // Delta یعنی «تفاوت» — هر بار فقط کاراکترهای جدید میان
            var text = chunk.Delta?.Text;

            // اگه متن خالی نبود، به caller برگردون
            // yield return = «الان این رو بده، بعداً ادامه بده»
            if (!string.IsNullOrEmpty(text))
                yield return text;
        }
    }

    // ───── تولید محتوا ─────────────────────────────────────────────────────
    public Task<string> GenerateContentAsync(string prompt, string tone = "professional")
    {
        // System Prompt = دستورالعمل اولیه که به AI میگیم «تو کی هستی و چیکار کنی»
        var system = $"You are a professional content writer. Write in a {tone} tone. " +
                     "Respond in the same language as the user's prompt. Be creative and engaging.";

        return AskAsync(system, prompt);
    }

    // ───── طراحی لوگو ──────────────────────────────────────────────────────
    public Task<string> GenerateLogoPromptAsync(string brandName, string industry, string style)
    {
        var system = "You are a professional brand designer. Generate a detailed, creative logo " +
                     "design description and DALL-E prompt for the given brand. " +
                     "Include color palette, typography style, icon concept, and overall visual feel.";

        // پیام کاربر رو از اطلاعات جداگانه می‌سازیم
        var user = $"Brand: {brandName}\nIndustry: {industry}\nStyle preference: {style}\n\n" +
                   "Generate a complete logo design concept with visual description, color codes, " +
                   "and image generation prompt.";

        return AskAsync(system, user);
    }

    // ───── ساخت رزومه ──────────────────────────────────────────────────────
    public Task<string> GenerateResumeAsync(ResumeInputDto input)
    {
        // زبان رزومه رو تعیین می‌کنیم
        var lang = input.Language == "fa" ? "Persian (Farsi)" : "English";

        var system = $"You are an expert resume writer. Create professional, ATS-optimized " +
                     $"resumes in {lang}. Format with clear sections using markdown.";

        // مهارت‌ها رو با ویرگول به هم وصل می‌کنیم
        var skills = string.Join(", ", input.Skills);

        // تجربه‌های کاری رو به صورت لیست میسازیم
        var exp = string.Join("\n", input.Experiences.Select(e =>
            $"- {e.Role} at {e.Company} ({e.Duration}): {e.Description}"));

        // تحصیلات رو هم به صورت لیست میسازیم
        var edu = string.Join("\n", input.Educations.Select(e =>
            $"- {e.Degree} in {e.Field}, {e.University} ({e.GraduationYear})"));

        // همه اطلاعات رو توی یه متن واحد می‌ریزیم
        var user = $"Name: {input.FullName}\nTitle: {input.JobTitle}\nSummary: {input.Summary}\n" +
                   $"Skills: {skills}\n\nExperience:\n{exp}\n\nEducation:\n{edu}";

        return AskAsync(system, user);
    }

    // ───── پست اینستاگرام ──────────────────────────────────────────────────
    public Task<string> GenerateInstagramPostAsync(string topic, string hashtags, string tone)
    {
        var system = "You are a social media expert specializing in Instagram content. " +
                     "Create engaging, viral-worthy posts with emojis, compelling captions, " +
                     "and strategic hashtag placement. Match the requested tone exactly.";

        var user = $"Topic: {topic}\nTone: {tone}\nHashtags to include: {hashtags}\n\n" +
                   "Create a complete Instagram post with caption, emojis, and hashtags. " +
                   "Also suggest 3 alternative caption variations.";

        return AskAsync(system, user);
    }

    // ───── اسکریپت ویدیو ───────────────────────────────────────────────────
    public Task<string> GenerateVideoScriptAsync(string topic, int durationSeconds)
    {
        var system = "You are a professional video scriptwriter and content creator. " +
                     "Write detailed, engaging video scripts with scene descriptions, dialogue, " +
                     "and visual directions. Include hook, main content, and call-to-action.";

        var user = $"Topic: {topic}\nTarget duration: {durationSeconds} seconds\n\n" +
                   "Write a complete video script with:\n" +
                   "1. Hook (first 5 seconds)\n"          + // هوک = جمله اول که بیننده رو قلاب می‌کنه
                   "2. Main content with timestamps\n"     + // محتوای اصلی با تایم‌کد
                   "3. Scene descriptions\n"               + // توضیح هر صحنه
                   "4. Narration/dialogue\n"               + // متن گفتاری
                   "5. Call-to-action ending\n"            + // CTA = دعوت بیننده به اقدام
                   "6. Suggested B-roll shots";              // B-Roll = تصاویر پس‌زمینه و کمکی

        return AskAsync(system, user);
    }
}
