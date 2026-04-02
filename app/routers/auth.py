"""API Key 验证路由"""
from fastapi import APIRouter

from app.config import get_settings
from app.models import VerifyRequest, VerifyResponse
from app.services.mimo_tts import get_http_client

router = APIRouter(prefix="/api/auth", tags=["Auth"])

settings = get_settings()


@router.post("/verify", response_model=VerifyResponse)
async def verify_api_key(request: VerifyRequest):
    """
    验证 API Key 是否有效

    通过调用 MiMoTTS API 进行简单测试来验证
    """
    if not request.api_key or not request.api_key.strip():
        return VerifyResponse(valid=False, message="API Key 不能为空")

    api_key = request.api_key.strip()

    # 构建一个最小化的测试请求
    test_request = {
        "model": "mimo-v2-tts",
        "messages": [
            {"role": "user", "content": "Read the following text aloud."},
            {"role": "assistant", "content": "测试"}
        ],
        "audio": {
            "format": "wav",
            "voice": "mimo_default"
        }
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    try:
        client = get_http_client()
        response = await client.post(
            settings.mimo_api_url,
            json=test_request,
            headers=headers
        )

        if response.status_code == 200:
            return VerifyResponse(valid=True, message="API Key 验证成功")
        elif response.status_code == 401:
            return VerifyResponse(valid=False, message="API Key 无效或已过期")
        elif response.status_code == 429:
            # 限流也认为是有效的，说明 key 是对的
            return VerifyResponse(valid=True, message="API Key 有效（但请求被限流，请稍后再试）")
        else:
            error_detail = response.text[:200] if response.text else "未知错误"
            return VerifyResponse(
                valid=False,
                message=f"验证失败: {response.status_code} - {error_detail}"
            )

    except Exception as e:
        return VerifyResponse(valid=False, message=f"验证出错: {str(e)}")
