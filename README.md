# video-watermark-removal

一个面向 AI Agent 的**视频水印 / 角标 / 时间戳擦除技能（Skill）**。

当用户要求去掉本地视频角落的水印、频道台标、品牌 logo、日期时间戳、AI 生成角标等固定叠加层时，技能会按「元信息探测 → 抽帧定位 → 归一化量框 → 云端擦除 → 轮询下载 → 抽帧复核」的固定流程执行，输出**非破坏性副本**：源文件保留，成片以 `_去水印.mp4` 后缀保存在同目录。

---

## 功能特性

- 支持右上角 / 左上角 / 左下角 / 右下角等任意角落的固定叠加层，横屏、竖屏均可。
- 支持单处、多处水印，以及文字与图标交替出现、位置随时间变化的形态。
- **只擦用户点名的区域**：片头标题、台词硬字幕、其他角标、画面内真实物体默认保留。
- 擦除框使用 `[0,1]` 归一化坐标，全部来自抽帧实测，不凭角落位置估算。
- 内置 Python 脚本生成**无 BOM 的 UTF-8 擦除框 JSON**，规避 Windows PowerShell 下引号被剥、BOM 解析失败等问题。
- 异步任务轮询（单次最长 9 分钟，可续查）、24 小时临时链接及时下载、失败重试、先写临时文件再落盘。
- 成片抽帧放大复核；明显残迹可二次擦除；复杂斑驳背景上的淡残迹不做强行像素修补，避免误伤画面。

## 工作流程

1. **探测元信息**：读取分辨率、时长、帧率、编码，确认输入不超过 2K、输出不超过 1080P。
2. **抽样定位**：在开头、中段、结尾抽帧，清点所有叠加层，先区分「水印」与「画面真实内容」。
3. **量框**：把像素边界换算成归一化坐标，四周留少量边距覆盖描边与阴影。
4. **提交擦除**：`Text` 模式整幅画面识别文字，`Size` 编码模式让码率贴近源片。
5. **轮询终态**：异步任务返回 `task_id`，轮询到 `completed` 后读取成片地址。
6. **下载成片**：临时文件下载并校验大小后，再移动为 `<源文件名>_去水印.mp4`。
7. **抽帧复核**：对成片在水印出现过的时刻重新抽帧、裁切角落放大检查。
8. **交付说明**：告知成片路径、保留了哪些未处理叠加层；有残留时如实说明。

## 环境要求

- 支持 `SKILL.md` 技能规范的 Agent 运行环境（例如 Doubao Work / 豆包办公）。
- `mediakit-cli` 已安装，且鉴权由运行环境注入。**本仓库不包含该 CLI，也不包含任何密钥或账号信息。**
- Python 3.8+（仅用于 `scripts/write_boxes_json.py` 生成擦除框 JSON）。
- `ffmpeg` 可选：用于本地抽帧；没有时可改用 `video-ocr` 辅助定位（需用户确认）。

## 安装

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
python scripts/write_boxes_json.py boxes.json \
  --box 0.62,0.02,0.98,0.16 \
  --box 0.02,0.84,0.36,0.97
```

## 命令速查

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

Windows PowerShell 下 JSON 参数不要用单引号包裹或 `$json` 变量传递（双引号会被剥掉）。推荐用脚本生成 JSON 文件后以 `file:///` 绝对路径传入：

```powershell
mediakit-cli video erase-video-subtitle-pro --video-url "<本地视频路径>" --mode Text --% --erase-ratio-location file:///C:/<abs>/boxes.json
```

更多参数、分段水印（`time-segment-filter`）、轮询与下载细节见 `references/erase-cli.md`；坐标量法与常见角落布局见 `references/box-measurement.md`。

## 限制与注意事项

- 输入分辨率最高 2K，输出最高 1080P；支持 mp4 / flv / ts / avi / mov / wmv / mkv。
- `Text` 模式基于 OCR 识别文字，纯图标、三角图形等非文字水印可能识别不到，需要确保擦除框完整覆盖图标区域。
- 成片地址为 24 小时有效的临时链接，请及时下载。
- 技能默认**不覆盖源文件**；是否用成片替换原片需要用户明确同意。
- 水印位置随时间变化时使用 `time-segment-filter` 分段框，不能与顶层 `erase-ratio-location` 同时传入。
- 本技能仅用于处理自己拥有版权或已获授权的视频，请遵守所在地法律法规与平台规则。

## 目录结构

```
video-watermark-removal/
├── SKILL.md                       # 技能入口：触发场景、标准流程、处置原则
├── README.md                      # 本文件
├── references/
│   ├── box-measurement.md         # 归一化坐标换算、角落布局、轮换形态框法
│   └── erase-cli.md               # CLI 参数、轮询、下载、Windows 传参与故障排查
└── scripts/
    └── write_boxes_json.py        # 生成无 BOM UTF-8 擦除框 JSON
```

## License

本项目以 [MIT License](LICENSE) 开源，可自由使用、修改与分发，风险自担。
