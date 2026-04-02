"""MiMoTTS API 服务封装"""
import httpx
import base64
import os
import re
import asyncio
import struct
import wave
from io import BytesIO
from typing import Optional, List
from datetime import datetime

from app.config import get_settings
from app.models import StyleTemplate

settings = get_settings()

# 长文本分段配置
MAX_TEXT_LENGTH = 200  # 单段最大字符数
MIN_SEGMENT_LENGTH = 50  # 最小分段长度

# 预置风格模板
STYLE_TEMPLATES = [
    StyleTemplate(name="默认", tag="", description="普通朗读，无特殊风格"),
    StyleTemplate(name="开心", tag="<style>开心</style>", description="欢快愉悦的语调"),
    StyleTemplate(name="悲伤", tag="<style>悲伤</style>", description="低沉悲伤的语调"),
    StyleTemplate(name="生气", tag="<style>生气</style>", description="愤怒激动的语调"),
    StyleTemplate(name="东北话", tag="<style>东北话</style>", description="东北方言风格"),
    StyleTemplate(name="粤语", tag="<style>粤语</style>", description="粤语风格"),
    StyleTemplate(name="四川话", tag="<style>四川话</style>", description="四川方言风格"),
    StyleTemplate(name="河南话", tag="<style>河南话</style>", description="河南方言风格"),
    StyleTemplate(name="台湾腔", tag="<style>台湾腔</style>", description="台湾口音风格"),
    StyleTemplate(name="悄悄话", tag="<style>悄悄话</style>", description="轻声细语风格"),
    StyleTemplate(name="说书", tag="<style>说书</style>", description="评书讲故事风格"),
    StyleTemplate(name="变快", tag="<style>变快</style>", description="加快语速"),
    StyleTemplate(name="变慢", tag="<style>变慢</style>", description="减慢语速"),
    StyleTemplate(name="孙悟空", tag="<style>孙悟空</style>", description="孙悟空角色扮演"),
    StyleTemplate(name="林黛玉", tag="<style>林黛玉</style>", description="林黛玉角色扮演"),
]

# 预置音色模板
VOICE_TEMPLATES = [
    {"name": "mimo_default", "description": "中文女声 - 默认音色"},
    {"name": "default_en", "description": "英文女声 - English Voice"},
]


# 全局并发控制信号量 - 限制同时进行的API请求数
_SEMAPHORE = asyncio.Semaphore(5)

# 全局HTTP客户端（延迟初始化）
_HTTP_CLIENT: Optional[httpx.AsyncClient] = None


def get_http_client() -> httpx.AsyncClient:
    """获取共享HTTP客户端实例"""
    global _HTTP_CLIENT
    if _HTTP_CLIENT is None or _HTTP_CLIENT.is_closed:
        _HTTP_CLIENT = httpx.AsyncClient(timeout=60.0)
    return _HTTP_CLIENT


class MiMoTTSClient:
    """MiMoTTS API 客户端"""

    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None):
        self.api_key = api_key or settings.mimo_api_key
        self.base_url = base_url or settings.mimo_api_url

        if not self.api_key:
            raise ValueError("MiMoTTS API Key 未配置，请在 .env 文件中设置 MIMO_API_KEY")

    def _build_request_body(self, text: str, style: str = "默认", speed: str = "正常", voice: str = "mimo_default") -> dict:
        """构建请求体 - 使用官方正确的 API 格式"""
        # 查找风格标签
        style_tag = ""
        for template in STYLE_TEMPLATES:
            if template.name == style:
                style_tag = template.tag
                break

        # 如果是自定义风格，直接使用
        if not style_tag and style != "默认":
            style_tag = f"<style>{style}</style>"

        # 添加语速标签
        speed_tag = ""
        if speed == "慢速":
            speed_tag = "<style>变慢</style>"
        elif speed == "快速":
            speed_tag = "<style>变快</style>"

        # 组合最终文本：语速标签 + 风格标签 + 文本
        prefix = ""
        if speed_tag:
            prefix += speed_tag
        if style_tag:
            prefix += style_tag

        final_text = f"{prefix}{text}" if prefix else text

        # 官方 API 格式：
        # - user 角色固定为 "Read the following text aloud."
        # - assistant 角色是要朗读的文本
        # - 需要添加 audio 参数
        return {
            "model": "mimo-v2-tts",
            "messages": [
                {
                    "role": "user",
                    "content": "Read the following text aloud."
                },
                {
                    "role": "assistant",
                    "content": final_text
                }
            ],
            "audio": {
                "format": "wav",
                "voice": voice
            }
        }

    async def synthesize(self, text: str, style: str = "默认", speed: str = "正常", voice: str = "mimo_default", retry_count: int = 3, api_key: Optional[str] = None) -> tuple[bytes, str]:
        """
        合成语音

        Args:
            text: 要合成的文本
            style: 风格名称
            speed: 语速 (慢速/正常/快速)
            voice: 音色 (mimo_default中文 / default_en英文)
            retry_count: 重试次数
            api_key: 可选的动态 API Key，优先使用

        Returns:
            (音频字节数据, 音频格式)
        """
        request_body = self._build_request_body(text, style, speed, voice)

        # 优先使用传入的 api_key，否则使用实例的 api_key
        effective_api_key = api_key or self.api_key

        headers = {
            "Authorization": f"Bearer {effective_api_key}",
            "Content-Type": "application/json"
        }

        last_error = None
        # 获取共享HTTP客户端
        client = get_http_client()

        for attempt in range(retry_count):
            async with _SEMAPHORE:  # 全局并发控制
                try:
                    response = await client.post(
                        self.base_url,
                        json=request_body,
                        headers=headers
                    )

                    if response.status_code == 429:  # 限流
                        wait_time = 2 ** attempt
                        print(f"[TTS] API限流，等待 {wait_time}秒后重试...")
                        await asyncio.sleep(wait_time)
                        continue

                    if response.status_code != 200:
                        error_msg = f"MiMoTTS API 错误: {response.status_code} - {response.text}"
                        raise Exception(error_msg)

                    result = response.json()

                    # 解析响应，提取音频数据
                    if "choices" in result and len(result["choices"]) > 0:
                        message = result["choices"][0].get("message", {})
                        audio_info = message.get("audio", {})

                        if audio_info and "data" in audio_info:
                            audio_data = base64.b64decode(audio_info["data"])
                            audio_format = "wav"
                        else:
                            raise Exception("API 响应中未找到音频数据")
                    else:
                        raise Exception(f"无法解析 API 响应格式: {result}")

                    return audio_data, audio_format

                except httpx.TimeoutException:
                    last_error = Exception(f"API 请求超时 (尝试 {attempt + 1}/{retry_count})")
                    print(f"[TTS] {last_error}")
                    await asyncio.sleep(1)
                except Exception as e:
                    last_error = e
                    if attempt < retry_count - 1:
                        await asyncio.sleep(1)
                    else:
                        raise

        raise last_error or Exception("未知错误")

    @staticmethod
    def get_available_styles() -> list[StyleTemplate]:
        """获取可用的风格模板列表"""
        return STYLE_TEMPLATES

    @staticmethod
    def get_available_voices() -> list[dict]:
        """获取可用的音色列表"""
        return VOICE_TEMPLATES

    async def synthesize_long_text(
        self,
        text: str,
        style: str = "默认",
        speed: str = "正常",
        voice: str = "mimo_default",
        on_progress: Optional[callable] = None,
        api_key: Optional[str] = None
    ) -> tuple[bytes, str]:
        """
        合成长文本语音 - 自动分段并行处理

        Args:
            text: 要合成的长文本
            style: 风格名称
            speed: 语速
            voice: 音色 (mimo_default中文 / default_en英文)
            on_progress: 进度回调函数
            api_key: 可选的动态 API Key，优先使用

        Returns:
            (合并后的音频数据, 音频格式)
        """
        # 分段
        segments = self._split_text(text)
        total = len(segments)

        if total == 1:
            # 单段直接处理
            return await self.synthesize(text, style, speed, voice, api_key=api_key)

        print(f"[TTS] 长文本分段: {total} 段")

        async def synthesize_with_index(idx: int, segment: str) -> tuple[int, bytes, str]:
            """包装任务，携带原始索引用于后续排序"""
            audio_data, audio_format = await self.synthesize(segment, style, speed, voice, api_key=api_key)
            return (idx, audio_data, audio_format)

        # 创建所有任务，每个任务携带原始索引
        tasks = [
            synthesize_with_index(i, segment)
            for i, segment in enumerate(segments)
        ]

        # 并行执行，收集结果
        results = []
        completed = 0

        for future in asyncio.as_completed(tasks):
            try:
                idx, audio_data, audio_format = await future
                results.append((idx, audio_data, audio_format))
                completed += 1
                if on_progress:
                    on_progress(completed, total)
                print(f"[TTS] 完成段落 {completed}/{total} (索引 {idx})")
            except Exception as e:
                print(f"[TTS] 段落合成失败: {e}")
                raise

        # 按原始顺序排序
        results.sort(key=lambda x: x[0])

        # 合并音频
        audio_chunks = [r[1] for r in results]
        merged_audio = self._merge_wav_files(audio_chunks)

        return merged_audio, "wav"

    def _split_text(self, text: str) -> List[str]:
        """
        智能分段文本

        按标点符号分段，优先在句号、问号、感叹号处分段
        """
        if len(text) <= MAX_TEXT_LENGTH:
            return [text]

        # 定义分段优先级（优先在这些符号处分段）
        primary_delimiters = r'[。！？\n]'
        secondary_delimiters = r'[，；：、]'

        segments = []
        current_segment = ""

        # 首先尝试按主要分隔符分段
        parts = re.split(f'({primary_delimiters})', text)

        for i, part in enumerate(parts):
            current_segment += part

            # 如果是分隔符本身，检查是否需要分段
            if re.match(primary_delimiters, part) or i == len(parts) - 1:
                if len(current_segment) >= MIN_SEGMENT_LENGTH:
                    segments.append(current_segment.strip())
                    current_segment = ""
                elif i == len(parts) - 1 and current_segment.strip():
                    # 最后一段，即使很短也加入
                    if segments:
                        segments[-1] += current_segment
                    else:
                        segments.append(current_segment.strip())

        # 处理剩余的未分段文本
        if current_segment.strip():
            if segments and len(segments[-1]) + len(current_segment) <= MAX_TEXT_LENGTH:
                segments[-1] += current_segment
            else:
                segments.append(current_segment.strip())

        # 如果分段后仍有超长段落，强制分割
        final_segments = []
        for seg in segments:
            if len(seg) > MAX_TEXT_LENGTH * 1.5:
                # 按次要分隔符分割
                sub_parts = re.split(f'({secondary_delimiters})', seg)
                sub_segment = ""
                for part in sub_parts:
                    if len(sub_segment) + len(part) <= MAX_TEXT_LENGTH:
                        sub_segment += part
                    else:
                        if sub_segment:
                            final_segments.append(sub_segment.strip())
                        sub_segment = part
                if sub_segment:
                    final_segments.append(sub_segment.strip())
            else:
                final_segments.append(seg)

        print(f"[TTS] 分段结果: {len(final_segments)} 段")
        for i, seg in enumerate(final_segments):
            print(f"  段落 {i+1}: {len(seg)} 字")

        return final_segments

    def _merge_wav_files(self, audio_chunks: List[bytes]) -> bytes:
        """
        合并多个 WAV 音频数据

        Args:
            audio_chunks: WAV 音频数据列表

        Returns:
            合并后的 WAV 音频数据
        """
        if not audio_chunks:
            raise ValueError("没有音频数据可合并")

        if len(audio_chunks) == 1:
            return audio_chunks[0]

        # 解析所有 WAV 文件并提取 PCM 数据
        pcm_data = []
        sample_rate = 24000  # MiMoTTS 默认采样率
        channels = 1
        sample_width = 2  # 16-bit

        for chunk in audio_chunks:
            try:
                with wave.open(BytesIO(chunk), 'rb') as wav_file:
                    if not pcm_data:
                        sample_rate = wav_file.getframerate()
                        channels = wav_file.getnchannels()
                        sample_width = wav_file.getsampwidth()
                    pcm_data.append(wav_file.readframes(wav_file.getnframes()))
            except Exception as e:
                print(f"[TTS] WAV 解析失败: {e}")
                continue

        if not pcm_data:
            raise ValueError("没有有效的音频数据")

        # 合并 PCM 数据
        merged_pcm = b''.join(pcm_data)

        # 创建新的 WAV 文件
        output = BytesIO()
        with wave.open(output, 'wb') as wav_file:
            wav_file.setnchannels(channels)
            wav_file.setsampwidth(sample_width)
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(merged_pcm)

        return output.getvalue()


# 创建默认客户端实例
def get_tts_client() -> MiMoTTSClient:
    """获取 TTS 客户端实例"""
    return MiMoTTSClient()
