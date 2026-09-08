// این فایل Controller چت زنده با AI هست
// از تکنیک SSE (Server-Sent Events) استفاده می‌کنه
//
// SSE چیه؟ معمولاً HTTP اینطوریه: کاربر درخواست میده → سرور جواب میده → تموم
// ولی SSE اینطوریه: کاربر درخواست میده → سرور شروع می‌کنه به فرستادن داده
//                   → هر بار که داده جدید داریم میفرستیم → تا وقتی تموم بشه
// این دقیقاً همون چیزیه که ChatGPT انجام میده (کلمه به کلمه میاد)

using AIServices.Application.Interfaces;
using Microsoft.AspNetCore.Mvc;
using System.Text;
using System.Text.Json;

namespace AIServices.Web.Controllers;

// Primary Constructor: IAIService از طریق DI تزریق میشه
public class ChatController(IAIService aiService) : Controller
{
    // دستورالعمل اولیه‌ای که به Claude میدیم — «تو کی هستی»
    // const یعنی این مقدار هیچوقت عوض نمیشه
    private const string DefaultSystem =
        "تو یک دستیار هوش مصنوعی حرفه‌ای و دوستانه هستی. " +
        "به زبانی که کاربر باهات صحبت می‌کنه جواب بده (فارسی یا انگلیسی). " +
        "جواب‌هات رو کوتاه، دقیق و مفید نگه دار. " +
        "از markdown برای فرمت‌بندی استفاده کن.";

    // GET /Chat — صفحه چت رو نشون بده
    public IActionResult Index() => View();

    // POST /chat/stream — endpoint اصلی استریمینگ
    // این متد IActionResult برنمیگردونه چون مستقیم روی Response می‌نویسه
    [HttpPost("/chat/stream")]
    public async Task Stream([FromBody] ChatStreamRequest req, CancellationToken ct)
    {
        // به مرورگر بگو این یه جریان SSE هست، نه یه پاسخ معمولی
        Response.Headers.Append("Content-Type", "text/event-stream");
        // بگو cache نکنه — هر بار باید data تازه باشه
        Response.Headers.Append("Cache-Control", "no-cache");
        // به nginx و proxy‌ها بگو buffer نکنن — بلافاصله بفرستن
        Response.Headers.Append("X-Accel-Buffering", "no");

        // اگه کاربر system prompt سفارشی نداد، از پیش‌فرض استفاده کن
        var system = string.IsNullOrWhiteSpace(req.System) ? DefaultSystem : req.System;

        try
        {
            // IAsyncEnumerable = یه دنباله که آیتم‌هاش یکی یکی و async میان
            // هر token که از Claude بیاد، بلافاصله به مرورگر میفرستیم
            await foreach (var token in aiService.StreamChatAsync(req.Messages, system, ct))
            {
                // فرمت SSE: هر پیام باید با "data: " شروع بشه و با "\n\n" تموم بشه
                var json = JsonSerializer.Serialize(new { token }); // {"token":"سلام"}
                var line = $"data: {json}\n\n";

                // بنویس روی Response stream
                await Response.WriteAsync(line, Encoding.UTF8, ct);

                // مطمئن شو بلافاصله فرستاده شد (buffer رو خالی کن)
                await Response.Body.FlushAsync(ct);
            }

            // یه پیام خاص بفرست که بگه «تموم شد»
            // جاوااسکریپت منتظر این [DONE] هست تا بفهمه streaming تموم شده
            await Response.WriteAsync("data: [DONE]\n\n", ct);
            await Response.Body.FlushAsync(ct);
        }
        catch (OperationCanceledException)
        {
            // اگه کاربر دکمه Stop رو زد یا مرورگر رو بست، این exception میاد
            // نیازی به کار خاصی نیست — فقط بدون خطا تموم میشه
        }
        catch (Exception ex)
        {
            // هر خطای دیگه‌ای: پیام خطا رو به مرورگر بفرست
            var err = JsonSerializer.Serialize(new { error = ex.Message });
            await Response.WriteAsync($"data: {err}\n\n", ct);
            await Response.Body.FlushAsync(ct);
        }
    }
}

// این record ساختار body درخواست POST رو تعریف می‌کنه
// record = کلاس سبک که فقط برای نگه داشتن داده‌ست (مثل DTO)
// [FromBody] در Controller میگه این رو از JSON body بخون
public record ChatStreamRequest(
    List<ChatMessage> Messages, // تاریخچه مکالمه — همه پیام‌های قبلی
    string? System = null       // دستورالعمل سفارشی — اختیاریه
);
