# 擦除框定位与坐标换算

## 坐标系

- 原点在画面左上角 `(0, 0)`，右下角 `(1, 1)`；X 向右、Y 向下。
- 每个框四个字段：`top_left_x`、`top_left_y`、`bottom_right_x`、`bottom_right_y`，均为归一化比例 `[0,1]`。
- 约束：`bottom_right_x > top_left_x`，`bottom_right_y > top_left_y`；最多 20 个框。

## 从抽帧像素换算

1. 先取源片宽高 `W`、`H`（`probe-video-metadata` 的 `video_stream_meta.width/height`）。
2. 在开头、中段、结尾各抽一帧，观察水印/角标在各时刻的边界像素 `(x0,y0,x1,y1)`。
3. 换算：

```
top_left_x   = x0 / W
top_left_y   = y0 / H
bottom_right_x = x1 / W
bottom_right_y = y1 / H
```

4. 四边外扩少量边距（建议占框宽/高的 5%~10%），把描边、半透明阴影、发光轮廓一并覆盖；不要把保留区域包进来。
5. 横竖屏分别按本帧宽高换算，不要套用另一部片的比例。

## 常见角落布局

| 位置 | 典型取值范围（示意，以实测为准） |
| --- | --- |
| 右上角 | `top_left_x ≈ 1 - 框宽`, `top_left_y ≈ 0.02~0.12`, `bottom_right_x ≈ 0.98~1` |
| 左上角 | `top_left_x ≈ 0.02`, `top_left_y ≈ 0.02~0.12`, `bottom_right_x ≈ 0.3~0.5` |
| 左下角 | `top_left_y ≈ 0.82~0.98`, `bottom_right_y ≈ 0.97~1` |
| 右下角 | `top_left_x ≈ 0.6~0.8`, `top_left_y ≈ 0.82~0.98` |

这些只是量级参考，框必须来自抽帧实测。

## 轮换 / 叠加形态

- **文字与图标交替出现**：同一个角落要同时覆盖文字框和图标框；若两者外轮廓不同，取外接矩形，或拆成两个框。
- **多处水印**：每处一个独立框，不要用一个大框横跨画面（会误伤主体与保留文字）。
- **位置随时间移动**：不用顶层 `erase-ratio-location`，改用 `time-segment-filter`，按时间段给各自的框；顶层框与分段框不能同时传。
- **时间戳数字变化**：字形宽度会跳动，框按最宽一位数字 + 边距取。

## 水印 vs 真实内容（提交前必查）

对照原帧确认框内对象：

- 属于要擦除：平台/品牌角标、频道 logo、日期时间戳、AI 生成标识、浮层水印。
- 必须保留：片头大标题、台词硬字幕、招牌/牌匾/路牌等场景文字、画面中的布片/树叶/道具等真实物体。
- 拿不准时先向用户确认该处去留；宁可漏擦，不要把真实内容当水印修掉。

## 生成框 JSON

用技能自带脚本生成**无 BOM** 的 UTF-8 JSON，避免 Windows 下编码与引号问题：

```bash
python scripts/write_boxes_json.py boxes.json \
  --box 0.62,0.02,0.98,0.16 \
  --box 0.02,0.84,0.36,0.97
```

输出即 `erase_ratio_location` 数组，可直接作为 `--erase-ratio-location` 的文件载荷。
