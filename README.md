# video-watermark-removal

一个面向 AI Agent 的**视频水印 / 角标 / 时间戳擦除技能（Skill）**，提供**双引擎**：

- **云端 AI 模式**：基于 MediaKit `erase-video-subtitle-pro`，AI 画面修复，复杂背景效果好，适合豆包工作（Doubao Work）环境。
- **本地 ffmpeg 模式**：基于 ffmpeg `delogo` 滤镜，**不依赖任何云端服务**，Windows / macOS / Linux 通用，可在其他 AI 平台或普通电脑上使用。

当用户要求去掉本地视频角落的水印、频道台标、品牌 logo、日期时间戳、AI 生成角标等固定叠加层时，技能会按「元信息探测 → 抽帧定位 → 归一化量框 → 擦除 → 轮询/本地处理 → 抽帧复核」的固定流程执行，输出**非破坏性副本**：源文件保留，成片以 `_去水印.mp4` 后缀保存在同目录。

---

## 功能特性

- 支持右上角 / 左上角 / 左下角 / 右下角等任意角落的固定叠加层，横屏、竖屏均可。
- 支持单处、多处水印，以及文字与图标交替出现、位置随时间变化的形态。
- **只擦用户点名的区域**：片头标题、台词硬字幕、其他角标、画面内真实物体默认保留。
- 擦除框使用 `[0,1]` 归一化坐标，全部来自抽帧实测，不凭角落位置估算；云端与本地两种模式共用同一套框 JSON。
- 内置 Python 脚本生成**无 BOM 的 UTF-8 擦除框 JSON**，规避 Windows PowerShell 下引号被剥、BOM 解析失败等问题。
- 云端模式：异步任务轮询（单次最长 9 分钟，可续查）、24 小时临时链接及时下载、失败重试、先写临时文件再落盘。
- 本地模式：一条命令完成探测分辨率、换算像素、delogo 擦除、编码输出，自动避开贴边框，源片不覆盖。
- 成片抽帧放大复核；明显残迹可二次处理；复杂斑驳背景上的淡残迹不做强行修补，避免误伤画面。

## 工作流程

1. **探测元信息**：读取分辨率、时长、帧率、编码，确认输入不超过 2K、输出不超过 1080P（云端模式限制）。
2. **抽样定位**：在开头、中段、结尾抽帧，清点所有叠加层，先区分「水印」与「画面真实内容」。
3. **量框**：把像素边界换算成归一化坐标，四周留少量边距覆盖描边与阴影。
4. **选择引擎并擦除**：
   - 有 `mediakit-cli` 且鉴权正常 → 云端 AI 模式（`Text` + `Size`）。
   - 否则 → 本地 ffmpeg 模式（`remove_watermark.py` + `delogo`）。
5. **获取成片**：云端轮询后下载；本地直接输出到源片同目录。
6. **抽帧复核**：对成片在水印出现过的时刻重新抽帧、裁切角落放大检查。
7. **交付说明**：告知成片路径、保留了哪些未处理叠加层；有残留时如实说明。

## 环境要求

**云端 AI 模式**

- 支持 `SKILL.md` 技能规范的 Agent 运行环境（例如 Doubao Work / 豆包办公）。
- `mediakit-cli` 已安装，且鉴权由运行环境注入。**本仓库不包含该 CLI，也不包含任何密钥或账号信息。**

**本地 ffmpeg 模式（跨平台）**

- Python 3.8+（仅用于两个辅助脚本，纯标准库）。
- **完整版 ffmpeg**（含 `delogo` 滤镜与 ffprobe），安装方式见下文。
- `ffmpeg` 可选用于抽帧；没有时可改用 `video-ocr` 辅助定位（云端模式，需用户确认）。

## 安装

### 方式一：作为 Agent 技能安装（推荐）

1. 下载或克隆本仓库。
2. 把整个 `video-watermark-removal/` 文件夹复制到 Agent 的用户技能目录，例如：
   - Windows：`%USERPROFILE%\DoubaoWork\skills\video-watermark-removal`
   - 或运行环境声明的 user skills 根目录（与内置 `.skills` 目录区分开）。
3. 重启会话或刷新技能列表，技能即会被识别。

注意目录层级应为：

```
<skills-root>/
└── video-watermark-removal/
    ├── SKILL.md
    ├── references/
    └── scripts/
```

不要嵌套成 `video-watermark-removal/video-watermark-removal/`。

### 方式二：只使用本地脚本（任何平台）

不安装技能也可以直接用脚本，只需 Python 3.8+ 和完整版 ffmpeg：

```bash
# Windows
winget install Gyan.FFmpeg

# macOS
brew install ffmpeg

# Debian / Ubuntu
sudo apt install ffmpeg
```

然后：

```bash
python scripts/write_boxes_json.py boxes.json --box 0.62,0.02,0.98,0.16
python scripts/remove_watermark.py "视频.mp4" --boxes boxes.json
```

## 跨平台与其他 AI 平台

| 平台类型 | 能否使用 | 方式 |
| --- | --- | --- |
| 豆包工作 / Doubao Work | ✅ 双引擎 | 复制到用户技能目录，云端 AI 优先 |
| Claude Code 等支持 SKILL.md 且能执行 shell 的 Agent | ✅ 本地模式为主 | 复制文件夹到其 skills 目录，确保本机有 ffmpeg |
| 扣子 / Coze、Dify、GPTs 等无 shell 的智能体平台 | ⚠️ 间接使用 | 把 `SKILL.md` 全文粘贴为自定义指令/知识库，由 AI 指导你在本机终端运行脚本；视频不上传 |
| 普通聊天机器人（网页版） | ⚠️ 间接使用 | 同上，AI 给命令、你在自己电脑执行 |
| 完全离线、无 Python/ffmpeg 的设备 | ❌ | 需先安装运行环境，或部署为在线 API |

> 想在无 shell 的平台上做成“上传视频即处理”的在线服务，可把 `scripts/remove_watermark.py` 用 FastAPI/Flask 包一层（服务器安装 ffmpeg），再在平台里配置自定义插件或工作流调用。

## 使用方式

直接用自然语言向 Agent 下达指令即可，例如：

- “去掉这个视频右上角的水印。”
- “把左下角台标和右下角的时间戳都擦掉。”
- “批量处理这个文件夹里的视频，水印位置都一样。”
- “去掉视频里的 AI 生成角标，其他内容保留。”

默认只处理用户点名的区域；若画面中同时存在台标、字幕、角标等多种叠加层且范围不明确，Agent 会先确认每一处的去留，不会默认全部擦除。

## 擦除框坐标说明

坐标系原点在画面左上角 `(0, 0)`，右下角为 `(1, 1)`，X 向右、Y 向下。设抽帧像素边界为 `(x0, y0, x1, y1)`，视频宽高为 `W、H`：

```text
top_left_x     = x0 / W
top_left_y     = y0 / H
bottom_right_x = x1 / W
bottom_right_y = y1 / H
```

一个擦除框的 JSON 示例：

```json
[
  {
    "top_left_x": 0.62,
    "top_left_y": 0.02,
    "bottom_right_x": 0.98,
    "bottom_right_y": 0.16
  }
]
```

可用自带脚本生成（自动校验范围并以无 BOM UTF-8 写出）：

```bash
python scripts/write_boxes_json.py boxes.json --box 0.62,0.02,0.98,0.16 --box 0.02,0.84,0.36,0.97
```

## 命令速查

### 本地 ffmpeg 模式（跨平台，无需云端）

```bash
# 生成框 JSON
python scripts/write_boxes_json.py boxes.json --box 0.62,0.02,0.98,0.16

# 擦除（输出 <源名>_去水印.mp4，不覆盖源片）
python scripts/remove_watermark.py "视频.mp4" --boxes boxes.json

# 或直接传框；--dry-run 只打印命令
python scripts/remove_watermark.py "视频.mp4" --box 0.62,0.02,0.98,0.16 --dry-run
```

### 云端 AI 模式（豆包环境）

```bash
# 1. 探测元信息（异步，返回 task_id 后再轮询）
mediakit-cli video probe-video-metadata --video-url "<本地视频路径>"

# 2. 提交擦除（固定位置水印，整段生效）
mediakit-cli video erase-video-subtitle-pro \
  --video-url "<本地视频路径>" \
  --mode Text \
  --output-encode-mode Size \
  --erase-ratio-location '[{"top_left_x":0.62,"top_left_y":0.02,"bottom_right_x":0.98,"bottom_right_y":0.16}]'

# 3. 轮询任务终态（单次最长 9 分钟，未完成可用同一 task_id 续查）
mediakit-cli shared query-task --task-id <task_id> --poll-complete
```

Windows PowerShell 下云端 JSON 参数不要用单引号包裹或 `$json` 变量传递（双引号会被剥掉）。推荐用脚本生成 JSON 文件后以 `file:///` 绝对路径传入：

```powershell
mediakit-cli video erase-video-subtitle-pro --video-url "<本地视频路径>" --mode Text --% --erase-ratio-location file:///C:/<abs>/boxes.json
```

更多参数、分段水印（`time-segment-filter`）、轮询与下载细节见 `references/erase-cli.md`；坐标量法与常见角落布局见 `references/box-measurement.md`；本地模式安装、平台适配与排查见 `references/local-ffmpeg.md`。

## 限制与注意事项

- 云端模式输入分辨率最高 2K、输出最高 1080P；支持 mp4 / flv / ts / avi / mov / wmv / mkv。
- 本地模式依赖完整版 ffmpeg；剪映等软件自带的精简版 ffmpeg 不含 `delogo` 滤镜，脚本会提示更换。
- `Text` 模式基于 OCR 识别文字，纯图标、三角图形等非文字水印可能识别不到，需要确保擦除框完整覆盖图标区域；本地 delogo 模式对框内整体插值，图标也能覆盖。
- 本地 delogo 适合简单背景上的规则角标；复杂纹理背景建议用云端 AI 模式。
- 云端成片地址为 24 小时有效的临时链接，请及时下载。
- 技能默认**不覆盖源文件**；是否用成片替换原片需要用户明确同意。
- 水印位置随时间变化时，云端模式使用 `time-segment-filter` 分段框，不能与顶层 `erase-ratio-location` 同时传入；本地模式目前按整段固定框处理。
- 本技能仅用于处理自己拥有版权或已获授权的视频，请遵守所在地法律法规与平台规则。

## 目录结构

```
video-watermark-removal/
├── SKILL.md                       # 技能入口：触发场景、双引擎流程、处置原则
├── README.md                      # 本文件
├── LICENSE                        # MIT
├── references/
│   ├── box-measurement.md         # 归一化坐标换算、角落布局、轮换形态框法
│   ├── erase-cli.md               # 云端 CLI 参数、轮询、下载、Windows 传参与排查
│   └── local-ffmpeg.md            # 本地 ffmpeg 模式、跨平台适配与故障排查
└── scripts/
    ├── write_boxes_json.py        # 生成无 BOM UTF-8 擦除框 JSON（双模式通用）
    └── remove_watermark.py        # 跨平台本地擦除脚本（ffmpeg delogo）
```

## License

本项目以 [MIT License](LICENSE) 开源，可自由使用、修改与分发，风险自担。
