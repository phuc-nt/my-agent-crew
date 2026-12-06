"""The words about a browser a person takes over (a Live View, a hand-off to the owner, a
named profile another agent holds), in the owner's language. `PAGE_*` are the Live View
page's; the others are read by a model or shown on an approval card."""

HELD = (
    "Lúc này không dùng được trình duyệt: chủ đang thao tác trong đó (Live View). Đợi chủ xong "
    "rồi gọi lại browser_navigate."
)
BUSY = (
    "Hồ sơ trình duyệt {profile} đang được agent {holder} dùng. Mỗi lúc chỉ một agent giữ hồ "
    "sơ này; thử lại sau vài phút."
)

HANDOFF_DESCRIPTION = (
    "Trao trình duyệt cho chủ làm một bước chỉ người làm được: đăng nhập, mã gửi về điện thoại, "
    "captcha, một lựa chọn agent không được tự quyết. Chủ mở trang agent đang đứng trong Live "
    "View, làm xong rồi trả lời; lệnh trả về khi chủ xong. Ghi rõ trong `reason` chủ cần làm gì."
)
PARAM_REASON = "Chủ cần làm gì trong trình duyệt, một hai câu."
ASK_HANDOFF = (
    "Agent cần chủ trong hồ sơ trình duyệt {profile}: {reason}\nMở Live View: {link}\n"
    "Xong thì bấm Duyệt; Từ chối để agent bỏ qua bước này."
)
HANDOFF_DONE = (
    "Chủ đã xong trong hồ sơ trình duyệt {profile}. Xem lại trang (browser_snapshot) trước khi "
    "làm tiếp."
)
HANDOFF_IN_JOB = (
    "Job này không có ai theo dõi nên không trao trình duyệt cho người được.\n"
    "fix: mở Live View của hồ sơ trình duyệt {profile} và {reason}, rồi chạy lại job."
)

PAGE_TITLE = "Live View: {profile}"
PAGE_DONE = "Xong"
PAGE_EXTEND = "Thêm 15 phút"
PAGE_TEXT = "Gõ vào đây rồi bấm Gửi (mật khẩu không được lưu)"
PAGE_SEND = "Gửi"
PAGE_UNTIL = "Kết thúc lúc"
PAGE_ENDED = "Live View đã kết thúc. Có thể đóng trang này."
PAGE_PASSWORD = "Mật khẩu để mở Live View"
PAGE_OPEN = "Mở"
PAGE_REFUSED = "Chưa mở được: kiểm tra mật khẩu rồi thử lại."
CONFINED_TITLE = "Không mở"
CONFINED = (
    "Profile trình duyệt {profile} chỉ mở trang của chính nó ({hosts}), nên {host} không được "
    "mở. Hãy mở trang này mà không dùng profile đó."
)
