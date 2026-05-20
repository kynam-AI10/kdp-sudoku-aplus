# KDP Sudoku A+ Content Generator

Claude Code skill tự động tạo Amazon A+ Content (Enhanced Brand Content) cho sách Sudoku KDP.

## Tính năng

- **4 khuôn mẫu** từ Top BSR competitors: KM1 Gift/Health · KM2 Kids · KM3 Volume · KM4 Premium
- **Dạng 1 Full Ảnh** — text baked vào ảnh, Amazon field để trống (visual mạnh)
- **Dạng 2 Hybrid** — ảnh sạch + Amazon text fields có SEO (KM3, KM4)
- AI image generation bằng **OpenAI gpt-image-2** (lấy bìa sách làm reference)
- Extract trang PDF thật từ interior.pdf để show puzzle thật trong ảnh
- Output: PNG 970×600px sẵn upload Amazon A+ Content Manager

## Cài đặt

### 1. Clone repo

```bash
git clone https://github.com/kynam-AI10/kdp-sudoku-aplus.git
cd kdp-sudoku-aplus
```

### 2. Cài Python packages

```bash
pip install -r requirements.txt
```

### 3. Cài Poppler (Windows — cần cho pdf2image)

Tải tại: https://github.com/oschwartz10612/poppler-windows/releases  
Giải nén vào `C:\Program Files\poppler\`

### 4. Tạo file `.env`

```bash
cp .env.example .env
# Điền API keys vào .env
```

Cần ít nhất 1 trong 2:
- `OPENAI_API_KEY` — gpt-image-2, chất lượng tốt nhất (cần billing)
- `AI33_KEY` — ai33.pro proxy, fallback miễn phí

## Sử dụng

### Với Claude Code (khuyến nghị)

Copy thư mục `.claude/skills/kdp-sudoku-aplus/` vào project của bạn, rồi nói với Claude:

```
tao a+ content cho sách large_print_sudoku_seniors_v2
```

### Chạy trực tiếp

```bash
# Template 1 — Gift/Health (Adults/Seniors), Dạng 1
python scripts/generate_aplus.py --theme large_print_sudoku_seniors_v2 --template 1

# Template 2 — Kids Animal/Ocean, Dạng 1  
python scripts/generate_aplus.py --theme sudoku_kids_ocean_8_12 --template 2

# Template 3 — Volume Strategy, Dạng 2
python scripts/generate_aplus.py --theme extra_large_print_sudoku --template 3

# Template 4 — Premium Quality, Dạng 2
python scripts/generate_aplus.py --theme large_print_sudoku_seniors_v2 --template 4
```

Output: `output/{theme}/aplus/km{N}_module*.png`

## Cấu trúc thư mục dữ liệu sách

Script đọc dữ liệu từ:
```
output/{theme_key}/
├── bookinfo.md      ← metadata sách (title, puzzle_count, difficulty...)
├── cover.png        ← bìa sách (dùng làm AI reference)
└── interior.pdf     ← nội thất PDF (extract trang puzzle thật)
```

## Template overview

| Template | Tên | Modules | Audience |
|---|---|---|---|
| `--template 1` | KM1 Gift/Health | 4 PNG | Adults/Seniors |
| `--template 2` | KM2 Kids | 4 PNG | Kids 6-12 |
| `--template 3` | KM3 Volume | 3 PNG | Adults, 400+ puzzles |
| `--template 4` | KM4 Premium | 5 PNG | Adults, quality focus |
