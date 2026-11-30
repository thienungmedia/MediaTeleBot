# MediaTeleBot

Quản lý file sản xuất, Google Drive và lịch qua Telegram. Bot chạy bằng tài khoản của bạn trên máy cần quản lý. Mỗi người cài đặt cần một bot token riêng từ [@BotFather](https://t.me/BotFather).

## Cài đặt

| Máy chủ | Cách cài |
| --- | --- |
| macOS 12 trở lên, Intel và Apple Silicon | Cài Python 3.10+ có Tkinter từ [Python.org](https://www.python.org/downloads/macos/). Dùng gói được ký trong [GitHub Releases](https://github.com/thienungmedia/MediaTeleBot/releases) khi có, hoặc chạy `bash CaiDat.command` từ bản sao mã nguồn. |
| Windows 10/11 | Cài Python 3.10+ có Tkinter từ [Python.org](https://www.python.org/downloads/windows/). Giải nén bản Windows hoặc tải mã nguồn rồi mở `CaiDat-Windows.cmd`. |
| Chạy thủ công | `python3 install_core.py --no-start` để cấu hình, sau đó `python3 bot.py`. Trên Windows, dùng `py -3` thay cho `python3`. |

1. Mở MediaTeleBot, dán bot token vào tab **Cài đặt & ghép cặp**, rồi chọn **Lưu và chạy bot**.
2. Mở chat riêng với bot và gửi lệnh `/pair` kèm mã hiện trên máy trong vòng 15 phút. Nếu mã hết hạn, chọn **Mã ghép cặp mới**.
3. Nhắn `/start` để mở bảng điều khiển. Cài lại bằng cùng token giữ nguyên Telegram ID của chủ. Dùng **Đặt lại chủ** trên máy khi cần đổi chủ.

Bot chạy với LaunchAgent theo người dùng trên Mac và có thể tự chạy khi tài khoản Windows đăng nhập. Máy cần hoạt động và kết nối mạng. Cài đặt ghi vào thư mục riêng của người dùng. Trên macOS, dữ liệu được giữ tại `~/Library/Application Support/MacFileBot` để đọc lại cấu hình cũ. Trên Windows, dữ liệu nằm tại `%LOCALAPPDATA%\MediaTeleBot`. Nút **Dừng bot** cũng tắt chức năng tự chạy khi đăng nhập.

## Khi bot trả lời chậm

Nhắn `/ping` để kiểm tra phiên bản và kết nối Telegram. Nhắn `/ai <câu hỏi>` để đi thẳng tới Gemini. Khi tác vụ cần thêm thời gian, bot báo đã nhận rồi gửi kết quả hoặc lỗi. Nếu bot im lặng kể cả với `/ping`, kiểm tra kết nối Internet trên máy chạy bot và xem `bot_service.err.log` (macOS) hoặc `bot_service.log` (Windows) trong thư mục dữ liệu. Khi mất kết nối Telegram, bot thử kết nối lại tự động.

## Tính năng

| Tính năng | macOS | Windows |
| --- | --- | --- |
| Duyệt ổ, tìm file, sao chép và dời | Có | Có |
| Chép vào thư mục đồng bộ Google Drive | Có | Có |
| Phát hiện link Drive từ metadata, kiểm tra và gỡ bản đã tải cục bộ | Tùy phiên bản Drive/File Provider | Lấy link và quản lý cache trong Google Drive trên Windows |
| Lịch bot, Âm lịch Việt Nam, Google Calendar qua Apps Script có khóa | Có | Có |
| Ghi và đọc qua Calendar.app đã chọn | Có | — |
| Gemini để trò chuyện và gợi ý câu lệnh | Có | Có |
| Chụp màn hình, click theo lưới, Vision, chuột/phím, Finder Trash và mở ứng dụng | Có, theo quyền và phiên đăng nhập | — |
| Soạn nội dung Zalo từ link Drive | Có nếu bot tìm được link | Dùng link lấy từ Drive và tự gửi trong Zalo |

- **File:** `/drives`, `/ls <thư mục>`, `/find <từ khóa>`, `/cp <nguồn> -> <đích>`, `/mv <nguồn> -> <đích>`. Bot tạo tên mới khi đích đã tồn tại. Lệnh dời giữa hai ổ sao chép trước rồi mới dọn nguồn.
- **Drive:** Cài và đăng nhập Google Drive for Desktop. Ở tab **Drive, lịch & Gemini**, chọn đúng thư mục Drive khi có nhiều tài khoản. Thêm các thư mục footage cần ưu tiên. Khi bot báo đã chép vào vùng đồng bộ, kiểm tra trạng thái upload và quyền truy cập trên Drive. Trên macOS, bot chỉ tự lấy link khi thấy được cloud ID của chính bản sao.
- **Cộng tác viên:** Từ chat riêng của chủ, dùng `/allow <Telegram ID>` hoặc `/revoke <Telegram ID>`. Chọn rõ các thư mục chia sẻ trong ứng dụng. Cộng tác viên chỉ dùng được `/find <từ khóa>` trong các thư mục đó.
- **Quyền trên Mac:** Cấp Ghi màn hình và Trợ năng cho tiến trình Python mà MediaTeleBot sử dụng. Finder và Calendar có thể cần thêm quyền Automation. Chụp lưới dùng màn hình chính. AI Vision gửi ảnh đến Gemini khi bạn bật tùy chọn tương ứng.
- **Zalo:** Bot soạn sẵn nội dung cho người nhận. Kiểm tra cuộc trò chuyện và gửi trong Zalo.
- **Gemini:** Nhập API key tại máy chủ. Bot hiện gợi ý câu lệnh để bạn kiểm tra trước khi gửi lại. Dùng lệnh trực tiếp nếu không muốn nội dung gửi tới Gemini.

## Lịch

### Đăng nhập Google Calendar trực tiếp bằng OAuth

MediaTeleBot tự đọc và ghi sự kiện cả ngày vào lịch chính của tài khoản Google đã cấp quyền, trên Mac hoặc Windows. Với bộ cài GitHub đã tích hợp OAuth Client chung, nhắn `/gcal` trong chat riêng, bấm **Đăng nhập Google Calendar** và mở link **trên máy đang chạy bot**. Mỗi người đăng nhập bằng tài khoản của họ. Bot giữ quyền truy cập trên máy đó.

#### Dùng OAuth Client riêng khi chạy từ source

1. Trong [Google Cloud Console](https://console.cloud.google.com/), chọn hoặc tạo project rồi bật **Google Calendar API**. Thiết lập Google Auth Platform. Nếu dùng **External / Testing**, thêm tài khoản Google của bạn vào danh sách **Test users**.
2. Trong **Clients**, tạo OAuth Client loại **Desktop app** và tải JSON. File này chỉ dùng trên máy chạy bot.
3. Mở MediaTeleBot → **Drive, lịch & Gemini** → **Nhập OAuth Desktop JSON**. Chọn **Đăng nhập Google Calendar**, hoặc nhắn `/gcal` trong chat riêng Telegram rồi bấm nút đăng nhập.
4. Hoàn tất trong trình duyệt **trên cùng máy đang chạy bot**, chọn tài khoản Google cần dùng và cấp quyền. Liên kết hết hạn sau 5 phút.
5. Nhắn `/gcal` để kiểm tra. Dùng `note lịch 20/12 quay sự kiện` hoặc `check lịch 20/12`. Các note đã lưu cục bộ trước đó có thể mở trên Google bằng nút lưu riêng, để tránh tạo trùng.

Google có thể hết hạn quyền sau 7 ngày nếu project External vẫn ở chế độ Testing. Một ứng dụng chia sẻ OAuth Client cho công chúng có thể cần Google xác minh quyền nhạy cảm. Muốn thu hồi quyền tại Google, dùng trang [Kết nối của bên thứ ba](https://myaccount.google.com/connections).

### Các cách kết nối khác

Mặc định, bot lưu sự kiện cục bộ. Trên macOS, nhập đúng tên lịch trong MediaTeleBot để dùng Calendar.app đã cấu hình. Nếu dùng Google Calendar hai chiều trên Mac hoặc Windows, mở `/gcal` và lấy mã Apps Script.

1. Tạo dự án Apps Script mới. Dán mã mà bot cung cấp. Đặt múi giờ dự án giống lịch Google của bạn.
2. Trong MediaTeleBot, chọn **Tạo và sao chép khóa Apps Script**. Lưu khóa đó trong **Project Settings → Script Properties** dưới tên `MEDIATELEBOT_SECRET`.
3. Triển khai Web App với **Execute as Me** và quyền gọi Web App phù hợp để máy chạy bot kết nối. Khóa trong yêu cầu POST bảo vệ thao tác đọc và ghi. Nếu Workspace chặn triển khai, dùng Calendar.app hoặc lịch bot.
4. Nhập URL `/exec` và khóa trong ứng dụng MediaTeleBot. Bấm **Kết nối Apps Script**. Nếu đã từng triển khai mẫu cũ của v1.7.2, tắt deployment cũ trong Google Apps Script.

## Phát hành bộ cài có OAuth Client chung

Bên phát hành tạo **một OAuth Desktop Client** cho MediaTeleBot trên Google Cloud, bật Calendar API và hoàn tất xác minh OAuth nếu phát hành rộng rãi. Scope được dùng cho lịch chính là `https://www.googleapis.com/auth/calendar.events.owned`.

1. Lưu nội dung file JSON Desktop của **project phát hành** vào GitHub repository secret `GOOGLE_OAUTH_DESKTOP_JSON`. Dữ liệu này là cấu hình app desktop và sẽ được đóng gói trong ZIP công khai. Chỉ dùng JSON Desktop Client do Google cấp. Token tài khoản, service-account key, Gemini key và bot token phải giữ riêng.
2. Chạy workflow **Publish MediaTeleBot release** trên nhánh `main`. Workflow kiểm tra có cấu hình hợp lệ trước khi phát ZIP. Bản cài đã nối bằng client riêng vẫn giữ kết nối của mình. Muốn chuyển sang client chung, chọn **Dùng OAuth Client chung** rồi đăng nhập lại.

## Build và kiểm thử

```sh
python3 -m unittest discover -s tests -v
python3 build_pkg.py --unsigned
python3 build_windows.py
```

Gói macOS `--unsigned` dành cho kiểm thử. Phát hành macOS dùng `build_pkg.py --app-identity ... --installer-identity ... --notary-profile ...` trên máy có Developer ID và quyền notarize. Build Windows tạo ZIP có trình cài đặt dùng Python hệ thống. Các gói nằm trong `dist/`.

Cập nhật được phân phối qua [GitHub Releases](https://github.com/thienungmedia/MediaTeleBot/releases). `/update` chỉ kiểm tra phiên bản và mở trang phát hành.
