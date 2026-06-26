from __future__ import annotations

import csv
import json
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_AUTO_SIZE, MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "基于BLIP视障辅助系统-答辩汇报.pptx"

W = Inches(13.333)
H = Inches(7.5)

NAVY = RGBColor(11, 31, 51)
BLUE = RGBColor(7, 89, 133)
TEAL = RGBColor(19, 166, 166)
AMBER = RGBColor(245, 158, 11)
RED = RGBColor(220, 38, 38)
GREEN = RGBColor(22, 163, 74)
SLATE = RGBColor(51, 65, 85)
MUTED = RGBColor(100, 116, 139)
BG = RGBColor(248, 250, 252)
PANEL = RGBColor(255, 255, 255)
CYAN_LIGHT = RGBColor(230, 247, 248)
AMBER_LIGHT = RGBColor(255, 247, 237)
BLUE_LIGHT = RGBColor(231, 245, 255)
GRAY_LINE = RGBColor(226, 232, 240)
CODE_BG = RGBColor(15, 23, 42)
CODE_TEXT = RGBColor(226, 232, 240)

FONT = "Microsoft YaHei"
MONO = "Consolas"


def read_json(path: str) -> dict:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def fmt(value: float, digits: int = 4) -> str:
    return f"{float(value):.{digits}f}"


def set_background(slide, color=BG) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def set_font(run, size=18, color=SLATE, bold=False, name=FONT) -> None:
    run.font.name = name
    run.font.size = Pt(size)
    run.font.color.rgb = color
    run.font.bold = bold


def add_text(
    slide,
    text: str,
    x,
    y,
    w,
    h,
    size=18,
    color=SLATE,
    bold=False,
    align=PP_ALIGN.LEFT,
    name=FONT,
    valign=MSO_ANCHOR.TOP,
):
    box = slide.shapes.add_textbox(x, y, w, h)
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
    tf.vertical_anchor = valign
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    set_font(run, size=size, color=color, bold=bold, name=name)
    return box


def add_title(slide, title: str, kicker: str | None = None) -> None:
    if kicker:
        add_text(slide, kicker, Inches(0.65), Inches(0.25), Inches(10), Inches(0.28), 10, TEAL, True)
    add_text(slide, title, Inches(0.65), Inches(0.54), Inches(11.6), Inches(0.55), 27, NAVY, True)
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.65), Inches(1.13), Inches(1.2), Inches(0.05))
    line.fill.solid()
    line.fill.fore_color.rgb = AMBER
    line.line.fill.background()


def add_footer(slide, idx: int) -> None:
    add_text(
        slide,
        f"{idx:02d}",
        Inches(12.45),
        Inches(7.05),
        Inches(0.45),
        Inches(0.22),
        8,
        MUTED,
        True,
        PP_ALIGN.RIGHT,
    )
    add_text(
        slide,
        "基于 BLIP 的图像字幕生成与语音播报视障辅助系统",
        Inches(0.65),
        Inches(7.05),
        Inches(7.4),
        Inches(0.22),
        8,
        MUTED,
    )


def add_panel(slide, x, y, w, h, fill=PANEL, line=GRAY_LINE, radius=True):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, x, y, w, h)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.color.rgb = line
    shape.line.width = Pt(1)
    return shape


def add_pill(slide, text: str, x, y, w, h, fill=CYAN_LIGHT, color=BLUE):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.fill.background()
    tf = shape.text_frame
    tf.clear()
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = text
    set_font(run, size=11, color=color, bold=True)
    return shape


def add_metric_card(slide, label: str, value: str, note: str, x, y, w, h, accent=TEAL):
    add_panel(slide, x, y, w, h)
    stripe = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, Inches(0.08), h)
    stripe.fill.solid()
    stripe.fill.fore_color.rgb = accent
    stripe.line.fill.background()
    add_text(slide, label, x + Inches(0.25), y + Inches(0.18), w - Inches(0.38), Inches(0.28), 10, MUTED, True)
    add_text(slide, value, x + Inches(0.25), y + Inches(0.50), w - Inches(0.38), Inches(0.48), 23, NAVY, True)
    add_text(slide, note, x + Inches(0.25), y + Inches(1.03), w - Inches(0.38), h - Inches(1.10), 9, MUTED)


def add_bullets(slide, items: list[str], x, y, w, h, size=17, color=SLATE, bullet_color=TEAL):
    box = slide.shapes.add_textbox(x, y, w, h)
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
    for idx, item in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        p.level = 0
        r1 = p.add_run()
        r1.text = "● "
        set_font(r1, size=size, color=bullet_color, bold=True)
        r2 = p.add_run()
        r2.text = item
        set_font(r2, size=size, color=color)
    return box


def add_code(slide, code: str, x, y, w, h, size=10.5):
    add_panel(slide, x, y, w, h, fill=CODE_BG, line=CODE_BG)
    box = slide.shapes.add_textbox(x + Inches(0.18), y + Inches(0.14), w - Inches(0.36), h - Inches(0.28))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = False
    tf.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = code
    set_font(run, size=size, color=CODE_TEXT, name=MONO)
    return box


def add_image_fit(slide, path: Path, x, y, w, h, line=True):
    if not path.exists():
        add_panel(slide, x, y, w, h, fill=RGBColor(241, 245, 249))
        add_text(slide, f"缺少图片\n{path.name}", x, y + h / 2 - Inches(0.25), w, Inches(0.5), 12, MUTED, True, PP_ALIGN.CENTER)
        return None
    with Image.open(path) as img:
        iw, ih = img.size
    img_ratio = iw / ih
    box_ratio = w / h
    if img_ratio > box_ratio:
        pic_w = w
        pic_h = int(w / img_ratio)
    else:
        pic_h = h
        pic_w = int(h * img_ratio)
    pic_x = x + int((w - pic_w) / 2)
    pic_y = y + int((h - pic_h) / 2)
    pic = slide.shapes.add_picture(str(path), pic_x, pic_y, width=pic_w, height=pic_h)
    if line:
        pic.line.color.rgb = GRAY_LINE
        pic.line.width = Pt(1)
    return pic


def add_table(slide, headers: list[str], rows: list[list[str]], x, y, w, h, font_size=9.5):
    table_shape = slide.shapes.add_table(len(rows) + 1, len(headers), x, y, w, h)
    table = table_shape.table
    for col_idx, header in enumerate(headers):
        cell = table.cell(0, col_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY
        cell.text = header
        for p in cell.text_frame.paragraphs:
            p.alignment = PP_ALIGN.CENTER
            for r in p.runs:
                set_font(r, size=font_size, color=RGBColor(255, 255, 255), bold=True)
    for row_idx, row in enumerate(rows, start=1):
        for col_idx, value in enumerate(row):
            cell = table.cell(row_idx, col_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = RGBColor(255, 255, 255) if row_idx % 2 else RGBColor(241, 245, 249)
            cell.text = value
            for p in cell.text_frame.paragraphs:
                p.alignment = PP_ALIGN.CENTER
                for r in p.runs:
                    set_font(r, size=font_size, color=SLATE)
    return table_shape


def connect(slide, x1, y1, x2, y2, color=TEAL):
    line = slide.shapes.add_connector(1, x1, y1, x2, y2)
    line.line.color.rgb = color
    line.line.width = Pt(2)
    return line


def add_step(slide, num: str, title: str, body: str, x, y, w, h, accent=TEAL):
    add_panel(slide, x, y, w, h, fill=PANEL)
    circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, x + Inches(0.18), y + Inches(0.18), Inches(0.38), Inches(0.38))
    circle.fill.solid()
    circle.fill.fore_color.rgb = accent
    circle.line.fill.background()
    add_text(slide, num, x + Inches(0.18), y + Inches(0.245), Inches(0.38), Inches(0.16), 8, RGBColor(255, 255, 255), True, PP_ALIGN.CENTER)
    add_text(slide, title, x + Inches(0.68), y + Inches(0.13), w - Inches(0.85), Inches(0.32), 13, NAVY, True)
    add_text(slide, body, x + Inches(0.22), y + Inches(0.62), w - Inches(0.44), h - Inches(0.72), 10.5, SLATE)


def load_data():
    data = read_json("outputs/data/data_summary.json")
    train = read_json("outputs/training/training_summary.json")
    base = read_json("outputs/evaluation/base_metrics.json")
    tuned = read_json("outputs/evaluation/finetuned_metrics.json")
    large = read_json("outputs/evaluation/large_metrics.json")
    acceptance = read_json("outputs/acceptance/acceptance_report.json")
    with (ROOT / "outputs/training/history.csv").open("r", encoding="utf-8-sig", newline="") as f:
        history = list(csv.DictReader(f))
    return data, train, base, tuned, large, acceptance, history


def slide_cover(prs, data, train):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide, NAVY)
    left = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(8.2), H)
    left.fill.solid()
    left.fill.fore_color.rgb = NAVY
    left.line.fill.background()
    add_text(slide, "课程设计答辩汇报", Inches(0.7), Inches(0.55), Inches(4), Inches(0.3), 12, TEAL, True)
    add_text(
        slide,
        "基于 BLIP 的\n图像字幕生成与语音播报\n视障辅助系统",
        Inches(0.7),
        Inches(1.15),
        Inches(7.0),
        Inches(2.05),
        34,
        RGBColor(255, 255, 255),
        True,
    )
    add_text(
        slide,
        "计算机视觉 + 自然语言处理 + 语音智能\nFlickr30k 训练与评估 · LoRA 轻量微调 · Gradio 可演示系统",
        Inches(0.74),
        Inches(3.55),
        Inches(6.9),
        Inches(0.85),
        16,
        RGBColor(203, 213, 225),
    )
    add_pill(slide, f"{data['total_images']:,} 张图片", Inches(0.74), Inches(4.75), Inches(1.7), Inches(0.38), fill=CYAN_LIGHT)
    add_pill(slide, f"{data['total_captions']:,} 条字幕", Inches(2.62), Inches(4.75), Inches(1.9), Inches(0.38), fill=AMBER_LIGHT, color=RGBColor(146, 64, 14))
    add_pill(slide, f"LoRA {train['trainable_percent']:.4f}% 参数", Inches(4.72), Inches(4.75), Inches(2.45), Inches(0.38), fill=BLUE_LIGHT)
    add_text(slide, "姓名 / 学号 / 组号：待填写", Inches(0.74), Inches(6.37), Inches(4.3), Inches(0.35), 13, RGBColor(226, 232, 240), True)

    image_paths = [ROOT / "demo_images/1003420127.jpg", ROOT / "demo_images/1019077836.jpg", ROOT / "demo_images/128396207.jpg"]
    add_panel(slide, Inches(8.1), Inches(0.55), Inches(4.55), Inches(6.25), fill=RGBColor(15, 45, 72), line=RGBColor(30, 64, 99))
    add_image_fit(slide, image_paths[0], Inches(8.35), Inches(0.83), Inches(3.9), Inches(2.0), line=False)
    add_image_fit(slide, image_paths[1], Inches(8.35), Inches(3.0), Inches(1.8), Inches(1.55), line=False)
    add_image_fit(slide, image_paths[2], Inches(10.35), Inches(3.0), Inches(1.8), Inches(1.55), line=False)
    add_text(slide, "从图片到中文描述、关键词、语音与热力图", Inches(8.35), Inches(5.05), Inches(3.95), Inches(0.55), 15, RGBColor(255, 255, 255), True, PP_ALIGN.CENTER)
    return slide


def slide_overview(prs, data, train, base, tuned, large):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide)
    add_title(slide, "项目定位与成果总览", "01 / OVERVIEW")
    add_metric_card(slide, "数据集规模", f"{data['total_images']:,}", "Flickr30k 自然场景图片，每图 5 条人工英文描述", Inches(0.65), Inches(1.55), Inches(2.8), Inches(1.55), TEAL)
    add_metric_card(slide, "训练参数占比", f"{train['trainable_percent']:.4f}%", f"{train['trainable_parameters']:,} / {train['total_parameters']:,} 参数可训练", Inches(3.72), Inches(1.55), Inches(2.8), Inches(1.55), AMBER)
    add_metric_card(slide, "完整测试集", f"{base['samples']:,}", "Base、LoRA、Large 均完成同一测试集评估", Inches(6.79), Inches(1.55), Inches(2.8), Inches(1.55), BLUE)
    add_metric_card(slide, "验收检查", "20 PASS", "数据、模型、TTS、图表、提交包等均通过", Inches(9.86), Inches(1.55), Inches(2.8), Inches(1.55), GREEN)

    add_panel(slide, Inches(0.65), Inches(3.55), Inches(5.85), Inches(2.75), fill=PANEL)
    add_text(slide, "系统目标", Inches(0.92), Inches(3.83), Inches(5.2), Inches(0.35), 17, NAVY, True)
    add_bullets(
        slide,
        [
            "帮助视障用户理解图片中的人物、物体、动作与场景",
            "输出中文描述、关键词、语音播报、注意力热力图",
            "支持单图、摄像头、批量处理、Excel 与音频导出",
        ],
        Inches(0.92),
        Inches(4.3),
        Inches(5.25),
        Inches(1.55),
        14,
    )

    add_panel(slide, Inches(6.82), Inches(3.55), Inches(5.85), Inches(2.75), fill=PANEL)
    add_text(slide, "模型结论一句话", Inches(7.09), Inches(3.83), Inches(5.2), Inches(0.35), 17, NAVY, True)
    add_bullets(
        slide,
        [
            f"Base BLEU-4 最高：{fmt(base['BLEU-4'])}，速度最快 {base['average_inference_seconds']:.3f}s/图",
            f"LoRA METEOR 最高：{fmt(tuned['METEOR'])}，更贴近参考描述的召回与词序",
            f"Large CIDEr 最高：{fmt(large['CIDEr'])}，语义区分度最好但成本更高",
        ],
        Inches(7.09),
        Inches(4.3),
        Inches(5.25),
        Inches(1.55),
        14,
        bullet_color=AMBER,
    )
    return slide


def slide_background(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide)
    add_title(slide, "问题背景与设计目标", "02 / WHY IT MATTERS")
    add_panel(slide, Inches(0.65), Inches(1.45), Inches(5.65), Inches(4.95), fill=RGBColor(255, 255, 255))
    add_text(slide, "痛点", Inches(0.95), Inches(1.8), Inches(2), Inches(0.35), 20, NAVY, True)
    add_bullets(
        slide,
        [
            "图片信息常被社交媒体、学习资料和生活场景承载",
            "分类只能给出有限类别，检测只能给出碎片化物体",
            "视障用户更需要“完整自然语言解释 + 可听输出”",
        ],
        Inches(0.95),
        Inches(2.35),
        Inches(4.9),
        Inches(2.0),
        16,
        bullet_color=RED,
    )
    add_text(slide, "系统边界：辅助理解图片，不替代导盲杖、导盲犬或专业无障碍设备。", Inches(0.95), Inches(5.15), Inches(4.9), Inches(0.65), 14, MUTED, True)

    add_panel(slide, Inches(6.7), Inches(1.45), Inches(5.95), Inches(4.95), fill=CYAN_LIGHT, line=RGBColor(181, 230, 230))
    add_text(slide, "目标能力", Inches(7.0), Inches(1.8), Inches(2), Inches(0.35), 20, NAVY, True)
    for i, (title, body) in enumerate(
        [
            ("看懂", "BLIP 生成英文图像字幕"),
            ("说清", "OPUS-MT 转换为中文描述"),
            ("提炼", "KeyBERT 输出关键词"),
            ("播报", "Coqui TTS 生成中文语音"),
            ("交付", "Gradio 展示与批量导出"),
        ]
    ):
        y = Inches(2.25 + i * 0.7)
        add_step(slide, str(i + 1), title, body, Inches(7.0), y, Inches(5.15), Inches(0.55), accent=TEAL)
    return slide


def slide_architecture(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide)
    add_title(slide, "系统总体架构", "03 / PIPELINE")
    x0, y0 = Inches(0.7), Inches(1.55)
    step_w, step_h, gap = Inches(2.05), Inches(1.05), Inches(0.42)
    steps = [
        ("图片输入", "上传 / 摄像头\nRGB 预处理", TEAL),
        ("BLIP", "英文 Caption\nBeam Search", BLUE),
        ("翻译", "OPUS-MT\n英译中", AMBER),
        ("关键词", "Jieba + KeyBERT\n3-5 个词", GREEN),
        ("语音", "Coqui / SAPI\nWAV / MP3", RED),
    ]
    positions = []
    for idx, (title, body, accent) in enumerate(steps):
        x = x0 + idx * (step_w + gap)
        positions.append((x, y0))
        add_step(slide, str(idx + 1), title, body, x, y0, step_w, step_h, accent)
        if idx:
            connect(slide, positions[idx - 1][0] + step_w, y0 + step_h / 2, x, y0 + step_h / 2, color=accent)

    add_panel(slide, Inches(1.1), Inches(3.35), Inches(11.15), Inches(2.45), fill=PANEL)
    add_text(slide, "工程模块落点", Inches(1.42), Inches(3.62), Inches(4.0), Inches(0.35), 18, NAVY, True)
    add_bullets(
        slide,
        [
            "app.py 启动 Gradio；src/ui/app.py 负责单图、摄像头、批量与实验页",
            "src/services/pipeline.py 编排字幕、翻译、关键词、TTS、热力图与导出",
            "src/evaluation/evaluate.py 对 Base、LoRA、Large 输出 JSON 指标和预测 CSV",
        ],
        Inches(1.42),
        Inches(4.1),
        Inches(10.3),
        Inches(1.15),
        14,
    )
    add_pill(slide, "输入", Inches(1.25), Inches(6.2), Inches(1.0), Inches(0.32))
    add_pill(slide, "视觉语言模型", Inches(2.55), Inches(6.2), Inches(1.65), Inches(0.32), fill=BLUE_LIGHT)
    add_pill(slide, "中文业务层", Inches(4.5), Inches(6.2), Inches(1.55), Inches(0.32), fill=AMBER_LIGHT, color=RGBColor(146, 64, 14))
    add_pill(slide, "无障碍交互", Inches(6.35), Inches(6.2), Inches(1.65), Inches(0.32), fill=CYAN_LIGHT)
    add_pill(slide, "可复现实验", Inches(8.3), Inches(6.2), Inches(1.65), Inches(0.32), fill=BLUE_LIGHT)
    return slide


def slide_data(prs, data):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide)
    add_title(slide, "数据准备与预处理", "04 / DATA")
    add_image_fit(slide, ROOT / "docs/assets/data_distribution.png", Inches(0.65), Inches(1.35), Inches(6.55), Inches(4.6))
    add_metric_card(slide, "图片", f"{data['total_images']:,}", "自然场景图像", Inches(7.55), Inches(1.35), Inches(2.25), Inches(1.28), TEAL)
    add_metric_card(slide, "字幕", f"{data['total_captions']:,}", "每图 5 条人工英文描述", Inches(10.05), Inches(1.35), Inches(2.25), Inches(1.28), AMBER)
    add_metric_card(slide, "训练 / 验证 / 测试", f"{data['split_images']['train']:,} / {data['split_images']['val']:,} / {data['split_images']['test']:,}", "按图片划分，避免同图字幕泄漏", Inches(7.55), Inches(2.9), Inches(4.75), Inches(1.28), BLUE)
    add_metric_card(slide, "平均字幕长度", f"{data['caption_words']['mean']:.3f} words", f"中位数 {data['caption_words']['median']:.0f}，最大 {data['caption_words']['max']}", Inches(7.55), Inches(4.45), Inches(4.75), Inches(1.28), GREEN)
    add_text(slide, "清洗动作：修复 2199200615.jpg 第 5 条描述的缺失分隔符，并检查空字幕、缺图、坏图和每图描述数量。", Inches(0.95), Inches(6.25), Inches(11.4), Inches(0.38), 13, MUTED, True)
    return slide


def slide_dataset_code(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide)
    add_title(slide, "训练样本构造与标签处理", "05 / CODE: DATASET")
    add_text(slide, "关键设计：每个 epoch 中每张图片只取一条描述，下一轮按固定顺序轮换；5 轮即可覆盖每图 5 条参考字幕。", Inches(0.75), Inches(1.35), Inches(11.9), Inches(0.45), 15, SLATE, True)
    code = """# src/data/dataset.py
caption = captions[(self.epoch + index) % len(captions)]

encoded = processor(
    images=images,
    text=captions,
    padding=True,
    truncation=True,
    max_length=40,
    return_tensors="pt",
)
labels = encoded["input_ids"].clone()
labels[labels == processor.tokenizer.pad_token_id] = -100
encoded["labels"] = labels"""
    add_code(slide, code, Inches(0.75), Inches(2.05), Inches(6.1), Inches(4.25), 12)
    add_panel(slide, Inches(7.25), Inches(2.05), Inches(5.25), Inches(4.25), fill=PANEL)
    add_text(slide, "为什么这样做", Inches(7.55), Inches(2.35), Inches(4.5), Inches(0.35), 18, NAVY, True)
    add_bullets(
        slide,
        [
            "避免同一图片的不同字幕被拆到不同集合，防止测试集泄漏",
            "保留五条人工描述的多样性，提升训练覆盖面",
            "padding token 设为 -100，不参与交叉熵损失",
            "图像增强只用于训练集，验证和测试保持稳定",
        ],
        Inches(7.55),
        Inches(2.85),
        Inches(4.5),
        Inches(2.65),
        15,
    )
    return slide


def slide_model_lora(prs, train):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide)
    add_title(slide, "模型方案：BLIP + LoRA 轻量微调", "06 / MODEL")
    add_panel(slide, Inches(0.65), Inches(1.35), Inches(5.8), Inches(5.3), fill=BLUE_LIGHT, line=RGBColor(186, 230, 253))
    add_text(slide, "BLIP 结构", Inches(1.0), Inches(1.7), Inches(4.8), Inches(0.35), 19, NAVY, True)
    add_bullets(
        slide,
        [
            "Vision Transformer 将图片切成 patch 并提取视觉表示",
            "跨模态注意力把视觉特征接入文本解码器",
            "Transformer Decoder 自回归生成英文图像字幕",
            "官方 BlipProcessor 保持输入尺寸、归一化和 tokenizer 一致",
        ],
        Inches(1.0),
        Inches(2.25),
        Inches(4.95),
        Inches(2.5),
        15,
        bullet_color=BLUE,
    )
    add_metric_card(slide, "总参数", f"{train['total_parameters']:,}", "BLIP Base + LoRA adapter", Inches(1.0), Inches(5.23), Inches(2.25), Inches(1.05), BLUE)
    add_metric_card(slide, "可训练参数", f"{train['trainable_parameters']:,}", f"仅 {train['trainable_percent']:.4f}%", Inches(3.48), Inches(5.23), Inches(2.25), Inches(1.05), AMBER)

    code = """# src/models/blip_lora.py
config = LoraConfig(
    r=8,
    lora_alpha=16,
    lora_dropout=0.05,
    bias="none",
    target_modules=["query", "value"],
)
model = get_peft_model(model, config)
freeze_vision_parameters(model)"""
    add_code(slide, code, Inches(6.85), Inches(1.35), Inches(5.75), Inches(3.25), 12)
    add_panel(slide, Inches(6.85), Inches(4.9), Inches(5.75), Inches(1.75), fill=PANEL)
    add_text(slide, "资源取舍", Inches(7.12), Inches(5.15), Inches(4.9), Inches(0.3), 16, NAVY, True)
    add_text(slide, "8GB 显存约束下，冻结视觉编码器并只训练 Query / Value 的低秩矩阵，保留预训练知识，同时让课程项目具备“真实训练过程”。", Inches(7.12), Inches(5.55), Inches(4.95), Inches(0.65), 13, SLATE)
    return slide


def slide_training(prs, train, history):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide)
    add_title(slide, "训练配置与训练过程", "07 / TRAINING")
    add_image_fit(slide, ROOT / "docs/assets/training_curves.png", Inches(0.6), Inches(1.35), Inches(7.0), Inches(4.95))
    last = history[-1]
    best = min(history, key=lambda r: float(r["val_loss"]))
    add_panel(slide, Inches(7.95), Inches(1.35), Inches(4.75), Inches(4.95), fill=PANEL)
    add_text(slide, "训练摘要", Inches(8.25), Inches(1.66), Inches(4.0), Inches(0.35), 18, NAVY, True)
    add_bullets(
        slide,
        [
            "BLIP Base，LoRA rank=8，alpha=16，dropout=0.05",
            "batch size=4，梯度累积=4，有效 batch size=16",
            f"完成 {train['epochs_completed']} 轮，最佳验证 Loss={train['best_val_loss']:.4f}",
            f"最终 BLEU-4={float(last['BLEU-4']):.4f}，ROUGE-L={float(last['ROUGE-L']):.4f}，CIDEr={float(last['CIDEr']):.4f}",
        ],
        Inches(8.25),
        Inches(2.2),
        Inches(4.0),
        Inches(2.35),
        14,
        bullet_color=AMBER,
    )
    add_text(slide, f"最佳轮次：第 {best['epoch']} 轮；训练脚本持续保存 best_adapter / last_adapter 和 trainer_state.pt，支持断点续训。", Inches(8.25), Inches(5.25), Inches(4.0), Inches(0.65), 13, MUTED, True)
    return slide


def slide_metrics_method(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide)
    add_title(slide, "评估方法与指标含义", "08 / EVALUATION METHOD")
    add_panel(slide, Inches(0.65), Inches(1.35), Inches(12.0), Inches(1.2), fill=PANEL)
    add_text(slide, "统一评估设置", Inches(0.95), Inches(1.63), Inches(2.2), Inches(0.3), 17, NAVY, True)
    add_text(slide, "对完整测试集 3,179 张图片评估；每张图片使用 5 条人工描述作为参考；生成参数 num_beams=4、max_length=40；同时输出质量指标、平均推理耗时和峰值显存。", Inches(3.05), Inches(1.55), Inches(9.1), Inches(0.55), 14, SLATE)
    cards = [
        ("BLEU-1~4", "n-gram 精确匹配", "越高阶越强调连续短语一致性", TEAL),
        ("ROUGE-L", "最长公共子序列", "衡量内容覆盖与表达顺序", BLUE),
        ("METEOR", "精确率 + 召回率 + 词序", "更关注语义覆盖和词序惩罚", AMBER),
        ("CIDEr", "TF-IDF n-gram 共识", "图像字幕领域常用，强调区分性", GREEN),
        ("Latency", "平均推理时间", "工程部署与交互体验指标", RED),
        ("GPU Mem", "峰值显存", "8GB 设备可用性判断", RGBColor(124, 58, 237)),
    ]
    for idx, (label, value, note, accent) in enumerate(cards):
        row, col = divmod(idx, 3)
        add_metric_card(slide, label, value, note, Inches(0.65 + col * 4.05), Inches(3.05 + row * 1.55), Inches(3.65), Inches(1.18), accent)
    return slide


def slide_eval_output(prs, base, tuned, large):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide)
    add_title(slide, "指标输出：三模型完整测试集对比", "09 / METRIC OUTPUT")
    rows = [
        ["BLIP Base", fmt(base["BLEU-1"]), fmt(base["BLEU-4"]), fmt(base["ROUGE-L"]), fmt(base["METEOR"]), fmt(base["CIDEr"]), f"{base['average_inference_seconds']:.3f}s", f"{base['peak_gpu_memory_mb']:.0f}MB"],
        ["BLIP Base + LoRA", fmt(tuned["BLEU-1"]), fmt(tuned["BLEU-4"]), fmt(tuned["ROUGE-L"]), fmt(tuned["METEOR"]), fmt(tuned["CIDEr"]), f"{tuned['average_inference_seconds']:.3f}s", f"{tuned['peak_gpu_memory_mb']:.0f}MB"],
        ["BLIP Large", fmt(large["BLEU-1"]), fmt(large["BLEU-4"]), fmt(large["ROUGE-L"]), fmt(large["METEOR"]), fmt(large["CIDEr"]), f"{large['average_inference_seconds']:.3f}s", f"{large['peak_gpu_memory_mb']:.0f}MB"],
    ]
    add_table(slide, ["模型", "BLEU-1", "BLEU-4", "ROUGE-L", "METEOR", "CIDEr", "耗时", "显存"], rows, Inches(0.55), Inches(1.35), Inches(12.25), Inches(1.55), 9.2)
    add_image_fit(slide, ROOT / "docs/assets/model_comparison.png", Inches(0.85), Inches(3.15), Inches(6.1), Inches(3.15))
    add_panel(slide, Inches(7.25), Inches(3.15), Inches(5.25), Inches(3.15), fill=PANEL)
    add_text(slide, "直接读数结论", Inches(7.55), Inches(3.43), Inches(4.4), Inches(0.32), 17, NAVY, True)
    add_bullets(
        slide,
        [
            f"BLEU-4 最高：Base {fmt(base['BLEU-4'])}，短语级匹配最好",
            f"METEOR 最高：LoRA {fmt(tuned['METEOR'])}，召回与词序更优",
            f"CIDEr 最高：Large {fmt(large['CIDEr'])}，区分性描述更强",
            f"速度最快：Base {base['average_inference_seconds']:.3f}s/图，适合实时辅助",
        ],
        Inches(7.55),
        Inches(3.9),
        Inches(4.5),
        Inches(1.9),
        13.5,
        bullet_color=AMBER,
    )
    return slide


def slide_analysis(prs, base, tuned, large):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide)
    add_title(slide, "评估结果分析", "10 / ANALYSIS")
    bleu_delta = tuned["BLEU-4"] - base["BLEU-4"]
    meteor_delta = tuned["METEOR"] - base["METEOR"]
    rouge_delta = tuned["ROUGE-L"] - base["ROUGE-L"]
    cider_delta = tuned["CIDEr"] - base["CIDEr"]
    large_cider_delta = large["CIDEr"] - base["CIDEr"]
    speed_ratio = large["average_inference_seconds"] / base["average_inference_seconds"]
    add_metric_card(slide, "LoRA vs Base / METEOR", f"{meteor_delta:+.4f}", "微调后召回与词序指标明显提升", Inches(0.65), Inches(1.4), Inches(3.0), Inches(1.3), GREEN)
    add_metric_card(slide, "LoRA vs Base / ROUGE-L", f"{rouge_delta:+.4f}", "内容覆盖略有提升", Inches(3.95), Inches(1.4), Inches(3.0), Inches(1.3), GREEN)
    add_metric_card(slide, "LoRA vs Base / BLEU-4", f"{bleu_delta:+.4f}", "连续短语精确匹配下降", Inches(7.25), Inches(1.4), Inches(2.55), Inches(1.3), RED)
    add_metric_card(slide, "Large vs Base / CIDEr", f"{large_cider_delta:+.4f}", f"耗时约为 Base 的 {speed_ratio:.1f} 倍", Inches(10.05), Inches(1.4), Inches(2.55), Inches(1.3), AMBER)

    add_panel(slide, Inches(0.65), Inches(3.15), Inches(5.8), Inches(3.05), fill=PANEL)
    add_text(slide, "为什么 LoRA 没有全面超过 Base？", Inches(0.95), Inches(3.45), Inches(5.0), Inches(0.35), 18, NAVY, True)
    add_bullets(
        slide,
        [
            "Base 已在大规模图文数据上具备强通用字幕能力",
            "LoRA 只更新少量 Query / Value 参数，表达空间更受限",
            "以 val_loss 保存最佳权重，不一定等价于 CIDEr/BLEU 最优",
            f"CIDEr 仅下降 {cider_delta:+.4f}，但 METEOR 明显提升，体现了不同指标的取向差异",
        ],
        Inches(0.95),
        Inches(3.95),
        Inches(5.0),
        Inches(1.9),
        13.5,
        bullet_color=RED,
    )
    add_panel(slide, Inches(6.85), Inches(3.15), Inches(5.8), Inches(3.05), fill=CYAN_LIGHT, line=RGBColor(181, 230, 230))
    add_text(slide, "工程取舍", Inches(7.15), Inches(3.45), Inches(5.0), Inches(0.35), 18, NAVY, True)
    add_bullets(
        slide,
        [
            "实时辅助优先：选 Base，速度最快、BLEU-4 最高",
            "课程训练展示优先：选 LoRA，微调链路完整、参数占比低",
            "语义质量展示优先：选 Large，CIDEr 最高但耗时和模型成本更高",
            "最终系统保留 LoRA 优先加载，缺失时回退 Base，保证演示稳定",
        ],
        Inches(7.15),
        Inches(3.95),
        Inches(5.0),
        Inches(1.9),
        13.5,
        bullet_color=TEAL,
    )
    return slide


def slide_pipeline_code(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide)
    add_title(slide, "核心业务链路与代码落地", "11 / CODE: PIPELINE")
    code = """# src/services/pipeline.py
caption_en, score, elapsed = self.captioner.generate(loaded)
caption_zh = self.translator.translate(caption_en)
keywords = self.keywords.extract(caption_zh)

audio_path = self.tts.synthesize(caption_zh)
heatmap_path = create_attention_heatmap(
    self.captioner.model,
    self.captioner.processor,
    loaded,
    self.output_dir / "heatmaps",
    self.captioner.device,
)"""
    add_code(slide, code, Inches(0.7), Inches(1.45), Inches(6.55), Inches(4.55), 12)
    add_panel(slide, Inches(7.65), Inches(1.45), Inches(4.95), Inches(4.55), fill=PANEL)
    add_text(slide, "模块边界清晰", Inches(7.95), Inches(1.75), Inches(4.1), Inches(0.35), 18, NAVY, True)
    add_bullets(
        slide,
        [
            "BLIP：只负责视觉理解与英文字幕生成",
            "OPUS-MT：负责英译中，业务界面只显示中文描述",
            "KeyBERT：从中文描述中抽取关键词",
            "TTS：生成音频；失败时不影响字幕与关键词",
            "Heatmap：辅助解释模型关注区域",
        ],
        Inches(7.95),
        Inches(2.25),
        Inches(4.15),
        Inches(2.45),
        14,
    )
    add_text(slide, "批量处理使用 process_batch：逐图隔离异常，最后由 export_results 生成 Excel 与音频 ZIP。", Inches(7.95), Inches(5.18), Inches(4.15), Inches(0.55), 13, MUTED, True)
    return slide


def slide_evaluation_code(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide)
    add_title(slide, "评估程序如何输出指标", "12 / CODE: EVALUATION")
    code = """# src/evaluation/evaluate.py
generated = model.generate(
    pixel_values=pixel_values,
    max_length=40,
    num_beams=num_beams,
)
captions = processor.batch_decode(
    generated,
    skip_special_tokens=True,
)

metrics = compute_caption_metrics(hypotheses, references)
metrics.update(parameter_statistics(model))
metrics.update({
    "samples": len(rows),
    "average_inference_seconds": mean_time,
    "peak_gpu_memory_mb": peak_memory,
})"""
    add_code(slide, code, Inches(0.7), Inches(1.45), Inches(6.25), Inches(4.75), 11.5)
    add_panel(slide, Inches(7.35), Inches(1.45), Inches(5.05), Inches(2.1), fill=BLUE_LIGHT, line=RGBColor(186, 230, 253))
    add_text(slide, "输出文件", Inches(7.65), Inches(1.75), Inches(4.1), Inches(0.32), 17, NAVY, True)
    add_bullets(
        slide,
        [
            "outputs/evaluation/base_metrics.json",
            "outputs/evaluation/finetuned_metrics.json",
            "outputs/evaluation/large_metrics.json",
            "对应 predictions.csv 保存每张测试图预测",
        ],
        Inches(7.65),
        Inches(2.15),
        Inches(4.2),
        Inches(1.0),
        12.5,
        bullet_color=BLUE,
    )
    add_panel(slide, Inches(7.35), Inches(3.9), Inches(5.05), Inches(2.3), fill=AMBER_LIGHT, line=RGBColor(253, 230, 138))
    add_text(slide, "指标实现", Inches(7.65), Inches(4.2), Inches(4.1), Inches(0.32), 17, NAVY, True)
    add_text(slide, "src/evaluation/metrics.py 自实现 BLEU、ROUGE、METEOR 近似实现与 CIDEr-D 风格 TF-IDF 余弦得分，减少额外语料下载依赖。", Inches(7.65), Inches(4.65), Inches(4.2), Inches(0.85), 13, SLATE)
    return slide


def slide_tts_ui(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide)
    add_title(slide, "中文翻译、关键词与语音播报", "13 / CN + SPEECH")
    cols = [
        ("中文翻译", "Helsinki-NLP OPUS-MT 将 BLIP 英文 caption 转为简体中文，使系统适合国内用户使用。", TEAL),
        ("关键词提取", "Jieba 生成候选词，多语 MiniLM 与 KeyBERT 计算语义相关度，输出 3-5 个关键词。", AMBER),
        ("语音合成", "优先使用 Coqui Baker 中文 TTS，失败时在 Windows 下回退 Microsoft Huihui / SAPI。", BLUE),
    ]
    for idx, (title, body, accent) in enumerate(cols):
        x = Inches(0.65 + idx * 4.1)
        add_panel(slide, x, Inches(1.45), Inches(3.55), Inches(4.45), fill=PANEL)
        add_pill(slide, title, x + Inches(0.35), Inches(1.82), Inches(1.55), Inches(0.38), fill=CYAN_LIGHT if idx != 1 else AMBER_LIGHT, color=BLUE if idx != 1 else RGBColor(146, 64, 14))
        add_text(slide, body, x + Inches(0.35), Inches(2.45), Inches(2.85), Inches(1.35), 15, SLATE)
        add_metric_card(slide, "工程策略", "可回退", "模型加载或语音失败时保留文字结果，答辩演示不中断", x + Inches(0.35), Inches(4.35), Inches(2.85), Inches(1.05), accent)
    add_text(slide, "这一层把英文字幕模型转化为真正面向中文视障用户的业务体验：能看、能读、能听、能批量导出。", Inches(0.85), Inches(6.25), Inches(11.3), Inches(0.38), 14, MUTED, True, PP_ALIGN.CENTER)
    return slide


def slide_ui_export(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide)
    add_title(slide, "Gradio 功能与交付形态", "14 / APP")
    add_panel(slide, Inches(0.65), Inches(1.35), Inches(12.0), Inches(4.9), fill=PANEL)
    items = [
        ("单图辅助", "上传/摄像头、中文描述、关键词、音频播放、注意力热力图", TEAL),
        ("批量处理", "最多 100 张图片，逐图容错，统一导出结果", BLUE),
        ("实验分析", "数据分布、训练曲线、模型对比，答辩时可直接展示", AMBER),
        ("Excel 导出", "识别结果工作表 + 技术详情工作表", GREEN),
        ("音频 ZIP", "每张图片对应 WAV/MP3 音频文件", RED),
        ("无障碍样式", "大字号、高对比、明确键盘焦点", RGBColor(124, 58, 237)),
    ]
    for idx, (title, body, accent) in enumerate(items):
        row, col = divmod(idx, 3)
        x = Inches(1.05 + col * 3.9)
        y = Inches(1.75 + row * 2.05)
        add_step(slide, str(idx + 1), title, body, x, y, Inches(3.35), Inches(1.45), accent)
    add_text(slide, "运行入口：python app.py 或 scripts/run_app.ps1；默认访问 http://127.0.0.1:7860。", Inches(1.0), Inches(6.45), Inches(11.2), Inches(0.32), 13, MUTED, True, PP_ALIGN.CENTER)
    return slide


def slide_visual_demo(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide)
    add_title(slide, "可视化与演示素材", "15 / VISUALS")
    add_image_fit(slide, ROOT / "demo_images/1003420127.jpg", Inches(0.7), Inches(1.4), Inches(3.65), Inches(2.25))
    add_image_fit(slide, ROOT / "demo_images/1019077836.jpg", Inches(4.75), Inches(1.4), Inches(3.65), Inches(2.25))
    add_image_fit(slide, ROOT / "demo_images/128396207.jpg", Inches(8.8), Inches(1.4), Inches(3.65), Inches(2.25))
    add_panel(slide, Inches(0.7), Inches(4.1), Inches(5.6), Inches(1.85), fill=PANEL)
    add_text(slide, "注意力热力图", Inches(1.0), Inches(4.38), Inches(2.5), Inches(0.32), 18, NAVY, True)
    add_text(slide, "系统读取 BLIP 视觉编码器最后一层 attention，将 CLS token 对 patch 的平均关注度还原为二维热力图并叠加到原图，用于辅助解释模型关注区域。", Inches(1.0), Inches(4.85), Inches(4.85), Inches(0.7), 13, SLATE)
    add_panel(slide, Inches(6.75), Inches(4.1), Inches(5.7), Inches(1.85), fill=CYAN_LIGHT, line=RGBColor(181, 230, 230))
    add_text(slide, "演示建议", Inches(7.05), Inches(4.38), Inches(2.5), Inches(0.32), 18, NAVY, True)
    add_bullets(
        slide,
        [
            "先展示实验分析页，再跑单图识别",
            "播放中文语音并说明 TTS 回退机制",
            "最后做 3 张图批量导出 Excel",
        ],
        Inches(7.05),
        Inches(4.85),
        Inches(4.85),
        Inches(0.75),
        12.5,
        bullet_color=TEAL,
    )
    return slide


def slide_acceptance(prs, acceptance):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide)
    add_title(slide, "测试验收与工程交付", "16 / ACCEPTANCE")
    summary = acceptance.get("summary", {})
    add_metric_card(slide, "PASS", str(summary.get("PASS", 0)), "项目验收脚本检查通过项", Inches(0.65), Inches(1.35), Inches(2.6), Inches(1.35), GREEN)
    add_metric_card(slide, "WARN", str(summary.get("WARN", 0)), "无警告项", Inches(3.55), Inches(1.35), Inches(2.6), Inches(1.35), AMBER)
    add_metric_card(slide, "FAIL", str(summary.get("FAIL", 0)), "无失败项", Inches(6.45), Inches(1.35), Inches(2.6), Inches(1.35), RED)
    add_metric_card(slide, "Python", acceptance.get("python", "3.12"), "当前验收环境", Inches(9.35), Inches(1.35), Inches(2.6), Inches(1.35), BLUE)
    add_panel(slide, Inches(0.65), Inches(3.15), Inches(12.0), Inches(3.05), fill=PANEL)
    add_text(slide, "验收覆盖", Inches(0.95), Inches(3.45), Inches(2.2), Inches(0.32), 18, NAVY, True)
    add_bullets(
        slide,
        [
            "Flickr30k 数据规模、图片级划分、无泄漏检查",
            "LoRA 权重、训练历史、三模型完整测试集评估",
            "BLIP Base / Large、OPUS-MT、MiniLM、Coqui Baker、pkuseg 离线缓存",
            "中文语音文件、数据图表、Word 报告、PPT、演示图、轻量提交包",
        ],
        Inches(0.95),
        Inches(3.95),
        Inches(10.7),
        Inches(1.45),
        14,
        bullet_color=GREEN,
    )
    add_text(slide, "自动化测试：pytest；项目验收：python scripts/project_acceptance.py --strict", Inches(0.95), Inches(5.75), Inches(10.7), Inches(0.28), 12.5, MUTED, True)
    return slide


def slide_limitations(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide)
    add_title(slide, "局限与改进方向", "17 / NEXT")
    add_panel(slide, Inches(0.65), Inches(1.45), Inches(5.85), Inches(4.85), fill=AMBER_LIGHT, line=RGBColor(253, 230, 138))
    add_text(slide, "当前局限", Inches(0.95), Inches(1.8), Inches(2.5), Inches(0.35), 20, NAVY, True)
    add_bullets(
        slide,
        [
            "复杂关系、遮挡、罕见物体可能描述错误",
            "英文生成再翻译可能引入主体、数量或动作偏差",
            "热力图只能辅助观察，不能证明完整因果解释",
            "系统不能用于道路穿越等高风险决策",
        ],
        Inches(0.95),
        Inches(2.35),
        Inches(4.95),
        Inches(2.3),
        15,
        bullet_color=RED,
    )
    add_panel(slide, Inches(6.85), Inches(1.45), Inches(5.8), Inches(4.85), fill=CYAN_LIGHT, line=RGBColor(181, 230, 230))
    add_text(slide, "后续改进", Inches(7.15), Inches(1.8), Inches(2.5), Inches(0.35), 20, NAVY, True)
    add_bullets(
        slide,
        [
            "加入中文图像字幕数据，减少翻译误差",
            "融合目标检测与 OCR，覆盖药品、路牌、票据等场景",
            "ONNX / 量化 / 蒸馏，提升移动端离线可用性",
            "增加语音指令与连续摄像头模式，并邀请真实用户做可用性测试",
        ],
        Inches(7.15),
        Inches(2.35),
        Inches(4.9),
        Inches(2.3),
        15,
        bullet_color=TEAL,
    )
    return slide


def slide_summary(prs, data, train, base, tuned, large):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide, NAVY)
    add_text(slide, "答辩总结", Inches(0.75), Inches(0.62), Inches(3.0), Inches(0.45), 14, TEAL, True)
    add_text(slide, "项目完成了从“看见图片”到“听懂图片”的完整 AI 链路", Inches(0.75), Inches(1.2), Inches(11.5), Inches(0.75), 29, RGBColor(255, 255, 255), True)
    add_panel(slide, Inches(0.8), Inches(2.35), Inches(11.75), Inches(3.15), fill=RGBColor(15, 45, 72), line=RGBColor(30, 64, 99))
    takeaways = [
        (f"{data['total_images']:,} 图 / {data['total_captions']:,} 字幕", "数据准备完整，图片级划分避免泄漏"),
        (f"LoRA {train['trainable_percent']:.4f}% 参数", "8GB 显存下完成可复现实训微调"),
        (f"Base BLEU-4 {fmt(base['BLEU-4'])}", "短语匹配与速度表现最好"),
        (f"LoRA METEOR {fmt(tuned['METEOR'])}", "内容召回与词序指标最佳"),
        (f"Large CIDEr {fmt(large['CIDEr'])}", "区分性语义描述最强"),
    ]
    for idx, (value, note) in enumerate(takeaways):
        x = Inches(1.12 + (idx % 3) * 3.75)
        y = Inches(2.75 + (idx // 3) * 1.18)
        add_metric_card(slide, "关键结果", value, note, x, y, Inches(3.25), Inches(0.92), TEAL if idx % 2 == 0 else AMBER)
    add_text(
        slide,
        "最终交付：可训练、可评估、可解释、可演示、可导出的中文视障辅助原型系统。",
        Inches(0.9),
        Inches(6.15),
        Inches(11.2),
        Inches(0.42),
        18,
        RGBColor(226, 232, 240),
        True,
        PP_ALIGN.CENTER,
    )
    return slide


def build() -> Path:
    data, train, base, tuned, large, acceptance, history = load_data()
    prs = Presentation()
    prs.slide_width = W
    prs.slide_height = H

    slide_builders = [
        lambda: slide_cover(prs, data, train),
        lambda: slide_overview(prs, data, train, base, tuned, large),
        lambda: slide_background(prs),
        lambda: slide_architecture(prs),
        lambda: slide_data(prs, data),
        lambda: slide_dataset_code(prs),
        lambda: slide_model_lora(prs, train),
        lambda: slide_training(prs, train, history),
        lambda: slide_metrics_method(prs),
        lambda: slide_eval_output(prs, base, tuned, large),
        lambda: slide_analysis(prs, base, tuned, large),
        lambda: slide_pipeline_code(prs),
        lambda: slide_evaluation_code(prs),
        lambda: slide_tts_ui(prs),
        lambda: slide_ui_export(prs),
        lambda: slide_visual_demo(prs),
        lambda: slide_acceptance(prs, acceptance),
        lambda: slide_limitations(prs),
        lambda: slide_summary(prs, data, train, base, tuned, large),
    ]
    slides = [builder() for builder in slide_builders]
    for idx, slide in enumerate(slides[1:-1], start=1):
        add_footer(slide, idx)

    prs.save(OUT)
    return OUT


if __name__ == "__main__":
    output = build()
    print(output)
