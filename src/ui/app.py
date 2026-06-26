from __future__ import annotations

import threading
from pathlib import Path

import gradio as gr
import pandas as pd
from PIL import Image

from src.evaluation.visualize import (
    comparison_table,
    data_distribution_figure,
    training_curves_figure,
)
from src.services.pipeline import VisionAssistantPipeline


_PIPELINE = None
_PIPELINE_LOCK = threading.Lock()


def get_pipeline() -> VisionAssistantPipeline:
    global _PIPELINE
    if _PIPELINE is None:
        with _PIPELINE_LOCK:
            if _PIPELINE is None:
                _PIPELINE = VisionAssistantPipeline()
    return _PIPELINE


def process_single(image: Image.Image | None, speech_enabled: bool):
    if image is None:
        raise gr.Error("请先上传图片或使用摄像头拍照。")
    try:
        result = get_pipeline().process(
            image, with_audio=speech_enabled, with_heatmap=True
        )
    except Exception as exc:
        raise gr.Error(f"处理失败：{exc}") from exc
    score = (
        f"{result.sequence_score:.3f}"
        if result.sequence_score is not None
        else "当前解码方式未提供"
    )
    status = (
        f"模型：{result.model_name}\n"
        f"字幕生成耗时：{result.generation_time:.2f} 秒\n"
        f"生成可信度参考：{score}\n"
        f"关键词后端：{get_pipeline().keywords.backend_name}"
    )
    if speech_enabled:
        status += f"\n语音后端：{get_pipeline().tts.last_backend}"
    if result.database_id:
        status += f"\nMySQL记录ID：{result.database_id}"
    if result.database_error:
        status += f"\nMySQL写入失败：{result.database_error}"
    if result.error:
        status += f"\n{result.error}"
    return (
        result.caption_zh,
        "、".join(result.keywords),
        result.audio_path,
        result.heatmap_path,
        status,
    )


def process_batch(files, progress=gr.Progress()):
    if not files:
        raise gr.Error("请至少上传一张图片。")
    paths = [file if isinstance(file, str) else file.name for file in files]

    def report(current: int, total: int) -> None:
        progress(current / total, desc=f"正在处理 {current}/{total}")

    try:
        results, xlsx_path, zip_path = get_pipeline().process_batch(paths, report)
    except Exception as exc:
        raise gr.Error(f"批量处理失败：{exc}") from exc
    table = pd.DataFrame(
        [
            {
                "图片名": result.filename,
                "中文描述": result.caption_zh,
                "关键词": "、".join(result.keywords),
                "耗时(秒)": round(result.generation_time, 3),
                "MySQL ID": result.database_id,
                "状态": result.error or "成功",
                "MySQL状态": result.database_error or "已写入",
            }
            for result in results
        ]
    )
    return table, xlsx_path, zip_path


def refresh_experiments():
    return (
        data_distribution_figure(),
        training_curves_figure(),
        comparison_table(),
    )


CSS = """
:root {
  --body-background-fill: #f5f7f8;
  --block-background-fill: #ffffff;
  --primary-500: #075985;
  --primary-600: #075985;
}
body, .gradio-container {
  font-size: 18px !important;
  color: #111827;
}
.gradio-container {
  max-width: 1280px !important;
}
h1 {
  font-size: 32px !important;
  letter-spacing: 0 !important;
}
button, input, textarea {
  font-size: 18px !important;
}
button:focus-visible, input:focus-visible, textarea:focus-visible {
  outline: 4px solid #f59e0b !important;
  outline-offset: 2px;
}
.safety-note {
  border-left: 5px solid #b45309;
  padding: 10px 14px;
  background: #fff7ed;
}
"""


def build_app() -> gr.Blocks:
    with gr.Blocks(title="明眸助手 - BLIP 视障图像描述系统") as demo:
        gr.Markdown("# 明眸助手")
        gr.Markdown(
            "本系统用于辅助理解图片内容，不能替代导盲杖、导盲犬或专业无障碍设备。",
            elem_classes=["safety-note"],
        )

        with gr.Tabs():
            with gr.Tab("单图辅助"):
                with gr.Row():
                    image_input = gr.Image(
                        label="图片",
                        type="pil",
                        sources=["upload", "webcam"],
                        height=420,
                    )
                    with gr.Column():
                        caption_output = gr.Textbox(
                            label="图像描述",
                            lines=4,
                        )
                        keyword_output = gr.Textbox(
                            label="关键物体与场景词",
                            lines=2,
                        )
                        speech_enabled = gr.Checkbox(
                            label="生成并播放中文语音",
                            value=True,
                        )
                        process_button = gr.Button(
                            "开始识别",
                            variant="primary",
                        )
                with gr.Row():
                    audio_output = gr.Audio(
                        label="语音播报",
                        type="filepath",
                        autoplay=True,
                    )
                    heatmap_output = gr.Image(
                        label="模型关注区域",
                        type="filepath",
                        height=320,
                    )
                status_output = gr.Textbox(label="运行信息", lines=3)
                process_button.click(
                    process_single,
                    inputs=[image_input, speech_enabled],
                    outputs=[
                        caption_output,
                        keyword_output,
                        audio_output,
                        heatmap_output,
                        status_output,
                    ],
                )

            with gr.Tab("批量处理"):
                batch_files = gr.File(
                    label="图片文件",
                    file_count="multiple",
                    file_types=["image"],
                    type="filepath",
                )
                batch_button = gr.Button("批量识别并导出", variant="primary")
                batch_table = gr.Dataframe(
                    label="批量结果",
                    interactive=False,
                    wrap=True,
                )
                with gr.Row():
                    excel_output = gr.File(label="Excel 结果")
                    zip_output = gr.File(label="MP3/WAV 语音压缩包")
                batch_button.click(
                    process_batch,
                    inputs=batch_files,
                    outputs=[batch_table, excel_output, zip_output],
                )

            with gr.Tab("实验分析"):
                refresh_button = gr.Button("刷新实验结果", variant="primary")
                with gr.Row():
                    data_plot = gr.Plot(
                        value=data_distribution_figure(),
                        label="数据分布",
                    )
                    training_plot = gr.Plot(
                        value=training_curves_figure(),
                        label="训练曲线",
                    )
                model_table = gr.Dataframe(
                    value=comparison_table(),
                    label="模型对比",
                    interactive=False,
                )
                refresh_button.click(
                    refresh_experiments,
                    outputs=[data_plot, training_plot, model_table],
                )
    return demo
