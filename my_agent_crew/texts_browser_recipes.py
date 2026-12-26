"""Lời của recipe trong browser: tìm phần tử theo role và tên, chạy và lưu recipe."""

# Phần tử gọi theo role và tên.
TARGET_BAD = (
    "`target` nhận `role` và `name` như outline in ra (role button, name Tìm), thêm `within` "
    "(tên phần tử bao quanh nó) và `nth` (1 là cái đầu trong nhiều cái) khi cần. Trong recipe "
    '`nth` có thể là đúng một tham số, "{{n}}".'
)
TARGET_NTH = "`nth` ra «{value}»; nó nhận số đếm từ 1 đến {most}."
TARGET_MISSING = "Trang không có {role} nào tên «{name}». Gọi browser_snapshot để xem trang."
TARGET_AMBIGUOUS = (
    "Có {count} phần tử là {role} tên «{name}». Thêm `within` hoặc `nth`, hoặc dùng ref."
)
TARGET_RESOLVED = "Phần tử đó là {role} «{name}»."
PARAM_TARGET = (
    "Thay cho ref và name: phần tử theo `role` và `name` như outline in ra, thêm `within` (tên "
    "phần tử bao quanh nó) và `nth` (1 là cái đầu trong nhiều cái) khi một cái chưa đủ."
)

# File recipe, đọc và kiểm tra.
RECIPE_YAML = "Recipe không phải YAML đọc được: {error}"
RECIPE_KEYS = "Recipe không có khóa {keys}."
RECIPE_NAME = "Tên recipe gồm chữ thường, số và gạch ngang, tối đa 60 ký tự."
RECIPE_NAME_FILE = "File của recipe {name} ghi tên một recipe khác."
RECIPE_HOSTS = "Recipe liệt kê các host nó vào ở `hosts`, ít nhất một."
RECIPE_STEPS = "Recipe có từ 1 đến {most} bước."
RECIPE_NO_EXPECT = (
    "Bước cuối nói điều gì cho thấy nó đã chạy đúng: một `expect`, hoặc bước wait, assert hay read."
)
RECIPE_EFFECT = "`effect` là một trong {effects}."
RECIPE_EFFECT_LOW = "Recipe có thao tác trên trang thì không là `effect: read`."
RECIPE_SHARED_PROFILE = "Recipe chung của crew chạy trên profile mới và không ghi profile nào."
RECIPE_PROFILE_NOT = (
    "Recipe {name} ghi profile {profile}, nhưng agent này không được cho mượn profile đó: ghi"
    " một trong {granted} hoặc bỏ trống."
)
RECIPE_RETURNS = "`returns` là tên mà một bước read hay extract giữ ở `as`."
RECIPE_PARAM_BAD = "Tham số {name} là `type: string` hoặc `type: integer`."
RECIPE_PARAM_PATTERN = "Tham số {name} là chữ nên cần `pattern` mà giá trị của nó khớp."
RECIPE_URL_BAD = "Recipe chỉ mở địa chỉ http hoặc https, không mở {url}."
RECIPE_URL_HOST = "Tham số không bao giờ đứng trong host hay scheme: {url}."
RECIPE_URL_OUTSIDE = "Host {host} không thuộc các host của recipe."
RECIPE_UNKNOWN = "Không có recipe {name}."
RECIPE_NO_OLDER = "Recipe {name} không còn giữ phiên bản cũ hơn."
RECIPE_NO_PROPOSAL = "Recipe {name} không có bản sửa đề xuất với phiên bản đó."
RECIPE_BUSY = "Một recipe của agent này đang chạy. Thử lại khi nó xong."
RECIPE_PACED = (
    "Recipe {name} phải chờ: {host} chỉ được chạy tối đa một lần mỗi {minutes} phút "
    "(browser_min_interval). Chạy lại sau {left} phút."
)
STEP_BAD = "Bước {step} là một trong {kinds}, có thể kèm `intent` và `expect`."
STEP_ACT_BAD = "`kind` của bước act là một trong {kinds}."
STEP_ACT_TARGET = "Bước act gọi phần tử bằng `target` (role và name)."
STEP_ACT_NEEDS = "Bước act loại {kind} cần `{what}`."
STEP_READ_BAD = "Bước read cần `query`; `as` là tên của cái nó giữ."
STEP_READ_NONE = "Bước này không tìm thấy gì để giữ."
STEP_ASKS = "Phần tử «{name}» có chữ «{word}», mà chưa ai đồng ý cho lần chạy này."
STEP_LEFT_HOSTS = "Trang đã sang {host}, không thuộc các host của recipe."
EXPECT_BAD = (
    "`expect` là một trong: role và name của phần tử, chữ trên trang, hoặc mẫu url; kèm "
    "`seconds` tối đa 60."
)
EXPECT_URL = "địa chỉ khớp {pattern}"
EXPECT_TEXT = "chữ «{text}»"
EXPECT_ELEMENT = "{role} tên «{name}»"
EXPECT_UNMET = "Sau {seconds} giây trang vẫn chưa có {what}."
PARAM_UNKNOWN = "Không có tham số {names}."
PARAM_MISSING = "Tham số {name} chưa có giá trị."
PARAM_WRONG = "Tham số {name} không đúng kiểu."
PARAM_PATTERN = "Giá trị của tham số {name} không khớp pattern của nó."

# Chạy, lưu và sửa recipe.
RECIPE_DESCRIPTION = (
    "Chạy một recipe đã lưu: việc trong browser được lưu một lần rồi làm lại từng bước không "
    "cần model, nhanh và rẻ hơn tự làm. Dùng nó mỗi khi có recipe hợp. Bước nào hỏng sẽ nói "
    "bước nào và vì sao; recipe hỏng hai lần thì bị đánh dấu broken tới khi được sửa. "
    "Các recipe: {names}."
)
PARAM_RECIPE_NAME = "Tên recipe."
PARAM_RECIPE_PARAMS = "Giá trị các tham số của recipe, theo tên."
RECIPE_DONE = "Recipe {name} chạy xong trong {seconds} giây."
RECIPE_FAILED = "Recipe {name} dừng ở bước {step} ({intent}): {reason}"
RECIPE_BROKEN = (
    "Recipe {name} đang hỏng ({error}), {hours} giờ nữa mới được chạy thử lại. "
    "Sửa bằng browser_recipe_fix hoặc tự làm việc đó."
)
RECIPE_NOW = "Recipe lúc này, để sửa bằng browser_recipe_fix:\n```yaml\n{yaml}\n```"
RECIPE_NEEDS_ACT = "Recipe {name} thao tác trên trang, mà browser của agent này chỉ đọc."
ASK_RECIPE_FIRST = "Recipe {name} thao tác trên trang và chưa chạy lần nào từ khi được viết."
ASK_RECIPE_EFFECT = "Recipe {name} là `effect: {effect}`."
ASK_RECIPE_HOSTS = "Recipe {name} vào host ngoài danh sách của agent này: {hosts}."
ASK_RECIPE_STEP = "Recipe {name}, bước {step}: phần tử «{element}» có chữ «{word}»."
ASK_RECIPE_SAVE = "Lưu recipe {name} ({effect}, host {hosts}) với các bước:\n{steps}"
SAVE_DESCRIPTION = (
    "Lưu việc vừa làm trong browser thành recipe để lần sau chạy lại không cần model. Đưa "
    "`name` và các giá trị thay đổi giữa các lần chạy ở `params` (mỗi cái kèm giá trị lần này "
    "và một `pattern`), hoặc cả recipe ở `yaml`. Recipe chỉ đọc được chạy thử ngay và giữ lại "
    "nếu chạy được; recipe có thao tác thì hỏi người trước."
)
PARAM_SAVE_YAML = "Cả recipe dạng YAML, thay cho việc vừa làm."
PARAM_SAVE_PARAMS = (
    "Tham số theo tên, mỗi cái là object có `value` (giá trị lần này), `pattern` (biểu thức "
    "chính quy mà giá trị khớp) và `type` (string hoặc integer)."
)
PARAM_SAVE_DESCRIPTION = "Recipe làm gì, trong một dòng."
PARAM_SAVE_RETURNS = "Tên mà một bước read hay extract giữ ở `as`, để trả lời bằng nó."
PARAM_SAVE_VALUES = "Giá trị để chạy thử recipe, theo tên tham số."
NOTHING_DONE = "Từ lần lưu recipe trước chưa làm gì trong browser."
PARAM_NOT_IN_RUN = "Giá trị của tham số {name} không xuất hiện trong việc vừa làm."
RECIPE_SAVED = "Đã lưu recipe {name}, phiên bản {version}."
RECIPE_SAVED_UNTRIED = "Đã lưu recipe {name}, phiên bản {version}, chưa chạy lần nào."
FIX_DESCRIPTION = (
    "Sửa một recipe bị hỏng: đưa `name`, cả recipe đã sửa ở `yaml` và `why`. Bản sửa không "
    "được đổi `effect`. Recipe chỉ đọc được chạy thử ngay và dùng luôn nếu chạy được; bản sửa "
    "của recipe có thao tác được gửi cho người như một đề xuất."
)
PARAM_FIX_WHY = "Trang đã đổi gì và bản sửa xử lý thế nào."
RECIPE_FIX_EFFECT = "Bản sửa giữ nguyên effect của recipe ({effect})."
RECIPE_FIXED = "Recipe {name} đã được sửa và chạy được, phiên bản {version}."
RECIPE_PROPOSED = "Bản sửa recipe {name} chờ người duyệt, phiên bản {version}."

# Thông báo trong inbox.
NOTICE_BROKEN_TITLE = "Recipe {name} hỏng"
NOTICE_BROKEN = "Recipe {name} hỏng hai lần liền ({error}). Agent sẽ tự làm tới khi nó được sửa."
NOTICE_PROPOSAL_TITLE = "Bản sửa recipe {name} chờ duyệt"
NOTICE_PROPOSAL = (
    "Có bản sửa cho recipe {name} (phiên bản {version}): {why}\nDuyệt trong trang recipe."
)


# Lời gọi của recipe: khối `api:`, gọi từ một trang hoặc không cần browser.
API_BAD = "Khối `api` không dùng được ở `{what}`: xem định dạng recipe."
API_HEADERS = "Request của `api` chỉ gửi các header: {names}."
API_EFFECT_LOW = "Lời gọi {method} ít nhất là `effect: {least}`."
API_EFFECT_HIGH = "Lời gọi là `effect: {effect}`, cao hơn `{recipe}` của chính recipe."
API_RETURNS = "`api.returns` đặt tên theo những gì các bước của recipe đọc, trong số: {names}."
API_STATUS = "Lời gọi trả về {status}, không phải {wanted}."
API_NOT_JSON = "Lời gọi không trả về JSON."
API_MISSING = "Câu trả lời của lời gọi không có gì ở `{path}`."
API_NO_PAGE = "Lời gọi không có trang để gọi từ đó: thêm `api.page`."
API_PRIME = "Không tìm thấy token `{name}` mà lời gọi cần."
API_REDIRECT = "Site chuyển lời gọi đi chỗ khác."
API_SIGNED_OUT = "Site trả về {status}: phiên cần tới browser."
API_BROWSER_UP = "Lời gọi cần browser: browser đang mở, hoặc chưa có phiên nào được giữ."
ASK_API_WORD = "Lời gọi của recipe {name} có từ «{word}» (ở {part})."
ASK_API_FIRST = "Recipe {name} gọi thẳng site lần đầu: {method} {url} {body}"
