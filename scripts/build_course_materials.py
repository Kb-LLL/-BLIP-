from __future__ import annotations

import csv
import json
import re
import os
import subprocess
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape


ROOT = Path(__file__).resolve().parents[1]


def _paragraph_xml(text: str, style: str | None = None) -> str:
    properties = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return (
        f"<w:p>{properties}<w:r><w:rPr><w:rFonts w:eastAsia=\"宋体\"/>"
        f'<w:sz w:val="24"/></w:rPr><w:t xml:space="preserve">'
        f"{escape(text)}</w:t></w:r></w:p>"
    )


def build_report_ooxml() -> Path:
    source = ROOT / "docs" / "课程设计报告.md"
    destination = ROOT / "课程设计报告-初稿.docx"
    paragraphs = []
    for raw_line in source.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            paragraphs.append("<w:p/>")
            continue
        heading = re.match(r"^(#{1,3})\s+(.+)$", line)
        if heading:
            paragraphs.append(
                _paragraph_xml(
                    heading.group(2),
                    "Title" if len(heading.group(1)) == 1 else f"Heading{len(heading.group(1))}",
                )
            )
        else:
            paragraphs.append(_paragraph_xml(line.replace("`", "")))

    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body>"
        + "".join(paragraphs)
        + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1701"/>'
        "</w:sectPr></w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
        'relationships/officeDocument" Target="word/document.xml"/></Relationships>'
    )
    document_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>'
    )
    styles = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
        '<w:name w:val="Normal"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/>'
        '<w:basedOn w:val="Normal"/><w:rPr><w:b/><w:sz w:val="44"/>'
        '<w:rFonts w:eastAsia="黑体"/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/>'
        '<w:basedOn w:val="Normal"/><w:rPr><w:b/><w:sz w:val="32"/>'
        '<w:rFonts w:eastAsia="黑体"/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/>'
        '<w:basedOn w:val="Normal"/><w:rPr><w:b/><w:sz w:val="28"/>'
        '<w:rFonts w:eastAsia="黑体"/></w:rPr></w:style>'
        "</w:styles>"
    )
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", root_rels)
        archive.writestr("word/document.xml", document_xml)
        archive.writestr("word/_rels/document.xml.rels", document_rels)
        archive.writestr("word/styles.xml", styles)
    return destination


def _set_docx_font(run, name: str = "宋体", size: int = 12, bold=False):
    from docx.oxml.ns import qn
    from docx.shared import Pt

    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    run.bold = bold


def build_report() -> Path:
    from docx import Document
    from docx.enum.section import WD_SECTION
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm

    source = ROOT / "docs" / "课程设计报告.md"
    destination = ROOT / "课程设计报告-初稿.docx"
    lines = source.read_text(encoding="utf-8").splitlines()
    document = Document()
    section = document.sections[0]
    section.top_margin = Cm(2.54)
    section.bottom_margin = Cm(2.54)
    section.left_margin = Cm(3.0)
    section.right_margin = Cm(2.5)

    styles = document.styles
    for style_name, font_name, size in (
        ("Normal", "宋体", 12),
        ("Title", "黑体", 22),
        ("Heading 1", "黑体", 16),
        ("Heading 2", "黑体", 14),
        ("Heading 3", "黑体", 12),
    ):
        style = styles[style_name]
        style.font.name = font_name
        style.font.size = __import__("docx").shared.Pt(size)
        style._element.rPr.rFonts.set(
            __import__("docx").oxml.ns.qn("w:eastAsia"), font_name
        )

    index = 0
    while index < len(lines):
        line = lines[index].strip()
        if not line:
            index += 1
            continue
        image = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", line)
        if image:
            image_path = (source.parent / image.group(2)).resolve()
            if image_path.exists():
                paragraph = document.add_paragraph()
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                run = paragraph.add_run()
                run.add_picture(str(image_path), width=Cm(15.5))
                if image.group(1):
                    caption = document.add_paragraph(image.group(1))
                    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
            index += 1
            continue
        if line.startswith("|") and index + 1 < len(lines) and "---" in lines[index + 1]:
            headers = [cell.strip() for cell in line.strip("|").split("|")]
            table_rows = []
            index += 2
            while index < len(lines) and lines[index].strip().startswith("|"):
                table_rows.append(
                    [cell.strip() for cell in lines[index].strip().strip("|").split("|")]
                )
                index += 1
            table = document.add_table(rows=1, cols=len(headers))
            table.style = "Table Grid"
            for cell, value in zip(table.rows[0].cells, headers):
                cell.text = value.replace("**", "").replace("`", "")
            for values in table_rows:
                cells = table.add_row().cells
                for cell, value in zip(cells, values):
                    cell.text = value.replace("**", "").replace("`", "")
            for row in table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        for run in paragraph.runs:
                            _set_docx_font(run, size=10)
            continue
        heading = re.match(r"^(#{1,3})\s+(.+)$", line)
        if heading:
            level = len(heading.group(1))
            title = heading.group(2)
            if level == 1 and document.paragraphs == []:
                paragraph = document.add_paragraph(style="Title")
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                run = paragraph.add_run(title)
                _set_docx_font(run, "黑体", 22, True)
            else:
                document.add_heading(title, level=min(level, 3))
            index += 1
            continue
        if re.match(r"^[-*]\s+", line):
            paragraph = document.add_paragraph(style="List Bullet")
            paragraph.add_run(re.sub(r"^[-*]\s+", "", line))
        elif re.match(r"^\d+\.\s+", line):
            paragraph = document.add_paragraph(style="List Number")
            paragraph.add_run(re.sub(r"^\d+\.\s+", "", line))
        else:
            paragraph = document.add_paragraph()
            paragraph.paragraph_format.first_line_indent = Cm(0.74)
            paragraph.paragraph_format.line_spacing = 1.5
            paragraph.add_run(line.replace("`", ""))
        for run in paragraph.runs:
            _set_docx_font(run)
        index += 1

    document.save(destination)
    return destination


def _add_bullets(slide, items: list[str]) -> None:
    from pptx.util import Pt

    frame = slide.shapes.placeholders[1].text_frame
    frame.clear()
    for index, item in enumerate(items):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.text = item
        paragraph.level = 0
        paragraph.font.name = "Microsoft YaHei"
        paragraph.font.size = Pt(22)


def _training_slide_bullets() -> list[str]:
    history_path = ROOT / "outputs" / "training" / "history.csv"
    if not history_path.exists():
        return [
            "记录 Train / Validation Loss 与 Token Accuracy",
            "每轮抽样计算 BLEU-4、ROUGE-L 和 CIDEr",
            "保存 best / last LoRA adapter 和断点状态",
            "完成训练后自动写入最佳轮次和真实指标",
        ]

    with history_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        return ["训练历史文件已创建，等待首轮指标写入"]

    best = min(rows, key=lambda row: float(row["val_loss"]))
    last = rows[-1]
    return [
        f"已完成 {len(rows)} 轮；最佳验证损失位于第 {best['epoch']} 轮",
        (
            f"最佳 Val Loss {float(best['val_loss']):.4f}，"
            f"Token Accuracy {float(best['val_token_accuracy']):.4f}"
        ),
        (
            f"该轮 BLEU-4 {float(best['BLEU-4']):.4f}，"
            f"ROUGE-L {float(best['ROUGE-L']):.4f}，"
            f"CIDEr {float(best['CIDEr']):.4f}"
        ),
        f"最后记录轮次：第 {last['epoch']} 轮；best / last adapter 均已保存",
    ]


def _comparison_slide_bullets() -> list[str]:
    evaluation_dir = ROOT / "outputs" / "evaluation"
    presets = (
        ("base", "BLIP Base 预训练"),
        ("finetuned", "BLIP Base LoRA"),
        ("large", "BLIP Large FP16"),
    )
    bullets = []
    metrics_by_preset = {}
    for preset, label in presets:
        path = evaluation_dir / f"{preset}_metrics.json"
        if not path.exists():
            bullets.append(f"{label}：等待完整测试集评估")
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        metrics_by_preset[preset] = payload
        bullets.append(
            f"{label}：BLEU-4 {float(payload['BLEU-4']):.4f}，"
            f"CIDEr {float(payload['CIDEr']):.4f}，"
            f"{float(payload.get('average_inference_seconds', 0.0)):.3f} 秒/图"
        )

    if {"base", "finetuned"} <= metrics_by_preset.keys():
        base = metrics_by_preset["base"]
        tuned = metrics_by_preset["finetuned"]
        bullets.append(
            "LoRA 相对 Base："
            f"BLEU-4 {float(tuned['BLEU-4']) - float(base['BLEU-4']):+.4f}，"
            f"CIDEr {float(tuned['CIDEr']) - float(base['CIDEr']):+.4f}"
        )
    return bullets


def build_presentation() -> Path:
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN
    from pptx.util import Inches, Pt

    destination = ROOT / "答辩演示文稿-初稿.pptx"
    presentation = Presentation()
    presentation.slide_width = Inches(13.333)
    presentation.slide_height = Inches(7.5)

    title_slide = presentation.slides.add_slide(presentation.slide_layouts[0])
    title_slide.shapes.title.text = "基于 BLIP 的视障图像字幕与语音播报系统"
    title_slide.placeholders[1].text = "计算机视觉 + 自然语言处理 + 语音智能\n姓名 / 学号 / 组号：待填写"

    slides = [
        (
            "项目背景与目标",
            [
                "帮助视障人士快速获取图片中的人物、物体、动作和场景信息",
                "输出中文自然语言描述、关键词与可播放语音",
                "支持摄像头、批量处理、Excel 与音频导出",
                "定位为辅助工具，不替代专业导盲设备",
            ],
        ),
        (
            "系统总体架构",
            [
                "图像输入 → BLIP 图像字幕生成",
                "英文字幕 → OPUS-MT 简体中文翻译",
                "中文描述 → KeyBERT 关键词 + Coqui TTS 语音",
                "Gradio 展示、注意力热力图、批量导出",
            ],
        ),
        (
            "Flickr30k 数据准备",
            [
                "31,783 张图片，每图 5 条人工描述，共 158,915 条",
                "自动修复 2199200615.jpg 的异常分隔行",
                "按图片划分 25,426 / 3,178 / 3,179，避免数据泄漏",
                "训练增强：随机裁剪、翻转、颜色扰动",
            ],
        ),
        (
            "BLIP 模型设计",
            [
                "Vision Transformer 提取图像 patch 表示",
                "跨模态注意力连接视觉编码器和文本解码器",
                "自回归生成符合图像内容的英文描述",
                "使用官方 BlipProcessor 保持预训练归一化一致",
            ],
        ),
        (
            "LoRA 微调策略",
            [
                "冻结视觉编码器，在 Query / Value 层注入低秩矩阵",
                "FP16 + 梯度累积，冻结视觉编码器适配 8GB 显存",
                "AdamW、余弦退火、5% warmup、Early Stopping",
                "搜索 rank 8/16 与学习率 2e-5、5e-5、1e-4",
            ],
        ),
        (
            "训练过程与曲线",
            _training_slide_bullets(),
        ),
        (
            "字幕质量评价",
            [
                "BLEU-1～4：n-gram 精确匹配",
                "ROUGE-1/2/L：词语重合和最长公共子序列",
                "METEOR：兼顾精确率、召回率和词序",
                "CIDEr：图像字幕领域常用 TF-IDF 共识指标",
            ],
        ),
        (
            "三模型对比",
            _comparison_slide_bullets(),
        ),
        (
            "中文语音业务链路",
            [
                "OPUS-MT 将英文字幕转换为简体中文",
                "Jieba + 多语言 MiniLM + KeyBERT 提取关键词",
                "Coqui Baker 模型合成中文语音",
                "Windows Huihui 离线回退保证现场演示稳定",
            ],
        ),
        (
            "Gradio 与拓展功能",
            [
                "单图上传、摄像头、自动播报与注意力热力图",
                "最多 100 张图片批量处理，单图异常隔离",
                "导出中文业务 Excel、英文技术详情和音频 ZIP",
                "实验页展示数据分布、训练曲线和模型对比",
            ],
        ),
        (
            "局限与改进",
            [
                "复杂关系、罕见物体和遮挡场景可能描述错误",
                "英文生成再翻译可能引入主体、数量和动作偏差",
                "未来融合目标检测、OCR、量化部署和语音指令",
                "邀请真实视障用户进行可用性评估",
            ],
        ),
        (
            "总结",
            [
                "完整覆盖视觉、语言、语音和无障碍业务场景",
                "实现可训练、可评估、可解释、可演示的工程流程",
                "LoRA 让 BLIP 在 8GB 消费级 GPU 上可复现微调",
                "所有报告指标坚持由代码真实生成",
            ],
        ),
    ]

    for title, bullets in slides:
        if title == "训练过程与曲线" and (
            ROOT / "outputs" / "figures" / "training_curves.png"
        ).exists():
            slide = presentation.slides.add_slide(
                presentation.slide_layouts[5]
            )
            slide.shapes.title.text = title
            slide.shapes.add_picture(
                str(ROOT / "outputs" / "figures" / "training_curves.png"),
                Inches(0.45),
                Inches(1.35),
                width=Inches(7.7),
            )
            text_box = slide.shapes.add_textbox(
                Inches(8.35),
                Inches(1.45),
                Inches(4.45),
                Inches(5.3),
            )
            frame = text_box.text_frame
            frame.clear()
            frame.word_wrap = True
            for index, item in enumerate(bullets):
                paragraph = (
                    frame.paragraphs[0]
                    if index == 0
                    else frame.add_paragraph()
                )
                paragraph.text = item
                paragraph.level = 0
                paragraph.font.name = "Microsoft YaHei"
                paragraph.font.size = Pt(17)
                paragraph.space_after = Pt(14)
        else:
            slide = presentation.slides.add_slide(
                presentation.slide_layouts[1]
            )
            slide.shapes.title.text = title
            _add_bullets(slide, bullets)

    for slide in presentation.slides:
        background = slide.background.fill
        background.solid()
        background.fore_color.rgb = RGBColor(248, 250, 252)
        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            for paragraph in shape.text_frame.paragraphs:
                paragraph.font.name = "Microsoft YaHei"
                paragraph.font.color.rgb = RGBColor(17, 24, 39)
        if slide.shapes.title:
            for paragraph in slide.shapes.title.text_frame.paragraphs:
                paragraph.font.size = Pt(30)
                paragraph.font.bold = True
                paragraph.font.color.rgb = RGBColor(7, 89, 133)

    presentation.save(destination)
    return destination


def main() -> None:
    try:
        report = build_report()
    except ImportError:
        report = build_report_ooxml()
    try:
        presentation = build_presentation()
    except ImportError:
        presentation = ROOT / "答辩演示文稿-初稿.pptx"
        if not presentation.exists():
            environment = os.environ.copy()
            environment["BLIP_PPT_NAME"] = presentation.name
            subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(ROOT / "scripts" / "build_ppt_com.ps1"),
                ],
                check=True,
                env=environment,
            )
    print(f"Generated: {report}")
    print(f"Generated: {presentation}")


if __name__ == "__main__":
    main()
