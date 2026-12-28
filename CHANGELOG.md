# Nhật ký cập nhật

***Tiếng Việt** · [English](CHANGELOG.en.md)*

Bản mới nhất ở trên cùng. Xem ngay trong app tại **Cài đặt → Cập nhật**.

## [1.0.4] - 2026-12-28
### Thêm mới
- **Gửi sticker Zalo thật.** Trên Zalo cá nhân, bot thả sticker khi khách nhờ, hoặc khi không khí đang vui như chào hỏi, cảm ơn, chúc mừng. Mỗi cuộc chat tối đa một sticker trong 3 phút. Không muốn thì ghi "không gửi sticker" vào hướng dẫn của Agent. Bạn cũng nhờ TOHA gửi được, ví dụ "gửi sticker chúc mừng cho nhóm Kinh doanh".
- **Rung chuông khi khách chờ quá lâu (mặc định tắt).** Ở trang Thống kê của Hội thoại, chọn số phút chờ, từ 5 phút đến 2 giờ. Quá giờ đó chưa ai trả lời thì chuông TOHA báo tên khách. TOHA không nhắn gì cho khách.
- **Nghe tin thoại trong nhóm (mặc định tắt).** Tick ở từng nhóm Zalo cá nhân để TOHA ghi tin thoại thành chữ. Tin thoại được gửi cho bộ nghe bạn đang dùng và có thể tính phí; bộ nghe offline thì nghe ngay trên máy.
- **Báo khoảng thời gian có thể thiếu tin nhóm.** Khi máy tắt hoặc mất mạng, đầu trang Bộ não nhóm cho biết từ mấy giờ đến mấy giờ và nhóm nào có thể thiếu tin.
- **Tự tìm kho Obsidian trên máy.** Mở khung chọn brain là thấy các kho chưa nối ở mục "Tìm thấy trên máy".
### Sửa lỗi
- **Đồ thị bộ não dễ nhìn hơn** khi di chuột vào từng điểm.
- **Khung "Bàn với Agent" không còn báo nhầm là thiếu công cụ** gửi sticker hay gửi tin. Agent đưa thẻ việc để bạn bấm chạy.

## [1.0.3] - 2026-12-27
### Thêm mới
- **Nối kho Obsidian có sẵn trên máy.** Mở khung chọn brain, bấm "Nối kho Obsidian có sẵn", rồi tick từng thư mục mà bot trả lời khách được đọc. Thư mục chưa tick thì bot khách không đọc.
- **Hồ sơ nhóm và lời dặn của bạn.** TOHA ghi nhóm dùng để làm gì, ai giữ vai trò gì, điều gì chưa rõ. Bạn gõ lời dặn cho từng nhóm, và lời bạn dặn luôn đúng hơn phần TOHA tự viết.
- **Bot hỏi chủ khi bí (mặc định tắt).** Bot chờ bạn duyệt câu trả lời rồi mới gửi.
- **Đọc tệp gửi vào nhóm (mặc định tắt).** Tick ở từng nhóm Zalo cá nhân để AI đọc cả PDF, Word, Excel, CSV. Tệp có nhắc mật khẩu, mã hay khoá thì bị bỏ qua. Tệp không đọc được sẽ có tên trong mục "Còn bỏ ngỏ" của nhóm.
- **Nhắc việc sắp tới hạn.** Việc có hạn được nhắc trước một ngày, đúng ngày, và một lần khi quá hạn. Lời nhắc vào chuông TOHA, và Telegram của bạn nếu đã nối, không nhắn vào nhóm.
### Bảo mật
- **Bot trả lời khách không còn đọc được ghi chú nhóm nội bộ** khi dùng chung một bộ não. Nên cập nhật nếu bạn có bot trả lời khách và đã bật Bộ não nhóm.
- **Che được nhiều kiểu gửi mật khẩu và mã OTP hơn.** Gồm hai người cùng gửi mã một lúc, mã nằm giữa câu, mã gửi lại sau khi gửi nhầm, và các câu như "Tổng đài gửi về tài khoản của khách … để đăng nhập".
- **Ghi chú cũ được quét lại một lần sau khi cập nhật.** Mã còn sót trong ghi chú và hàng chờ của Bộ não nhóm được che. Trang Bộ não nhóm báo số dòng đã che và chỗ bạn cần tự xem. Phần đã gửi cho AI, bản sao lưu và lịch sử Git cũ thì không rút lại được, nên hãy đổi những mật khẩu từng gửi trong nhóm.
- **Câu trả lời của bot có lộ khoá hoặc token thì bị giữ lại**, không gửi ra ngoài.
### Sửa lỗi
- **Không che nhầm số bình thường.** Giá, mã đơn, số tài khoản, số điện thoại, "mk" (mình) và "pass" (sang lại) được giữ nguyên, kể cả khi đứng cùng tin với mã OTP.
- **AI trả lời hỏng một phần thì hỏi lại một lần** và giữ phần đúng. Việc do AI bịa ra không được ghi.
- **Việc lặp lại sau khi đã xong được ghi thành việc mới.**
- **Tin sửa trên Telegram:** Hộp thư và ghi chú đổi theo nội dung mới.
- **Lời của chính bot không còn thành kiến thức của nhóm.**
- **Chuông ghi lỗi thì không còn bị coi là đã nhắc.** TOHA thử lại sau 10 phút, và Telegram không nhận cùng một lời nhắc hai lần.
- **Tệp cài đặt của Bộ não nhóm bị khoá hoặc hỏng** thì TOHA dùng bản dự phòng, không mất danh sách nhóm.
- **Hai tài khoản có nhóm trùng mã** không còn đọc nhầm nhóm của nhau khi tìm kiếm.
- **Bảng kiểm sau khi cài:** đổi nơi sao lưu thì phải sao lưu lại mới báo xong.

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
