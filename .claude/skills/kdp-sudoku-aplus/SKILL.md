---
name: kdp-sudoku-aplus
description: >
  Tạo A+ Content (Enhanced Brand Content) cho sách Sudoku KDP đã live. Hỗ trợ 2 dạng:
  Dạng 1 Full Ảnh (text chìm vào ảnh, Amazon field để trống) và Dạng 2 Hybrid (ảnh sạch
  + text Amazon text field có SEO). 4 khuôn mẫu thực chiến từ Top BSR: Quà Tặng/Sức Khỏe,
  Tutorial/Infographic, Số Lượng Khủng, Chất Lượng/Pain-point. Gen PNG mockup vào
  output/{theme_key}/aplus/. Trigger khi user nói: "tao a+ content", "make aplus",
  "a+ content", "aplus sudoku", "lam aplus", "content A+", "a plus content",
  "enhanced brand content", "A+ cho sach", "tao aplus", "kdp a+ content",
  "amazon a+ content", "trang san pham A+".
allowed-tools: Read, Write, Bash, Glob, Grep, AskUserQuestion, TodoWrite
---

# KDP Sudoku A+ Content Generator

Skill tạo kịch bản A+ Content hoàn chỉnh cho sách Sudoku đã live trên Amazon KDP,
dựa trên phân tích Top BSR ngách Sudoku/Puzzle.

---

## Thông số kỹ thuật Amazon (Bất biến)

| Thông số | Giá trị |
|---|---|
| Module type | **Standard Image Header with Text** |
| Kích thước ảnh | **970 × 600 px** |
| Dạng 1 — Amazon text fields | **ĐỂ TRỐNG** — text baked vào ảnh |
| Dạng 2 — Amazon text fields | **ĐIỀN VÀO** (SEO indexed) |
| Số module tối đa (Standard plan) | 7 |
| Thời gian duyệt | 24–48 giờ |

Các ảnh nối tiếp nhau như một landing page dọc. Module 2–4 phải đồng nhất màu nền
để tạo cảm giác liền mạch, chỉ module 1 (Hero) được phép dùng màu nền khác biệt.

---

## Quy trình thực hiện

### BƯỚC 0 — Xác định sách

Nếu user cung cấp `theme_key` → validate `output/{theme_key}/bookinfo.md` tồn tại.
Nếu không có → Glob `output/*/bookinfo.md` → hiển thị danh sách dạng bảng:

```
[theme_key]  |  [title]  |  [audience]  |  [puzzle_count] puzzles
```

→ AskUserQuestion: Chọn sách nào?

### BƯỚC 1 — Đọc dữ liệu sách

Read `output/{theme_key}/bookinfo.md`. Extract từ JSON fence:

| Field | Dùng để |
|---|---|
| `title` | Copy tham khảo |
| `puzzle_count` | Con số chính trên Hero Banner |
| `difficulty_distribution` | Số puzzle từng cấp + nội dung checklist |
| `audience` | Đề xuất khuôn mẫu phù hợp |
| `page_size` | Ghi chú kích thước vật lý |
| `font_size_pt` | Spec "Large Print" (nếu có) |
| `actual_page_count` | Ước tính vị trí trang giải đáp |
| `kdp_listing.description_html` | Tham khảo USP, benefit |
| `kdp_listing.keywords_7` | Không lặp lại trong A+ copy |

Infer cấu trúc interior.pdf:
- Trang 1–2: Title page + Copyright
- Trang 3–4 (adults) / 3–6 (kids): How-to-play / Tutorial
- Puzzle section bắt đầu: ~trang 5 (adults) / ~trang 7 (kids)
- Khối Easy: từ trang puzzle_start → puzzle_start + easy_count - 1
- Khối Medium: tiếp theo sau Easy
- Solutions section: ~25% cuối file

### BƯỚC 2 — Chọn Dạng → Chọn Khuôn mẫu

**Bước 2a — Chọn Dạng:**

```
AskUserQuestion:
Option A — "Dạng 1: Full Ảnh"
  → Toàn bộ text thiết kế chìm vào ảnh. Amazon text field để TRỐNG.
  → Visual mạnh, phù hợp muốn trang sản phẩm trông như landing page.
Option B — "Dạng 2: Hybrid (Ảnh + Text Amazon)"
  → Ảnh sạch, chỉ chứa mockup. Text copy-paste vào Amazon Headline/Body.
  → Copy được Amazon index SEO. Dễ chỉnh sửa sau mà không cần redesign ảnh.
```

**Bước 2b — Chọn Khuôn mẫu trong Dạng đã chọn:**

Nếu chọn **Dạng 1 (Full Ảnh)**:
```
Option A — "Khuôn mẫu 1: Quà Tặng & Sức Khỏe" (Adults/Seniors, 4 ảnh)
  Pattern: Rody Publishing Top BSR — số lớn + radial benefits + checklist + gift CTA.
  CLI: python scripts/generate_aplus.py --theme {theme} --template 1
Option B — "Khuôn mẫu 2: Kids Animal/Ocean" (Kids 6-12, 4 ảnh)
  Pattern: gpt-image-2 full composition cho Hero+Gift, real PDF pages cho Features+Quiz.
  CLI: python scripts/generate_aplus.py --theme {theme} --template 2
```

Nếu chọn **Dạng 2 (Hybrid)**:
```
Option C — "Khuôn mẫu 3: Số Lượng Khủng" (Sách dày ≥400 puzzles, 3 module)
  Pattern: Nova Publishing 1000+ — minimalist, ảnh sạch + Amazon text SEO.
  CLI: python scripts/generate_aplus.py --theme {theme} --template 3
Option D — "Khuôn mẫu 4: Chất Lượng & Pain-point" (Premium quality, 5 module)
  Pattern: Mind & Logic Books 2026 — dark premium, verified by hand, infographic.
  CLI: python scripts/generate_aplus.py --theme {theme} --template 4
```

Logic đề xuất tự động:
- `audience` = `kids_*` → đề xuất Khuôn mẫu 2 (Dạng 1)
- `audience` = `adults/seniors`, `puzzle_count` ≥ 400 → đề xuất KM3 (Dạng 2)
- `audience` = `adults/seniors`, `puzzle_count` < 400 → đề xuất KM4 (Dạng 2)
- KM1 (Dạng 1): khi muốn visual mạnh, emotion-driven cho adults
- Dạng 1 vs 2: luôn hỏi user, không tự đoán

### BƯỚC 3 — Nhận Competitor Reference (Optional)

```
AskUserQuestion: Bạn có muốn paste copy/mô tả A+ của đối thủ không?
Option A: Có — paste vào đây
Option B: Bỏ qua, dùng template mặc định
```

Nếu có competitor data → phân tích headline formula, benefit claims, visual pattern
→ điều chỉnh copy và image direction trong output cho phù hợp.

### BƯỚC 4 — Tạo kịch bản thiết kế

In kịch bản theo khuôn mẫu đã chọn (xem chi tiết bên dưới).
Mỗi module xuất ra theo cấu trúc sau — BẮT BUỘC đúng format để user dễ copy.

**Format output cho Dạng 1 (Full Ảnh):**
```
---
## ẢNH [N] — [Tên module]
**Amazon Module Type:** Standard Image Header with Text
**Kích thước:** 970 × 600 px
**Amazon Headline:** [ĐỂ TRỐNG]
**Amazon Body Text:** [ĐỂ TRỐNG]

### Chỉ đạo hình ảnh
[Màu nền, bố cục, vị trí element, tỷ lệ chia panel]

### Trang PDF cần extract
[Trang số X từ output/{theme_key}/interior.pdf — mục đích gì]

### Text Overlay (thiết kế trên Canva — text chìm vào ảnh)
[CHÍNH XÁC text cần chèn, font style, màu sắc hex, vị trí]

### Alt Text (bắt buộc khi upload Amazon)
[Mô tả ảnh]

### Prompt gen ảnh nền (Gemini/AI renderer)
[Prompt tiếng Anh]
---
```

**Format output cho Dạng 2 (Hybrid):**
```
---
## MODULE [N] — [Tên module]
**Amazon Module Type:** Standard Image Header with Text
**Kích thước ảnh:** 970 × 600 px

### HÌNH ẢNH (Thiết kế trên Canva — ảnh SẠCH, ít text)
[Mô tả: màu nền, mockup sách, trang PDF cần extract, bố cục]
[KHÔNG nhúng nhiều text vào ảnh — chỉ logo/badge nhỏ nếu cần]

### VĂN BẢN AMAZON ← COPY-PASTE VÀO ĐÂY
┌─────────────────────────────────────────────┐
│ Headline (≤160 chars):                      │
│ [text headline — được Amazon index SEO]     │
│                                             │
│ Body (≤1000 chars):                         │
│ [text body — bullet points hoặc paragraph]  │
└─────────────────────────────────────────────┘

### Alt Text (bắt buộc)
[Mô tả ảnh]

### Prompt gen ảnh nền (Gemini/AI renderer)
[Prompt tiếng Anh]
---
```

### BƯỚC 5 — Tạo PNG mockup

Tạo thư mục `output/{theme_key}/aplus/` nếu chưa có, sau đó chạy:

```bash
python scripts/generate_aplus.py --theme {theme_key} --template {N}
```

**Mapping template:**
| Khuôn mẫu | `--template` | Dạng | Modules | AI Model |
|---|---|---|---|---|
| KM1 Gift/Health | `1` | Dạng 1 Full Ảnh | 4 PNG | gpt-image-2 + Pillow |
| KM2 Kids Animal/Ocean | `2` | Dạng 1 Full Ảnh | 4 PNG | gpt-image-2 full AI (M1+M4), Pillow PDF (M2+M3) |
| KM3 Minimalist Volume | `3` | Dạng 2 Hybrid | 3 PNG | gpt-image-2 + Pillow |
| KM4 Premium Quality | `4` | Dạng 2 Hybrid | 5 PNG | gpt-image-2 + Pillow |

Script tự động:
1. Đọc `bookinfo.md` (không cần DB)
2. Extract trang PDF thật bằng pdf2image + Poppler (Windows: `C:\Program Files\poppler\Library\bin`)
3. Tạo 3D book tilt bằng Pillow perspective transform (từ `cover.png`)
4. Gọi **OpenAI gpt-image-2** cho AI scenes — nhận `cover.png` làm reference input
5. Fallback chain: OpenAI → Gemini → ai33 → Pillow solid bg
6. Lưu PNG vào `output/{theme_key}/aplus/km{N}_module_*.png`

**Output files:**
```
output/{theme_key}/aplus/
├── km1_module1_hero.png         (template 1 — Dạng 1)
├── km1_module2_radial.png
├── km1_module3_checklist.png
├── km1_module4_gift.png
│
├── km2_module1_hero.png         (template 2 — Dạng 1, Kids)
├── km2_module2_features.png
├── km2_module3_quiz.png
├── km2_module4_gift.png
│
├── km3_module1_hero.png         (template 3 — Dạng 2)
├── km3_module2_look_inside.png
├── km3_module3_features.png
│
├── km4_module1_dark_hero.png    (template 4 — Dạng 2)
├── km4_module2_difficulty.png
├── km4_module3_layout.png
├── km4_module4_benefits.png
└── km4_module5_infographic.png
```

**Prereqs:**
- `pip install openai google-genai pdf2image pillow python-dotenv`
- Poppler: tải tại https://github.com/oschwartz10612/poppler-windows/releases → giải nén vào `C:\Program Files\poppler\`
- `.env`: `OPENAI_API_KEY=sk-...` (billing enabled), `GEMINI_API_KEY=...` (fallback)

### BƯỚC 6 — QA Check

Trước khi in kết quả cuối, rà soát toàn bộ:
- [ ] Copy tiếng Anh tự nhiên, điềm đạm, không hứa hẹn phóng đại
- [ ] **Từ cấm tuyệt đối:** "bestseller", "price", "buy now", "reviews", "#1",
      "guaranteed", "cure", "prevent", "treat", "diagnose"
- [ ] Số liệu (puzzle_count, font_size_pt) khớp chính xác với bookinfo.md
- [ ] Không lặp lại từ khóa từ `kdp_listing.keywords_7` (A+ không được index)
- [ ] Mỗi module có đủ 3 thành phần: [Chỉ đạo ảnh] → [Text Overlay] → [Alt Text]

### BƯỚC 7 — Lưu & Báo cáo

1. Write `output/{theme_key}/aplus/aplus_brief.md` — kịch bản đầy đủ
2. Báo cáo danh sách files đã tạo
3. In Amazon Upload Checklist (xem cuối file)

---

## KHUÔN MẪU 1 — Quà Tặng & Sức Khỏe (Adults/Seniors)

*Pattern: Rody Publishing Top BSR — số liệu mạnh, radial benefits, feature checklist, gift CTA.*
*4 ảnh 970×600px. Module 2–4 đồng nhất màu nền sage green để liền mạch.*

---

### ẢNH 1 — Hero Banner

**Mục tiêu:** Gây ấn tượng ngay bằng con số + USP rõ ràng trong 2 giây.

**Chỉ đạo hình ảnh:**
- LEFT panel (55% width): Màu xanh đậm `#1B4332`. Overlay lưới Sudoku 9×9 mờ
  (stroke trắng 1px, opacity 12–15%). Bìa sách 3D tilt 8–10°, drop shadow đậm
  (offset 8px, blur 20px, opacity 70%), chiếm 80–85% chiều cao panel.
- RIGHT panel (45% width): Màu kem sáng `#FFFDE7`.
- Badge nhỏ góc phải trên: "[N] LEVELS" hình ngôi sao hoặc ribbon đỏ.
- KHÔNG có ảnh người, không cảnh thiên nhiên.

**Trang PDF cần extract:** Không cần — dùng `output/{theme_key}/cover.png` làm bìa sách.

**Text Overlay (RIGHT panel, font Extra Bold / Black weight, ALL CAPS):**
```
[puzzle_count]           ← Size ~110–120pt, màu đỏ đậm #B71C1C
[SIZE_LABEL] PRINT       ← "LARGE" nếu large_print=true, "CLEAR" nếu không
SUDOKU PUZZLES           ← Size ~44–48pt, màu navy #1A237E hoặc dark green
TO TRAIN YOUR
BRAIN!
```
→ Ví dụ với puzzle_count=100: **"100 LARGE PRINT SUDOKU PUZZLES TO TRAIN YOUR BRAIN!"**
→ Con số [puzzle_count] phải là element lớn nhất trong ảnh — người nhìn phải thấy ngay.

**Alt Text:** "Cover of [title] — [puzzle_count] large print sudoku puzzles, [N] levels of difficulty"

**Prompt gen ảnh nền (Gemini):**
```
Minimalist product mockup for Amazon listing. Left half: dark forest green background
(#1B4332) with faint 9x9 sudoku grid lines in white at 12% opacity. Right half: light
cream (#FFFDE7). No text, no people, no nature. Studio lighting. 970x600 pixels.
```

---

### ẢNH 2 — Lợi ích tâm lý & sức khỏe (Radial Diagram)

**Mục tiêu:** Kết nối cảm xúc — não bộ, sức khỏe, sự tĩnh lặng.

**Chỉ đạo hình ảnh:**
- Background: Màu sage green nhạt `#E8F5E9`, subtle diamond/checker pattern (opacity 20%).
- CENTER (50% width, 65% height): Ảnh cuốn sách mở (open spread), trang showing sudoku
  grid với số to rõ. Sách chiếm trung tâm ảnh, nhìn hơi từ trên xuống (top-down angle).
- 4 góc của ảnh: Mỗi góc 1 element (icon tròn 60–70px + text ngắn).
- 4 đường/mũi tên màu đỏ cong từ sách ra 4 góc để connect.
- (Optional) Badge nhỏ ở bottom center: "[font_size_pt]-POINT PRINT" nếu large_print=true.

**Trang PDF cần extract:** Trang đầu tiên của Easy section (~trang 5–6) làm mockup sách mở.

**Text Overlay (ALL CAPS, Bold, dark navy `#1A237E`):**
- TOP LEFT: 🧠 (não) icon + `"STRENGTHEN LOGIC\nAND CONCENTRATION"`
- TOP RIGHT: 💡 (bóng đèn) icon + `"STIMULATE\nMENTAL AGILITY"`
- BOTTOM LEFT: 🌿 (thiền/calm) icon + `"REDUCE STRESS\nAND PROMOTE CALM"`
- BOTTOM RIGHT: ⚡ (lightning/energy) icon + `"KEEP YOUR MIND\nSHARP AT ANY AGE"`
- BOTTOM CENTER badge: `"[font_size_pt]-PT LARGE PRINT"` (nếu có, màu đỏ, hình pill)

→ 4 text block phải ngắn gọn, tối đa 3–4 từ mỗi dòng, 2 dòng mỗi block.

**Alt Text:** "Open sudoku book in center with four benefit arrows: strengthen logic, stimulate agility, reduce stress, keep mind sharp"

**Prompt gen ảnh nền (Gemini):**
```
An open puzzle book lying flat, pages showing sudoku grids with large clear numbers.
Light sage green background (#E8F5E9) with subtle diamond tile pattern. Top-down angle,
soft natural lighting. No text on the pages. Clean and airy. 970x600 pixels.
```

---

### ẢNH 3 — Lợi ích vật lý (Feature Checklist)

**Mục tiêu:** Chứng minh chất lượng thực tế bằng trang sách thật.

**Chỉ đạo hình ảnh:**
- Background: Cùng sage green `#E8F5E9` với Ảnh 2 — liền mạch.
- LEFT (45% width): 3–4 trang sudoku từ interior.pdf xếp quạt/chồng nhẹ. Mỗi trang
  nghiêng từ -8° đến +8°, overlap 30%. Trang trên cùng (dễ nhìn nhất) là Easy puzzle
  với grid to, số rõ.
- RIGHT (55% width): Danh sách checklist căn trái hoặc căn giữa.
- KHÔNG có người, KHÔNG decoration thừa.

**Trang PDF cần extract:**
- Trang Easy puzzle 1: ~trang 5 (dùng làm trang trên cùng của fan)
- Trang Easy puzzle 2: ~trang 6
- Trang Medium puzzle 1: ~trang (5 + easy_count)
- 3 trang xếp quạt, trang trên cùng nghiêng 0°, hai trang dưới nghiêng ±8°.

**Text Overlay (RIGHT, màu xanh đậm `#1B5E20` cho dấu tick, navy `#1A237E` cho text):**
```
✓ 9×9 GRID
✓ [N] LEVELS OF DIFFICULTY:
  [list levels from difficulty_distribution,
   e.g. "EASY, MEDIUM, AND HARD"]
✓ LARGE PRINT FOR A
  COMFORTABLE SOLVING
  EXPERIENCE
✓ CLEAN LAYOUT WITH
  SOLUTIONS INCLUDED
```
→ Adapt số levels và tên levels trực tiếp từ `difficulty_distribution` trong bookinfo.md.
→ Dấu ✓: Bold, xanh đậm, size ~36pt. Text: Bold, ALL CAPS, navy, size ~28–32pt.
→ Spacing rộng giữa các dòng (line-height 1.6) — dễ quét mắt.

**Alt Text:** "Fan of sudoku puzzle pages with checkmark list: 9x9 grid, 3 difficulty levels, large print, solutions included"

---

### ẢNH 4 — Gift CTA (Chốt Sale)

**Mục tiêu:** Mở rộng lý do mua — không chỉ cho bản thân, mà còn làm quà.

**Chỉ đạo hình ảnh:**
- Background: Cùng sage green `#E8F5E9` HOẶC chuyển sang warm cream `#FFF8E1`
  nếu muốn cảm giác ấm áp, lễ hội hơn.
- RIGHT (50%): Bìa sách 3D đặt bên cạnh hoặc nhô ra khỏi hộp quà đỏ lớn có nơ vàng.
  Hộp quà mở hé, sách nhìn thấy bên trong. Drop shadow nhẹ.
- LEFT (50%): Text theo chiều dọc.
- KHÔNG có ảnh người, KHÔNG snowflake/xmas-specific (để dùng quanh năm).

**Trang PDF cần extract:** Không cần — dùng `cover.png` + asset hộp quà.

**Text Overlay (LEFT, màu đỏ đậm `#B71C1C`, font Extra Bold):**
```
THE IDEAL GIFT:     ← Size ~52pt, đây là heading lớn nhất

RETIREMENT          ← Size ~34–38pt, Bold, spacing đều nhau
BIRTHDAYS & ANNIVERSARIES
MOTHER'S & FATHER'S DAY
TRAVEL & LEISURE
RECOVERY & WELLNESS
```
→ "THE IDEAL GIFT:" phải lớn hơn hẳn các dòng bên dưới.
→ Các dòng occasions: ALL CAPS, khoảng cách đều, clean, không icon (giống Rody pattern).
→ Điều chỉnh danh sách occasions cho phù hợp audience (ví dụ kids: thêm "BACK TO SCHOOL").

**Alt Text:** "Sudoku book as the ideal gift for retirement, birthdays, Mother's Day, travel, and recovery"

**Prompt gen ảnh nền (Gemini):**
```
A colorful red gift box with gold ribbon bow, partially open, on a light cream background.
Clean product photography, festive but minimal. No text, no confetti, no people.
The box should look like it contains a book. 970x600 pixels, soft lighting.
```

---

## KHUÔN MẪU 2 — Hướng dẫn chơi / Infographic (Kids/Logic-focused)

*Pattern: Murdoku — narrative hook, character-driven, step-by-step tutorial.*
*3–4 ảnh 970×600px. Tone vui nhộn, approachable, không all-caps toàn bộ.*

---

### ẢNH 1 — Hook Nhập vai (Welcome)

**Mục tiêu:** Tạo tò mò, kéo người xem vào câu chuyện.

**Chỉ đạo hình ảnh:**
- Background: Màu tươi sáng phù hợp theme (ví dụ: xanh lá cho animals, xanh dương cho ocean).
- LEFT (40%): Bìa sách 3D + nhân vật minh họa phù hợp theme (động vật, robot, thám tử...).
  Nhân vật có speech bubble nhỏ nếu có thể.
- RIGHT (60%): Text box bo tròn (rounded rectangle, màu trắng với border theme).

**Text Overlay (RIGHT, font Rounded/Friendly — ví dụ Nunito hoặc Fredoka, Mixed Case):**
```
[Character name or emoji], are you ready?

[puzzle_count] SUDOKU PUZZLES
WAITING FOR YOU!

Ages [reading_age_min]–[reading_age_max]

"Welcome! Let's train your brain!"
```
→ Không all-caps toàn bộ — kids content cần tone friendly, sentence case cho body text.
→ Headline vẫn có thể Bold/Caps cho impact.

**Alt Text:** "Cheerful [theme] characters inviting kids ages [min]-[max] to solve [puzzle_count] sudoku puzzles"

---

### ẢNH 2 — Tutorial: Giải thích luật chơi

**Mục tiêu:** Dạy cách chơi bằng hình ảnh, không phải chữ dài.

**Chỉ đạo hình ảnh:**
- Background: Trắng hoặc very light (giảm visual noise để người xem tập trung vào grid).
- CENTER-LEFT (55%): Trang tutorial/how-to-play extract từ interior.pdf.
  Phóng to để grid rõ ràng. Thêm circle đỏ khoanh vào 1 ô cụ thể để highlight.
- RIGHT (45%): Text giải thích ngắn + step indicator.

**Trang PDF cần extract:** Trang How-to-play từ interior.pdf (~trang 3 hoặc 4).

**Text Overlay:**
```
STEP 1
Fill each ROW with numbers 1 to [6 or 9].
No repeats! 🎯

→ [Arrow pointing to a row on the extracted page]
```
→ "STEP 1" to, Bold, màu accent (cam hoặc xanh).
→ Instruction text: Medium size, sentence case, friendly.
→ Mũi tên đỏ/cam chỉ vào row cụ thể trên ảnh PDF.

**Alt Text:** "Step 1 sudoku tutorial: fill each row with unique numbers 1 to [6 or 9]"

---

### ẢNH 3 — Tutorial: Thực hành ví dụ

**Mục tiêu:** Show ví dụ cụ thể để người xem tự thấy "tôi làm được."

**Chỉ đạo hình ảnh:**
- Cùng background trắng/light với Ảnh 2.
- CENTER-LEFT (55%): Trang puzzle dễ đầu tiên (6×6 nếu có, hoặc 9×9 Easy).
  Khoanh tròn 2–3 ô trống để highlight vị trí cần điền.
- RIGHT (45%): Tiếp nối step.

**Trang PDF cần extract:**
- Nếu có 6×6: Trang đầu của 6×6 section.
- Nếu chỉ có 9×9: Trang đầu Easy section.

**Text Overlay:**
```
STEP 2
Check each COLUMN & BOX too.
Same rule: no number twice! 🔍

[Circle around 2-3 empty cells on the extracted puzzle]
Can you find the missing numbers?
```

**Alt Text:** "Step 2 tutorial: check columns and boxes — puzzle page showing circled empty cells to fill"

---

### ẢNH 4 (Optional) — Comparison hoặc Puzzle Levels

**Sử dụng khi:** Kids series có nhiều cuốn (Animals / Ocean / Sky) — để cross-sell.

**Chỉ đạo hình ảnh:**
- 3 bìa sách cạnh nhau, mỗi cuốn có badge level/audience.
- Hoặc: 3 mini puzzle grids với label "WARM-UP", "MEDIUM", "HARD".

**Text Overlay:**
```
[Book 1 title — this book] ← highlighted với border/glow
[Book 2 title]
[Book 3 title]

Choose your level!
```

---

---

## Amazon Upload Checklist

Sau khi có đủ ảnh, thực hiện theo thứ tự:

1. **KDP path:** Bookshelf → `[...]` bên cạnh title → Promote and Advertise → A+ Content Manager
2. Chọn **"Standard"** (không phải Premium)
3. Click **"Add Module"** → chọn **"Standard Image Header with Text"** cho MỌI module
4. Upload ảnh PNG (970×600px)
5. **Để trống** Headline và Body text của Amazon
6. Điền **Alt Text** (bắt buộc theo accessibility policy Amazon)
7. Lặp lại cho mỗi module (tối đa 7)
8. Preview **Desktop + Mobile** trước khi Submit
9. Submit → chờ 24–48 giờ duyệt
10. **Quan trọng:** A+ Content KHÔNG thay thế KDP description — cả 2 cùng hiển thị

---

## Output Files

```
output/{theme_key}/aplus/
├── km1_module1_hero.png        (template 1 — KM1 Gift/Health)
├── km1_module2_radial.png
├── km1_module3_checklist.png
├── km1_module4_gift.png
│
├── km2_module1_hero.png        (template 2 — KM2 Kids)
├── km2_module2_features.png
├── km2_module3_quiz.png
├── km2_module4_gift.png
│
├── km3_module1_hero.png        (template 3 — KM3 Volume)
├── km3_module2_look_inside.png
├── km3_module3_features.png
│
├── km4_module1_dark_hero.png   (template 4 — KM4 Quality)
├── km4_module2_difficulty.png
├── km4_module3_layout.png
├── km4_module4_benefits.png
└── km4_module5_infographic.png
```

---

---

# DẠNG 2: HYBRID (Ảnh Sạch + Amazon Text Fields)

> ⚠️ **Trạng thái:** Spec đã thiết kế, code đang pending. Chạy `--template 3` và `--template 4` hiện tạo ảnh nhưng chưa xuất file `aplus_copy.md` riêng. Sẽ update khi có thêm spec từ user.

**Bản chất:** Ảnh chỉ chứa mockup/visual, không nhúng nhiều chữ. Text Headline + Body
gõ vào Amazon — được index bởi Amazon search algorithm (SEO benefit).

**Thông số kỹ thuật Dạng 2:**

| Thông số | Giá trị |
|---|---|
| Module type | Standard Image Header with Text |
| Kích thước ảnh | **970 × 600 px** |
| Amazon Headline | **ĐIỀN VÀO** (≤160 chars) — SEO indexed |
| Amazon Body Text | **ĐIỀN VÀO** (≤1000 chars) — SEO indexed |
| Text trên ảnh | Tối thiểu — chỉ badge nhỏ nếu cần |

**QA riêng cho Dạng 2:**
- VĂN BẢN AMAZON phải chứa từ khóa chuẩn SEO: "sudoku puzzle book", "large print",
  "logic puzzle", tên cấp độ khó, "solutions included"
- Headline phải compelling — đây là thứ người dùng đọc đầu tiên khi scroll
- Body nên dùng bullet points hoặc short paragraphs — dễ scan
- KHÔNG lặp lại từ khóa từ `kdp_listing.keywords_7` (A+ ĐƯỢC index riêng)
- Đóng khung VĂN BẢN AMAZON trong box ┌───┐ để user copy chính xác

---

## KHUÔN MẪU 3 — Số Lượng Khủng (Volume Strategy)

*Pattern: Nova Publishing 1000+ Sudoku Top BSR.*
*Minimalist + trực diện. Để con số tự nói. 3 module.*
*Dùng cho sách có puzzle_count ≥ 400 hoặc muốn emphasis số lượng.*

---

### MODULE 1 — Hook thị giác & Lời thách thức

**Mục tiêu:** Gây ấn tượng ngay bằng volume — người xem phải nghĩ "nhiều quá!"

**HÌNH ẢNH (970×600px):**
- Background: Trắng tinh `#FFFFFF` hoặc màu trơn rất nhạt — MINIMALIST tối đa.
- Bìa sách 3D tilt nhẹ 5–8°, nổi bật ở center-left, drop shadow sắc nét.
- KHÔNG decoration thừa. KHÔNG text overlay. KHÔNG patterns.
- Cảm giác "studio photography" — sạch, professional.

**Trang PDF cần extract:** Không cần — dùng `cover.png`.

**VĂN BẢN AMAZON:**
```
┌──────────────────────────────────────────────────────┐
│ Headline:                                            │
│ Are you ready to solve [puzzle_count]+ sudoku        │
│ puzzles?                                             │
│                                                      │
│ Body:                                                │
│ This sudoku puzzle book packs [puzzle_count]         │
│ carefully selected puzzles — from relaxing warm-ups  │
│ to serious brain challenges. Whether you solve one   │
│ puzzle a day or power through a whole section, this  │
│ book keeps your mind active and engaged.             │
│                                                      │
│ • [puzzle_count]+ unique puzzles — hours of mental   │
│   workout                                            │
│ • Suitable for all levels: Beginner to Expert        │
│ • Clean, easy-to-read [page_size] format             │
│ • Full solutions in the back                         │
└──────────────────────────────────────────────────────┘
```
→ Adapt [puzzle_count] và [page_size] từ bookinfo.md.

**Alt Text:** "[puzzle_count]+ sudoku puzzle book cover — clean studio shot on white background"

**Prompt gen ảnh (Gemini):**
```
Minimalist product photography. A sudoku puzzle book standing upright on a pure white
background. Slight 3D perspective, sharp drop shadow. No text, no props, no decoration.
Clean studio lighting. 970x600 pixels.
```

---

### MODULE 2 — Khoe nội dung thật (Look Inside)

**Mục tiêu:** Chứng minh "bên trong thật sự có gì" — build trust bằng trang sách thật.

**HÌNH ẢNH (970×600px):**
- Background: Màu đơn tươi sáng (teal `#00897B`, xanh navy `#1A237E`, hoặc màu
  accent của bìa sách — lấy từ `front_color_scheme` trong bookinfo.md).
- Sách mở bung 180°, spine nhìn thấy rõ (thể hiện độ dày). Đặt hơi nghiêng,
  góc nhìn từ trên xuống nhẹ (15–20°).
- Trang bên trái: trang puzzle. Trang bên phải: trang puzzle khác cấp độ khác.
- Gáy sách in tiêu đề rõ ràng.

**Trang PDF cần extract:**
- Trang Easy puzzle (~trang 5): đặt bên trái
- Trang Medium puzzle (~trang 5 + easy_count): đặt bên phải

**VĂN BẢN AMAZON:**
```
┌──────────────────────────────────────────────────────┐
│ Headline:                                            │
│ [N] Levels of Difficulty — [list levels from         │
│ difficulty_distribution, e.g. Beginner to Expert]    │
│                                                      │
│ Body:                                                │
│ This book grows with you.                            │
│                                                      │
│ Start with the easy puzzles to warm up your logic    │
│ skills, then gradually work your way to the          │
│ challenging expert-level grids that will truly test  │
│ your mental focus.                                   │
│                                                      │
│ [For each level in difficulty_distribution:]         │
│ • [Level name]: [count] puzzles                      │
│                                                      │
│ Every puzzle has exactly one solution.               │
└──────────────────────────────────────────────────────┘
```

**Alt Text:** "Open sudoku book showing interior puzzle pages — [N] difficulty levels from [easy] to [hard]"

**Prompt gen ảnh (Gemini):**
```
An open puzzle book with both pages visible, showing sudoku grids with large clear numbers.
The book is open flat with spine visible. [COLOR] background. Slight overhead angle.
No text overlay. Clean product shot. 970x600 pixels.
```
→ Replace [COLOR] với màu accent từ bookinfo.md `front_color_scheme`.

---

### MODULE 3 — Thông số kỹ thuật & Features

**Mục tiêu:** Giải đáp tất cả câu hỏi còn lại trước khi mua.

**HÌNH ẢNH (970×600px):**
- Background: Cùng màu với Module 2 — liền mạch.
- Trang giải đáp (Answer Key) extract từ interior.pdf — clean, numbers visible.
- Đặt trang ở center hoặc left, góc nhìn thẳng (không tilt).
- Không cần decoration.

**Trang PDF cần extract:** Trang đầu tiên của Solutions section
(trang ~actual_page_count - 20 → actual_page_count - 5).

**VĂN BẢN AMAZON:**
```
┌──────────────────────────────────────────────────────┐
│ Headline:                                            │
│ Book Details & Features                              │
│                                                      │
│ Body:                                                │
│ • Format: [page_size] inches — [actual_page_count]   │
│   pages                                              │
│ • [puzzle_count] puzzles across [N] difficulty       │
│   levels                                             │
│ • [font_size_pt]-point print — easy on the eyes      │
│   (nếu large_print=true)                             │
│ • 1 puzzle per page — generous margin for notes      │
│   (nếu puzzles_per_page=1)                           │
│   HOẶC                                               │
│ • [puzzles_per_page] puzzles per page —              │
│   maximum value (nếu puzzles_per_page > 1)           │
│ • Single-sided pages — no bleed-through              │
│ • Complete answer key included                       │
│ • White paper — reduces eye strain                   │
│ • Matte cover — no glare                             │
└──────────────────────────────────────────────────────┘
```
→ Adapt toàn bộ số liệu từ bookinfo.md. Chỉ ghi những field thực sự có giá trị.

**Alt Text:** "Sudoku answer key page showing clean, organized solutions for all [puzzle_count] puzzles"

---

## KHUÔN MẪU 4 — Chất Lượng & Pain-point (Premium Quality)

*Pattern: Mind & Logic Books 2026 — dark premium aesthetic, verified by hand, 5 module.*
*Dùng cho sách emphasize chất lượng hơn số lượng. puzzle_count < 400, focus vào USP.*

---

### MODULE 1 — Khẳng định vị thế (Dark Premium Hero)

**Mục tiêu:** Định vị ngay từ đầu — "đây không phải cuốn sudoku bình thường."

**HÌNH ẢNH (970×600px):**
- Background: Tối sang trọng — đen `#121212` hoặc dark wood texture.
- Bìa sách 3D nổi bật, hard drop shadow, floating effect.
- Badge nhỏ nếu có USP mạnh (ví dụ: "VERIFIED BY HAND" hình stamp tròn, màu vàng).
- TUYỆT ĐỐI không dùng nền trắng — must feel premium.
- Text tối thiểu trên ảnh — chỉ badge nhỏ.

**Trang PDF cần extract:** Không cần — dùng `cover.png` + badge asset.

**VĂN BẢN AMAZON:**
```
┌──────────────────────────────────────────────────────┐
│ Headline:                                            │
│ Smart Design. Trusted Quality. [puzzle_count]        │
│ Hand-Checked Sudoku Puzzles.                         │
│                                                      │
│ Body:                                                │
│ At [imprint], we set our own standard.               │
│                                                      │
│ This sudoku puzzle book brings you [puzzle_count]    │
│ carefully curated puzzles across [list levels] —     │
│ all hand-checked to ensure a single clean solution.  │
│                                                      │
│ No broken grids. No duplicates. No confusion.        │
│                                                      │
│ Just pure, satisfying logic — for thinkers who       │
│ value quality over quantity.                         │
└──────────────────────────────────────────────────────┘
```
→ Replace [imprint] từ bookinfo.md `imprint` field.

**Alt Text:** "[title] sudoku puzzle book on dark premium background — [puzzle_count] hand-checked puzzles"

**Prompt gen ảnh (Gemini):**
```
Premium product mockup on dark background (#121212). A sudoku puzzle book standing
upright, 3D perspective, glowing edge lighting, hard drop shadow. Minimalist luxury feel.
No text overlay, no decorative elements. 970x600 pixels.
```

---

### MODULE 2 — Trực quan hóa cấp độ khó (Difficulty Cards)

**Mục tiêu:** Người xem tự nhận ra "tôi đang ở cấp độ nào" → khớp nhu cầu → mua.

**HÌNH ẢNH (970×600px):**
- Background: Đen `#121212` hoặc dark slate — tiếp nối Module 1.
- Layout 3 cột bằng nhau (hoặc theo số level trong `difficulty_distribution`):
  - Cột EASY: Nền xanh lá đậm `#2E7D32`. Header "EASY", mini grid 9×9 thật
    (extract từ Easy page của interior.pdf), footer label "START HERE".
  - Cột MEDIUM: Nền vàng đậm `#F57F17`. Header "MEDIUM", mini grid Medium,
    footer "CHALLENGE YOURSELF".
  - Cột HARD: Nền đỏ đậm `#C62828`. Header "HARD", mini grid Hard,
    footer "BECOME A PRO".
- Mỗi cột: badge góc phải trên "[N] PUZZLES" (số từ difficulty_distribution).
- Tiêu đề toàn ảnh (top): "FROM EASY TO HARD — FIND YOUR LEVEL" (text trên ảnh, OK).

**Trang PDF cần extract:**
- Easy puzzle sample: ~trang 5 → crop grid 9×9, scale xuống ~200×200px
- Medium puzzle sample: ~trang (5 + easy_count) → crop grid
- Hard puzzle sample: ~trang (5 + easy_count + medium_count) → crop grid

**VĂN BẢN AMAZON:**
```
┌──────────────────────────────────────────────────────┐
│ Headline:                                            │
│ Level Up Your Sudoku Skills — One Puzzle at a Time   │
│                                                      │
│ Body:                                                │
│ Whether you're just getting started or ready for     │
│ the next level, this book grows with you.            │
│                                                      │
│ [For each level in difficulty_distribution:]         │
│ • [Level]: [count] puzzles — [1-line description]    │
│                                                      │
│ Each puzzle is unique. No repeats. No guessing —     │
│ just clean, logic-only solutions.                    │
└──────────────────────────────────────────────────────┘
```
→ 1-line description per level: Easy="warm-up your logic", Medium="build focus",
  Hard="sharpen your skills", Expert="the ultimate test".

**Alt Text:** "Three difficulty level cards — Easy (green), Medium (yellow), Hard (red) — each showing a real sudoku grid"

---

### MODULE 3 — Trực quan hóa Layout thực tế

**Mục tiêu:** Giải tỏa lo ngại về chất lượng in ấn — "sách này nhìn có thoải mái không?"

**HÌNH ẢNH (970×600px):**
- Background: Đen hoặc dark — tiếp nối chuỗi.
- CENTER-LEFT (55%): Ảnh sách mở, 2 trang puzzle thật (extract từ interior.pdf).
  Nhìn từ trên xuống nhẹ. Thấy rõ grid, số to, margin rộng.
- RIGHT (45%): Checklist icon tick xanh lá.
- Tiêu đề nhỏ top: "DESIGNED FOR COMFORT AND FOCUS" + "Actual page layout – [page_size] inches"
  (text nhỏ trên ảnh là OK cho module này).

**Trang PDF cần extract:**
- Trang Easy puzzle page: trang ~5
- Trang Medium puzzle page: trang ~(5 + easy_count)
- 2 trang đặt cạnh nhau như sách mở

**VĂN BẢN AMAZON:**
```
┌──────────────────────────────────────────────────────┐
│ Headline:                                            │
│ Designed for Comfort and Focus                       │
│                                                      │
│ Body:                                                │
│ We believe clarity matters.                          │
│                                                      │
│ This book uses a clean, easy-to-read layout with     │
│ [puzzles_per_page] puzzle(s) per page and full       │
│ solutions in the back. No clutter. No confusion.     │
│ Just pure logic, comfortably presented.              │
│                                                      │
│ ✓ Large-format [page_size] pages                     │
│ ✓ [puzzles_per_page] puzzle(s) per page              │
│ ✓ Full solutions included                            │
│ ✓ White paper — reduces glare                        │
│ ✓ Matte cover finish                                 │
└──────────────────────────────────────────────────────┘
```

**Alt Text:** "Open sudoku book showing actual page layout — [puzzles_per_page] puzzle(s) per page, large clear grid"

---

### MODULE 4 — 3 cột lợi ích (Benefits Trifecta)

**Mục tiêu:** Tóm gọn 3 lý do mua trong 1 cái nhìn — não bộ, chất lượng, quà tặng.

**HÌNH ẢNH (970×600px):**
- Background: Đen `#121212` — giữ theme premium.
- 3 cột bằng nhau, mỗi cột có icon tròn lớn (100–120px) + heading + body ngắn:
  - Cột 1: Icon não bộ puzzle-piece (colorful) — "COGNITIVE CHALLENGE"
  - Cột 2: Icon stamp/seal vàng — "VERIFIED BY HAND" (nếu USP, nếu không: "PURE LOGIC")
  - Cột 3: Icon hộp quà vàng — "MAKES A GREAT GIFT"
- Text dưới icon: 2–3 dòng mô tả ngắn (text nhỏ trên ảnh, font ~18pt).
- Tiêu đề toàn ảnh: "TRAIN YOUR BRAIN THE RIGHT WAY" (top, text lớn trên ảnh).

**Chú ý:** Module này ĐƯỢC nhúng text ngắn vào ảnh vì đây là icon-label pattern —
user không cần đọc nhiều, chỉ scan visual.

**VĂN BẢN AMAZON:**
```
┌──────────────────────────────────────────────────────┐
│ Headline:                                            │
│ Train Your Brain the Right Way                       │
│                                                      │
│ Body:                                                │
│ Relax your mind. Train your focus. Enjoy every       │
│ puzzle.                                              │
│                                                      │
│ Designed for a smooth solving experience — no        │
│ clutter, no confusion, just clean logic and          │
│ satisfaction.                                        │
└──────────────────────────────────────────────────────┘
```

**Alt Text:** "Three benefit icons on dark background: Cognitive Challenge (brain), Verified by Hand (stamp), Makes a Great Gift (gift box)"

**Prompt gen ảnh (Gemini):**
```
Dark background (#121212). Three circular icons side by side: a colorful brain puzzle-piece
icon, a gold verification stamp icon, and a gold gift box icon. Each icon is 100px with
soft glow. No text, just the icons. Clean, premium feel. 970x600 pixels.
```

---

### MODULE 5 — Infographic "Why Manual Check Matters"

**Mục tiêu:** Giải quyết nỗi đau sâu nhất — "sách AI-generated có nhiều lỗi grid không
có unique solution" → positioning của bạn là đối lập hoàn toàn.

**HÌNH ẢNH (970×600px):**
- Background: Trắng hoặc cream nhạt `#FAFAFA` — khác biệt với 4 module tối,
  tạo visual contrast cuối cùng, giữ sự chú ý.
- Layout Before/After (chia đôi):
  - LEFT (45%): "Bad case" — icon người nhức đầu/confused + speech bubble
    "Solution 1, Solution 2, Solution 3..." + label đỏ "TOO MANY SOLUTIONS" +
    sudoku grid nhỏ có dấu ❌.
  - CENTER: Mũi tên lớn → (từ đỏ chuyển xanh).
  - RIGHT (45%): "Good case" — sudoku grid 9×9 đầy đủ + dấu ✓ xanh lá lớn +
    label "Solved" + stamp "VERIFIED BY HAND".
- Tiêu đề top: "Why Manual Check Matters." (font lớn, dark navy).

**Trang PDF cần extract:** Không cần — infographic hoàn toàn.

**VĂN BẢN AMAZON:**
```
┌──────────────────────────────────────────────────────┐
│ Headline:                                            │
│ Why Manual Check Matters                             │
│                                                      │
│ Body:                                                │
│ Many sudoku books are generated by algorithm         │
│ alone — resulting in puzzles with multiple valid     │
│ solutions, inconsistent difficulty, or broken grids. │
│                                                      │
│ Every puzzle in this book is hand-reviewed to        │
│ ensure:                                              │
│ • Exactly one unique solution                        │
│ • No broken or repeated numbers                      │
│ • Consistent difficulty within each level            │
│ • A clean, satisfying solving experience             │
│                                                      │
│ No guessing. No frustration. Just logic.             │
└──────────────────────────────────────────────────────┘
```

**Alt Text:** "Before/after infographic: confused person with multiple solutions vs. clean solved sudoku grid with verification checkmark"

**Prompt gen ảnh (Gemini):**
```
Split-panel infographic on light cream background. Left side: a frustrated cartoon person
holding their head, with a speech bubble saying multiple solutions. Red X symbol on a
small sudoku grid. Right side: a completed 9x9 sudoku grid with a large green checkmark
overlay. Center: a left-to-right arrow transitioning from red to green. No text overlay.
Clean illustration style. 970x600 pixels.
```

---

## QA Bổ sung cho Dạng 2

Sau khi in xong kịch bản Dạng 2, kiểm tra thêm:
- [ ] **VĂN BẢN AMAZON** của mỗi module có chứa ít nhất 1 keyword SEO chính:
  `sudoku puzzle book`, `large print`, `sudoku puzzles for adults`, tên level khó
- [ ] Headline ≤ 160 chars — đếm chính xác
- [ ] Body ≤ 1000 chars — đếm chính xác
- [ ] Số liệu trong body (puzzle_count, page_size, puzzles_per_page) khớp bookinfo.md
- [ ] Không dùng từ cấm trong text Amazon: "bestseller", "price", "buy now", "reviews"
- [ ] Box ┌───┐ bao quanh VĂN BẢN AMAZON để user copy chính xác
