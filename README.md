# Taskbar Runner

![Taskbar Runner Preview](assets/preview.png)

Game **platformer 2D pixel-art** siêu nhẹ, mã nguồn mở, chạy ngay trên **thanh Taskbar của Windows 10/11** — biến chính các ứng dụng đang ghim & đang mở của bạn (Chrome, VS Code, Zalo, Terminal, Explorer...) thành bệ nhảy, bệ lò xo và điểm thưởng theo thời gian thực, kèm phím **Boss Key ẩn trong 0ms** khi sếp đi qua.

100% hình ảnh pixel & âm thanh 8-bit tự thiết kế gốc. Không cần server, không thu thập dữ liệu, không quảng cáo, miễn phí hoàn toàn theo giấy phép MIT.

---

## Mới trong bản `v1.1.0`

- **Nhảy đúp (Double Jump):** bấm `Space` lần 2 ngay trên không để nhảy vượt hộp `?`, quái hoặc ăn xu cao dễ dàng (đạp bệ lò xo xanh hay dẫm quái cũng tự hồi lượt nhảy).
- **Hệ thống 3 Tim & Game Over mượt:** dính quái từ hai bên mất 1 tim; hết 3 tim hiện gọn `GAME OVER` ngay góc Taskbar — bấm **`Space`** để chơi lại từ `Stage 1` ngay lập tức.
- **3 Power-Up bung ra từ hộp `?`:**
  - **☕ Cà Phê Tăng Tốc (`TURBO CA PHE`):** chạy nhanh hơn trong 6 giây kèm vệt lửa pixel.
  - **🛡️ Khiên Xanh (`KHIEN +1`):** bao quanh nhân vật viền xanh phát sáng, đỡ miễn phí 1 cú va chạm quái.
  - **❤️ Hồi Tim (`+1 TIM`):** tự ưu tiên xuất hiện khi bạn đang mất tim.
- **Cột Cờ Về Đích qua màn (`Stage 1 → 2 → 3...`):** ăn đủ 100% xu vàng trong màn sẽ bật **Cột Cờ Về Đích** ở đầu bên kia thanh Taskbar — chạy tới chạm cờ để nhận thưởng `STAGE CLEAR` rồi sang màn khó hơn!
- **Ảnh minh họa `assets/preview.png`** render trực tiếp từ engine thật.

---

## Tính năng nổi bật

- **Biến chính ứng dụng trên Taskbar thành màn chơi:**
  - **App đang ghim (chưa mở):** thành **bệ gạch** nằm khớp đúng tọa độ icon thật để nhảy lên đứng.
  - **App đang chạy:** thành **bệ lò xo viền xanh** giúp nhân vật nảy cao hơn để ăn xu & power-up trên cao.
  - **App đang dùng (Active):** thành **trạm nghỉ viền vàng** — ở chế độ *Chill*, nhân vật tự chạy về ngồi ngủ gật trên nóc app bạn đang làm việc.
  - **App có thông báo mới (Zalo / Teams / Slack / Discord):** kích hoạt sự kiện **PING BONUS!** kèm cốc cà phê thưởng & quái mini *Deadline* để đạp lấy combo.
  - **Tự đồng bộ bố cục thật:** hỗ trợ cả Taskbar Windows 11 căn giữa (tự trượt theo mượt mà khi bạn mở/đóng app) lẫn Windows 10 căn trái, luôn giữ trống khu vực đồng hồ System Tray.
- **Thiết kế kín đáo — không làm ảnh hưởng công việc:**
  - **Xuyên chuột 100% (Click-Through):** bấm vào nút Start, Chrome, VS Code, Zalo hay khay đồng hồ vẫn hoạt động hoàn toàn bình thường.
  - **Boss Key ẩn tức thì 0ms (`Esc` khi đang chơi, hoặc `Ctrl + Shift + Space` mọi lúc):** ẩn sạch game ngay lập tức, tạm dừng vòng lặp, tắt tiếng và đổi icon khay hệ thống sang chấm xám trung tính.
  - **Tự nhả phím khi quay lại làm việc:** khi đang ở *Play Mode*, chỉ cần bạn gõ chữ bình thường, bấm phím tắt (`Ctrl+C`, `Alt+Tab`) hoặc chuyển sang cửa sổ khác → game tự chuyển về *Chill Mode* và trả lại bàn phím 100%.
  - **Tự ẩn khi bật Fullscreen & tự làm mờ khi xem trước Taskbar:** không che slide trình chiếu, video toàn màn hình hay khung xem trước cửa sổ.
  - **Mặc định tắt tiếng:** hiệu ứng âm thanh 8-bit có thể bật/tắt tùy ý ở khay hệ thống.
- **2 nhân vật pixel gốc đổi nhanh 1-click:** **🐱 Pixel Cat (Mèo Pixel)** và **💻 Pixel Dev (Dev Văn Phòng)**.

---

## Tải về & Chơi ngay (Không cần cài Python)

1. Vào trang [**Releases**](https://github.com/hoangquocviet-dev/taskbar-runner/releases/latest) và tải file **`TaskbarRunner.exe`**.
2. Bấm đúp chạy **`TaskbarRunner.exe`** — nhân vật sẽ xuất hiện ngay trên thanh Taskbar ở **Play Mode** (điều khiển ngay bằng `← / → / Space` hoặc `A / D / W`).
3. Bấm **`Alt + G`** để chuyển sang **Chill Mode** (tự đi dạo/ngủ gật lúc làm việc), hoặc bấm **`Esc`** để ẩn ngay 0ms!

---

## Phím điều khiển

| Phím / Thao tác | Chức năng |
|---|---|
| **`Alt + G`** | Bật / tắt **Play Mode** ↔ **Chill Mode** (cũng dùng để hiện lại sau khi bấm Boss Key) |
| **`←` / `→`** hoặc **`A` / `D`** | Di chuyển trái / phải *(chỉ hoạt động trong Play Mode)* |
| **`Space` / `↑` / `W`** | Nhảy / **Nhảy đúp** trên không / Bấm lại để chơi lại khi `GAME OVER` |
| **`Esc`** | **Boss Key ẩn 0ms** *(khi đang ở Play Mode)* |
| **`Ctrl + Shift + Space`** | **Boss Key toàn cục 0ms** *(ẩn tức thì ở mọi chế độ)* |
| **Icon ở khay hệ thống (System Tray)** | Click trái để chuyển Play/Chill; click phải để đổi nhân vật, bật/tắt âm thanh, bật Stealth HUD (ẩn bảng điểm), hoặc thoát |

---

## Chạy từ mã nguồn (Dành cho lập trình viên)

Yêu cầu: Windows 10/11, Python 3.11+

```bash
git clone https://github.com/hoangquocviet-dev/taskbar-runner.git
cd taskbar-runner
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python main.py
```

Chạy bộ unit test:

```bash
python -m pytest -v
```

Tự đóng gói file `.exe` độc lập:

```bash
pyinstaller --noconfirm --clean TaskbarRunner.spec
```

---

## Giấy phép

Phát hành theo [MIT License](LICENSE) — hoàn toàn miễn phí để sử dụng, chỉnh sửa và chia sẻ. Nếu thấy vui bạn cho repo xin 1 ⭐ để theo dõi các bản cập nhật mới nhé!
