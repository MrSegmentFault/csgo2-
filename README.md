# CS2 实时翻译助手 · 桌面测试版

Windows x64 已在本地测试启动。macOS 和 Linux 仅有适配源码及原生构建流程，需在对应主机验证。不同操作系统使用不同安装包。本项目不提供移动端或游戏客户端。

## Windows 快速开始

推荐 [离线完整版 CS2Translator-Offline.exe](https://github.com/MrSegmentFault/csgo2-/releases/download/v0.3.0/CS2Translator-Offline.exe)（约 1.44 GB）。已内置 Systran faster-whisper base、small 、Argos 中英双向翻译模型及 [M2M100 418M INT8](https://huggingface.co/jncraton/m2m100_418M-ct2-int8)，第一次解压后复用缓存。请为运行时和模型额外预留 3 GB。无需同时安装两个版本。

也可下载 [CS2Translator-Setup.exe](https://github.com/MrSegmentFault/csgo2-/releases/download/v0.3.0/CS2Translator-Setup.exe)，双击后只显示一个状态窗。首次解压可能需要十几秒。已包含 Python 和依赖，自动从 Hugging Face 和 Argos 下载约 290 MB 的识别和中英翻译模型，缓存在 %LOCALAPPDATA%\CS2Translator\models。其他语种首次使用时按需下载约 496 MB 的多语模型。若网络中断请联网重启。软件未签名。

- 右键单行字幕显示或隐藏识别原文，拖动可移位，滚轮调透明度，点 × 退出，无需配置密钥。自动选择系统默认播放设备、优先使用默认实体麦克风。系统回环会听到同一设备上的其他应用。语音和翻译在本机处理，关闭小窗即可停止。
- 队友语音自动转中文。在 CS2 前台、聊天框关闭时按住 F8 说话，松开后跟随最近识别到的受支持外语回复，默认英语。支持中英俄日韩法，中文与日语、韩语、俄语、法语直接互译，中英使用双语模型。短句、游戏音效和专有名词可能影响准确度。
- 按住 F8 说外语时仅显示简体中文，只有说中文时才暂存外语回复，队友字幕不会被粘贴。看到译文就绪后，自己按 U 打开队伍聊天或 Y 打开全体聊天，点击左下方输入框，助手粘贴一次并覆盖剪贴板。程序通过默认按键和游戏左下区域的点击推断输入框，无法直接判断输入焦点。切出、45 秒超时或重新录音会清除暂存。请核对后按回车发送或 Esc 取消。切出游戏会取消填入。建议无边框窗口。未实测真实对局及反作弊兼容性。
- 默认走文字回复，不需要虚拟声卡。需要 OCR 或译音时，以 --settings 参数启动高级模式。以下手动配置说明适用于高级模式及其他平台。CPU 模式下如果已缓存 base 和 small，2.4 秒以内的队友报点优先用 base，语种不确定、普通短句识别质量偏低或韩语未匹配战术用语时交给 small 复核。其他情况优先使用本机已缓存的 small，否则使用 base，按显存选择 CUDA 或 CPU，失败时尝试备用模型。

快速模式仅在内存中缓存待处理语音。队友语音最多排队两段，F8 保留最新一段，优先处理 F8。识别结束释放音频及编码缓存。自动回复默认用英语，按下 F8 时确定目标语种，跟随最近可靠识别的外语。

## 高级模式硬件选择

识别设备和模型默认 auto。每次启动语音会话查询 NVIDIA GPU 0 的空闲显存，按预留 3072 MiB 的预算选择模型。该预算只是估算，不锁定显存。低于 4096 MiB 或未检测到 NVIDIA 时使用 CPU base。加载或推理异常时依次尝试更小的模型及 CPU。AMD、Intel 和 Apple Silicon 使用 CPU，不包含 DirectML、OpenVINO 或 Metal 后端。可手动选择 cuda 或 cpu。

## macOS 和 Linux

在 cs2-translator 下用含 Tk 的 Python 3.12 运行 bash build_native.sh。GitHub Actions 的 Native macOS and Linux 工作流构建 macOS 应用压缩包和 Linux x64 目录压缩包。macOS 仅本地签名，未公证。

- macOS 用虚拟音频设备（如 BlackHole）将游戏声音回送给助手，选择对应输入。按需授权麦克风、屏幕录制及输入监控。系统语音使用 say。这里只适配翻译助手，可用于串流音频。
- Linux 推荐 X11，安装 PortAudio、Tk、eSpeak NG、Tesseract 和所需语言包。用 PulseAudio 或 PipeWire 将游戏输出的监听源映射到 PortAudio 输入，手动选择该输入。Wayland 下全局热键、置顶及截图可能受限，窗口按钮可以控制录音和播放。
- 回送和译音输出使用独立路由，避免回声。助手只向所选设备播放译音，游戏语音键需自行按住。非 Windows 下字幕可能阻挡鼠标。高级模式需要翻译 API。

## Windows 高级模式

使用 CS2Translator-Setup.exe --settings 打开。

1. CS2 使用无边框窗口。在助手中选择游戏声音所在的播放设备，点击预览字幕。系统回环也会收录其他应用的声音，建议关闭无关播放。
2. 翻译服务页填写可信的 OpenAI 兼容接口、模型和密钥，识别文本会发给该服务并可能计费。密钥仅在当前会话使用。GPU 需安装适配 CTranslate2 的 CUDA、cuBLAS 和 cuDNN，遇到加载错误改用 CPU。
3. 队友语音可自动识别或指定中、英、俄、韩、日、法语。短句可能误判，枪声可能干扰分段。
4. 发言时勾选中文转队友，选实体麦克风和 CABLE Input，CS2 选 CABLE Output 并把游戏语音键改为 F9。需自行安装虚拟声卡。按住 F8 说中文，松开后等待译音就绪，再按住 F9 到播完。快捷键全局有效。Windows 合成需相应 SAPI 语音，API 合成会把译文交给所选服务。
5. 聊天 OCR 需另装 Tesseract 和语言包。在聊天识别页设置屏幕像素范围，按需选 eng+rus+kor+jpn+fra+chi_sim。只框聊天区域，避免其他窗口或字幕被识别。截图临时保存在本机，识别文本会发给翻译服务。切出游戏前先停止。
6. 程序不注入游戏。尚未验证真实对局、反作弊兼容性和各语言准确率。

## 构建

进入 cs2-translator，用独立干净的 Windows x64 Python 3.12 环境先运行 python -m pip install -r requirements.txt，再运行 python bundle.py。打包包含该解释器的 site-packages，请勿使用日常环境。准备好全部模型缓存后用 python bundle.py --offline 生成离线版。使用干净的标准 Python 发行版，构建前检查运行时目录。使用 build.ps1 构建包含 Python 第三方依赖的 PyInstaller 版。运行 python -m unittest discover -s tests 进行离线测试。发布 GitHub Release 后，Actions 将尝试为同一个版本追加三平台构建和校验文件。OCR、虚拟声卡等可选功能需额外安装相关组件。
