"""
日報表產生器模組
提供圖片和 PDF 格式的日報表產生功能
"""

from PIL import Image, ImageDraw, ImageFont
from datetime import datetime
import io
import os


# 工種列表
WORKER_TYPES = {
    'rebar': '鋼筋工',
    'formwork': '模板工',
    'electrical': '水電工',
    'masonry': '泥作工',
    'other': '其他'
}


def generate_report_image(report_data):
    """
    產生日報表圖片
    
    Args:
        report_data: 日報表資料字典
        
    Returns:
        BytesIO: 圖片的二進位資料
    """
    # 圖片尺寸
    width = 800
    height = 1200
    
    # 建立白色背景圖片
    img = Image.new('RGB', (width, height), color='white')
    draw = ImageDraw.Draw(img)
    
    # 定義顏色
    color_header = '#2C5F2D'  # 深綠色
    color_title = '#333333'   # 深灰色
    color_text = '#666666'    # 灰色
    color_border = '#CCCCCC'  # 淺灰色
    
    # 嘗試載入字型
    try:
        font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
        font_header = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24)
        font_normal = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 20)
        font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
    except:
        font_title = ImageFont.load_default()
        font_header = ImageFont.load_default()
        font_normal = ImageFont.load_default()
        font_small = ImageFont.load_default()
    
    # 繪製標題背景
    draw.rectangle([(0, 0), (width, 80)], fill=color_header)
    
    # 繪製標題文字
    title = "工地日報表"
    bbox = draw.textbbox((0, 0), title, font=font_title)
    title_width = bbox[2] - bbox[0]
    draw.text(((width - title_width) / 2, 25), title, fill='white', font=font_title)
    
    # 當前 Y 座標
    y = 100
    
    # 格式化日期
    date_obj = datetime.strptime(report_data['date'], '%Y-%m-%d')
    date_str = date_obj.strftime('%Y年%m月%d日')
    
    # 天氣圖示
    weather_icons = {
        '晴天': '☀️',
        '陰天': '☁️',
        '雨天': '🌧️',
        '其他': '🌤️'
    }
    weather_icon = weather_icons.get(report_data['weather'], '🌤️')
    
    # 繪製基本資訊
    draw.text((50, y), f"日期: {date_str}", fill=color_text, font=font_normal)
    y += 35
    draw.text((50, y), f"天氣: {weather_icon} {report_data['weather']}", fill=color_text, font=font_normal)
    y += 35
    draw.text((50, y), f"填寫人: {report_data['reporter_name']}", fill=color_text, font=font_normal)
    y += 50
    
    # 繪製分隔線
    draw.line([(50, y), (width - 50, y)], fill=color_border, width=2)
    y += 30
    
    # 工作項目
    draw.text((50, y), "工作項目", fill=color_title, font=font_header)
    y += 40
    
    work_items = report_data['work_items']
    lines = wrap_text(work_items, font_normal, width - 120)
    for line in lines:
        draw.text((70, y), line, fill=color_text, font=font_normal)
        y += 30
    
    y += 20
    
    # 施工人數（工種統計）
    draw.text((50, y), "施工人數", fill=color_title, font=font_header)
    y += 40
    
    total_workers = sum(report_data['workers'].values())
    draw.text((70, y), f"總計: {total_workers} 人", fill=color_text, font=font_normal)
    y += 30
    
    for worker_type, count in report_data['workers'].items():
        if count > 0:
            draw.text((90, y), f"• {WORKER_TYPES[worker_type]}: {count} 人", fill=color_text, font=font_normal)
            y += 28
    
    y += 20
    
    # 施工照片
    photo_count = len(report_data.get('photos', []))
    if photo_count > 0:
        draw.text((50, y), "施工照片", fill=color_title, font=font_header)
        y += 40
        draw.text((70, y), f"共 {photo_count} 張", fill=color_text, font=font_normal)
        y += 50
    
    # 備註
    if report_data.get('remarks'):
        draw.text((50, y), "備註", fill=color_title, font=font_header)
        y += 40
        
        remarks_lines = wrap_text(report_data['remarks'], font_normal, width - 120)
        for line in remarks_lines:
            draw.text((70, y), line, fill=color_text, font=font_normal)
            y += 30
        
        y += 20
    
    # 繪製底部分隔線
    draw.line([(50, y), (width - 50, y)], fill=color_border, width=2)
    y += 20
    
    # 建立時間
    draw.text((50, y), f"建立時間: {report_data['created_at']}", fill=color_text, font=font_small)
    
    # 將圖片轉換為 BytesIO
    img_byte_arr = io.BytesIO()
    img.save(img_byte_arr, format='PNG')
    img_byte_arr.seek(0)
    
    return img_byte_arr


def wrap_text(text, font, max_width):
    """
    將文字換行以符合最大寬度
    """
    lines = []
    words = text.split()
    
    if not words:
        return ['']
    
    current_line = words[0]
    
    for word in words[1:]:
        test_img = Image.new('RGB', (1, 1))
        test_draw = ImageDraw.Draw(test_img)
        
        test_line = current_line + ' ' + word
        bbox = test_draw.textbbox((0, 0), test_line, font=font)
        width = bbox[2] - bbox[0]
        
        if width <= max_width:
            current_line = test_line
        else:
            lines.append(current_line)
            current_line = word
    
    lines.append(current_line)
    return lines


def generate_report_pdf(report_data):
    """
    產生日報表 PDF
    """
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.units import cm
        from reportlab.pdfgen import canvas
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.lib import colors
    except ImportError:
        return None
    
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    
    try:
        pdfmetrics.registerFont(TTFont('DejaVu', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'))
        font_name = 'DejaVu'
    except:
        font_name = 'Helvetica'
    
    # 標題
    c.setFont(font_name, 24)
    c.drawCentredString(width / 2, height - 3 * cm, "工地日報表")
    
    c.setStrokeColor(colors.grey)
    c.setLineWidth(2)
    c.line(3 * cm, height - 3.5 * cm, width - 3 * cm, height - 3.5 * cm)
    
    y = height - 5 * cm
    
    # 格式化日期
    date_obj = datetime.strptime(report_data['date'], '%Y-%m-%d')
    date_str = date_obj.strftime('%Y年%m月%d日')
    
    # 基本資訊
    c.setFont(font_name, 12)
    c.drawString(3 * cm, y, f"日期: {date_str}")
    y -= 0.7 * cm
    c.drawString(3 * cm, y, f"天氣: {report_data['weather']}")
    y -= 0.7 * cm
    c.drawString(3 * cm, y, f"填寫人: {report_data['reporter_name']}")
    y -= 1.5 * cm
    
    # 工作項目
    c.setFont(font_name, 14)
    c.drawString(3 * cm, y, "工作項目")
    y -= 0.8 * cm
    c.setFont(font_name, 11)
    c.drawString(3.5 * cm, y, report_data['work_items'])
    y -= 1.5 * cm
    
    # 施工人數
    c.setFont(font_name, 14)
    c.drawString(3 * cm, y, "施工人數")
    y -= 0.8 * cm
    c.setFont(font_name, 11)
    
    total_workers = sum(report_data['workers'].values())
    c.drawString(3.5 * cm, y, f"總計: {total_workers} 人")
    y -= 0.6 * cm
    
    for worker_type, count in report_data['workers'].items():
        if count > 0:
            c.drawString(4 * cm, y, f"• {WORKER_TYPES[worker_type]}: {count} 人")
            y -= 0.5 * cm
    
    y -= 1 * cm
    
    # 施工照片
    photo_count = len(report_data.get('photos', []))
    if photo_count > 0:
        c.setFont(font_name, 14)
        c.drawString(3 * cm, y, "施工照片")
        y -= 0.8 * cm
        c.setFont(font_name, 11)
        c.drawString(3.5 * cm, y, f"共 {photo_count} 張")
        y -= 1.5 * cm
    
    # 備註
    if report_data.get('remarks'):
        c.setFont(font_name, 14)
        c.drawString(3 * cm, y, "備註")
        y -= 0.8 * cm
        c.setFont(font_name, 11)
        c.drawString(3.5 * cm, y, report_data['remarks'])
        y -= 1.5 * cm
    
    # 底部資訊
    c.setStrokeColor(colors.grey)
    c.setLineWidth(1)
    c.line(3 * cm, 3 * cm, width - 3 * cm, 3 * cm)
    
    c.setFont(font_name, 9)
    c.drawString(3 * cm, 2.5 * cm, f"建立時間: {report_data['created_at']}")
    
    c.save()
    
    buffer.seek(0)
    return buffer

