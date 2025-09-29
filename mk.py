from PIL import Image, ImageDraw, ImageFont
import os

# ตั้งค่า
output_dir = "/home/geomanss/Documents/Dev/game/card_images"
if not os.path.exists(output_dir):
    os.makedirs(output_dir)
card_width, card_height = 100, 150

# พยายามโหลดฟอนต์ที่มีในระบบ หรือใช้ฟอนต์เริ่มต้น
font = None
possible_fonts = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/ubuntu/Ubuntu-R.ttf",
]
for font_path in possible_fonts:
    if os.path.exists(font_path):
        try:
            font = ImageFont.truetype(font_path, 12)
            print(f"Using font: {font_path}")
            break
        except IOError as e:
            print(f"Warning: Could not load font {font_path}: {e}")
if font is None:
    print("Warning: No specified fonts found, using default font")
    font = ImageFont.load_default()

# ฟังก์ชันวาดตัวละครการ์ตูน
def draw_cartoon_character(draw, x, y, level, is_special=False):
    """Draw a simple cartoon character with varying colors and accessories based on level."""
    # หัว (วงกลม)
    head_color = (255, 224, 189) if not is_special else (255, 255, 200)  # สีผิวอ่อนหรือสีพิเศษ
    draw.ellipse((x, y, x+30, y+30), fill=head_color, outline=(0, 0, 0))
    
    # ตา (วงกลมเล็ก 2 อัน)
    eye_color = (255, 255, 255)  # สีขาว
    pupil_color = (0, 0, 0)  # สีดำ
    draw.ellipse((x+8, y+8, x+12, y+12), fill=eye_color, outline=pupil_color)
    draw.ellipse((x+18, y+8, x+22, y+12), fill=eye_color, outline=pupil_color)
    draw.ellipse((x+9, y+9, x+11, y+11), fill=pupil_color)
    draw.ellipse((x+19, y+9, x+21, y+11), fill=pupil_color)
    
    # ร่างกาย (สี่เหลี่ยมผืนผ้า)
    body_color = (100, 100, 255 - level * 2) if not is_special else (200, 0, 0)  # ไล่สีตามระดับ
    draw.rectangle((x+5, y+30, x+25, y+60), fill=body_color, outline=(0, 0, 0))
    
    # แขน (เส้น)
    arm_color = (0, 0, 0)
    draw.line((x+5, y+30, x, y+50), fill=arm_color, width=2)
    draw.line((x+25, y+30, x+30, y+50), fill=arm_color, width=2)
    
    # ขา (เส้น)
    draw.line((x+10, y+60, x+10, y+80), fill=arm_color, width=2)
    draw.line((x+20, y+60, x+20, y+80), fill=arm_color, width=2)
    
    # อุปกรณ์ (เช่น ดาบหรือโล่ ตามระดับ)
    if level > 50 or is_special:
        # วาดดาบ (สำหรับ Hero 51-100 หรือ Special)
        draw.line((x+30, y+40, x+40, y+30), fill=(150, 150, 150), width=3)
    if level > 80 or is_special:
        # วาดโล่ (สำหรับ Hero 81-100 หรือ Special)
        draw.rectangle((x-10, y+40, x, y+50), fill=(150, 150, 150), outline=(0, 0, 0))

# สร้างการ์ด Hero (1-100)
for i in range(1, 101):
    img = Image.new("RGBA", (card_width, card_height), (255, 255, 255, 255))  # พื้นหลังขาว
    draw = ImageDraw.Draw(img)
    # วาดขอบ (สีเขียวไล่ตามระดับ)
    green_value = 100 + (i * 155 // 100)  # จากเขียวอ่อน (100) ถึงเข้ม (255)
    draw.rectangle((2, 2, card_width-2, card_height-2), outline=(0, green_value, 0), width=2)
    # วาดพื้นหลัง (ไล่สีน้ำเงินตาม index)
    blue_value = 100 + (i * 155 // 100)  # จากน้ำเงินอ่อน (100) ถึงเข้ม (255)
    draw.rectangle((4, 4, card_width-4, card_height-4), fill=(100, 150, blue_value))
    # วาดตัวละครการ์ตูน
    draw_cartoon_character(draw, 35, 40, i)
    # วาดข้อความ
    draw.text((10, 10), f"Hero {i}", fill=(0, 0, 0), font=font)
    # วาดดาว (จำนวนดาวตามระดับ)
    star_count = (i - 1) // 20 + 1  # 1 ดาวสำหรับ Hero 1-20, 2 ดาวสำหรับ Hero 21-40, ...
    for s in range(star_count):
        draw.text((10 + s * 10, 25), "★", fill=(255, 215, 0))
    # บันทึกไฟล์
    img.save(os.path.join(output_dir, f"Hero {i}.png"))
    print(f"Created Hero {i}.png")

# สร้างการ์ด Special (1-10)
for i in range(1, 11):
    img = Image.new("RGBA", (card_width, card_height), (255, 215, 0, 255))  # พื้นหลังทอง
    draw = ImageDraw.Draw(img)
    # วาดขอบ (สีทอง)
    draw.rectangle((2, 2, card_width-2, card_height-2), outline=(255, 215, 0), width=2)
    # วาดพื้นหลัง (สีแดงเข้ม)
    draw.rectangle((4, 4, card_width-4, card_height-4), fill=(200, 0, 0))
    # วาดเอฟเฟกต์แวววาว (จุดสีขาว)
    draw.ellipse((10, 120, 15, 125), fill=(255, 255, 255))
    draw.ellipse((80, 120, 85, 125), fill=(255, 255, 255))
    # วาดตัวละครการ์ตูน
    draw_cartoon_character(draw, 35, 40, i, is_special=True)
    # วาดข้อความ
    draw.text((10, 10), f"Special {i}", fill=(0, 0, 0), font=font)
    # วาดสัญลักษณ์พิเศษ
    draw.text((10, 25), "✦", fill=(255, 255, 255))
    # บันทึกไฟล์
    img.save(os.path.join(output_dir, f"Special {i}.png"))
    print(f"Created Special {i}.png")