# Nhật ký cập nhật

***Tiếng Việt** · [English](CHANGELOG.en.md)*

Bản mới nhất ở trên cùng. Xem ngay trong app tại **Cài đặt → Cập nhật**.

## [1.0.2] - 2026-12-26
### Bảo mật
- **Mật khẩu và mã OTP gửi tách thành nhiều tin cũng được che.** Ở bản 1.0.1, nhắn "OTP" rồi gửi mã ở tin sau thì mã vẫn lọt vào ghi chú. Nay che thêm các kiểu như `access_token`, `client_secret`, `DB_PASSWORD`. Nên cập nhật nếu bạn đã bật Bộ não nhóm.
- **Tin thu hồi trên Zalo cũng mất khỏi ghi chú và Hộp thư.** Nội dung bị xoá khỏi tin gốc, ghi chú, việc cần làm, phần trích dẫn và Hộp thư của nhóm đang bật Bộ não nhóm. Phần đã gửi cho AI và lịch sử sao lưu cũ thì không rút lại được.
- **Bộ não nhóm chỉ nhận nhóm.** Không bật được cho chat riêng, và chat riêng lỡ bật từ trước thì không còn được đọc.
### Sửa lỗi
- **AI trả lời hỏng thì tin không bị coi là đã xong.** Tin được giữ lại, trang Bộ não nhóm hiện số tin và lý do. Bấm "Chưng cất ngay" để thử lại.
- **Bảng kiểm sau khi cài chỉ báo xong khi chạy được thật.** Bộ não nhóm phải đang bật và có thư mục não, sao lưu phải có lần gần nhất thành công.
- **Trang Bộ não nhóm theo đúng nền sáng hoặc tối của app.**
- **Hướng dẫn cài cho Claude Code và Codex nhận ra máy đã có tài khoản TOHA**, không còn bảo tạo lại.

## [1.0.1] - 2026-12-26
### Thêm mới
- **Bộ não nhóm.** Bật nhóm Zalo hoặc Telegram nào thì tin của nhóm đó được ghi vào Obsidian và AI rút ra việc cần làm, quyết định, kiến thức, khách hàng, có dẫn về tin gốc. Mỗi nhóm chỉ hỏi được ghi chú của chính nhóm đó. Tin thu hồi trên Zalo thì nội dung cũng bị xoá khỏi phần tin gốc.
- **Các bước sau khi cài.** Trang Bộ não nhóm cho biết đã nối AI, nối Zalo, bật nhóm và bật sao lưu hay chưa, kiểm theo tình trạng thật trên máy.
### Bảo mật
- **Mỗi nhóm chỉ đọc được ghi chú của chính nhóm đó.** Ở bản 1.0.0, người trong một nhóm có thể hỏi ra ghi chú của nhóm khác. Nên cập nhật nếu bạn đã bật Bộ não nhóm.
- **Tên nhóm lạ không còn chạy được mã trong trang Bộ não nhóm.** Mọi tên hiện ra dưới dạng chữ thường.
- **Che thêm nhiều kiểu viết mật khẩu và mã OTP** trước khi gửi tin cho AI.
### Sửa lỗi
- **Bộ não nhóm hiện đủ nhóm và gọi được AI.** Ở bản 1.0.0 danh sách nhóm luôn trống.
- **AI mất đăng nhập hoặc hết hạn mức thì tin nhắn chờ**, không bị bỏ qua. TOHA thử lại thưa dần thay vì gọi liên tục.
- **Bảng kiểm sau khi cài báo đúng.** Máy mới cài không còn hiện là đã nối AI, và Zalo hết phiên đăng nhập thì hiện là chưa xong.
- **Nút Đặt lại linh vật trả về màu xanh TOHA.**

## [1.0.0] - 2026-12-25
### Thêm mới
- **Bản TOHA OS đầu tiên.** Tên, tài liệu và bộ cài mang thương hiệu TOHA.
- **Cài bằng một câu nói.** Đưa link repo cho Claude Code hoặc Codex rồi nói "cài TOHA OS giúp tôi".
- **Zalo dùng được ngay sau khi quét QR.** Chương trình Zalo và các công cụ mở rộng (gửi ảnh, file, tag người, ghi chú, nhắc hẹn, poll, đọc ảnh, kết bạn) đi sẵn trong app, không phải tải hay cài thêm. Chưa đấu Zalo thì chúng tự ẩn.
- **Chọn nhóm Zalo được lưu.** Tích nhóm nào thì TOHA chỉ lưu tin của nhóm đó; nhóm khác và chat riêng không lưu. Chưa tích nhóm nào thì chưa lưu gì. Tài khoản có bot trực là ngoại lệ: bot cần đọc mọi cuộc chat để trả lời.
### Thay đổi
- **Tắt Ghi hội thoại là tắt hẳn.** Tiến trình Zalo của tài khoản đó đóng lại, tin gửi trong lúc tắt không được lấy về sau.
- **Mã QR đăng nhập Zalo chỉ xem được trên chính máy chạy TOHA**, máy khác cùng mạng không mở được.
- **TOHA OS không đếm lượt cài.** Máy không tự gửi thông tin nào về việc bạn đang dùng TOHA.
- **Không còn nút mua gói và lời mời tặng sao.**
- **Tạm ẩn TOHA Store khỏi menu** cho tới khi có kho riêng. Vẫn cài được plugin hoặc gói từ tệp .zip ở trang Công cụ.
### Sửa lỗi
- **Thẻ Auto trong Cài đặt không còn hiện mã lạ** ngay sau khi mở trang.
- **Nhận giọng nói không còn sửa nhầm "tòa nhà", "toa thuốc" hay tên "Thoa" thành TOHA.** Gọi "tô ha ơi" vẫn được hiểu là gọi TOHA.
