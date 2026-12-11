# Backlog

## [Vừa] Nghe thử và chỉnh tham số các gói bộ lọc âm thanh

`audio-filters/avs-filter-mind` và `audio-filters/avs-filter-fx` (18 hiệu ứng) mới được chỉnh theo lý thuyết và đo mức âm trên một tiếng nói tổng hợp (lệch so với giọng gốc trong khoảng 3 dB, riêng hai hiệu ứng thì thầm nhỏ hơn có chủ ý), chưa ai nghe bằng tai trên giọng thật. Cần nghe trong editor và chỉnh lại: độ vang của `cave`, `hall`, `ghost`, `dream` (reverb `room_size` trên 0,85 vang lâu hơn 3 giây preroll của editor nên phần đuôi sau 3 giây bị cắt ở ranh khối), độ rè của `telephone`, `radio`, `megaphone`, và `whisper` có nghe ra tiếng thở hay chỉ là tiếng xì.

## [Thấp] Kiểu chữ và kiểu phụ đề AI Video Studio chưa port được

Gói `text-styles/` chỉ giữ phần tĩnh viết được bằng schema `text-style`/`subtitle-style` hiện có. Các kiểu dưới đây bị bỏ vì cần thứ editor chưa có; làm được khi editor có shader chữ, hạt, texture, blend hoặc chuyển động theo từng ký tự.

- Kiểu chữ `Đánh máy` (`type`) và `Lật chữ` (`tumble`): phần đáng giá là hiệu ứng theo từng ký tự; chỉ giữ màu thì tên kiểu gây hiểu nhầm.
- Kiểu phụ đề HyperFrames: `hf_glitch_rgb` (tách kênh RGB, scanline), `hf_particle_burst` (nổ hạt), `hf_matrix_decode` (xáo ký tự), `hf_blend_difference` (mix-blend difference), `hf_texture` (tô texture), `hf_parallax_layers` (nhiều lớp chữ trôi).
- `bc_holo` (tấm HUD, góc chéo, vạch âm thanh động) và `multicam` (màu theo người nói).
- Phần động của các kiểu đã port: gradient chữ (`hf_gradient_fill`, nền gradient của `transform`), emoji bật (`hf_emoji_pop`), từ đập từng từ (`hf_kinetic_slam`), lau chữ (`hf_clip_wipe`), đổi độ đậm (`hf_weight_shift`), hai cỡ chữ trong một clip (`print_kdoc`, `mt_result`, `ex_pp`, `hf_editorial_emphasis`). Mục `karaoke` của từng kiểu đã ghi sẵn thông số cho lúc editor vẽ được.
