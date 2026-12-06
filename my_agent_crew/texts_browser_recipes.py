"""Lời của recipe trong browser: tìm phần tử theo role và tên, chạy và lưu recipe."""

# Phần tử gọi theo role và tên.
TARGET_BAD = (
    "`target` nhận `role` và `name` như outline in ra (role button, name Tìm), thêm `within` "
    "(tên phần tử bao quanh nó) và `nth` (1 là cái đầu trong nhiều cái) khi cần."
)
TARGET_MISSING = "Trang không có {role} nào tên «{name}». Gọi browser_snapshot để xem trang."
TARGET_AMBIGUOUS = (
    "Có {count} phần tử là {role} tên «{name}». Thêm `within` hoặc `nth`, hoặc dùng ref."
)
TARGET_RESOLVED = "Phần tử đó là {role} «{name}»."
PARAM_TARGET = (
    "Thay cho ref và name: phần tử theo `role` và `name` như outline in ra, thêm `within` (tên "
    "phần tử bao quanh nó) và `nth` (1 là cái đầu trong nhiều cái) khi một cái chưa đủ."
)
