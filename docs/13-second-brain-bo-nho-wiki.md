# Second Brain: bộ nhớ, Wiki, INGEST

***Tiếng Việt** · [English](en/13-second-brain.md)*

Second Brain là "bộ não ngoài" của TOHA: một thư mục chứa các ghi chú Markdown mà TOHA đọc, tích luỹ và nhớ lâu dài. Nhờ nó, TOHA không chỉ trả lời câu hỏi trong lúc chat mà còn nhớ về bạn, về việc kinh doanh của bạn, và ngày càng hiểu bạn hơn theo thời gian.

Trang này hướng dẫn: hiểu Second Brain gồm những gì, cách tạo và chọn nhiều "não" khác nhau, cách để TOHA nhớ (bộ nhớ dài hạn), và cách "tiêu hoá" tài liệu (INGEST) để biến file thô thành tri thức dùng lại được.

## Tính năng này là gì

Một Second Brain (gọi tắt là "brain" hay "vault") là một thư mục trên máy/VPS gồm các nhóm con:

| Lớp | Thư mục | Vai trò |
|---|---|---|
| Sources | `sources/` | Ghi chú thô: bài viết, ảnh chụp, file bạn thả vào. Đây là "bản gốc". |
| Wiki | `wiki/` | Tri thức đã chưng cất: khái niệm, framework, quy trình, có liên kết chéo `[[...]]`. |
| Memory | `memory/` | Bộ nhớ sống: những gì TOHA nhớ về bạn và doanh nghiệp. |
| Agents / Workflows | `agents/`, `workflows/` | Lớp vận hành (xem [Agents & Workflows](07-agents-va-workflows.md)). |
| Skills | `skills/` | Bản chuẩn của kỹ năng, mỗi skill một thư mục `skills/<slug>/SKILL.md`. TOHA tự mirror sang `.claude/skills` cho Claude Code nạp native (xem [Skills](06-skills.md)). |
| Tầng vận hành | `TOHA/` | Thứ do chat sinh ra: việc lặp `TOHA/loops/<slug>.md`, luật từng cuộc chat Zalo `TOHA/zalo/<slug>.md`, nhắc hẹn `TOHA/reminders.json`, và chỉ mục năng lực `TOHA/index.md` (tự sinh từ file, đừng sửa tay). |
| Sổ bullet journal | `00 - Dashboard/`, `01 - Daily Log/`, `02 - Weekly Log/`... | Nơi ghi chép và task hằng ngày; khối Dataview kéo dữ liệu từ đây (xem [Task & Dataview trong note](19-task-va-dataview.md)). |
| Vùng cache | `attachments/`, `inbox/` | Ảnh và file đính kèm; `inbox/telegram/` là nơi file gửi qua Telegram rơi xuống. **Hai thư mục này là cache, tự hết hạn** - đọc mục riêng bên dưới trước khi để tài liệu quý ở đây. |

Ba lớp cốt lõi của "second brain" theo đúng nghĩa là **Sources + Wiki + Memory**:

- **Sources** là nơi chứa nguyên liệu thô, chưa xử lý.
- **Wiki** là tri thức đã tinh lọc, nối với nhau thành mạng, chính là thứ TOHA vẽ ra trong [Đồ thị tri thức](03-do-thi-tri-thuc.md).
- **Memory** là bộ nhớ dài hạn giúp TOHA "nhớ bạn".

Nguyên lý vận hành: **Sources -> (INGEST) -> Wiki**. Tri thức được tích luỹ dần, làm dày bộ não, không phải mỗi lần hỏi lại đi tìm từ đầu.

## Brain nằm ở đâu trên đĩa

Mọi brain nằm chung trong một thư mục cha tên `brains/`, mỗi thư mục con là một brain. Bản chạy trên máy thì đó là `brains/` ngay trong thư mục TOHA; bản Docker/VPS mặc định là `/brains` (mount riêng để sao lưu được). Đổi chỗ bằng biến môi trường `BRAINS_DIR`, xem [Cấu hình .env](16-cau-hinh-env.md).

Brain khởi đầu tên **Brain Default**, nằm ở `brains/Brain Default`.

Biến `BRAIN_PATH` chỉ còn là biến cũ từ thời TOHA có một brain duy nhất, giữ lại để chuyển dữ liệu sang cấu trúc mới. Đừng dùng nó để trỏ brain đang làm việc.

## Mở ở đâu trong TOHA

Second Brain không nằm gọn trong một trang riêng mà rải ở vài chỗ trên dashboard (cổng mặc định `7777`). Rail điều hướng bên trái gom các trang thành nhóm, phải mở nhóm mới thấy mục con:

1. **Thanh trên cùng, góc trái**: ô chọn brain cùng 3 nút nhỏ ➕ 🗑 📁. Đây là nơi tạo, chọn, xoá brain.
2. **Khung chat** (màn **TOHA** hoặc trang **Trò chuyện**, nhóm **Trợ lý**): nơi thả file để INGEST và ra lệnh "nhớ điều này".
3. **Trang Tự học** (nhóm **Bộ não**): số ký ức đã học, nút học ngay, Curator dọn dẹp, và khối đồng bộ brain lên GitHub. Xem [Tự học](22-tu-hoc.md).
4. **Trang Tệp tin** (nhóm **Bộ não**): duyệt, sửa, tải lên/tải về mọi file trong brain. Xem [Quản lý tệp tin](05-quan-ly-tep-tin.md).
5. **Trang Việc định kỳ** (nhóm **Làm việc**): đặt việc lặp để TOHA tự tiêu hoá nguồn theo lịch. Xem [Việc định kỳ & Nhắc hẹn](08-viec-dinh-ky.md).
6. **Trang Cài đặt** (nhóm **Hệ thống**): nhóm **Giao diện & Brain**, mục **Cấu trúc brain**, để chuẩn hoá thư mục.

## Đa-brain: nhiều bộ não trong một TOHA

Bạn có thể nuôi nhiều brain tách biệt, ví dụ một brain cho công việc kinh doanh, một brain cho học tập cá nhân. Mỗi brain là một second brain độc lập: sources, wiki, bộ nhớ, skills, agents đều riêng.

Ô chọn brain nằm ở góc trái thanh trên cùng. Bên cạnh nó có 3 nút:

| Nút | Nhãn (di chuột để xem) | Việc nó làm |
|---|---|---|
| ➕ | Tạo brain mới trong thư mục brains | Tạo một second brain mới |
| 🗑 | Xoá brain đang chọn (xác nhận gõ đúng tên) | Đưa brain đang chọn vào thùng rác (giữ 30 ngày) |
| 📁 | Chọn brain từ folder ngoài bất kỳ | Trỏ tới một thư mục ghi chú `.md` sẵn có trên máy |

Brain khởi đầu tên **Brain Default**, không xoá được (đây là "não gốc").

### Chọn brain đang làm việc

1. Bấm vào ô chọn brain ở góc trái thanh trên.
2. Chọn tên brain muốn dùng. Mỗi dòng hiện tên brain và số ghi chú bên dưới (số note `.md` TOHA đếm được). Nếu số đó chạm trần đếm (5000) sẽ có thêm dấu `+`, nghĩa là "ít nhất ngần này" chứ không phải tổng thật. Trên máy tính danh sách thả xuống dưới nút, trên điện thoại nó trượt lên từ đáy màn hình; nhiều brain thì có ô tìm.
3. Toàn bộ TOHA (chat, đồ thị, bộ nhớ, agents) lập tức chuyển sang brain đó. Không cần tải lại trang.

### Sắp thứ tự brain

1. Mở ô chọn brain, bấm **Sắp xếp**.
2. Kéo tay nắm (biểu tượng mũi tên hai chiều) ở đầu dòng, hoặc bấm mũi tên lên / xuống ở cuối dòng.
3. Bấm **Xong**. Thứ tự lưu trên máy chủ TOHA nên điện thoại và máy tính đều thấy giống nhau.

Chưa sắp lần nào thì brain xếp theo tên hiển thị, số đọc theo giá trị: "2-..." đứng trước "10-...". Brain mới tạo sau khi đã sắp sẽ đứng cuối danh sách.

### Các bộ não kín với nhau

Mỗi bộ não là một góc riêng. Cộng sự, chatbot và việc chạy nền của bộ não nào chỉ đọc và sửa được bộ não đó, kể cả khi chạy ở Toàn quyền. Không cần bật gì, mặc định đã kín.

Muốn cộng sự ở bộ não khác đọc được một bộ não:

1. Bấm vào tên bộ não ở góc trái thanh trên cùng.
2. Bấm cây bút ở hàng của bộ não muốn mở.
3. Tích **Cho cộng sự ở bộ não khác đọc**. Có hiệu lực ngay, không cần Lưu. Bỏ tích là kín lại.

Mở ra thì cộng sự nơi khác chỉ **đọc** được, không sửa được. Hàng của bộ não đó hiện dòng **Cho đọc chung**. Ô tích này là của riêng máy đang chạy TOHA, không đi theo bản sao lưu GitHub: nhiều máy thì tích ở từng máy.

| Ai | Đọc được bộ não nào |
|---|---|
| Cộng sự, quy trình, Nhóm, chatbot | Bộ não của nó, và bộ não bạn đã cho đọc chung |
| Lịch nhắc, việc lặp, Kanban, webhook | Bộ não của việc đó, và bộ não bạn đã cho đọc chung |
| Bộ não con | Thêm bộ não chính của nó, chỉ đọc |
| Bạn chat trực tiếp với TOHA | Mọi bộ não |

Các **kết nối** (Gmail, Facebook, CRM...) vẫn dùng chung cho mọi bộ não như trước, phần này chỉ nói về tệp, ghi nhớ và lịch sử chat.

**Chặn chắc tới đâu.** Chạy bằng Docker trên Linux (kernel 5.13 trở lên, Docker 23 trở lên) thì hệ điều hành tự từ chối, viết lệnh kiểu gì cũng không mở được. Máy Windows, macOS, hoặc Linux cài thẳng với bộ não nằm trong thư mục người dùng thì TOHA chặn ở công cụ đọc tệp và lệnh máy của Claude Code và các model dùng API key; còn Codex, Grok Build và Antigravity mới chỉ được dặn, và bảng chọn bộ não ghi rõ điều đó. Cũng trên các máy này, lệnh máy ghi vào một bộ não đang cho đọc chung thì chưa bị chặn. Kernel cũ hơn 5.19 thì vẫn chặn, chỉ khác là cộng sự không chuyển thẳng tệp từ thư mục này sang thư mục khác bằng `git mv` được, phải chép rồi xoá.

Còn vài chỗ chưa tách theo bộ não vì công cụ AI cần dùng: tệp bạn vừa gửi vào khung chat, kết quả dài của lệnh máy, lời dặn của lượt đang chạy, tệp do Việc nền làm ra, và nhật ký riêng của Claude Code, Codex... trong thư mục người dùng của máy. Plugin tự viết trong một bộ não là mã chạy trong chính TOHA nên cũng không bị giới hạn.

**Script đọc hội thoại khách.** Hội thoại của mọi bộ não nằm chung một kho, nên kho đó cũng đóng. Script Python của một bộ não mở kho này theo đúng đường dẫn cũ thì nhận một bản chỉ có hội thoại của bộ não mình, luôn mới và chỉ đọc được, không phải sửa gì trong script. Chatbot trả lời khách thì không có bản này, trừ bot để mức Toàn quyền.

Biến `TOHA_BRAIN_WALL` trong [Cấu hình .env](16-cau-hinh-env.md) tắt được phần này.

### Tạo brain mới

1. Bấm nút ➕ ở cạnh ô chọn brain.
2. Nhập tên vào ô hiện ra (dòng hỏi là "Tên brain mới:"), rồi xác nhận.
3. TOHA tạo một thư mục con mới trong `brains/` kèm sẵn cấu trúc chuẩn (sources, agents, workflows, memory, skills, wiki, attachments và bộ sổ bullet journal) rồi chọn ngay brain vừa tạo.

Tên brain sẽ bị bỏ các ký tự đặc biệt (`: * ? " < > |`), bỏ dấu chấm ở hai đầu, và cắt còn tối đa 60 ký tự cho an toàn.

### Chọn một thư mục ghi chú sẵn có (folder ngoài)

Nếu bạn đã có sẵn một kho ghi chú `.md` ở đâu đó trên máy (ví dụ vault Obsidian):

1. Bấm nút 📁.
2. Chọn đúng thư mục chứa các file `.md`.
3. TOHA dùng thư mục đó làm brain. Lưu ý: folder ngoài chỉ được "trỏ tới", nút 🗑 sẽ không xoá nó khỏi ổ đĩa (chỉ bỏ khỏi danh sách).

Danh sách folder ngoài được TOHA tự dọn: entry nào trùng đường dẫn với một brain thật, hoặc trỏ tới thư mục đã bị xoá khỏi ổ đĩa, sẽ tự biến khỏi menu. Trường hợp không kiểm chứng được (server chớp lỗi) thì entry được giữ nguyên, không xoá nhầm.

### Nối kho Obsidian trên máy

Cách này tiện hơn nút 📁 khi kho của bạn đã mở trong Obsidian trên chính máy chạy TOHA.

1. Mở khung chọn brain. TOHA tự tìm các kho Obsidian đang biết và hiện kho chưa nối ở mục **Tìm thấy trên máy**. Muốn xem cả kho đã nối thì bấm **Nối kho Obsidian có sẵn**.
2. Bấm vào kho, tick những **thư mục bot trả lời khách được đọc**. Không tick gì thì bot khách không đọc được gì.
3. Bấm **Nối kho**.

Kho nằm nguyên chỗ cũ, TOHA không cài thêm gì và không sắp xếp lại. Nhóm chat ghi vào kho này nằm riêng trong thư mục `Bộ não nhóm TOHA`. Bấm **Ngắt nối** thì chỉ gỡ mối nối, file trong kho giữ nguyên.

Cần biết trước:

- Tick chỉ chặn bot trả lời khách. Bot ở mức **Toàn quyền** và chính bạn khi trò chuyện vẫn đọc được cả kho.
- Kho đã nối **không** đi theo sao lưu GitHub của TOHA. Hãy sao lưu kho theo cách bạn đang làm.
- Kho có Git riêng thì ghi chú nhóm chat sẽ đi theo nơi Git đó đẩy lên.
- **TOHA chạy trong Docker** không nhìn thấy ổ đĩa của máy ngoài, nên không tự tìm được. Trong tệp compose, gắn thư mục kho vào container theo **đúng đường dẫn thật** của nó, và gắn tệp `obsidian.json` của máy vào `/home/toha/.var/app/md.obsidian.Obsidian/config/obsidian/obsidian.json`. Thêm `:ro` ở cuối dòng thì TOHA chỉ đọc được kho.

### Xoá một brain (vào thùng rác, giữ 30 ngày)

Xoá brain **không phải là mất vĩnh viễn**. TOHA chuyển cả thư mục vào thùng rác cục bộ rồi mới dọn hẳn sau 30 ngày. Đồng thời TOHA ghi một "giấy báo tử" để việc xoá lan sang mọi máy đang đồng bộ chung, và nếu bạn đã bật sao lưu GitHub thì lệnh xoá được đẩy lên remote ngay chứ không chờ chu kỳ.

1. Chọn brain muốn xoá trong ô chọn brain.
2. Bấm nút 🗑.
3. Hộp thoại hiện ra ghi rõ: "Não này sẽ được chuyển vào THÙNG RÁC (giữ 30 ngày rồi tự xoá hẳn), và việc xoá sẽ ĐỒNG BỘ sang mọi máy khác." Nó yêu cầu **gõ CHÍNH XÁC tên brain** để xác nhận.
4. Gõ đúng thì brain được đưa vào thùng rác và TOHA quay về Brain Default, kèm thông báo "Đã xoá brain ... (đưa vào thùng rác 30 ngày, đồng bộ xoá sang các máy khác)". Gõ sai tên thì hiện "Tên không khớp - đã huỷ xoá".

Thùng rác nằm ở thư mục `brain-trash` trong thư mục state của TOHA (`TOHA_STATE_DIR`; bản chạy máy là thư mục `server/`, bản Docker là volume state). Mỗi lần xoá tạo một thư mục con dạng `Tên brain__20260729-153012`. Việc dọn thùng rác quá 30 ngày chạy kèm mỗi lượt đồng bộ brain lên GitHub.

Không thể xoá **Brain Default**, bấm 🗑 lúc đang chọn nó sẽ báo "Không thể xoá Brain mặc định (não khởi đầu)."

Với folder ngoài (📁), nút 🗑 làm việc khác hẳn: nó hỏi 'Bỏ folder ngoài "..." khỏi danh sách? Chỉ gỡ khỏi menu chọn não, KHÔNG xoá dữ liệu trên ổ đĩa' rồi chỉ gỡ entry khỏi menu. Dữ liệu trên đĩa còn nguyên.

### Chuẩn hoá cấu trúc một brain

Nếu một brain có cấu trúc cũ (ví dụ ghi chú nằm trong `TOHA/agents`, `Memory` viết hoa, skill nằm trong `.claude/skills`), bạn có thể gom về dạng phẳng đồng nhất:

1. Vào **Cài đặt** (nhóm **Hệ thống** trên rail).
2. Mở nhóm **Giao diện & Brain**, kéo tới mục **Cấu trúc brain**.
3. Bấm **Chuẩn hóa brain đang chọn**, rồi xác nhận hộp thoại: "Chuẩn hóa cấu trúc brain đang chọn? (Di chuyển TOHA/agents→agents, TOHA/workflows→workflows, Memory→memory. Có git backup.)"

Thao tác này an toàn: chỉ di chuyển khi thư mục đích chưa tồn tại, không ghi đè. Nó gộp `TOHA/agents` về `agents/`, `TOHA/workflows` về `workflows/`, `Memory` về `memory/`, và dời skill cũ ở `.claude/skills` sang `skills/` (kể cả nhánh skill đang tắt, để skill bạn đã tắt không bị bật lại).

## `attachments/` và `inbox/` là vùng cache, không phải kho lưu trữ

Đây là luật dễ làm mất dữ liệu nhất nếu không biết trước. Từ bản 0.9.247, hai thư mục này được TOHA coi là **vùng cache**: nguyên liệu đi qua, không phải tri thức.

- File trong hai thư mục đó quá **30 ngày** sẽ tự bị dọn. Nếu tổng dung lượng vượt trần **300MB**, TOHA dọn từ cũ tới mới cho tới khi xuống dưới trần.
- Riêng ghi chú `.md` lỡ nằm trong hai thư mục đó thì được chừa ra, không bị dọn.
- TOHA quét dọn mỗi 6 tiếng. Thư mục stage tạm (nơi file bạn vừa dán vào khung chat rơi xuống) có hạn riêng, ngắn hơn: **3 ngày**.
- Hai thư mục này **nằm ngoài git của brain**, nên chúng không đi theo bản sao lưu GitHub và không phình lịch sử repo.
- Ảnh cũ đã hết hạn khi hiện lại trong hội thoại sẽ thành một ô xám viền đứt ghi **"Ảnh đã hết hạn"** thay vì biểu tượng ảnh vỡ.
- Muốn tắt hẳn việc tự dọn, đặt `enabled: false` ở khoá `media` trong `settings.json`. Ngưỡng ngày và dung lượng cũng chỉnh ở đó.

Kết luận thực dụng: tài liệu bạn muốn giữ lâu dài thì chuyển sang `sources/` hoặc `wiki/`, đừng để nằm trong `attachments/` hay `inbox/`. Chi tiết ở [Quản lý tệp tin](05-quan-ly-tep-tin.md).

## Bộ nhớ dài hạn: làm TOHA "nhớ bạn"

Bộ nhớ sống nằm ở `memory/` trong brain đang chọn, gồm:

- `memory/MEMORY.md`: chỉ mục, mỗi ký ức một dòng. File này được nạp sẵn vào đầu mỗi câu hỏi, nên TOHA luôn "nhớ nền" về bạn.
- `memory/facts/*.md`: chi tiết từng ký ức, mỗi file là một sự thật.
- `memory/conversations/YYYY-MM-DD.md`: log hội thoại thô, làm nguyên liệu để học.

TOHA phân 4 loại ký ức: thông tin về bạn (`user`), cách bạn thích làm việc (`preference`), sự thật về kinh doanh (`business`), và quyết định đã chốt (`decision`).

### Chỉ mục MEMORY.md có trần nạp vào ngữ cảnh

Vì `MEMORY.md` được nạp vào **mọi** lượt chat, nó có trần khoảng **20.000 ký tự** (đổi bằng biến môi trường `TOHA_MEMORY_INDEX_MAX`). Brain dày lên vượt trần thì TOHA hạ dần theo bậc, ưu tiên giữ đủ số ký ức:

1. Rút mô tả mỗi dòng còn 100 ký tự, rồi 60 ký tự.
2. Chỉ giữ tiêu đề và đường dẫn file, bỏ mô tả.
3. Cùng lắm mới bỏ bớt dòng, và khi đó TOHA ghi rõ còn bao nhiêu ký ức chưa liệt kê kèm lời chỉ đường đọc tiếp trong `Memory/facts/`.

Nghĩa là ký ức không mất, chỉ là chỉ mục hiển thị gọn lại; chi tiết đầy đủ vẫn nằm trong `memory/facts/` và TOHA đọc được bất cứ lúc nào.

### Log hội thoại được che secret trước khi ghi

Trước khi ghi vào `memory/conversations/`, TOHA tự che (mask) những thứ trông giống bí mật mà bạn lỡ dán vào chat: khoá API (`sk-`, `xai-`, `gsk_`, `hf_`, `tvly-`), token GitHub (`ghp_`, `gho_`, `github_pat_`), khoá Google (`AIza`), JWT, token bot Telegram, header `Authorization`, và mật khẩu trong chuỗi kết nối cơ sở dữ liệu. Chúng bị thay bằng dạng rút gọn kiểu `sk-abc...wxyz` hoặc `***`.

Ngoài ra mỗi tin nhắn dài hơn 4.000 ký tự bị cắt bớt phần giữa (giữ 2.800 ký tự đầu và 1.000 ký tự cuối) kèm dòng ghi rõ đã cắt bao nhiêu, để log không phình.

Hai điểm nữa đáng biết:

- Hội thoại qua **Telegram** cũng được ghi vào `memory/conversations/` giống chat web, và cũng vào vòng tự học. Xem [Kênh Telegram](11-telegram.md).
- Thư mục `memory/conversations/` nằm trong `.gitignore` của brain, nên log thô **không** lên bản sao lưu GitHub. Git chỉ version tri thức đã chưng cất: `facts/`, `wiki/`, `skills/`, `MEMORY.md`.

### Xem số ký ức đã học

Số ký ức nằm ở dòng **Chỉ số** trên trang **Tự học** (nhóm **Bộ não**), dạng `Chỉ số · Ký ức: 87 · Wiki: 42 · MEMORY.md: 18363B ...`. Con số "Ký ức" chính là số file trong `memory/facts/` của brain đang chọn; đổi brain thì con số đổi theo.

Widget "BỘ NHỚ DÀI HẠN" ở cột chat ngày trước đã được gỡ, mọi thứ liên quan tới học và bộ nhớ nay gom về trang Tự học.

### Ép TOHA ghi nhớ một điều

Trong lúc chat, chỉ cần nói rõ:

- "nhớ điều này"
- "ghi nhớ ..."

Khi bạn dùng các cụm đó, TOHA bắt buộc tạo ngay một ký ức mới: viết một file trong `memory/facts/` và thêm một dòng vào `MEMORY.md`. Ví dụ: "Nhớ điều này: shop tôi nghỉ bán Chủ Nhật" sẽ được lưu thành một sự thật `business`.

TOHA chỉ ghi những điều bền vững, đáng nhớ. Nó bỏ qua chuyện nhất thời và không nhân bản ký ức đã có (trùng thì cập nhật file cũ).

### Học từ hội thoại (vòng hợp nhất)

Đây là vòng lặp giúp TOHA thông minh dần: đọc lại hội thoại gần đây, rút ra sự thật mới, gộp trùng lặp, bỏ ký ức đã sai, và **đúc kết khái niệm tái dùng được vào Wiki**.

Vòng này nay chạy tự động ở tầng server sau mỗi lượt chat (có độ trễ chống dồn dập), bằng một tiến trình học chỉ-đọc và cô lập; người ghi file là code tin cậy chứ không phải AI. Mặc định bật sẵn.

Điểm quan trọng của vòng này: TOHA phân biệt rõ hai thứ. Sự thật về bạn và doanh nghiệp vào `memory/facts/`. Còn khái niệm, framework, quy trình dùng lại được thì chưng cất thành trang Wiki (có `[[wikilink]]`). Cái nào ra cái nấy, nhờ vậy đồ thị tri thức dày lên chứ không lẫn lộn với ghi chú cá nhân.

Bật/tắt, chọn chế độ ghi, chọn học cái gì, bấm học ngay, xem "TOHA đã tự học gì" và hoàn tác một lần học: tất cả ở trang **Tự học**. Xem [Tự học](22-tu-hoc.md).

## Bộ não nhóm: nhóm chat thành ghi chú

Plugin **Bộ não nhóm** đọc những nhóm chat bạn bật, lưu tin gốc và nhờ AI rút ra quyết định, việc cần làm, kiến thức, khách hàng. Mỗi ý đều dẫn về tin gốc. TOHA che mật khẩu, mã OTP, khóa API và số thẻ trước khi ghi, và gỡ tin đã thu hồi.

- **Hồ sơ nhóm:** nhóm để làm gì, ai giữ vai trò gì, điều gì chưa rõ. Vai trò AI đoán thì ghi là đoán. Bot trả lời trong nhóm có đọc hồ sơ này.
- **Lời dặn của bạn:** gõ ngay trong ô của nhóm, mỗi dòng một ý. Lời bạn dặn luôn đúng hơn phần TOHA tự viết.
- **Lời của bot không thành kiến thức:** bot nói sai giá thì câu đó không vào ghi chú. Chỉ lời của người trong nhóm mới được tính.
- **Đọc tệp (mặc định tắt):** tick ở từng nhóm Zalo cá nhân để AI đọc cả PDF, Word, Excel, CSV gửi vào nhóm. Mỗi lần gọi AI đọc tối đa 3 tệp và 6.000 ký tự mỗi tệp; gửi nhiều hơn thì TOHA gọi thêm lượt để đọc hết. Tệp có nhắc tới mật khẩu, mã hay khóa thì TOHA bỏ qua cả tệp. Tệp bị bỏ qua hoặc không đọc được sẽ có tên trong mục **Còn bỏ ngỏ** của nhóm. Nội dung tệp không được lưu riêng.
- **Tin thoại thành chữ (mặc định tắt):** tick ở từng nhóm Zalo cá nhân để TOHA nghe tin thoại và ghi thành chữ ngay ở dòng tin gốc, rồi chưng cất như tin thường. Chỉ nghe tin gửi từ lúc bạn tick. Tin thoại được gửi cho bộ nghe bạn đang dùng (Groq, OpenAI, Gemini hoặc ChatGPT), có thể tính phí theo gói của bạn; **Bộ nghe offline** ở trang Công cụ thì nghe ngay trên máy. Máy nghe có thể sai tên và số, nên việc quan trọng hãy mở tin gốc nghe lại. Tin có thể chứa mật khẩu hay mã thì TOHA không ghi, chỉ để lại một dòng trong mục **Còn bỏ ngỏ**. Tin nghe không được thì thử 3 lần rồi cũng ghi ở mục đó. Chưa có bộ nghe thì trang Bộ não nhóm báo cách cài.
- **Khoảng thời gian có thể thiếu tin:** máy tắt, mất mạng hoặc bị Zalo ngắt thì tin nhóm gửi lúc đó có khi không về. Khi nối lại, Zalo tự gửi bù tin cũ; lần nào bù chưa đủ thì đầu trang Bộ não nhóm hiện từ mấy giờ đến mấy giờ và những nhóm nào **có thể** thiếu, kèm một dòng trong chuông (không rung điện thoại). TOHA không biết chắc có tin nào bị mất hay không, bạn mở nhóm trên điện thoại xem lại rồi bấm **Đã xem**. Chỉ báo cho Zalo cá nhân, khoảng từ 10 phút trở lên, trong 14 ngày gần nhất.
- **Nhắc việc:** mỗi việc có hạn được nhắc trước một ngày, đúng ngày, và một lần khi quá hạn, sau 8 giờ sáng. Lời nhắc vào chuông TOHA của bạn, **không** nhắn vào nhóm. Có nhiều việc thì TOHA chia ra, mỗi thông báo tối đa 15 việc. Chuông lỗi thì TOHA thử lại sau 10 phút, và không nhắc trùng. Tích xong việc trong Obsidian thì TOHA thôi nhắc. Ngày hạn do AI đọc từ tin nhắn nên lời nhắc kèm luôn câu gốc để bạn đối chiếu.

## INGEST: tiêu hoá tài liệu thành tri thức

INGEST là quy trình biến một file thô (bài viết, ảnh chụp, ghi chú) thành nguồn trong `sources/`, rồi từ đó chưng cất lên Wiki. Kết quả: TOHA tóm tắt, rút insight, viết Wiki và có thể gợi ý task.

### Cách dùng (từng bước)

1. Mở khung chat (màn **TOHA** hoặc trang **Trò chuyện**).
2. Thả file vào ô nhập chat (kéo thả, vùng thả ghi "📎 Thả file vào đây → lưu vào Sources"), hoặc bấm nút đính kèm hình cái ghim giấy cạnh ô nhập (tooltip "Đính kèm file (ảnh, text, tài liệu) → lưu vào Sources"). Ảnh và file văn bản đều được. File được tải lên và chờ ở khu tạm.
3. Mặc định, TOHA **chỉ đọc file rồi trả lời**, chưa lưu đi đâu. Nếu bạn chỉ cần tóm tắt nhanh thì gõ câu hỏi bình thường.
4. Muốn TOHA lưu và tiêu hoá, hãy nói rõ trong tin nhắn một trong các cụm: **"lưu vào source"**, **"ingest"**, hoặc **"ghi vào second brain"**.
5. Khi đó TOHA sẽ:
   - Với file văn bản: đọc toàn bộ, tạo một file `.md` sạch trong `sources/` kèm frontmatter nguồn.
   - Với ảnh: đọc hiểu và mô tả nội dung ảnh bằng tiếng Việt, tạo `.md` trong `sources/`, chuyển ảnh gốc vào `attachments/` rồi nhúng lại.
6. Từ nguồn đó, TOHA rút insight và cập nhật Wiki, đồng thời có thể đề xuất task nếu tài liệu mở ra việc cần làm.

Nhớ luật vùng cache ở trên: ảnh gốc trong `attachments/` sẽ hết hạn sau 30 ngày, còn file `.md` trong `sources/` thì ở lại vĩnh viễn. Đó chính là lý do phải ingest chứ không chỉ thả file rồi để đó.

### Để TOHA xử lý mẻ nguồn theo lịch

Nếu bạn dồn nhiều nguồn chưa xử lý, có thể giao cho TOHA một **việc lặp** chạy nền:

1. Vào **Việc định kỳ** (nhóm **Làm việc** trên rail).
2. Bấm **+ Thêm việc**.
3. Ở **Loại việc**, giữ **🔁 Việc lặp**.
4. Đặt **Tên** (ví dụ "Tiêu hoá nguồn mới").
5. Điền ô **Mô tả nhiệm vụ (mỗi vòng TOHA làm đúng việc này)**, ví dụ: "Mỗi vòng đọc 1 source chưa xử lý trong sources rồi đề xuất Wiki page nên tạo".
6. Chọn **Chế độ**: **Toàn quyền** (mặc định) để TOHA tự thao tác thật, **Tự làm (ghi nháp)** để nó chỉ ghi file nháp trong brain, hoặc **Đề xuất (chỉ đọc)** để nó chỉ gợi ý.
7. Đặt **Chu kỳ (phút, tối thiểu 5)**, chọn **Brain (nơi lưu việc)**, rồi bấm **💾 Lưu**.

Chi tiết từng chế độ, cách bật/tắt, xem nhật ký và mẹo an toàn: [Việc định kỳ & Nhắc hẹn](08-viec-dinh-ky.md).

## Hỏi Wiki: tìm trước, đọc sau

Khi bạn hỏi điều đã có trong brain ("wiki có gì về giá bán", "so sánh hai framework"), TOHA không đọc cả `wiki/index.md` rồi mở nguyên từng trang nữa. Nó dùng công cụ `toha_wiki` để lấy đúng đoạn cần, nên mỗi câu hỏi tốn ít token hơn hẳn khi Wiki đã dày.

Bạn không phải bật gì. Lần hỏi đầu, TOHA tự lập chỉ mục cho mọi ghi chú trong `wiki/` và `sources/`; các lần sau nó chỉ đọc lại file vừa đổi.

Công cụ làm ba việc:

- **Tìm** (`op=search`): trả về các đoạn khớp nhất, trang Wiki xếp trước trang nguồn, kèm các trang có `[[link]]` nối với chúng. Gõ không dấu vẫn ra chữ có dấu.
- **Đọc** (`op=read`): một đoạn kèm chữ xung quanh, hoặc chỉ một mục của một trang (dạng `[[Trang#Mục]]`). Trang dài mà không nêu mục thì TOHA nhận mục lục để chọn, không phải đọc cả trang.
- **Bản đồ** (`op=map`): tổng quan khoảng 1.500 ký tự gồm số trang, các trang được nối nhiều nhất, các thư mục, trang mồ côi và link gãy.

Mỗi câu trả lời của công cụ có trần ký tự (mặc định 6.000 khi tìm, 8.000 khi đọc). Vượt trần thì đoạn khớp nhất luôn được giữ, còn phần bị cắt được nêu tên kèm số ký tự cần để lấy đủ, nên TOHA biết mình đang thiếu gì.

Chỉ mục nằm trong thư mục state của TOHA (file `wiki_recall.db`), không nằm trong brain. Xoá file đó thì lần hỏi sau TOHA tự lập lại. Muốn tắt hẳn: đặt `TOHA_WIKI_RECALL=0` trong `.env` rồi khởi động lại, TOHA quay về cách đọc `wiki/index.md` như trước. Bot chăm khách không thấy công cụ này.

## Soát lỗi Wiki (LINT)

Khi Wiki đã dày, bạn nên soát định kỳ. LINT chỉ **đọc và liệt kê vấn đề**, không tự sửa, nên rất an toàn.

Nút "LINT Wiki" riêng lẻ ngày trước không còn nữa. LINT nay chạy bên trong **Curator** ở trang **Tự học** (nhóm **Bộ não**), với mô tả đúng chữ trên giao diện: "Dọn index, LINT Wiki (chỉ đề xuất), nén MEMORY.md. Không xoá."

1. Vào **Tự học** ở nhóm **Bộ não** trên rail.
2. Bấm **🧹 Curator ngay** để chạy một lượt liền. Nút đổi thành "Đang dọn...".
3. Hoặc bấm nút trạng thái ở mục **Curator (bảo trì định kỳ)** cho nó chuyển từ "○ Tắt" sang "● Bật", rồi bấm **💾 Lưu cấu hình** để TOHA tự chạy theo chu kỳ (mặc định Curator đang tắt, chu kỳ khi bật là 24 giờ).

Kết quả không sửa gì cả, chỉ đổ xuống khối **Nhật ký học** dưới dạng "Wiki LINT (đề xuất, chưa sửa)". Nó tìm: trang trùng lặp, trang không ai trỏ tới (orphan), liên kết `[[...]]` gãy, mâu thuẫn chưa giải, và vùng kiến thức mỏng (gap). Đọc danh sách rồi tự quyết định sửa cái nào, đừng để TOHA sửa hàng loạt cùng lúc. Muốn xem nhanh trang mồ côi và link gãy mà không chạy cả lượt, hỏi TOHA "bản đồ wiki" (công cụ `toha_wiki` op=map).

## Bảng tra nhanh nút và trạng thái

| Bạn muốn | Vào đâu | Bấm gì |
|---|---|---|
| Đổi brain đang làm việc | Thanh trên cùng, góc trái | Ô chọn brain (`🧠 Tên brain · số note`) |
| Tạo brain mới | Thanh trên cùng, góc trái | ➕ |
| Xoá brain (vào thùng rác 30 ngày) | Thanh trên cùng, góc trái | 🗑, rồi gõ đúng tên brain |
| Trỏ tới vault Obsidian sẵn có | Thanh trên cùng, góc trái | 📁 |
| Gỡ folder ngoài khỏi menu | Chọn folder ngoài rồi bấm | 🗑 (không đụng ổ đĩa) |
| Xem số ký ức, số trang Wiki | Nhóm Bộ não → Tự học | Đọc dòng **Chỉ số** |
| Ép học một lượt ngay | Nhóm Bộ não → Tự học | **▶ Học ngay** |
| Soát lỗi Wiki | Nhóm Bộ não → Tự học | **🧹 Curator ngay** |
| Hoàn tác lần học gần nhất | Nhóm Bộ não → Tự học | **↶ Hoàn tác lần học gần nhất** |
| Sao lưu brain lên GitHub | Nhóm Bộ não → Tự học | Khối **⇅ Đồng bộ brain với GitHub (2 chiều)** |
| Duyệt/sửa file trong brain | Nhóm Bộ não → Tệp tin | Cây thư mục bên trái |
| Giao việc lặp tiêu hoá nguồn | Nhóm Việc → Việc định kỳ | **+ Thêm việc** |
| Chuẩn hoá thư mục brain | Nhóm Hệ thống → Cài đặt | **Chuẩn hóa brain đang chọn** |

## Mẹo

- **Tách brain theo mục đích.** Một brain cho kinh doanh, một brain cho cá nhân sẽ giúp đồ thị tri thức và bộ nhớ gọn, đỡ nhiễu.
- **Nói "nhớ điều này" cho những gì bền vững.** Ví dụ ngách sản phẩm, kênh bán chính, quyết định giá. Đừng ghi chuyện nhất thời (hôm nay bận, tin nhắn vừa gửi), TOHA vốn đã bỏ qua loại này.
- **Muốn tiêu hoá tài liệu thì phải nói rõ.** Chỉ thả file không đủ để lưu, phải kèm cụm "lưu vào source" hoặc "ingest". Nếu chỉ hỏi bình thường, TOHA đọc xong là thôi.
- **Bộ nhớ đi theo thư mục.** Đổi máy hoặc chuyển VPS, chỉ cần trỏ TOHA về đúng thư mục brain là mọi ký ức và Wiki còn nguyên.
- **Đừng tự dựng git tay để đồng bộ.** TOHA đã có sẵn khối **⇅ Đồng bộ brain với GitHub (2 chiều)** trên trang Tự học: đẩy toàn bộ thư mục brains lên một repo riêng tư và kéo thay đổi từ máy khác về. Hướng dẫn từng bước ở [Sao lưu brain lên GitHub](18-sao-luu-github.md).
- **Xem tri thức trực quan** ở [Đồ thị tri thức](03-do-thi-tri-thuc.md): mỗi nguồn và trang Wiki là một điểm, liên kết `[[...]]` là các đường nối.

## Sự cố thường gặp

- **Không tìm thấy mục "BỘ NHỚ DÀI HẠN" hay nút "Học ngay từ hội thoại" ở cột chat.** Widget đó đã được gỡ. Mọi thứ về học và bộ nhớ nay ở trang **Tự học** (nhóm **Bộ não**): số ký ức ở dòng **Chỉ số**, học tay bằng nút **▶ Học ngay**.
- **Số ký ức vẫn là 0 dù đã chat nhiều.** Ký ức chỉ được ghi khi có thông tin bền vững đáng nhớ, hoặc khi bạn nói "nhớ điều này", hoặc sau khi chạy một lượt học. Chat phiếm không sinh ký ức. Kiểm tra thêm ở trang Tự học xem tự học có đang bật và chế độ ghi có phải **Tự ghi** không.
- **Thả file mà không thấy vào Sources.** Đúng như thiết kế: mặc định chỉ đọc. Phải gõ kèm "lưu vào source" / "ingest" trong tin nhắn thì TOHA mới tạo file `.md` trong `sources/`.
- **Ảnh cũ trong hội thoại thành ô xám "Ảnh đã hết hạn".** Đúng như thiết kế: `attachments/` là vùng cache, ảnh quá 30 ngày bị dọn. Nội dung ảnh đã được rút thành `.md` trong `sources/` lúc ingest thì vẫn còn.
- **Xoá nhầm brain.** Không mất ngay: thư mục nằm trong `brain-trash` ở thư mục state của TOHA, tên dạng `Tên brain__20260729-153012`, giữ 30 ngày. Cách lấy lại an toàn: bấm ➕ tạo lại brain **đúng tên cũ** (thao tác này gỡ giấy báo tử để brain không bị xoá lại khi đồng bộ), rồi chép nội dung từ thùng rác vào thư mục đó.
- **Brain báo cấu trúc chưa chuẩn.** Vào Cài đặt, nhóm Giao diện & Brain, mục Cấu trúc brain, bấm **Chuẩn hóa brain đang chọn** để TOHA gom lại các thư mục.
- **Ký ức không theo sang máy mới.** Kiểm tra bạn đã trỏ đúng thư mục brain chứa `memory/`. Bộ nhớ nằm trong thư mục, không nằm trong tài khoản. Muốn hai máy tự khớp nhau thì bật đồng bộ GitHub, xem [Sao lưu brain lên GitHub](18-sao-luu-github.md).
- **Sao lưu GitHub xong không thấy log hội thoại và ảnh.** Đúng như thiết kế: `memory/conversations/`, `attachments/` và `inbox/` đều nằm ngoài git của brain. Bản sao lưu chỉ giữ tri thức đã chưng cất.

## Liên quan

- [Tự học](22-tu-hoc.md) - bật/tắt tự học, chế độ ghi, Curator, hoàn tác một lần học.
- [Quản lý tệp tin](05-quan-ly-tep-tin.md) - duyệt và sửa trực tiếp file trong brain, chi tiết vùng cache.
- [Sao lưu brain lên GitHub](18-sao-luu-github.md) - đồng bộ hai chiều mọi brain giữa các máy.
- [Đồ thị tri thức](03-do-thi-tri-thuc.md) - nhìn Sources và Wiki dưới dạng mạng lưới.
- [Skills](06-skills.md) - kỹ năng nằm trong `skills/` của brain.
- [Agents & Workflows](07-agents-va-workflows.md) - lớp vận hành trong `agents/` và `workflows/`.
- [Việc định kỳ & Nhắc hẹn](08-viec-dinh-ky.md) - giao việc lặp cho TOHA tiêu hoá nguồn theo lịch.
- [Task & Dataview trong note](19-task-va-dataview.md) - bộ sổ bullet journal trong brain.
- [Cấu hình .env](16-cau-hinh-env.md) - biến `BRAINS_DIR`, `TOHA_STATE_DIR`, `TOHA_MEMORY_INDEX_MAX`.
