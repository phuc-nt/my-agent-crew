// The words for an agent's browser recipes on its page: each recipe, how it ran on each way,
// where its call stands, a fix the agent proposed, and going back a version.
import type { RecipeEffect, RecipeStatus } from "../../api/types";

const ways = { steps: "Theo bước", api: "Lời gọi từ trang", http: "Không cần trình duyệt" } as const;

export const viRecipes = {
  recipes: {
    title: "Recipe",
    hint: "Việc agent đã lưu để làm lại trên trang. Chạy đủ số lần khớp thì recipe chuyển sang lời gọi nhanh hơn, không tốn token.",
    empty: "Agent chưa lưu recipe nào. Agent lưu bằng browser_recipe_save sau khi làm xong một việc trên trang.",
    list: "Các recipe",
    shared: "dùng chung",
    effect: { read: "chỉ đọc", write: "ghi", send: "gửi đi", delete: "xoá" } satisfies Record<RecipeEffect, string>,
    status: { new: "chưa chạy", unverified: "chưa chạy thử", ok: "chạy được", broken: "hỏng" } satisfies Record<RecipeStatus, string>,
    failsInRow: (count: number) => `hỏng ${count} lần liên tiếp`,
    ways,
    rung: (way: keyof typeof ways, ok: number, runs: number, seconds: number) =>
      `${ways[way]}: ${ok}/${runs} lần được, trung bình ${seconds.toLocaleString("vi-VN")} giây`,
    call: (page: string, browserless: string) => `Lời gọi: từ trang ${page}, không cần trình duyệt ${browserless}`,
    callState: { candidate: "đang thử", verified: "đã tin" },
    lastError: (error: string) => `Lỗi lần cuối: ${error}`,
    unreadable: (error: string) => `Tệp không đọc được: ${error}`,
    versions: (count: number) => `${count} phiên bản`,
    showFile: "Xem tệp",
    loading: "Đang tải…",
    proposal: (why: string) => `Agent đề xuất bản sửa${why ? `: ${why}` : "."}`,
    accept: "Nhận bản sửa",
    acceptNamed: (name: string) => `Nhận bản sửa của ${name}`,
    accepting: "Đang nhận…",
    rollback: "Về bản trước",
    rollbackNamed: (name: string) => `Về bản trước của ${name}`,
    rollingBack: "Đang trả về…",
    acceptNote: "Bản sửa được giữ ở trạng thái chưa chạy thử: lần chạy đầu sẽ hỏi bạn như mọi recipe mới.",
  },
};
