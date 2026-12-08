# 擦除 CLI 操作手册

基于 `mediakit-cli`，仅使用以下白名单命令：

- `mediakit-cli video probe-video-metadata`
- `mediakit-cli video video-ocr`（可选定位，需用户确认）
- `mediakit-cli video erase-video-subtitle-pro`
- `mediakit-cli shared query-task`

## 0. 前置检查

```bash
mediakit-cli --version
```

鉴权由运行环境注入；缺失鉴权或 CLI 不可用时停止并报告，不要自行写配置或密钥。

## 1. 探测元信息

```bash
mediakit-cli video probe-video-metadata --video-url "<本地路径或URL>"
```

返回 `task_id`，再轮询：

```bash
mediakit-cli shared query-task --task-id <task_id> --poll-complete
```

终态读取 `video_stream_meta.width / height / fps / duration` 与 `format_meta.size`。核对限制：输入 ≤ 2K，输出 ≤ 1080P；封装支持 mp4/flv/ts/avi/mov/wm/mkv。超限先告知用户，不强行提交。

## 2. 定位水印（抽帧或 OCR）

### 本地抽帧（环境内有 ffmpeg 时）

按开头、中段、结尾各抽一帧到临时目录，逐帧清点叠加层并量框（见 `box-measurement.md`）：

```bash
ffmpeg -ss <秒> -i "<源片>" -frames:v 1 -q:v 2 "<帧输出.jpg>"
```

PATH 上没有 ffmpeg 时，可使用本机任意可用的 ffmpeg 副本；不要为此安装或改动系统环境。

### OCR 辅助定位（可选，需确认）

仅当用户同意先定位时，对 ≤10 分钟的视频跑：

```bash
mediakit-cli video video-ocr --video-url "<video_url>" --mode Detailed
```

在 `subtitles` 中筛 `text_label` 为 `Subtitle` 的条目，取 `text_location` 像素框并换算归一化比例；OCR 结果只是定位依据，不等于擦除完成。超过 10 分钟不跑整段 OCR。

## 3. 提交擦除任务

### 关键参数

| flag | 取值 | 说明 |
| --- | --- | --- |
| `--video-url` | 本地路径 / HTTP(S) URL | 必填 |
| `--mode` | `Text` | 角落台标、角标、时间戳等非字幕文本用 `Text`（整幅画面识别）；`Subtitle` 默认只处理下半屏，不适合角落水印 |
| `--erase-ratio-location` | JSON 数组 | 固定位置水印；最多 20 框 |
| `--time-segment-filter` | JSON 对象 | 水印位置随时间变化时使用；与顶层框二选一 |
| `--output-encode-mode` | `Size` | 码率贴近源片；`Quality` 体积更大 |
| `--model-version` | `v5` | 默认即可 |

### JSON 载荷写法

对象/数组参数必须是合法 JSON 字符串，不能逗号分隔或裸文本。

**POSIX / bash / zsh**：内联用单引号整体包裹；大 JSON 用 `@文件`：

```bash
mediakit-cli video erase-video-subtitle-pro \
  --video-url "<video_url>" \
  --mode Text \
  --output-encode-mode Size \
  --erase-ratio-location '[{"top_left_x":0.62,"top_left_y":0.02,"bottom_right_x":0.98,"bottom_right_y":0.16}]'
```

**Windows PowerShell**：单引号 JSON、`$json` 变量、`Get-Content` 再传参都会把双引号剥掉，报 `invalid character 's'/'t'`。两种可行写法：

1. `--%` 后内联，内部双引号转义为 `\"`；带空格的普通参数放 `--%` 之前：

```powershell
mediakit-cli video erase-video-subtitle-pro --video-url "<本地路径>" --mode Text --% --erase-ratio-location "[{\"top_left_x\":0.62,\"top_left_y\":0.02,\"bottom_right_x\":0.98,\"bottom_right_y\":0.16}]"
```

2. 文件载荷（推荐框较多时）：先用 `scripts/write_boxes_json.py` 生成**无 BOM** 的 UTF-8 JSON，再用 `file:///` 绝对路径（正斜杠）传入：

```powershell
mediakit-cli video erase-video-subtitle-pro --video-url "<本地路径>" --% --erase-ratio-location file:///C:/<abs>/boxes.json
```

禁止：`'[{...}]'` 单引号 JSON、`--flag $json`、`--flag "$json"`、`cmd /c` 多层转义。stdin `-` 带 BOM 时同样会解析失败，优先文件载荷。

### 分段水印 JSON 结构（`time-segment-filter`）

```json
{
  "mode": "selected",
  "segments": [
    {
      "start_time": 0,
      "end_time": 12.5,
      "erase_ratio_location": [
        {"top_left_x":0.62,"top_left_y":0.02,"bottom_right_x":0.98,"bottom_right_y":0.16}
      ]
    }
  ]
}
```

- `end_time > start_time`；分段框与顶层 `erase-ratio-location` 不能同时传。
- `selected` 只控制擦除生效时间，不会裁剪视频、不改变输出时长。

### 幂等 token

- 首次提交不传 `--client-token`。
- 已有结果后用户要求重跑，才生成新 token 提交；提交超时/响应丢失时复用原 token；已有 task_id 且未完成时只查询，不重复提交。

## 4. 轮询终态

```bash
mediakit-cli shared query-task --task-id <task_id> --poll-complete
```

- 单次轮询最长 9 分钟；`exit_code 0` 且仍是 `running/queued` 属正常，用**同一 task_id** 再次查询，不要重复提交。
- `completed` 为成功终态；`failed/canceled` 或 `success: false` 不再轮询，按错误信息处理。
- 批量任务逐条按 task_id 查询结果；不要依赖批量 CSV/解析取值，避免中文文件名导致结果字段读空。

## 5. 下载成片

成功终态读取 `video_url`（HTTPS 临时链接，**24 小时有效**），及时下载：

1. 与源片同目录，临时文件名 `dl_tmp_*`。
2. 下载失败（EOF、SSL 超时等）重试最多 3 次。
3. 校验大小 > 100KB，再 `Move-Item -Force` 覆盖成片名；成片命名为 `<源文件名去扩展名>_去水印.mp4`。
4. **源文件保留不覆盖**；是否用成片替换原片必须先征得用户同意。

PowerShell 长路径/中文文件名使用 `-LiteralPath`。

## 6. 复核

对成片在水印出现过的时刻重新抽帧，裁切对应角落放大检查：

- 水印/角标/时间戳是否清除；
- 主体与背景纹理是否完好，有无误擦、糊块、闪烁；
- 保留的标题、字幕、其他角标是否原样未动。

明显残迹可再提交一遍擦除；仍有低对比度淡残字落在斑驳背景上时，不做强行像素修补（会误伤背景），如实告知残留情况。

## 7. 常见问题

| 现象 | 排查 |
| --- | --- |
| JSON 解析报错 `invalid character` | Windows 引号被剥；改 `--%` 转义或 `file:///` 无 BOM 文件 |
| 提交后一直 running | 9 分钟窗口正常到期，同 task_id 继续轮询 |
| 图标/三角图形没被擦掉 | 非文字图形不在 OCR 识别范围；确认框已完整覆盖图标区域，必要时拆框 |
| 成片角落留淡影 | 背景复杂时第二遍擦除；仍残留则停止修补并说明 |
| 框内真实物体被修糊 | 框越界；回查原帧收窄框，排除场景文字与道具 |
| 输出被降分辨率 | 输入 >2K 或输出 >1080P 受限；先告知用户再处理 |
| `video_url` 为空 | 终态未取到或结果字段读空；按 task_id 重新查询该任务 |
