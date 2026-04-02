"""应用配置管理"""
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """应用配置"""
    # MiMoTTS API 配置
    mimo_api_key: str = ""
    mimo_api_url: str = "https://api.xiaomimimo.com/v1/chat/completions"

    # 应用配置
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    # 数据库配置
    database_url: str = "sqlite:///./data/mimo_voice.db"

    # 输出目录
    output_dir: str = "./output"

    # 缓存配置
    cache_dir: str = "./cache"
    preview_cache_dir: str = "./cache/preview"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    """获取配置单例"""
    return Settings()
