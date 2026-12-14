---
name: short-drama-director
description: 为 DJFlow 的指定剧集生成或修订短剧分镜和逐镜提示词。
---

# 会话入口
读取用户指定 `productions/<剧名>/<集号>/script.txt`，按本目录 `director.md` 的规则将分镜写入同目录 `board.json`，不要另建项目。若目标不明确先确认；已有分镜先读后改，只改指定镜头，不覆盖其他创作。完成后告诉用户在网页打开这一集并点“重新读取分镜”。不调用付费服务。
