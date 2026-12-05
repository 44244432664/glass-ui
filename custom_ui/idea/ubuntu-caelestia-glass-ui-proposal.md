# Đề xuất ý tưởng: Caelestia-inspired Glass UI cho Ubuntu

> **Định hướng:** Giữ nguyên trải nghiệm sử dụng Ubuntu mặc định, tái thiết kế lớp giao diện và hiệu ứng chuyển động theo phong cách Caelestia Glass. Ưu tiên hiệu năng, tính ổn định, khả năng bảo trì và rollback thay vì hiệu ứng thị giác bằng mọi giá.

- **Nền tảng mục tiêu:** Ubuntu Desktop, GNOME Shell + Mutter (ưu tiên Wayland).
- **Môi trường tham chiếu:** Ubuntu 24.04 LTS / GNOME 46; laptop Intel Core i5-8265U, Intel UHD 620 nếu vẫn là thiết bị đang sử dụng. Cần xác nhận phiên bản và phần cứng thực tế trước khi triển khai.
- **Phương pháp:** GNOME extensions, theme, shader và API sẵn có; có thể phát triển bằng Codex hoặc OpenCode, kết hợp manual testing.
- **Trạng thái:** Bản đề xuất ý tưởng, không phải đặc tả bắt buộc hay kết quả benchmark. Các thông số bên dưới là điểm khởi đầu để thử nghiệm.

---

## 1. Mục tiêu và nguyên tắc thiết kế

Xây dựng một desktop có cảm giác hiện đại, nhẹ nhàng, trong suốt, có chiều sâu và animation đồng nhất giống Caelestia, nhưng vẫn vận hành như Ubuntu GNOME mặc định.

### 1.1. Những thứ phải giữ nguyên

- Các phím tắt hiện có của Ubuntu/GNOME, bao gồm phím Super, Alt+Tab, phím tắt workspace, tìm ứng dụng và thao tác cửa sổ.
- Chức năng của Activities, Overview, Application Grid, Quick Settings và System Settings.
- Hành vi dock/taskbar: mở ứng dụng, chuyển cửa sổ, ghim ứng dụng, hiển thị ứng dụng đang chạy và preview theo cấu hình hiện tại.
- Nút minimize, maximize/restore, close; giữ vị trí và hành vi hiện tại của các nút.
- Kéo thả, resize, snap cửa sổ, workspace, multi-monitor và fullscreen.
- Các tích hợp hệ thống: thông báo, clipboard, khóa màn hình, quản lý nguồn, screen sharing, thiết bị nhập và accessibility.
- Các ứng dụng, dữ liệu, môi trường phát triển, package và service đang sử dụng.

Không mặc định thay đổi layout sang dynamic tiling, thêm keybinding mới thay thế shortcut cũ hoặc loại bỏ tính năng hệ thống chỉ để giao diện đẹp hơn.

### 1.2. Những thứ được phép tái thiết kế

- Taskbar/dock, top panel và các thành phần trực quan của chúng.
- Border, corner radius, shadow, độ trong suốt và hiệu ứng của cửa sổ.
- Animation mở, đóng, thu nhỏ, khôi phục, phóng to và chuyển workspace.
- Quick Settings, notification, calendar, launcher và dashboard ở mức không thay đổi hành vi mặc định.
- Bảng màu, typography, khoảng cách, gradient, highlight, hover và hiệu ứng glass.

### 1.3. Ngoài phạm vi ban đầu

- Thay GNOME/Mutter bằng Hyprland hoặc cài nguyên bộ Caelestia.
- Patch Mutter, biên dịch lại GNOME Shell hoặc sửa trực tiếp file thuộc package hệ thống.
- Tái viết toàn bộ desktop shell, bắt buộc các ứng dụng thay toolkit hoặc thay đổi workflow của người dùng.
- Hiệu ứng khúc xạ toàn màn hình, shader phức tạp luôn chạy, transparency bắt buộc cho tất cả ứng dụng.

## 2. Định hướng kiến trúc

Caelestia Shell được xây dựng trên Quickshell và tích hợp với Hyprland. Dự án này lấy cảm hứng từ **ngôn ngữ thiết kế và chuyển động** của Caelestia, không giả định có thể chạy trực tiếp các thành phần QML hoặc cấu hình compositor của nó trên GNOME.

```mermaid
flowchart TD
    A[Caelestia-inspired visual design] --> B[Shared design tokens and preferences]
    B --> C[Dock and panel styling]
    B --> D[Window decorations and effects]
    B --> E[Shell animations]
    B --> F[Quick Settings and notifications]
    C --> G[GNOME extensions: GJS / St / CSS]
    D --> G
    E --> G
    F --> G
    G --> H[GNOME Shell / Mutter / Clutter / Cogl]
    H --> I[Ubuntu Desktop]
```

| Thành phần | Công nghệ đề xuất | Vai trò |
|---|---|---|
| Desktop shell | GNOME Shell | Giữ workflow Ubuntu |
| Compositor | Mutter | Quản lý cửa sổ và compositing |
| Extension logic | GJS (JavaScript) | Tích hợp, điều khiển UI và vòng đời extension |
| Shell UI | St + CSS | Widget, panel, styling, trạng thái tương tác |
| Animation | Clutter và API GNOME Shell | Transition, easing, animation actor |
| Graphics effects | Clutter/Cogl, GLSL khi phù hợp | Blur và hiệu ứng GPU có giới hạn |
| Preferences | GSettings; JSON khi phù hợp | Điều chỉnh theme, animation và chất lượng |
| Tooling | Bash/Python tùy nhu cầu | Cài đặt, kiểm thử, đo hiệu năng, backup |
| Version control | Git | Theo dõi thay đổi, rollback |

CSS của GNOME Shell không phải CSS trình duyệt đầy đủ. Không giả định `backdrop-filter`, CSS variables, keyframes hoặc mọi tính năng web có thể dùng nguyên trạng; cần kiểm tra API thực tế. Với GTK/libadwaita, Qt, Electron và ứng dụng tự vẽ title bar, khả năng đổi theme cũng khác nhau.

## 3. Phong cách Glass

Ưu tiên một lớp kính có màu nền nhẹ, độ tương phản tốt, bo góc mềm, viền sáng mảnh và shadow tinh tế. Không cần mọi bề mặt đều phải mô phỏng vật lý ánh sáng.

| Kiểu hiệu ứng | Đặc điểm | Phạm vi đề xuất |
|---|---|---|
| Transparent glass | Nền alpha, tint, viền | Panel, icon container, widget |
| Static frosted glass | Hình nền đã blur và được tái sử dụng | Dock, launcher, overview, lock screen nếu tương thích |
| Dynamic frosted glass | Blur nội dung thực tế phía sau | Popover, Quick Settings, vùng nhỏ cần thiết |
| Liquid/refraction glass | Shader mô phỏng biến dạng, khúc xạ, highlight | Thử nghiệm tùy chọn sau khi bản cơ sở ổn định |

Static blur không phản ánh chính xác cửa sổ đang nằm phía sau. Đây là sự đánh đổi có chủ ý để giảm chi phí render. Nếu cần phản ánh nội dung động, sử dụng dynamic blur có giới hạn vùng và chất lượng.

### 3.1. Design tokens dùng chung

Đề xuất giá trị ban đầu; không xem đây là các thiết lập hiệu năng đã được kiểm chứng.

| Token | Giá trị tham khảo |
|---|---|
| Corner radius | 12–20 px cho panel; 8–14 px cho cửa sổ |
| Border | 1 px, màu tương phản nhẹ |
| Glass surface alpha | 0.65–0.85, tùy độ tương phản |
| Shadow | Mềm, bán kính vừa phải, không lan quá rộng |
| Padding / gap | 4 / 8 / 12 / 16 px |
| Hover duration | 100–150 ms |
| Popup duration | 150–220 ms |
| Window transition | 160–240 ms |
| Workspace transition | 180–280 ms |
| Easing | Ease-out hoặc ease-in-out; hạn chế overshoot |

Tạo một nguồn design tokens dùng chung cho palette, radius, opacity, spacing, duration và easing. Có thể dùng bảng màu cố định trước, sau đó bổ sung dynamic palette theo wallpaper. Không thay đổi theme liên tục nếu wallpaper hoặc trạng thái không đổi.

## 4. Các module giao diện chính

### 4.1. Taskbar / Dock / Top panel — ưu tiên rất cao

- Thiết kế dock nổi dạng capsule/pill, có khoảng hở với cạnh màn hình; giữ vị trí dock hiện tại theo mặc định.
- Nền frosted glass, border nhẹ, shadow và các nhóm icon có khoảng cách đồng nhất.
- Indicator ứng dụng đang chạy và cửa sổ đang focus dễ nhận biết.
- Hover highlight, scale nhẹ hoặc dịch chuyển nhỏ, không gây thay đổi layout hay dịch hitbox bất ngờ.
- Tooltip, preview và animation chuyển đổi trạng thái nhất quán.
- Có thể nhóm workspace, system tray và media control thành các cụm capsule trong top panel, nếu không làm mất chức năng.
- Giữ tương tác Ubuntu Dock hiện tại, gồm click, scroll, drag-and-drop, autohide và phím tắt theo cấu hình của người dùng.
- Ưu tiên tùy biến Ubuntu Dock hiện có hoặc tham khảo upstream Dash to Dock; chỉ thay dock nếu có lý do rõ ràng. Không chạy đồng thời nhiều extension cùng quản lý dock.

### 4.2. Window appearance — ưu tiên rất cao

- Bo góc ngoài cửa sổ, viền mảnh và shadow mềm; phân biệt focused/unfocused bằng màu viền hoặc cường độ highlight.
- Thử border gradient tĩnh nếu API cho phép và chi phí thấp.
- Giữ nguyên các nút điều khiển và vùng resize, không làm sai input region.
- Giữ nội dung ứng dụng opaque theo mặc định để chữ và code dễ đọc.
- Cho phép terminal hoặc ứng dụng được chọn có transparency/blur riêng khi phù hợp.
- Tắt hoặc giản lược bo góc, shadow và blur trên cửa sổ maximized, tiled hoặc fullscreen khi cần.
- Kiểm tra riêng ứng dụng dùng client-side decoration, XWayland, GTK/libadwaita, Qt và Electron. Không hứa hẹn đồng nhất tuyệt đối title bar của tất cả ứng dụng chỉ bằng shell extension.

### 4.3. Window animation — ưu tiên rất cao

| Sự kiện | Ý tưởng hiệu ứng |
|---|---|
| Open | Fade-in kết hợp scale nhẹ |
| Close | Fade-out và scale nhẹ, ngắn hơn open |
| Minimize | Thu về biểu tượng dock nếu API cho phép xác định đích; fallback fade/scale |
| Restore | Chuyển động ngược lại minimize |
| Maximize / unmaximize | Nội suy kích thước và vị trí mượt, không gây nhấp nháy |
| Focus change | Chuyển border/highlight và shadow nhẹ |
| Workspace change | Slide/fade có hướng, giữ semantics GNOME |
| Popup/menu | Fade/scale ngắn, mở từ điểm neo |

Yêu cầu quan trọng: animation có thể bị ngắt khi người dùng thao tác liên tục; dọn trạng thái actor khi hủy animation, khi extension bị disable hoặc khi cửa sổ biến mất. Không làm mất thao tác input, trì hoãn tương tác hoặc vô hiệu hóa thiết lập reduced motion của hệ thống.

Ưu tiên animate opacity, translation và scale thay vì liên tục thay đổi geometry/layout hoặc tính lại blur radius. Đối với animation thật sự cần resize cửa sổ, đo hiệu năng và tránh vòng lặp cập nhật không cần thiết.

### 4.4. Quick Settings, notifications, launcher — giai đoạn sau

- Restyle Quick Settings thành các card bo góc, có tint, trạng thái bật/tắt và transition ngắn.
- Thông báo dạng frosted glass có animation xuất hiện/biến mất nhẹ; không làm mất action, urgency hoặc lịch sử thông báo.
- Launcher/Overview giữ phím Super, tìm kiếm, navigation bằng bàn phím và semantics mặc định; chỉ thay presentation.
- Dashboard có thể bổ sung media controls, lịch và thông tin hệ thống thông qua API phù hợp; không cần tái viết các service đã có.
- Morphing giữa panel và popup là tính năng tùy chọn, chỉ triển khai khi baseline đã ổn định.

## 5. Chiến lược hiệu năng

Mục tiêu là tránh GPU/CPU hoạt động liên tục chỉ để hiển thị một desktop đứng yên. Không mặc định Linux hoặc GNOME nhanh hơn Windows: phải đo trên cùng phần cứng, độ phân giải và workload.

### 5.1. Phân bổ hiệu ứng theo bề mặt

| Bề mặt | Hiệu ứng mặc định | Nâng cao tùy chọn |
|---|---|---|
| Dock/top panel | Static blur + tint + border | Dynamic blur vùng nhỏ |
| Quick Settings | Static frosted hoặc tint | Dynamic blur khi mở |
| Notifications | Tint/static blur | Dynamic blur khi thực sự cần |
| Launcher/Overview | Static blur | Morphing animation |
| Window frame | Radius + shadow nhẹ | Gradient border |
| Nội dung IDE/browser | Opaque | Không ưu tiên blur toàn cửa sổ |
| Terminal | Opaque hoặc alpha có chủ ý | Blur nếu chi phí hợp lý |
| Maximize/fullscreen | Tối giản hiệu ứng không cần | Theo profile |

### 5.2. Nguyên tắc render

- Tận dụng GPU và render pipeline có sẵn; không dùng CPU để blur ảnh màn hình từng frame.
- Cache texture static blur, chỉ invalidate khi wallpaper, monitor geometry, scale hoặc tham số liên quan thay đổi.
- Với dynamic blur, giới hạn region, thử downsampling và blur hiệu quả như Dual Kawase nếu được hỗ trợ; xử lý đúng trường hợp nền thay đổi để tránh stale frame.
- Tránh nested blur, nhiều extension cùng tạo effect hoặc các render pass trùng lặp. Tái sử dụng texture khi pipeline thực tế cho phép.
- Không bắt buộc single-pass nếu thuật toán nhiều pass hiệu quả hơn; benchmark thay vì chọn theo số pass đơn thuần.
- Không polling ở tần suất cao; ưu tiên signal/event và repaint theo nhu cầu. Timer phục vụ chức năng thật phải được cleanup.
- Không chạy shader/animation vô hạn khi UI không đổi. Không giữ effect, actor, signal handler hoặc timer sau disable.
- Tôn trọng fullscreen, idle, reduced motion, power profile và cơ chế compositor; không giả định mọi effect đều có thể vô hiệu hóa tự động trên mọi phiên bản.
- Không dùng định kỳ GPU readback/screenshot để giả lập blur nền nếu chưa có lý do và benchmark rõ ràng.

### 5.3. Quality profiles đề xuất

| Thiết lập | Eco | Balanced (mặc định) | High |
|---|---|---|---|
| Static blur | Nhẹ hoặc tắt | Bật | Bật |
| Dynamic blur | Tắt | Giới hạn popup | Vùng chọn lọc |
| Refraction | Tắt | Tắt | Tùy chọn thử nghiệm |
| Shadow | Nhẹ | Vừa | Vừa |
| Animation | Ngắn, đơn giản | Đầy đủ cơ bản | Thêm morphing |
| Wallpaper palette | Theo sự kiện | Theo sự kiện | Theo sự kiện |

Có thể bổ sung chế độ giảm chất lượng khi dùng pin hoặc khi GPU quá tải, nhưng ưu tiên cấu hình thủ công ban đầu. Nếu tự động thích ứng, dùng ngưỡng và hysteresis hợp lý để tránh bật/tắt effect liên tục; không thêm hệ thống monitoring nặng chỉ để tối ưu giao diện.

## 6. Source code và tài liệu tham khảo

Các link dưới đây là điểm bắt đầu khảo sát, không phải danh sách extension bắt buộc cài đặt. Cần kiểm tra phiên bản tương thích, license và trạng thái bảo trì trước khi reuse code. Không giả định bản GNOME 46 có mọi tính năng của phiên bản mới nhất.

| Nguồn | Mục đích tham khảo |
|---|---|
| [Caelestia Shell](https://github.com/caelestia-dots/shell) | Visual language, palette, capsule, animation, dashboard |
| [Blur My Shell](https://github.com/aunetx/blur-my-shell) | Blur pipeline, static/dynamic blur, effect lifecycle; xác minh shader khả dụng theo phiên bản |
| [Dash to Dock](https://github.com/micheleg/dash-to-dock) | Dock layout, app interaction, indicators |
| [Dash to Panel](https://github.com/home-sweet-gnome/dash-to-panel) | Panel, taskbar layout, workspace và window interaction |
| [Dash2Dock Lite](https://github.com/icedman/dash2dock-lite) | Ý tưởng hover và animation dock |
| [Rounded Window Corners Reborn](https://extensions.gnome.org/extension/7048/rounded-window-corners-reborn/) | Radius, border, shadow và tương thích cửa sổ |
| [Burn My Windows](https://github.com/Schneegans/Burn-My-Windows) | Hook window animation, shader và cleanup |
| [Material You Colors](https://github.com/FrancescoCaracciolo/material-you-colors) | Dynamic palette |
| [Just Perfection](https://extensions.gnome.org/extension/3843/) | Tùy chỉnh GNOME Shell có chọn lọc |
| [GJS Guide](https://gjs.guide/extensions/) | Extension development, API, lifecycle, debugging |
| [GNOME Shell API](https://gnome.pages.gitlab.gnome.org/gnome-shell/) | API các thành phần Shell |
| [Mutter](https://gitlab.gnome.org/GNOME/mutter) | Compositor, Clutter/Cogl và giới hạn kỹ thuật |

Không cần cài tất cả extension tham khảo. Nếu hai extension patch cùng actor, method hoặc effect của GNOME Shell, chọn một implementation chính và kiểm tra conflict trước khi kết hợp.

## 7. Tổ chức dự án đề xuất

Một extension chính được chia module, hoặc một nhóm extension nhỏ độc lập nếu cần bật/tắt riêng biệt. Chưa cần xây dựng framework phức tạp khi chưa xác định đủ tính năng.

```text
ubuntu-glass-ui/
├── README.md
├── docs/
│   ├── proposal.md
│   ├── architecture.md
│   ├── test-plan.md
│   └── compatibility.md
├── extension/
│   ├── metadata.json
│   ├── extension.js
│   ├── prefs.js
│   ├── stylesheet.css
│   ├── schemas/
│   └── src/
│       ├── theme/
│       │   ├── tokens.js
│       │   └── palette.js
│       ├── dock/
│       ├── panel/
│       ├── windows/
│       ├── animations/
│       ├── effects/
│       └── utils/
├── scripts/
│   ├── inspect-environment.sh
│   ├── install.sh
│   ├── backup.sh
│   ├── rollback.sh
│   └── benchmark.sh
└── tests/
```

Đây là cấu trúc gợi ý, chưa phải project skeleton đã triển khai. Tách module theo ownership của UI, giữ một nguồn preferences và quản lý rõ lifecycle `enable()` / `disable()`. Nếu chỉnh sửa extension hiện có, ưu tiên fork hoặc bản local được version-control, không sửa package hệ thống tại chỗ.

## 8. Roadmap triển khai

| Giai đoạn | Phạm vi | Điều kiện hoàn thành |
|---|---|---|
| 0. Baseline & audit | Kiểm tra OS, GNOME, session, GPU, extension hiện có; backup và đo hiệu năng gốc | Có thể khôi phục; biết chính xác phiên bản cần hỗ trợ |
| 1. Visual foundation | Design tokens, theme tĩnh, dock/panel capsule | Giữ toàn bộ tương tác dock; không xuất hiện lỗi shell mới |
| 2. Glass foundation | Static blur, tint, border, shadow | Không có repaint liên tục do extension khi idle |
| 3. Window decoration | Radius, border, focus state, ngoại lệ maximize/fullscreen | Resize, title bar, nút điều khiển vẫn hoạt động |
| 4. Window animation | Open/close, minimize/restore, maximize, workspace | Animation không gây lỗi input hoặc actor tồn dư |
| 5. System surfaces | Quick Settings, notifications, Overview, palette | Không làm mất chức năng, keyboard navigation và readability |
| 6. Advanced glass | Dynamic blur, morphing, shader/refraction tùy chọn | Có benchmark và fallback; đạt ngân sách hiệu năng |
| 7. Hardening | Compatibility, regression, packaging, rollback | Có hướng dẫn cài/gỡ và báo cáo đo trước/sau |

Mỗi giai đoạn nên có commit riêng và kiểm thử thủ công trước khi triển khai giai đoạn tiếp theo. Nếu một tính năng chạm giới hạn GNOME, thử giảm phạm vi hoặc thay bằng hiệu ứng tương đương trước khi cân nhắc đổi compositor.

## 9. Kiểm thử và benchmark

### 9.1. Kiểm tra môi trường ban đầu (read-only)

```bash
cat /etc/os-release
gnome-shell --version
printf 'Session: %s\n' "$XDG_SESSION_TYPE"
gnome-extensions list --enabled
lspci -nnk | grep -A3 -Ei 'VGA|3D|Display'
```

Ghi lại độ phân giải, refresh rate, fractional scaling, số màn hình, power profile và driver GPU. Không tự động nâng cấp distro hay đổi session để phục vụ thử nghiệm nếu chưa có sự đồng ý.

### 9.2. Các kịch bản cần kiểm thử

- Idle desktop, không tương tác, không có video hoặc ứng dụng nền thay đổi nội dung.
- Mở/đóng liên tục cửa sổ, minimize/restore nhanh, Alt+Tab, Super, chuyển workspace.
- Kéo, resize, snap, maximize, fullscreen; mở menu và popup trong lúc animation.
- Terminal, VS Code, Firefox/Chromium, Files, Settings và ứng dụng XWayland nếu có.
- Chạy video, họp chia sẻ màn hình, game fullscreen nếu có; không ảnh hưởng tới input và media.
- Multi-monitor, fractional scaling, sleep/resume, lock/unlock, thay wallpaper, disable/enable extension, logout/login.
- Sử dụng pin, tải CPU/GPU cao và reduced motion; kiểm tra khả năng đọc chữ trên nền sáng/tối.

### 9.3. Metric và tiêu chí nghiệm thu tham khảo

| Metric | Mục tiêu ban đầu |
|---|---|
| Frame budget | 16.67 ms ở 60 Hz; 8.33 ms ở 120 Hz, tính cả workload compositor |
| Frame pacing | So sánh p95/p99 frame time và dropped frames với baseline; không chỉ nhìn FPS trung bình |
| Idle CPU/GPU | Gần baseline; không có hoạt động liên tục do effect khi nội dung đứng yên |
| RAM/VRAM | Không tăng liên tục qua các chu kỳ mở/đóng UI hoặc enable/disable |
| Power | Đo tương đối với baseline trong điều kiện giống nhau; không chấp nhận hao pin đáng kể chỉ vì UI idle |
| Stability | Không có crash, lỗi shell mới lặp lại hoặc tình trạng mất input |
| UX | Không mất shortcut, nút điều khiển, accessibility và chức năng mặc định |

Ví dụ ngưỡng thử nghiệm có thể đặt: median/p95 frame time không xấu đi quá 10% so với baseline trong cùng kịch bản, đồng thời theo dõi số frame vượt budget. Đây là mục tiêu đề xuất, có thể điều chỉnh sau khi đo hệ thống thật. Nếu baseline vốn không đạt refresh rate, không coi ngưỡng tuyệt đối là cam kết.

Công cụ có thể dùng: Sysprof khi phiên bản hỗ trợ profiling GNOME, `intel_gpu_top` cho Intel GPU (cần quyền và package phù hợp), `pidstat`, GNOME Looking Glass, `journalctl`, và công cụ đo power tương thích. Không lấy số FPS của một ứng dụng riêng để kết luận hiệu năng toàn compositor.

Ví dụ xem log:

```bash
journalctl --user -b | grep -Ei 'gnome-shell|mutter|extension'
```

Thực hiện A/B test với cùng wallpaper, monitor, power profile và workload; thử baseline, static glass, dynamic glass và từng module riêng. Ghi lại phiên bản, mẫu đo, điều kiện và kết quả. Manual testing hình ảnh là cần thiết vì coding agent không nhất thiết nhìn thấy hoặc đánh giá được compositor thực tế.

## 10. Backup, rollback và an toàn hệ thống

- Backup cấu hình GNOME hiện tại và danh sách extension trước khi thay đổi. Ví dụ:

```bash
backup_dir="$HOME/gnome-ui-backup-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$backup_dir"
dconf dump /org/gnome/ > "$backup_dir/gnome.dconf"
gnome-extensions list --enabled > "$backup_dir/enabled-extensions.txt"
```

- Nếu thay đổi cấu hình hoặc code extension hiện có, backup thêm thư mục extension tương ứng trong `~/.local/share/gnome-shell/extensions/` và các dữ liệu liên quan. Dump dconf không sao lưu source code hay asset.
- Cài extension thử nghiệm ở user space; không sửa `/usr/share/gnome-shell/` hoặc file do package manager quản lý.
- Đảm bảo mỗi module có thể disable hoặc revert. Dùng Git commit nhỏ, có changelog.
- Nếu có lỗi, ưu tiên disable extension vừa thay đổi bằng `gnome-extensions disable <UUID>` khi session còn hoạt động; logout/login nếu cần. Trên Wayland không dựa vào Alt+F2 rồi `r` để restart Shell như Xorg.
- Nếu cần phục hồi dconf, chỉ nạp subtree bị thay đổi từ backup sau khi xác minh phạm vi. `dconf load /org/gnome/ < backup` có thể ghi đè nhiều preference, không nên dùng như bước đầu tiên.
- Test recovery trong session hoặc user thử nghiệm khi thay đổi có nguy cơ làm mất desktop. Không mặc định rằng lệnh GNOME extension từ TTY luôn kết nối được session bị lỗi.

## 11. Brief dành cho Codex / OpenCode

Có thể dùng phần này cùng toàn bộ tài liệu làm context cho coding agent.

```text
Mục tiêu: phát triển UI Ubuntu lấy cảm hứng từ Caelestia Glass,
nhưng giữ GNOME Shell + Mutter và workflow Ubuntu mặc định.

Trước hết audit môi trường hiện tại ở chế độ read-only:
OS, GNOME Shell, Wayland/Xorg, GPU, extensions, shortcut, dock,
window buttons và cấu hình có liên quan. Không giả định phiên bản.

Đề xuất implementation theo từng module nhỏ:
1. Taskbar/dock và top panel: capsule, tint, static blur, border,
   hover animation; giữ chức năng hiện tại.
2. Window appearance: rounded corners, shadow, focus highlight;
   không ép transparency nội dung ứng dụng.
3. Window animation: open/close, minimize/restore, maximize,
   workspace; hỗ trợ cancel và cleanup.
4. Shared design tokens và quality profiles.
5. Quick Settings/notifications/launcher, sau đó mới thử dynamic
   blur, morphing hoặc refraction nếu có ngân sách hiệu năng.

Ưu tiên API và extension tương thích phiên bản GNOME thực tế.
Tham khảo source code các extension hiện có, kiểm tra license.
Không thay compositor, không patch Mutter, không sửa system files,
không đổi shortcut, window buttons hay workflow nếu chưa được duyệt.

Sử dụng GPU acceleration, cache, invalidation theo event, giới hạn
blur region và render pass. Không polling/repaint liên tục khi idle.
Tôn trọng fullscreen, reduced motion và khả năng truy cập.

Trước khi sửa: đưa ra plan, file bị ảnh hưởng, rủi ro, cách backup
và rollback. Không cài package, dùng sudo, thay session hay thực hiện
thay đổi phá hủy nếu chưa được người dùng đồng ý.

Sau mỗi module: validate, kiểm tra log, chạy test có thể tự động hóa,
cung cấp manual testing checklist và A/B benchmark so với baseline.
Báo cáo giới hạn, conflict, vấn đề chưa xác minh; không khẳng định
hiệu ứng hoạt động hoặc tối ưu nếu chưa kiểm thử thực tế.
```

## 12. Khi nào mới cân nhắc Hyprland?

Chỉ xem xét Hyprland hoặc KDE Plasma/KWin nếu thử nghiệm thực tế chứng minh GNOME/Mutter không đáp ứng một yêu cầu quan trọng, chẳng hạn blur cấp compositor trên nhiều cửa sổ, decoration đồng nhất bất kể toolkit, animation/window rules chuyên sâu, hoặc shell được tái thiết kế gần như hoàn toàn.

Đổi compositor có thể đòi hỏi xây dựng lại hành vi dock, shortcut, workspace và các tích hợp desktop. Vì mục tiêu hiện tại là thay đổi appearance và animation nhưng giữ cách sử dụng Ubuntu, **GNOME + Mutter + custom extensions là phương án khởi đầu hợp lý nhất**.

---

**Kết luận:** Xây dựng một bản Glass UI có nền static frosted glass, capsule dock, cửa sổ opaque với border/radius/shadow nhẹ, animation ngắn và đồng nhất. Chỉ bổ sung dynamic blur hoặc liquid glass ở nơi tạo ra giá trị thị giác rõ ràng và sau khi đo hiệu năng. Đẹp, mượt, dễ sử dụng, ít tài nguyên và có thể rollback là các tiêu chí ngang hàng; không đánh đổi chức năng Ubuntu để đạt hiệu ứng trang trí.
