"""MiMo Voice - 文字转语音 Web 应用"""
import os
from pathlib import Path
from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import init_db, get_db
from app.models import TTSHistory
from app.routers import tts, history, auth

settings = get_settings()

# 创建 FastAPI 应用
app = FastAPI(
    title="MiMo Voice",
    description="基于小米 MiMoTTS 的文字转语音应用",
    version="1.0.0"
)

# 初始化数据库
@app.on_event("startup")
async def startup_event():
    init_db()
    os.makedirs("output", exist_ok=True)
    os.makedirs("cache/preview", exist_ok=True)  # 预览缓存目录

# 挂载静态文件
app.mount("/static", StaticFiles(directory="static"), name="static")

# 模板配置
jinja_env = Environment(
    loader=FileSystemLoader("templates"),
    autoescape=select_autoescape(["html", "xml"])
)

# 注册路由
app.include_router(tts.router)
app.include_router(history.router)
app.include_router(auth.router)


# 页面路由
@app.get("/", response_class=HTMLResponse)
async def index_page(request: Request):
    """主页面"""
    template = jinja_env.get_template("index.html")
    return HTMLResponse(content=template.render(request=request))


@app.get("/history", response_class=HTMLResponse)
async def history_page(request: Request):
    """历史记录页面"""
    template = jinja_env.get_template("history.html")
    return HTMLResponse(content=template.render(request=request))


@app.get("/download/{record_id}")
async def download_audio(record_id: int, db: Session = Depends(get_db)):
    """下载音频文件"""
    record = db.query(TTSHistory).filter(TTSHistory.id == record_id).first()

    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")

    if not os.path.exists(record.audio_path):
        raise HTTPException(status_code=404, detail="音频文件不存在")

    # 根据文件扩展名确定媒体类型
    ext = os.path.splitext(record.audio_path)[1].lower()
    media_types = {
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
        ".ogg": "audio/ogg",
        ".m4a": "audio/mp4"
    }
    media_type = media_types.get(ext, "audio/mpeg")

    return FileResponse(
        path=record.audio_path,
        media_type=media_type,
        filename=f"mimo_voice_{record_id}{ext}"
    )


@app.get("/download/preview/{filename}")
async def download_preview_audio(filename: str):
    """下载预览音频文件（从缓存目录）"""
    # 优先从缓存目录查找
    cache_path = os.path.join("cache", "preview", filename)
    if os.path.exists(cache_path):
        return FileResponse(
            path=cache_path,
            media_type="audio/wav",
            filename=filename
        )

    # 兼容旧的output目录
    filepath = os.path.join("output", filename)
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="预览文件不存在")

    return FileResponse(
        path=filepath,
        media_type="audio/wav",
        filename=filename
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=True
    )
