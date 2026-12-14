# DJflow 短剧生成器

在 Windows 本地将中文剧本做成 1280×720（16:9 横屏）、25 fps 的动态分镜 MP4。画面是 AI 插画加缓慢推镜，不是人物动作视频或口型同步。命令行版不需要额外的 Python 包。

## 用浏览器访问

在项目目录打开 PowerShell：

```powershell
python -m pip install streamlit
python -m streamlit run web.py --server.address 127.0.0.1 --server.port 8501
```

访问 http://127.0.0.1:8501 。页面可直接打开；实际生成前，请先在启动服务的终端设置下文的 API 密钥，并安装 FFmpeg。成片和素材保存在 `productions` 里。按 Ctrl+C 停止服务。

## 创作流程

打开「作品库 → 末班车 / 01」查看随附示例，也可新建剧名、集号。每集固定保存在 `productions/<剧名>/<集号>/`。剧本是 `script.txt`，分镜是 `board.json`。旧版单层作品目录也会被列出，不需要搬迁。默认在当前会话使用导演说明，不需要网页文本模型 Key：保存剧本，将网页给出的指令发给助手，它按 `skills/short-drama-director/SKILL.md` 写回分镜，点「重新读取分镜」查看。网页不会自行调用当前聊天。

展开镜头卡可改台词、画面、景别、音色、构图和顺序；用「复制为下一镜」后分别修改可拆镜。保存后可只生成/重做这一镜的画面或声音，原始输入相同的素材共享缓存。导出 MP4 时会复用匹配的缓存，仅缺失素材会触发 API 调用。画面和配音生成需要 `OPENAI_API_KEY`；只有合成需要 FFmpeg。预计时长仅供审片，不会强行截断语音。

## 网页设置

左侧可切换简体中文（默认）和 English。切换仅影响界面，不会翻译剧本。分镜模型可选 Anthropic、OpenAI、DeepSeek，或自定义支持 `/chat/completions` 的服务。填写服务商提供的模型 ID 和 API Key；选择自定义时填写 Base URL（例如 Ollama 的 `http://localhost:11434/v1`）而非完整的聊天接口路径。自定义地址不会自动使用环境变量里的密钥。模型必须能按提示返回分镜 JSON。

网页输入的密钥仅用于当前会话的分镜请求，不写入作品文件。渲染仍使用 `OPENAI_API_KEY` 环境变量生成画面和配音。命令行 `plan` 默认仍使用 Anthropic。

## 第一次使用

安装 Python 3.10 或更高版本，以及包含 `ffmpeg`、`ffprobe` 和 libx264 的 FFmpeg 发行版，把它们加入 PATH。在项目目录打开 PowerShell。下面的环境变量只在当前终端生效；不要把真实密钥放进剧本、源码或聊天记录。

```powershell
$env:ANTHROPIC_API_KEY = '你的 Anthropic 密钥'
python drama.py plan example.txt --out board.json
```

打开 `board.json`，先核对顺序和原台词。`style` 写整集风格、人物外貌和服装；每个 `shots` 条目是一镜，`visual` 是画面，`speaker` 是角色，`line` 是实际朗读内容。可以复制、删除或移动镜头。每镜默认用 `alloy` 配音，可在某一镜增加 `"voice": "nova"` 等 tts-1 支持的音色；同一角色请选同一音色。若只想试效果，先把分镜另存为 `test-board.json`，仅保留第一镜。

```powershell
$env:OPENAI_API_KEY = '你的 OpenAI 密钥'
python drama.py render board.json --out episode.mp4
```

`plan` 将剧本发给 Anthropic；如账号无默认文本模型权限，可通过 `DRAMA_TEXT_MODEL` 指定可用的 Messages API 模型。`render` 将画面提示和台词分别发给 OpenAI 图像及语音服务，按供应商规则计费。工具不上传最终视频。输出目录须已存在，不会主动覆盖已有分镜或成片。

分镜所在目录的 `.drama-assets` 保存生成的图片和语音。失败后直接重跑 `render`；内容和参数不变的已缓存素材不会重新生成。改台词会重做该句语音；改统一风格则影响每个画面。生成的不同镜头之间不保证角色长相完全一致。
