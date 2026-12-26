# Hướng dẫn cho AI cài TOHA OS

File này viết cho AI đang chạy trên máy người dùng (Claude Code, Codex). Người dùng chỉ đưa link repo và nói "cài TOHA OS giúp tôi". Phần lớn họ không rành máy tính, nên bạn làm hết, chỉ gọi họ khi máy hiện hộp thoại cần chính tay họ bấm.

Nếu bạn không chạy được lệnh trên máy họ (ví dụ đang ở trang chat trên web), nói rõ điều đó và mời họ mở Claude Code hoặc Codex trên máy.

## Cách nói chuyện

- Nói tiếng Việt đơn giản, câu ngắn. Đừng bắt người dùng gõ lệnh.
- Trước khi cài, nói một câu: sẽ cài Git, Python, Node.js, bốn công cụ AI (Claude Code, Codex, Antigravity, Grok) và TOHA OS vào thư mục `TohaOS`, mất khoảng vài phút đến vài chục phút tuỳ mạng, và TOHA OS sẽ tự chạy khi mở máy.
- Không hỏi, không in và không chép lại mật khẩu, mã đăng nhập hay khoá API. Người dùng tự nhập trên trang TOHA OS.

## Bước 1. Kiểm tra máy

Mac:

```bash
uname -sm; sw_vers -productVersion; df -h "$HOME" | tail -1; ls -d "$HOME/TohaOS" 2>/dev/null; lsof -nP -iTCP:7777 -sTCP:LISTEN
```

Windows (PowerShell):

```powershell
[Environment]::OSVersion.Version; Get-PSDrive C | Select-Object Free; Test-Path "$env:USERPROFILE\TohaOS"; Get-NetTCPConnection -LocalPort 7777 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Get-Process -Id $_.OwningProcess }
```

- Đã có thư mục `TohaOS`: máy đã cài, hoặc lần cài trước bị dở. Hỏi app bằng lệnh ở Bước 3: có trả lời là đã cài và đang chạy, chỉ cần mở lên cho người dùng, không cài lại. Không trả lời thì làm Bước 2 để cài nốt và bật lên. Không xoá, không cài đè. Dữ liệu của người dùng nằm trong đó. Chạy lại lệnh ở Bước 2 là an toàn, các bước đã xong sẽ được bỏ qua.
- Cổng 7777 đang có chương trình khác không phải TOHA OS: dừng lại, nói tên chương trình cho người dùng và hỏi. Trên Windows bộ cài sẽ tắt chương trình đang giữ cổng này mà không hỏi, nên chưa được người dùng đồng ý thì chưa chạy Bước 2.
- Ổ đĩa còn dưới 5 GB: nói người dùng dọn bớt trước.

## Bước 2. Cài

Việc cài cần mạng Internet và quyền ghi vào thư mục người dùng. Nếu bạn đang chạy trong chế độ giới hạn quyền, hãy xin người dùng cho phép một lần, giải thích ngắn vì sao.

Lệnh có thể chạy lâu hơn giới hạn thời gian của bạn. Chạy nền, ghi nhật ký ra file, rồi xem nhật ký cho đến khi xong. Đừng chạy hai lần cùng lúc.

Mac:

```bash
curl -fsSL https://raw.githubusercontent.com/toha-group/toha-os/main/packaging/macos/bootstrap.sh -o "$TMPDIR/toha-cai-dat.sh" && nohup bash "$TMPDIR/toha-cai-dat.sh" < /dev/null > "$HOME/toha-cai-dat.log" 2>&1 &
```

Windows (PowerShell):

```powershell
Invoke-WebRequest https://raw.githubusercontent.com/toha-group/toha-os/main/packaging/windows/bootstrap.ps1 -OutFile "$env:TEMP\toha-cai-dat.ps1" -UseBasicParsing
Start-Process powershell -WindowStyle Hidden -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$env:TEMP\toha-cai-dat.ps1`" -NoPause -LogFile `"$env:USERPROFILE\toha-cai-dat.log`""
```

Trong lúc chờ, báo trước cho người dùng:

- Mac: nếu hiện hộp thoại "Command Line Tools", bấm **Install (Cài đặt)** rồi **Agree (Đồng ý)**. Phần này có thể mất 5 đến 45 phút.
- Windows: nếu hiện bảng hỏi quyền, bấm **Yes (Có)**.

Nhật ký có dòng `Xong.` là bộ cài đã chạy hết. Có dòng `[LOI]` thì xem mục "Khi bị lỗi". Không thấy dòng nào mà nhật ký đã ngừng thêm chữ thì xem 40 dòng cuối, rồi làm Bước 3. Bước 3 mới cho biết app chạy được hay chưa.

Windows cần thêm một lệnh để bật (Mac tự bật):

```powershell
Start-Process "$env:USERPROFILE\TohaOS\TOHA OS.bat"
```

Máy chủ Linux: `git clone https://github.com/toha-group/toha-os.git toha-os && cd toha-os && chmod +x install.sh && ./install.sh`. Lệnh này cần chính người dùng chạy trong Terminal vì nó hỏi mật khẩu quản trị.

## Bước 3. Tự kiểm tra trước khi báo xong

```bash
curl -s http://localhost:7777/auth/status
```

(Windows: `curl.exe -s http://localhost:7777/auth/status`.) Chờ tối đa hai phút sau khi cài xong, rồi đọc câu trả lời:

| Trả về | Nghĩa là |
|---|---|
| Có `"needs_setup":true` | Cài xong, chưa đặt tài khoản. Sang Bước 4 |
| Có `"needs_setup":false` | App đang chạy và đã có tài khoản từ trước. Mở lên cho người dùng tự đăng nhập, bỏ qua phần tạo tài khoản ở Bước 4 |
| Trả lời khác, không có `needs_setup` | Chương trình khác đang giữ cổng 7777. Nói tên chương trình đó và hỏi người dùng |
| Không trả lời | App chưa chạy, chưa được nói là đã cài xong. Xem mục "Khi bị lỗi" |

Đừng dùng `/version` để kiểm tra: máy đã có tài khoản thì địa chỉ đó đòi đăng nhập.

## Bước 4. Chỉ người dùng làm tiếp

Mở http://localhost:7777 giúp họ, rồi nói:

1. **Cá nhân hoá (Personalize):** Tiếng Việt đã được chọn sẵn (có thể đổi sang English nếu muốn), điền tên muốn TOHA gọi mình.
2. **Tài khoản (Account):** đặt tên đăng nhập và mật khẩu. Ghi lại ở chỗ an toàn.
3. **Kết nối AI (Connect AI):** đăng nhập một AI đang dùng, Claude hoặc ChatGPT. Chưa có thì bỏ qua, nối sau ở trang **Models**.
4. Muốn nối Zalo thì vào trang **Ứng dụng**, kết nối Zalo và quét mã QR. Nên dùng một tài khoản Zalo phụ, vì đây là cách nối không chính thức và tài khoản có thể bị Zalo hạn chế.
5. Vào mục **Bộ não nhóm** (trong nhóm **Bộ não**), xem bốn bước sau khi cài và bật nhóm Zalo hoặc Telegram muốn ghi vào Obsidian. Nhóm Zalo chỉ hiện ở đây sau khi đã tích ở trang **Chatbot** và có tin mới.
6. Nên bật sao lưu bộ não lên GitHub riêng tư (trang **Tự học**, phần Đồng bộ brain với GitHub) vì toàn bộ ghi chú nằm trên máy của bạn.
7. Lần sau mở máy, TOHA OS tự chạy. Mở lại bằng địa chỉ http://localhost:7777.

## Khi bị lỗi

Đọc 40 dòng cuối của `toha-cai-dat.log` trong thư mục người dùng, sửa nguyên nhân, chạy lại Bước 2.

| Dấu hiệu | Cách xử lý |
|---|---|
| Không tải được mã nguồn | Kiểm tra mạng, thử lại. Báo 404 nghĩa là link repo sai hoặc repo chưa công khai |
| Mac báo chưa có Git | Người dùng chưa bấm Install. Chạy `xcode-select --install`, nhờ họ bấm |
| Chưa cài được Python | Mời người dùng tải Python 3.12 ở python.org, cài xong chạy lại |
| Thiếu một trong bốn công cụ AI | Không chặn việc dùng. TOHA OS chỉ cần một AI. Cài thêm sau thì khởi động lại TOHA |
| Máy công ty chặn cài phần mềm | Dừng lại, nói người dùng liên hệ người quản lý máy |

Không tắt phần mềm diệt virus, tường lửa hay tính năng bảo mật để cài cho được. Không xoá thư mục `TohaOS` khi người dùng chưa đồng ý rõ ràng.

## Gỡ tự khởi động

Mac: `~/TohaOS/bin/toha-autostart.sh uninstall`. Windows: `toha-autostart.bat uninstall` trong thư mục `TohaOS`. Dữ liệu vẫn còn nguyên trong thư mục.
