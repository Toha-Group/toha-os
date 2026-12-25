# toha-zalo

Chương trình nói chuyện với Zalo cá nhân (đăng nhập QR, đọc và gửi tin, nhóm, bạn bè), kèm máy chủ MCP cho trợ lý. TOHA OS chạy
thẳng tệp `toha-zalo.mjs`: máy cài TOHA chỉ cần Node.js 20 trở lên, không tải thêm gói nào.

The Zalo personal-account CLI and MCP server TOHA OS runs. `toha-zalo.mjs` is self-contained: Node.js 20+ is all it needs.

| Tệp | Là gì |
|---|---|
| `toha-zalo.mjs` | Bản đóng gói mà TOHA chạy: `src/` cùng mọi thư viện. Tệp sinh ra, đừng sửa tay |
| `src/`, `package.json`, `package-lock.json` | Mã nguồn và số bản thư viện đã khoá |
| `BUILD.json` | Số bản và mã băm, `tests/python/test_zalo_bundled.py` dùng để báo khi quên đóng gói lại |
| `LICENSE` | Giấy phép MIT và dòng bản quyền gốc của phần mã này |
| `THIRD-PARTY-LICENSES.txt` | Giấy phép của các thư viện nằm trong bản đóng gói |
| `DISCLAIMER.md` | Zalo không hỗ trợ cách kết nối này, tài khoản có thể bị hạn chế hoặc khoá |

Đóng gói lại sau khi sửa `src/` hoặc đổi bản thư viện:

```bash
npm ci --ignore-scripts
npm test
npm run build
```

So với bản gốc: đổi tên, ghi thẳng số bản vào tệp gộp, và tắt việc hỏi npm xem thư viện Zalo có bản mới ở mỗi lần đăng nhập.
