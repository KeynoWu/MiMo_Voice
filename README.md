# MiMo Voice

基于小米 MiMoTTS 的文字转语音 Web 应用。

## 功能特性

- 🎙️ **文本转语音** - 支持中英文文本转换为自然流畅的语音
- 🎭 **15种风格模板** - 默认、开心、悲伤、生气、东北话、粤语、四川话等多种风格
- ⚡ **语速控制** - 慢速、正常、快速三档调节
- 🎵 **音色选择** - 中文女声、英文女声
- 📝 **长文本处理** - 自动智能分段，支持大段文字转换
- 📦 **批量转换** - 支持多行文本批量处理
- 💾 **历史记录** - 自动保存转换记录，支持收藏和下载

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置 API Key

复制配置模板并填入你的 API Key：

```bash
cp .env.example .env
```

编辑 `.env` 文件：

```env
MIMO_API_KEY=your_api_key_here
```

获取 API Key：[小米 API 平台](https://platform.xiaomimimo.com/#/console/api-keys)

### 3. 启动服务

```bash
uvicorn app.main:app --reload --port 8000
```

### 4. 访问应用

浏览器打开 http://localhost:8000

## API 接口

### 文字转语音

```
POST /api/tts
Content-Type: application/json

{
    "text": "要转换的文本",
    "style": "默认",
    "speed": "正常",
    "voice": "mimo_default"
}
```

### 批量转换

```
POST /api/tts/batch
Content-Type: application/json

{
    "items": [
        {"text": "第一句"},
        {"text": "第二句"}
    ]
}
```

### 获取风格列表

```
GET /api/tts/styles
```

### 历史记录

```
GET /api/history           # 获取历史列表
PUT /api/history/{id}/favorite  # 收藏切换
DELETE /api/history/{id}   # 删除记录
```

## 项目结构

```
MiMo_Voice/
├── app/
│   ├── main.py          # 应用入口
│   ├── config.py        # 配置管理
│   ├── models.py        # 数据模型
│   ├── database.py      # 数据库操作
│   ├── services/        # 业务服务
│   └── routers/         # API 路由
├── templates/           # HTML 模板
├── static/              # 静态资源
├── data/                # 数据库文件
├── output/              # 生成的音频
└── cache/               # 预览缓存
```

## 技术栈

- **后端**: FastAPI + SQLAlchemy
- **前端**: Jinja2 + Vanilla JS
- **API**: 小米 MiMoTTS

## 注意事项

1. **API Key 安全** - 不要将 `.env` 文件提交到版本控制
2. **音频文件** - `output/` 目录中的音频文件需定期清理
3. **使用限制** - 请遵守 MiMoTTS API 的使用条款

## 相关链接

- [MiMoTTS 官方平台](https://platform.xiaomimimo.com/)
- [MiMoTTS 使用文档](https://platform.xiaomimimo.com/#/docs/news/v2-tts-release)

## 许可证

[MIT License](LICENSE)
