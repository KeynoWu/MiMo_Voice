"""数据模型定义"""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel
from sqlalchemy import Column, Integer, String, Boolean, DateTime, create_engine, Index
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

Base = declarative_base()


class TTSHistory(Base):
    """TTS 历史记录模型"""
    __tablename__ = "tts_history"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    text = Column(String, nullable=False)  # 输入文本
    style = Column(String, default="默认")  # 使用的风格
    audio_path = Column(String, nullable=False)  # 音频文件路径
    duration = Column(Integer, default=0)  # 音频时长(秒)
    is_favorite = Column(Boolean, default=False, index=True)  # 是否收藏
    created_at = Column(DateTime, default=datetime.now, index=True)  # 创建时间

    # 复合索引：用于按收藏状态和时间查询
    __table_args__ = (
        Index('ix_tts_history_favorite_created', 'is_favorite', 'created_at'),
    )


# Pydantic 模型用于 API
class TTSRequest(BaseModel):
    """TTS 请求模型"""
    text: str
    style: str = "默认"
    speed: str = "正常"  # 语速: 慢速/正常/快速
    voice: str = "mimo_default"  # 音色: mimo_default(中文) / default_en(英文)
    api_key: Optional[str] = None  # 可选的动态 API Key


class TTSResponse(BaseModel):
    """TTS 响应模型"""
    id: int
    text: str
    style: str
    voice: str = "mimo_default"
    audio_url: str
    duration: int
    created_at: datetime


class HistoryItem(BaseModel):
    """历史记录项"""
    id: int
    text: str
    style: str
    audio_url: str
    duration: int
    is_favorite: bool
    created_at: datetime

    class Config:
        from_attributes = True


class BatchTTSRequest(BaseModel):
    """批量 TTS 请求"""
    items: list[TTSRequest]


class StyleTemplate(BaseModel):
    """风格模板"""
    name: str
    tag: str
    description: str


class VerifyRequest(BaseModel):
    """验证请求模型"""
    api_key: str


class VerifyResponse(BaseModel):
    """验证响应模型"""
    valid: bool
    message: str
