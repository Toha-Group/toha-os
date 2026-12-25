# TOHA OS

[English](../../../README.md) · **Tiếng Việt**

Trợ lý AI tự chạy trên máy của bạn, đổi được bộ não: Claude, ChatGPT, Gemini, Grok hoặc model chạy ngay trên máy. Trí nhớ và tài liệu nằm trong một thư mục Markdown mở được bằng Obsidian. Zalo và Telegram là các kênh nối vào cùng một hệ thống.

## Cài đặt

**Cách dễ nhất: để AI cài hộ.** Mở Claude Code hoặc Codex trên máy, gửi link repo này và nói:

> cài TOHA OS giúp tôi

AI sẽ cài mọi thứ còn thiếu rồi mở TOHA OS lên. Bạn chỉ bấm đồng ý khi máy hỏi quyền.

**Dành cho AI:** đọc và làm đúng theo [CAI-DAT-CHO-AI.md](../../../CAI-DAT-CHO-AI.md) trước khi chạy lệnh nào.

**Tự cài bằng tay**, khi máy đã có Git và đã tải repo về:

| Máy | Lệnh |
|---|---|
| Windows | `powershell -ExecutionPolicy Bypass -File install.ps1` |
| Mac, Linux | `chmod +x install.sh && ./install.sh` |

Cài xong, mở http://localhost:7777, chọn ngôn ngữ, đặt mật khẩu quản trị, rồi đăng nhập một AI ở trang **Models**.

- Mở như một ứng dụng trên Windows: bấm đúp `TOHA OS.bat`. Bật hoặc tắt tự khởi động: `toha-autostart.bat install` / `toha-autostart.bat uninstall`.
- Cài thêm một công cụ AI khi TOHA đang chạy thì cần khởi động lại TOHA để nó nhận ra.
- Mọi cấu hình: [16-cau-hinh-env](../../16-cau-hinh-env.md). Gặp trục trặc: [17-khac-phuc-su-co](../../17-khac-phuc-su-co.md).

## TOHA là gì?

TOHA OS không chỉ trả lời. Nó đọc và ghi file, gọi công cụ, chạy việc nền, đặt lịch và nhắc hẹn, rồi ghi lại những gì học được vào bộ não của bạn.

Nguyên tắc: **năng lực nằm ở TOHA, không nằm ở model.** Đổi bộ não thì trí nhớ, kỹ năng và kết nối vẫn còn nguyên. Hiện có 15 nhà cung cấp để chọn ở trang **Models**. Khác biệt duy nhất là các công cụ dòng lệnh như Claude Code và Codex chạy thêm được lệnh trên máy.

Các trang trong app nằm ở thanh bên trái, chia thành **5 nhóm**.

## Lưu ý trước khi dùng

- TOHA OS có quyền đọc, ghi file và chạy lệnh trên máy cài nó. Hãy đặt mật khẩu mạnh, và chỉ mở ra Internet khi đã bật xác thực hai lớp.
- Gói cá nhân của các hãng AI thường dành cho việc dùng thông thường. Chạy nền liên tục hoặc nhiều người dùng chung một tài khoản có thể khiến tài khoản bị khoá. Việc chạy nền nên dùng khoá API.
- Kết nối Zalo cá nhân là cách không chính thức. Nên dùng tài khoản phụ.

## Tài liệu và giấy phép

Tài liệu đầy đủ: [docs](../../README.md). Bộ cài làm gì trên máy: [Code signing policy](../../code-signing-policy.md) · [Privacy policy](../../../PRIVACY.md) (tiếng Anh). Mã nguồn theo giấy phép [MIT](../../../LICENSE), ghi công ở [NOTICE.md](../../../NOTICE.md).
