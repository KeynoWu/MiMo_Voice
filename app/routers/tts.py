"""TTS 相关 API 路由"""
import os
import uuid
import hashlib
import asyncio
from datetime import datetime
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
import aiofiles

from app.database import get_db
from app.models import (
    TTSRequest, TTSResponse, BatchTTSRequest,
    TTSHistory, HistoryItem, StyleTemplate
)
from app.services.mimo_tts import get_tts_client, MiMoTTSClient, MAX_TEXT_LENGTH

router = APIRouter(prefix="/api/tts", tags=["TTS"])

# 确保输出目录存在
os.makedirs("output", exist_ok=True)
os.makedirs("cache/preview", exist_ok=True)

# 预览文本
PREVIEW_TEXT = "你好，哥哥，我是MiMo Voice"


def get_preview_cache_path(style_name: str, speed: str = "正常") -> str:
    """获取预览缓存文件路径"""
    # 使用风格名称和语速生成唯一缓存键
    cache_key = hashlib.md5(f"{style_name}_{speed}_{PREVIEW_TEXT}".encode()).hexdigest()
    return os.path.join("cache", "preview", f"{cache_key}.wav")


async def process_batch_item(client, item, db, api_key=None):
    """处理单个批量任务项"""
    try:
        audio_data, audio_format = await client.synthesize(
            item.text, item.style, item.speed, item.voice,
            api_key=api_key
        )
        record = await save_audio_and_record(
            item.text, item.style, audio_data, audio_format, db
        )
        return {
            "success": True,
            "id": record.id,
            "text": item.text,
            "audio_url": f"/download/{record.id}"
        }
    except Exception as e:
        return {
            "success": False,
            "text": item.text,
            "error": str(e)
        }


async def save_audio_and_record(
    text: str,
    style: str,
    audio_data: bytes,
    audio_format: str,
    db: Session
) -> TTSHistory:
    """保存音频文件并创建历史记录"""
    # 生成文件名
    filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}.{audio_format}"
    filepath = os.path.join("output", filename)

    # 异步保存音频文件
    async with aiofiles.open(filepath, "wb") as f:
        await f.write(audio_data)

    # 创建数据库记录
    record = TTSHistory(
        text=text,
        style=style,
        audio_path=filepath,
        duration=0,  # 实际时长需要解析音频文件获取
        is_favorite=False
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return record


@router.post("", response_model=TTSResponse)
async def text_to_speech(
    request: TTSRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    文字转语音

    将文本转换为语音并返回音频信息
    支持长文本自动分段并行处理
    """
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="文本不能为空")

    # 打印请求信息用于调试
    text_len = len(request.text)
    print(f"[TTS] 收到请求: text_length={text_len}, style=\"{request.style}\", speed=\"{request.speed}\", voice=\"{request.voice}\"")

    try:
        client = get_tts_client()

        # 长文本使用分段处理
        if text_len > MAX_TEXT_LENGTH:
            print(f"[TTS] 检测到长文本 ({text_len}字)，启用分段处理")
            audio_data, audio_format = await client.synthesize_long_text(
                request.text,
                request.style,
                request.speed,
                request.voice,
                api_key=request.api_key
            )
        else:
            audio_data, audio_format = await client.synthesize(
                request.text,
                request.style,
                request.speed,
                request.voice,
                api_key=request.api_key
            )

        print(f"[TTS] API 返回: audio_size={len(audio_data)} bytes, format={audio_format}")

        # 保存文件和记录
        record = await save_audio_and_record(
            request.text, request.style, audio_data, audio_format, db
        )

        print(f"[TTS] 保存成功: id={record.id}, path={record.audio_path}")

        return TTSResponse(
            id=record.id,
            text=record.text,
            style=record.style,
            voice=request.voice,
            audio_url=f"/download/{record.id}",
            duration=record.duration,
            created_at=record.created_at
        )

    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"语音合成失败: {str(e)}")


@router.post("/batch")
async def batch_text_to_speech(
    request: BatchTTSRequest,
    db: Session = Depends(get_db)
):
    """
    批量文字转语音

    支持一次提交多个文本进行并行转换
    """
    if not request.items:
        raise HTTPException(status_code=400, detail="批量任务不能为空")

    client = get_tts_client()

    # 获取 api_key（从第一个 item 获取，或为 None）
    api_key = request.items[0].api_key if request.items else None

    # 并行处理所有任务（内部有 semaphore 控制并发）
    tasks = [process_batch_item(client, item, db, api_key=api_key) for item in request.items]
    results = await asyncio.gather(*tasks)

    return {"results": list(results)}


@router.get("/styles", response_model=list[StyleTemplate])
async def get_style_templates():
    """获取可用的风格模板列表"""
    return MiMoTTSClient.get_available_styles()


@router.get("/voices")
async def get_voice_templates():
    """获取可用的音色列表"""
    return MiMoTTSClient.get_available_voices()


@router.post("/preview/{style_name}")
async def preview_style(
    style_name: str,
    db: Session = Depends(get_db)
):
    """
    风格预览 - 生成预设文字的语音用于预览风格效果

    使用本地缓存，不存入历史记录数据库
    """
    cache_path = get_preview_cache_path(style_name)

    # 检查缓存是否存在
    if os.path.exists(cache_path):
        print(f"[TTS] 预览缓存命中: style={style_name}, path={cache_path}")
        return {
            "style": style_name,
            "preview_text": PREVIEW_TEXT,
            "audio_url": f"/download/preview/{os.path.basename(cache_path)}",
            "cached": True
        }

    try:
        client = get_tts_client()
        audio_data, audio_format = await client.synthesize(PREVIEW_TEXT, style_name, "正常")

        # 保存到缓存目录（不存入历史记录数据库）
        async with aiofiles.open(cache_path, "wb") as f:
            await f.write(audio_data)

        print(f"[TTS] 预览缓存已生成: style={style_name}, path={cache_path}")

        return {
            "style": style_name,
            "preview_text": PREVIEW_TEXT,
            "audio_url": f"/download/preview/{os.path.basename(cache_path)}",
            "cached": False
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"预览生成失败: {str(e)}")
