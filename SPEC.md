# toAuto - AI 助手 with 知识库

## 1. 项目概述

**项目名称**: toAuto
**项目类型**: AI 对话助手 + RAG 知识库
**核心功能**: 类似 Google Notebook 的 AI 助手，支持上传文档/URL 作为知识库，勾选后参与对话
**目标用户**: 需要基于自有文档进行 AI 对话的用户

## 2. 技术架构

### 2.1 技术栈
- **前端**: HTML + CSS + JavaScript (原生，无框架依赖)
- **后端**: Python + FastAPI
- **向量数据库**: ChromaDB (嵌入式，无需独立部署)
- **AI 编排**: LangChain
- **文档解析**: PyPDF2 (PDF), python-docx (Word), requests (URL)
- **Embedding**: OpenAI text-embedding-3-small (或本地替代方案)

### 2.2 目录结构
```
/Volumes/E/code/aidemo/
├── SPEC.md
├── main.py              # 主程序入口 (FastAPI)
├── requirements.txt     # 依赖
├── data/
│   ├── uploads/         # 上传文件存储
│   └── chroma_db/       # ChromaDB 数据目录
├── static/
│   ├── index.html       # 前端页面
│   ├── style.css        # 样式
│   └── app.js           # 前端逻辑
└── src/
    ├── __init__.py
    ├── api.py           # API 路由
    ├── document_loader.py # 文档解析
    ├── vector_store.py  # 向量存储
    └── chat.py          # 对话逻辑
```

## 3. 功能模块

### 3.1 资源管理 (左侧面板)

#### 3.1.1 添加资源
- **文件上传**: 支持 PDF、DOCX、TXT 格式
- **URL 输入**: 输入网页 URL，自动抓取内容
- 每个资源有唯一 ID，状态包含：
  - `id`: 唯一标识符
  - `name`: 资源名称（文件名或 URL 标题）
  - `type`: "file" | "url"
  - `checked`: 是否勾选参与对话
  - `created_at`: 添加时间
  - `status`: "ready" | "processing" | "error"
  - `chunk_count`: 分块数量

#### 3.1.2 资源列表
- 显示所有已添加的资源
- 每个资源左侧有 Checkbox
- 勾选的资源会参与对话检索
- 资源卡片显示：名称、类型、状态、分块数量
- 支持删除资源（从向量库中一并删除）

### 3.2 对话窗口 (中间区域)

#### 3.2.1 聊天界面
- 消息列表：显示用户问题和 AI 回复
- 输入框：多行文本输入，支持 Shift+Enter 换行，Enter 发送
- 发送按钮
- 对话历史会话管理（简单本地存储）

#### 3.2.2 对话逻辑
- **未勾选资源时**: 普通 AI 对话（直接调用 LLM）
- **勾选资源时**:
  1. 获取所有被勾选资源的 ID
  2. 在向量库中检索与问题相关的 Top-K 片段（K=3-5）
  3. 将检索到的片段作为上下文组装进 Prompt
  4. 调用 LLM 生成回答
  5. 回复时显示"参考了 X 个文档片段"

#### 3.2.3 消息显示
- 用户消息：右对齐，蓝色气泡
- AI 消息：左对齐，灰色气泡
- 参考来源折叠显示：可展开查看引用的文档片段

## 4. API 设计

### 4.1 资源管理 API

#### POST /api/resources
添加资源（文件上传或 URL）
```json
Request (file):
  - file: multipart/form-data

Response:
{
  "id": "res_abc123",
  "name": "document.pdf",
  "type": "file",
  "status": "processing",
  "created_at": "2026-04-23T10:00:00Z"
}
```

#### POST /api/resources/url
添加 URL 资源
```json
Request:
{
  "url": "https://example.com/article"
}

Response:
{
  "id": "res_xyz789",
  "name": "Example Article",
  "type": "url",
  "status": "processing",
  "created_at": "2026-04-23T10:00:00Z"
}
```

#### GET /api/resources
获取所有资源列表
```json
Response:
{
  "resources": [
    {
      "id": "res_abc123",
      "name": "document.pdf",
      "type": "file",
      "checked": false,
      "status": "ready",
      "chunk_count": 15,
      "created_at": "2026-04-23T10:00:00Z"
    }
  ]
}
```

#### PATCH /api/resources/{id}
更新资源状态（如勾选/取消勾选）
```json
Request:
{
  "checked": true
}

Response:
{
  "id": "res_abc123",
  "checked": true
}
```

#### DELETE /api/resources/{id}
删除资源
```json
Response:
{
  "success": true
}
```

### 4.2 对话 API

#### POST /api/chat
发送消息并获取 AI 回复
```json
Request:
{
  "message": "关于预算的部分是什么？",
  "resource_ids": ["res_abc123", "res_xyz789"]  // 可选，指定资源范围
}

Response (SSE streaming):
event: message
data: {"content": "根据文档，..."}

event: source
data: {"sources": [{"resource_id": "res_abc123", "chunk": "...相关段落...", "score": 0.85}]}

event: done
data: {}
```

### 4.3 健康检查

#### GET /api/health
```json
Response:
{
  "status": "ok",
  "chroma_status": "ready"
}
```

## 5. 数据模型

### 5.1 ChromaDB Collection
Collection 名称: `documents`

每个 Document 的 metadata:
```json
{
  "resource_id": "res_abc123",
  "resource_name": "document.pdf",
  "resource_type": "file",
  "chunk_index": 0,
  "total_chunks": 15,
  "created_at": "2026-04-23T10:00:00Z"
}
```

### 5.2 资源元数据存储
使用 JSON 文件 `data/resources.json` 存储资源元数据：
```json
{
  "resources": [
    {
      "id": "res_abc123",
      "name": "document.pdf",
      "type": "file",
      "path": "data/uploads/res_abc123.pdf",
      "checked": false,
      "status": "ready",
      "chunk_count": 15,
      "created_at": "2026-04-23T10:00:00Z"
    }
  ]
}
```

## 6. RAG 流程详解

### 6.1 文档入库流程
1. 接收文件/URL
2. 解析文档内容（PDF/DOCX/TXT/网页）
3. 文本分块（每块约 500 字，块之间有 50 字重叠）
4. 对每个 chunk 调用 Embedding 模型生成向量
5. 存储到 ChromaDB，metadata 包含 resource_id
6. 更新资源状态为 "ready"

### 6.2 对话检索流程
1. 接收用户消息
2. 将消息 embedding
3. 在 ChromaDB 中检索（filter by resource_ids if specified）
4. 获取 Top-5 相关片段
5. 组装 Prompt：
   ```
   你是一个高效的助手。请仅根据以下【参考资料】回答用户问题。
   如果资料中没有答案，请直接说"资料中未提及"，不要编造。

   【参考资料】
   <doc_1> [chunk 1 内容] </doc_1>
   <doc_2> [chunk 2 内容] </doc_2>

   【用户问题】
   {user_query}
   ```
6. 调用 LLM 生成回复
7. 返回回复及参考来源

## 7. UI/UX 设计

### 7.1 布局
- 整体：左右分栏布局
- 左侧边栏：280px 宽度，深色主题
- 右侧主区域：剩余宽度，浅色主题
- 响应式：小屏幕时左侧可折叠

### 7.2 颜色主题
- **Primary**: #6366f1 (Indigo)
- **Secondary**: #8b5cf6 (Purple)
- **Background (侧边栏)**: #1e1e2e
- **Background (主区域)**: #f8fafc
- **Surface**: #ffffff
- **Text Primary**: #1e293b
- **Text Secondary**: #64748b
- **User Bubble**: #6366f1
- **AI Bubble**: #e2e8f0
- **Error**: #ef4444
- **Success**: #22c55e

### 7.3 组件状态
- **Buttons**: hover 时亮度提升，active 时 scale(0.98)
- **Inputs**: focus 时有 2px primary 色边框
- **Checkboxes**: 自定义样式，checked 时显示 primary 色
- **Loading**: 骨架屏 + 脉冲动画
- **Empty States**: 居中图标 + 提示文字

### 7.4 字体
- 主字体: Inter, -apple-system, BlinkMacSystemFont, sans-serif
- 代码/等宽: JetBrains Mono, monospace

## 8. 错误处理

### 8.1 错误类型
- `FILE_TOO_LARGE`: 文件超过 50MB
- `UNSUPPORTED_FORMAT`: 不支持的文件格式
- `PARSE_ERROR`: 文档解析失败
- `EMBEDDING_ERROR`: 向量化失败
- `LLM_ERROR`: LLM 调用失败
- `RESOURCE_NOT_FOUND`: 资源不存在
- `NETWORK_ERROR`: 网络请求失败

### 8.2 错误显示
- Toast 通知（右下角，3秒自动消失）
- 资源卡片显示错误状态和原因
- 对话中优雅降级（无法检索时回退到普通对话）

## 9. 配置项

环境变量或 config.json:
```json
{
  "openai_api_key": "xxx",
  "openai_base_url": "https://llm.onerouter.pro/v1",
  "openai_model": "anthropic/claude-opus-4.7",
  "embedding_model": "text-embedding-3-small",
  "chunk_size": 500,
  "chunk_overlap": 50,
  "top_k": 5,
  "max_file_size_mb": 50,
  "allowed_extensions": [".pdf", ".docx", ".txt"],
  "data_dir": "data",
  "upload_dir": "data/uploads",
  "chroma_dir": "data/chroma_db"
}
```

## 10. 验收标准

### 10.1 功能验收
- [ ] 可以上传 PDF/DOCX/TXT 文件并解析
- [ ] 可以添加 URL 并抓取内容
- [ ] 资源列表正确显示所有已添加的资源
- [ ] 可以勾选/取消勾选资源
- [ ] 勾选资源后，对话能检索相关内容
- [ ] 未勾选资源时进行普通对话
- [ ] 可以删除资源（向量库同步删除）
- [ ] 对话历史正确显示

### 10.2 体验验收
- [ ] 页面加载时间 < 2秒
- [ ] 文件上传和解析有 loading 状态
- [ ] 错误信息友好提示
- [ ] 响应式布局正常

### 10.3 技术验收
- [ ] API 响应时间合理
- [ ] ChromaDB 数据持久化
- [ ] 无明显的内存泄漏
- [ ] 支持并发请求
