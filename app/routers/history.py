"""历史记录 API 路由"""
import os
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.database import get_db
from app.models import TTSHistory, HistoryItem

router = APIRouter(prefix="/api/history", tags=["History"])


@router.get("", response_model=list[HistoryItem])
async def get_history_list(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    favorite_only: bool = False,
    db: Session = Depends(get_db)
):
    """
    获取历史记录列表

    - skip: 跳过记录数
    - limit: 返回记录数
    - favorite_only: 仅返回收藏记录
    """
    query = db.query(TTSHistory)

    if favorite_only:
        query = query.filter(TTSHistory.is_favorite == True)

    records = query.order_by(desc(TTSHistory.created_at)).offset(skip).limit(limit).all()

    return [
        HistoryItem(
            id=r.id,
            text=r.text,
            style=r.style,
            audio_url=f"/download/{r.id}",
            duration=r.duration,
            is_favorite=r.is_favorite,
            created_at=r.created_at
        )
        for r in records
    ]


@router.put("/{record_id}/favorite")
async def toggle_favorite(
    record_id: int,
    db: Session = Depends(get_db)
):
    """切换收藏状态"""
    record = db.query(TTSHistory).filter(TTSHistory.id == record_id).first()

    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")

    record.is_favorite = not record.is_favorite
    db.commit()

    return {
        "id": record.id,
        "is_favorite": record.is_favorite
    }


@router.delete("/{record_id}")
async def delete_record(
    record_id: int,
    db: Session = Depends(get_db)
):
    """删除历史记录（同时删除音频文件）"""
    record = db.query(TTSHistory).filter(TTSHistory.id == record_id).first()

    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")

    # 删除音频文件
    if record.audio_path and os.path.exists(record.audio_path):
        os.remove(record.audio_path)

    # 删除数据库记录
    db.delete(record)
    db.commit()

    return {"message": "删除成功"}


@router.get("/{record_id}", response_model=HistoryItem)
async def get_record_detail(
    record_id: int,
    db: Session = Depends(get_db)
):
    """获取单条记录详情"""
    record = db.query(TTSHistory).filter(TTSHistory.id == record_id).first()

    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")

    return HistoryItem(
        id=record.id,
        text=record.text,
        style=record.style,
        audio_url=f"/download/{record.id}",
        duration=record.duration,
        is_favorite=record.is_favorite,
        created_at=record.created_at
    )
