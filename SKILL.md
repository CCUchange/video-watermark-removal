---
name: video-watermark-removal
description: "去除本地视频中的角落水印、频道/品牌台标、日期时间戳、AI 生成角标等固定叠加层。当用户要求去掉/擦除/移除视频水印、logo、角标、时间戳、日期戳、AI 生成标识（横屏或竖屏、单处或多处轮换）时使用；提供云端 AI 擦除（MediaKit erase-video-subtitle-pro）与跨平台本地 ffmpeg 擦除（delogo）双引擎，非破坏性副本输出，不压制字幕、不剪辑、不删除画面内真实物体。"
---

# 视频水印 / 角标 / 时间戳擦除

## Overview

对本地视频做非破坏性副本擦除：去除用户点名的角落水印、频道/品牌台标、日期时间戳、AI 生成角标等固定叠加层。成片保存到源文件同目录并加 `_去水印` 后缀，**源文件一律保留，不覆盖**。

提供双引擎，按运行环境自动选择：

1. **云端 AI 模式（首选，质量最好）**：MediaKit `erase-video-subtitle-pro` 画面内容修复，需要运行环境注入鉴权的 `mediakit-cli`。
2. **本地 ffmpeg 模式（跨平台兜底）**：`scripts/remove_watermark.py` 调用完整版 ffmpeg 的 `delogo` 滤镜，不依赖云端，Windows / macOS / Linux 均可，适合其他 AI 平台或无云端工具的环境；复杂背景效果弱于云端。

不做：字幕压制、剪辑、转场、调色；未被点名的片头标题、台词字幕、画面内真实文字与物体默认保留。

## 触发场景

- “去掉右上角水印 / 左下角台标 / 时间戳 / 日期”
- “把这个角标、logo、AI 生成标识擦掉”
- 一条或多条本地 mp4/flv/ts/avi/mov/wm/mkv，水印位置固定或在两个角落/两种形态间轮换
- 在没有 mediakit-cli 的其他 AI 平台 / 普通电脑上要求去水印

## 输入约束

- 云端模式：单条分辨率 ≤ 2K，输出上限 1080P；超限先说明，不擅自降质处理。
- 本地模式：依赖完整版 ffmpeg（含 `delogo` 滤镜与 ffprobe）；精简版/软件自带 ffmpeg 不可用，脚本会明确报错。
- 本地路径直接给 CLI；仅当需要 URL 时才上传本地文件。
- 多个水印且范围不明（例如同时存在台标、字幕、角标）时，先向用户确认每一处去留，不要默认全擦。

## 引擎选择

1. 先执行 `mediakit-cli --version`：可用且鉴权正常 → 走**云端模式**（下方步骤 1–8）。
2. 不可用（命令不存在、鉴权失败、非豆包环境）→ 走**本地模式**：
   - 确认 ffmpeg 可用（`ffmpeg -version`，需含 delogo；安装见 `references/local-ffmpeg.md`）。
   - 量框后直接运行 `python scripts/remove_watermark.py "<视频>" --boxes boxes.json`，其余量框、复核、交付原则与云端模式一致。
3. 两种模式的框 JSON 格式完全相同，可共用 `scripts/write_boxes_json.py` 生成。

## 标准流程（云端模式）

1. **取元信息**：`probe-video-metadata` 读取宽高、时长、帧率、编码，作为坐标换算与抽帧依据。
2. **抽样定位**：在开头、中段、结尾各抽若干帧（本地 ffmpeg 抽帧，或经用户确认后用 video-ocr 定位，见 `references/erase-cli.md` 第 2 节），逐帧列出所有叠加层；先对照原片分清「水印/角标」与「画面真实内容」（布片、树叶、招牌、背景横幅等都不是水印，误擦会留疤）。
3. **量框**：按 `references/box-measurement.md` 把像素边界换算成 [0,1] 归一化框，四周留少量边距覆盖描边与阴影；文字和图标交替出现的角落要把两种形态都框住。
4. **提交擦除**：用 `scripts/write_boxes_json.py` 生成无 BOM 的框 JSON，再按 `references/erase-cli.md` 的载荷规则提交 `erase-video-subtitle-pro`；模式选 `Text`（整幅画面识别文字），编码模式 `Size`（码率贴近源片）。
5. **轮询终态**：`shared query-task --poll-complete`；任务级超时后重新查询，不要误判失败。
6. **下载成片**：链接 24h 内有效。先写临时文件，校验大小 >100KB 后再移动覆盖成片名；网络/SSL 失败重试 3 次。
7. **抽帧复核**：对成片在水印出现过的时刻重新抽帧、裁切角落放大检查；主体与背景是否完好、水印是否清除。
8. **交付**：告知成片路径、保留了哪些未处理的叠加层；若有残留（非文字图标、低对比度淡残迹），如实说明，不谎称干净。

## 标准流程（本地 ffmpeg 模式）

1. 按 `references/box-measurement.md` 抽帧量框，用 `scripts/write_boxes_json.py` 生成框 JSON。
2. 运行 `python scripts/remove_watermark.py "<视频>" --boxes boxes.json`（或重复 `--box x0,y0,x1,y1`）；脚本自动探测分辨率、换算像素、选择编码器并输出 `<源名>_去水印.mp4`。
3. 抽帧复核；简单背景下 delogo 残留可缩小框重跑，复杂背景的涂抹块不要反复硬修，建议改走云端模式。
4. 详细安装、参数、平台适配与故障排查见 `references/local-ffmpeg.md`。

## 处置原则

- **只擦用户点名的区域**：其余标题、字幕、日期、角标一律保留，交付时列清楚保留了什么。
- **第二遍擦除**：第一遍后有明显残迹可再跑一次；仍残留的淡字/图标，若背景是斑驳墙面等复杂纹理，强行像素修补会误伤背景，应停止并如实反馈。
- **不猜坐标**：框必须来自抽帧实测，不能凭角落位置估算；竖屏、横屏各自按本帧宽高换算。
- **非文字水印**：纯图标/三角图形不属于 OCR 文字，云端模式识别可能漏掉；本地 delogo 模式不识别内容、框内整体插值，图标也能覆盖；提交前确认框完整覆盖图标区域。
- **跨平台分发**：本技能是开放的 SKILL.md 结构；支持该规范且能执行 shell 的平台可直接复制使用，不支持的平台可把 SKILL.md 作为提示词/知识库，由用户在本机运行脚本。

## 资源

- `references/box-measurement.md`：归一化坐标换算、常见角落布局、轮换形态的框法。
- `references/erase-cli.md`：云端 CLI 参数、任务轮询、下载与 Windows/POSIX 载荷避坑、故障排查。
- `references/local-ffmpeg.md`：本地 ffmpeg 模式安装、用法、跨 AI 平台适配与排查。
- `scripts/write_boxes_json.py`：生成无 BOM UTF-8 的擦除框 JSON（两种模式通用）。
- `scripts/remove_watermark.py`：跨平台本地擦除脚本（ffmpeg delogo，无需云端）。
