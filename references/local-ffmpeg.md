# 本地 ffmpeg 模式（跨平台兜底）

不依赖 `mediakit-cli` 和云端鉴权，任何安装了**完整版 ffmpeg** 的 Windows / macOS / Linux 都能跑。适合在其他 AI 平台、其他电脑或没有云端工具的环境中使用。

## 1. 安装 ffmpeg

| 系统 | 安装方式 |
| --- | --- |
| Windows | `winget install Gyan.FFmpeg`；或从 gyan.dev 下载 release-full 压缩包，解压后把 `bin` 目录加入 PATH |
| macOS | `brew install ffmpeg` |
| Linux (Debian/Ubuntu) | `sudo apt update && sudo apt install ffmpeg` |
| Linux (其他) | 用对应发行版包管理器安装 `ffmpeg` |

安装后验证：

```bash
ffmpeg -version
ffprobe -version
```

> 注意：剪映等软件自带的 `ffmpeg.exe` 通常是**精简版**（没有 `delogo` 滤镜、没有 `libx264` 编码器），不能用于本模式。脚本会自动检测并给出明确提示，此时请安装完整版，或用 `--ffmpeg` / `--ffprobe` 指向完整版可执行文件。

## 2. 量框

按 `box-measurement.md` 抽帧、换算归一化坐标，再用自带脚本生成无 BOM 的框 JSON：

```bash
python scripts/write_boxes_json.py boxes.json --box 0.62,0.02,0.98,0.16 --box 0.02,0.84,0.36,0.97
```

## 3. 运行擦除

```bash
# 方式一：框 JSON 文件
python scripts/remove_watermark.py "视频.mp4" --boxes boxes.json

# 方式二：直接传框（可重复 --box）
python scripts/remove_watermark.py "视频.mp4" --box 0.62,0.02,0.98,0.16 --box 0.02,0.84,0.36,0.97

# 指定输出路径
python scripts/remove_watermark.py "视频.mp4" --boxes boxes.json --output "成片.mp4"

# 只打印将要执行的 ffmpeg 命令，不实际处理
python scripts/remove_watermark.py "视频.mp4" --boxes boxes.json --dry-run
```

行为约定：

- 成片默认保存在源片同目录，命名为 `<源文件名>_去水印.mp4`，**不覆盖源文件**；同名成片已存在时自动追加 `_1`、`_2`。
- 脚本用 ffprobe 读取真实分辨率，把归一化框换算成像素，并自动内缩 1 像素避免贴边报错。
- 视频流优先用 `libx264` 编码；当前 ffmpeg 没有该编码器时回退到原生 `mpeg4`（文件更大、画质略低，脚本会警告）。
- 音轨用 `-c:a copy` 直接复制，不重新编码。
- 也可用 `--ffmpeg`、`--ffprobe` 指定可执行文件路径，或设置环境变量 `FFMPEG_BIN`、`FFPROBE_BIN`。

## 4. 与云端 AI 模式对比

| 维度 | 云端 AI 模式（mediakit-cli） | 本地 ffmpeg 模式（delogo） |
| --- | --- | --- |
| 依赖 | 豆包运行环境 + 注入鉴权的 `mediakit-cli` | 任意完整版 ffmpeg + Python 3.8+ |
| 修复方式 | AI 画面内容修复，可处理复杂背景与阴影 | 从框边缘插值像素，适合规则、静态角标 |
| 复杂背景（人物、树叶、斑驳墙面） | 效果好 | 容易出现模糊块、涂抹感 |
| 纯图标 / 非文字水印 | 需框覆盖，OCR 可能漏 | 不识别内容，框内整体插值，图标也能盖掉 |
| 平台 | 仅支持该 CLI 的 Agent 环境 | Windows / macOS / Linux 全平台 |
| 视频是否上传 | 是（云端处理） | 否，全程本地 |
| 速度 | 取决于云端排队与编码 | 取决于本机 CPU/GPU |

选择建议：在豆包工作环境里优先用云端模式；在其他平台或需要本地处理时用 ffmpeg 模式。

## 5. 在其他 AI 平台上使用

- **支持 SKILL.md 规范且能执行 shell 的平台**（如 Claude Code 等）：把整个 `video-watermark-removal/` 文件夹复制到该平台的技能目录，新会话即可被识别；Agent 会按 `SKILL.md` 自动判断走云端还是本地模式。
- **不支持技能格式的平台**（扣子 / Coze、Dify、GPTs、普通聊天机器人等）：把 `SKILL.md` 的全文粘贴到该平台的自定义指令 / 系统提示词 / 知识库中，让 AI 按流程指导操作；实际命令由你在本机终端执行，视频不需要上传给该平台。
- **完全没有命令行执行能力的平台**：无法直接运行本地脚本。若需要在线服务，可把 `remove_watermark.py` 包成 FastAPI / Flask 接口部署到自己的服务器（安装 ffmpeg），再在平台中配置自定义插件或工作流调用该接口。

## 6. 故障排查

| 现象 | 原因与处理 |
| --- | --- |
| `ffmpeg not found` | 未安装或不在 PATH；安装完整版 ffmpeg，或用 `--ffmpeg` 指定路径 |
| `does not include the 'delogo' filter` | 用了精简版/软件自带 ffmpeg；换完整版（见第 1 节） |
| `Logo area is outside the frame` | 框贴边或越界；脚本已自动内缩，仍报错时把框收窄 1~2 个像素 |
| 成片有模糊块 / 涂抹感 | delogo 对复杂背景能力有限；缩小框、减少边距，或改用云端 AI 模式 |
| 图标没被盖掉 | 框没有完整覆盖图标；按 `box-measurement.md` 重新量框 |
| 输出文件明显变大 | 回退到了 mpeg4 编码；安装含 libx264 的完整版 ffmpeg |
| 中文 / 空格路径报错 | 用引号包裹路径；使用 Python 3.8+，不要用旧版 Python |
| 成片没有声音 | 确认源片有音轨；脚本使用 `-c:a copy`，若源片本身无音轨则正常 |
