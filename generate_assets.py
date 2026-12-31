#!/usr/bin/env python3
"""
Генерация ассетов для Giveaway Bot:
- Аватарка бота (512x512)
- Баннер для профиля (1600x400)
- Картинка для розыгрыша (1200x600)
- Иконка приза
"""

from PIL import Image, ImageDraw, ImageFont, ImageFilter
import os

OUTPUT_DIR = "assets"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Цветовая схема
BG_DARK = (18, 18, 28)
BG_CARD = (28, 28, 42)
GOLD = (255, 204, 0)
GOLD_DARK = (204, 163, 0)
WHITE = (255, 255, 255)
GRAY = (180, 180, 190)
ACCENT_BLUE = (0, 180, 255)
ACCENT_PURPLE = (160, 100, 255)
GRADIENT_START = (30, 30, 60)
GRADIENT_END = (18, 18, 28)


def create_gradient_background(width, height, start_color=GRADIENT_START, end_color=GRADIENT_END):
    """Создает градиентный фон"""
    img = Image.new('RGB', (width, height), start_color)
    draw = ImageDraw.Draw(img)
    for y in range(height):
        ratio = y / height
        r = int(start_color[0] + (end_color[0] - start_color[0]) * ratio)
        g = int(start_color[1] + (end_color[1] - start_color[1]) * ratio)
        b = int(start_color[2] + (end_color[2] - start_color[2]) * ratio)
        draw.line([(0, y), (width, y)], fill=(r, g, b))
    return img


def add_noise(img, intensity=15):
    """Добавляет легкий шум для текстуры"""
    import random
    pixels = img.load()
    for x in range(img.width):
        for y in range(img.height):
            if random.random() < 0.03:
                r, g, b = pixels[x, y]
                n = random.randint(-intensity, intensity)
                pixels[x, y] = (
                    max(0, min(255, r + n)),
                    max(0, min(255, g + n)),
                    max(0, min(255, b + n))
                )
    return img


def draw_rounded_rect(draw, xy, radius, fill=None, outline=None, width=1):
    """Рисует закругленный прямоугольник"""
    x1, y1, x2, y2 = xy
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def get_font(size, bold=False):
    """Пытается загрузить шрифт, иначе использует дефолтный"""
    try:
        if bold:
            return ImageFont.truetype("arialbd.ttf", size)
        return ImageFont.truetype("arial.ttf", size)
    except:
        return ImageFont.load_default()


# ==================== 1. АВАТАРКА БОТА (512x512) ====================
def create_bot_avatar():
    size = 512
    img = create_gradient_background(size, size)
    img = add_noise(img, 10)
    draw = ImageDraw.Draw(img)
    
    center = size // 2
    radius = 180
    
    # Внешнее свечение
    for i in range(15, 0, -1):
        alpha = int(30 * (1 - i/15))
        glow_color = (*GOLD[:3], alpha) if len(GOLD) == 4 else GOLD
        draw.ellipse(
            [center - radius - i, center - radius - i, center + radius + i, center + radius + i],
            outline=GOLD_DARK, width=2
        )
    
    # Основной круг
    draw.ellipse(
        [center - radius, center - radius, center + radius, center + radius],
        fill=BG_CARD, outline=GOLD, width=4
    )
    
    # Внутреннее кольцо
    draw.ellipse(
        [center - radius + 8, center - radius + 8, center + radius - 8, center + radius - 8],
        outline=GOLD_DARK, width=2
    )
    
    # Иконка подарка в центре
    gift_size = 120
    gift_x = center - gift_size // 2
    gift_y = center - gift_size // 2 + 10
    
    # Коробка подарка
    box_h = gift_size - 40
    box_y = gift_y + 40
    draw.rounded_rectangle(
        [gift_x + 20, box_y, gift_x + gift_size - 20, box_y + box_h],
        radius=8, fill=GOLD, outline=GOLD_DARK, width=2
    )
    
    # Крышка
    draw.rounded_rectangle(
        [gift_x + 15, box_y - 15, gift_x + gift_size - 15, box_y + 5],
        radius=6, fill=GOLD_DARK, outline=GOLD_DARK, width=2
    )
    
    # Бантик (верх)
    bow_y = box_y - 25
    draw.ellipse([center - 25, bow_y, center - 5, bow_y + 20], fill=ACCENT_PURPLE)
    draw.ellipse([center + 5, bow_y, center + 25, bow_y + 20], fill=ACCENT_PURPLE)
    draw.ellipse([center - 10, bow_y + 5, center + 10, bow_y + 15], fill=ACCENT_PURPLE)
    
    # Лента по вертикали
    draw.rectangle([center - 3, gift_y + 30, center + 3, box_y + box_h], fill=ACCENT_PURPLE)
    # Лента по горизонтали
    draw.rectangle([gift_x + 20, center - 3, gift_x + gift_size - 20, center + 3], fill=ACCENT_PURPLE)
    
    # Блик на коробке
    draw.rectangle([gift_x + 35, box_y + 10, gift_x + 45, box_y + box_h - 10], fill=(255, 230, 100))
    
    # Текст "HS" внизу
    font = get_font(48, bold=True)
    text = "HS"
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    draw.text((center - tw//2, center + radius - 60), text, font=font, fill=GOLD)
    
    # Сохраняем
    img.save(f"{OUTPUT_DIR}/bot_avatar.png", "PNG")
    # Круглый вариант для Telegram
    mask = Image.new('L', (size, size), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.ellipse([0, 0, size, size], fill=255)
    circular = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    circular.paste(img, (0, 0), mask)
    circular.save(f"{OUTPUT_DIR}/bot_avatar_circular.png", "PNG")
    print(f"Avatar saved: {OUTPUT_DIR}/bot_avatar.png + circular")


# ==================== 2. БАННЕР ПРОФИЛЯ (1600x400) ====================
def create_profile_banner():
    w, h = 1600, 400
    img = create_gradient_background(w, h, (25, 20, 45), (15, 10, 30))
    img = add_noise(img, 8)
    draw = ImageDraw.Draw(img)
    
    # Декоративные элементы - круги
    for cx, cy, r, color in [
        (150, 80, 120, (*ACCENT_PURPLE, 30)),
        (1450, 320, 150, (*ACCENT_BLUE, 30)),
        (800, 200, 200, (*GOLD, 20)),
    ]:
        for i in range(r, 0, -10):
            alpha = int(15 * (1 - i/r))
            draw.ellipse([cx-i, cy-i, cx+i, cy+i], outline=color[:3], width=1)
    
    # Левая часть - иконка
    icon_size = 200
    icon_x = 120
    icon_y = h // 2 - icon_size // 2
    
    # Коробка подарка
    draw.rounded_rectangle(
        [icon_x + 40, icon_y + 60, icon_x + icon_size - 40, icon_y + icon_size - 20],
        radius=12, fill=GOLD, outline=GOLD_DARK, width=3
    )
    draw.rounded_rectangle(
        [icon_x + 30, icon_y + 30, icon_x + icon_size - 30, icon_y + 65],
        radius=10, fill=GOLD_DARK, outline=GOLD_DARK, width=3
    )
    # Бантик
    draw.ellipse([icon_x + icon_size//2 - 30, icon_y + 10, icon_x + icon_size//2, icon_y + 40], fill=ACCENT_PURPLE)
    draw.ellipse([icon_x + icon_size//2, icon_y + 10, icon_x + icon_size//2 + 30, icon_y + 40], fill=ACCENT_PURPLE)
    draw.ellipse([icon_x + icon_size//2 - 12, icon_y + 20, icon_x + icon_size//2 + 12, icon_y + 32], fill=ACCENT_PURPLE)
    
    # Текст справа от иконки
    title_font = get_font(72, bold=True)
    subtitle_font = get_font(32)
    
    text_x = icon_x + icon_size + 50
    text_y = h // 2 - 60
    
    # Основной заголовок с градиентом (эмуляция)
    draw.text((text_x + 3, text_y + 3), "Hunter Giveaway Bot", font=title_font, fill=(0, 0, 0, 100))
    draw.text((text_x, text_y), "Hunter Giveaway Bot", font=title_font, fill=WHITE)
    
    # Подзаголовок
    draw.text((text_x + 2, text_y + 85), "🎁 Create • Join • Win Giveaways", font=subtitle_font, fill=GRAY)
    draw.text((text_x, text_y + 83), "🎁 Create • Join • Win Giveaways", font=subtitle_font, fill=GOLD)
    
    # Фичи
    features = ["✅ Auto Winner Selection", "📢 Channel Announcements", "👑 Admin Panel", "🔒 Subscription Check"]
    feat_font = get_font(24)
    for i, feat in enumerate(features):
        fy = text_y + 145 + i * 35
        # Буллет
        draw.rounded_rectangle([text_x, fy + 8, text_x + 20, fy + 28], radius=4, fill=GOLD)
        draw.text((text_x + 35, fy), feat, font=feat_font, fill=WHITE)
    
    # Декоративная линия
    line_y = h - 60
    for x in range(text_x, w - 100, 4):
        ratio = (x - text_x) / (w - 100 - text_x)
        r = int(GOLD[0] * (1 - ratio) + ACCENT_PURPLE[0] * ratio)
        g = int(GOLD[1] * (1 - ratio) + ACCENT_PURPLE[1] * ratio)
        b = int(GOLD[2] * (1 - ratio) + ACCENT_PURPLE[2] * ratio)
        draw.line([(x, line_y), (x + 2, line_y)], fill=(r, g, b), width=3)
    
    img.save(f"{OUTPUT_DIR}/profile_banner.png", "PNG")
    print(f"Banner saved: {OUTPUT_DIR}/profile_banner.png")


# ==================== 3. КАРТИНКА ДЛЯ РОЗЫГРЫША (1200x600) ====================
def create_giveaway_image():
    w, h = 1200, 600
    img = create_gradient_background(w, h, (20, 15, 40), (10, 5, 25))
    img = add_noise(img, 10)
    draw = ImageDraw.Draw(img)
    
    # Декоративные частицы
    import random
    random.seed(42)
    for _ in range(50):
        x = random.randint(0, w)
        y = random.randint(0, h)
        size = random.randint(1, 4)
        color = random.choice([GOLD, ACCENT_BLUE, ACCENT_PURPLE, WHITE])
        alpha = random.randint(30, 100)
        draw.ellipse([x, y, x + size, y + size], fill=color)
    
    # Центральная карточка
    card_w, card_h = 900, 450
    card_x = (w - card_w) // 2
    card_y = (h - card_h) // 2
    
    # Тень карточки
    for i in range(20, 0, -1):
        alpha = int(20 * (1 - i/20))
        draw.rounded_rectangle(
            [card_x - i, card_y - i, card_x + card_w + i, card_y + card_h + i],
            radius=24 + i, outline=None, fill=(0, 0, 0, alpha)
        )
    
    # Карточка
    draw.rounded_rectangle(
        [card_x, card_y, card_x + card_w, card_y + card_h],
        radius=24, fill=BG_CARD, outline=GOLD, width=2
    )
    
    # Внутренняя рамка
    draw.rounded_rectangle(
        [card_x + 4, card_y + 4, card_x + card_w - 4, card_y + card_h - 4],
        radius=20, outline=GOLD_DARK, width=1
    )
    
    # Верхняя полоска с иконкой
    top_h = 80
    draw.rounded_rectangle(
        [card_x, card_y, card_x + card_w, card_y + top_h],
        radius=24, fill=(35, 30, 55)
    )
    # Фикс закруглений внизу
    draw.rectangle([card_x, card_y + top_h - 24, card_x + card_w, card_y + top_h], fill=(35, 30, 55))
    
    # Иконка подарка в шапке
    icon_cx = card_x + card_w // 2
    icon_cy = card_y + top_h // 2
    draw.ellipse([icon_cx - 25, icon_cy - 25, icon_cx + 25, icon_cy + 25], fill=GOLD, outline=GOLD_DARK, width=2)
    draw.rectangle([icon_cx - 15, icon_cy - 5, icon_cx + 15, icon_cy + 20], fill=GOLD_DARK)
    draw.rectangle([icon_cx - 3, icon_cy - 25, icon_cx + 3, icon_cy + 20], fill=ACCENT_PURPLE)
    draw.rectangle([icon_cx - 15, icon_cy + 2, icon_cx + 15, icon_cy + 8], fill=ACCENT_PURPLE)
    
    # Заголовок
    title_font = get_font(48, bold=True)
    prize_font = get_font(40, bold=True)
    info_font = get_font(28)
    small_font = get_font(22)
    
    title_y = card_y + top_h + 30
    draw.text((card_x + card_w//2, title_y), "🎁 НОВЫЙ РОЗЫГРЫШ!", font=title_font, fill=WHITE, anchor="mm")
    
    # Приз (пример)
    prize_y = title_y + 70
    draw.rounded_rectangle(
        [card_x + 60, prize_y, card_x + card_w - 60, prize_y + 80],
        radius=16, fill=(35, 30, 55), outline=GOLD_DARK, width=1
    )
    draw.text((card_x + card_w//2, prize_y + 15), "🎮 Steam Deck OLED 1TB", font=prize_font, fill=GOLD, anchor="mm")
    draw.text((card_x + card_w//2, prize_y + 55), "Цена: ~$650  •  1 победитель", font=info_font, fill=GRAY, anchor="mm")
    
    # Инфо блоки
    info_y = prize_y + 110
    block_w = (card_w - 180) // 3
    blocks = [
        ("👥", "Участников", "0", GOLD),
        ("⏱", "Осталось", "23:59:00", ACCENT_BLUE),
        ("🏆", "Победителей", "1", ACCENT_PURPLE),
    ]
    
    for i, (icon, label, value, color) in enumerate(blocks):
        bx = card_x + 60 + i * (block_w + 30)
        by = info_y
        draw.rounded_rectangle([bx, by, bx + block_w, by + 100], radius=16, fill=(35, 30, 55), outline=color, width=1)
        draw.text((bx + block_w//2, by + 20), icon, font=get_font(36), fill=color, anchor="mm")
        draw.text((bx + block_w//2, by + 60), value, font=get_font(32, bold=True), fill=WHITE, anchor="mm")
        draw.text((bx + block_w//2, by + 85), label, font=small_font, fill=GRAY, anchor="mm")
    
    # Кнопка "Участвовать"
    btn_y = info_y + 130
    btn_w, btn_h = 300, 60
    btn_x = card_x + card_w//2 - btn_w//2
    
    # Тень кнопки
    for i in range(10, 0, -1):
        draw.rounded_rectangle(
            [btn_x - i, btn_y - i, btn_x + btn_w + i, btn_y + btn_h + i],
            radius=16 + i, fill=(0, 0, 0, int(30 * (1 - i/10)))
        )
    
    # Кнопка с градиентом
    for y in range(btn_h):
        ratio = y / btn_h
        r = int(GOLD[0] * (1 - ratio) + GOLD_DARK[0] * ratio)
        g = int(GOLD[1] * (1 - ratio) + GOLD_DARK[1] * ratio)
        b = int(GOLD[2] * (1 - ratio) + GOLD_DARK[2] * ratio)
        draw.line([(btn_x, btn_y + y), (btn_x + btn_w, btn_y + y)], fill=(r, g, b))
    
    draw.rounded_rectangle([btn_x, btn_y, btn_x + btn_w, btn_y + btn_h], radius=16, outline=GOLD, width=2)
    draw.text((btn_x + btn_w//2, btn_y + btn_h//2 - 2), "✅ УЧАСТВОВАТЬ", font=get_font(26, bold=True), fill=(255, 255, 255), anchor="mm")
    
    # Бейдж снизу
    badge_y = card_y + card_h - 40
    draw.text((card_x + card_w//2, badge_y), "Powered by Hunter Giveaway Bot  •  @hsgiveaway_bot", font=small_font, fill=GRAY, anchor="mm")
    
    img.save(f"{OUTPUT_DIR}/giveaway_promo.png", "PNG")
    print(f"Giveaway image saved: {OUTPUT_DIR}/giveaway_promo.png")


# ==================== 4. ИКОНКА ПРИЗА (512x512) ====================
def create_prize_icon():
    size = 512
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    center = size // 2
    radius = 200
    
    # Фон
    draw.ellipse([center - radius, center - radius, center + radius, center + radius], fill=BG_CARD, outline=GOLD, width=4)
    
    # Коробка
    box_w, box_h = 200, 160
    box_x = center - box_w // 2
    box_y = center - box_h // 2 + 30
    
    # Тень
    draw.rounded_rectangle([box_x + 5, box_y + 5, box_x + box_w + 5, box_y + box_h + 5], radius=12, fill=(0, 0, 0, 80))
    
    # Коробка
    draw.rounded_rectangle([box_x, box_y + 30, box_x + box_w, box_y + box_h], radius=12, fill=GOLD, outline=GOLD_DARK, width=3)
    # Крышка
    draw.rounded_rectangle([box_x - 10, box_y, box_x + box_w + 10, box_y + 40], radius=10, fill=GOLD_DARK, outline=GOLD_DARK, width=3)
    
    # Бантик
    bow_y = box_y - 30
    draw.ellipse([center - 40, bow_y, center - 8, bow_y + 32], fill=ACCENT_PURPLE)
    draw.ellipse([center + 8, bow_y, center + 40, bow_y + 32], fill=ACCENT_PURPLE)
    draw.ellipse([center - 16, bow_y + 8, center + 16, bow_y + 24], fill=ACCENT_PURPLE)
    
    # Ленты
    draw.rectangle([center - 4, box_y - 10, center + 4, box_y + box_h + 30], fill=ACCENT_PURPLE)
    draw.rectangle([box_x - 10, center - 4, box_x + box_w + 10, center + 4], fill=ACCENT_PURPLE)
    
    # Блик
    draw.rounded_rectangle([box_x + 20, box_y + 40, box_x + 40, box_y + box_h + 20], radius=6, fill=(255, 230, 100))
    
    img.save(f"{OUTPUT_DIR}/prize_icon.png", "PNG")
    print(f"Prize icon saved: {OUTPUT_DIR}/prize_icon.png")


# ==================== MAIN ====================
if __name__ == "__main__":
    print("Generating assets for Giveaway Bot...\n")
    
    create_bot_avatar()
    create_profile_banner()
    create_giveaway_image()
    create_prize_icon()
    
    print(f"\nAll assets generated in ./{OUTPUT_DIR}/")
    print("Files:")
    for f in os.listdir(OUTPUT_DIR):
        print(f"   - {f}")