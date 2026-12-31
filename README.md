# 审美日更

**用一句话找画师、追新作、挑参考图。** 给出作品出处，讲清楚画面里有什么值得学。适用于支持本地技能的 Codex，也可通过已连接电脑的 Dot 使用。

[下载安装包](https://github.com/XwenQing/aesthetic-daily/releases/latest/download/aesthetic-daily.zip) · [使用指南](docs/GUIDE.md) · [每周复盘](skills/aesthetic-daily/references/weekly-review.md) · [评分细则](skills/aesthetic-daily/references/scoring.md) · [升级规范](docs/SPEC.md) · [版本记录](https://github.com/XwenQing/aesthetic-daily/releases)

## [咫尺之间 · A Breath Apart](https://xwenqing.github.io/aesthetic-daily/)

[![雪山寺院里，女子向石狮颔下的一滴水伸出手。点击进入《咫尺之间》。](docs/exhibition/images/01-drop.png)](https://xwenqing.github.io/aesthetic-daily/?lang=zh)

一滴水，一只纸船，一尾红鱼，一场雪。四次相遇，都停在彼此将要触碰的那一刻。

**[进入展厅 ↗](https://xwenqing.github.io/aesthetic-daily/)**　[中文](https://xwenqing.github.io/aesthetic-daily/?lang=zh) · [English](https://xwenqing.github.io/aesthetic-daily/?lang=en) · [日本語](https://xwenqing.github.io/aesthetic-daily/?lang=ja) · [한국어](https://xwenqing.github.io/aesthetic-daily/?lang=ko) · [Français](https://xwenqing.github.io/aesthetic-daily/?lang=fr) · [Español](https://xwenqing.github.io/aesthetic-daily/?lang=es) · [Deutsch](https://xwenqing.github.io/aesthetic-daily/?lang=de)

点画面可放大，按左右键或在手机上滑动可换画。也可以直接在 GitHub 翻阅[七语图录](docs/exhibition/README.md)。展览使用单独提供的四幅作品，题名为本展所拟。

## v0.4.0 · 一张图，三个用途

| 用途 | 判断办法 |
| --- | --- |
| 审美主选 | 整张作品哪里值得反复看？人物有没有处境、互动或具体情绪？ |
| 技法参考 | 画面哪一处的构图、用光、材质或笔触值得练习？ |
| Cosplay 摄影 | 能说出一个能演示的角色动作，或给出人物在场景里的位置、透视和光线吗？ |

同一件作品可多选，去重后只算一次。摄影只分「张力动作」「合成场景」，可独立入选。周图册默认先盲评，揭晓后可按用途筛选。

```text
用 $aesthetic-daily 试选最多 5 张角色插画。先看角色装饰和动作是否协调，优先肩胯错开且真人能演示的姿态。审美主选、技法参考和 Cosplay 摄影分别判断。每张摄影参考给一句摆姿口令或合成提示，附可见图片和出处。只预览，不入库。
```

## 用审美日更找参考

> 想找一张小人与巨兽在森林里对视的画。人物要小，彼此的目光要能接上。光从树冠漏下来，最好是横构图。

把这种描述交给「审美日更」，它会按人物比例、视线、光线和空间关系扩展检索词，再逐张比较能看到的作品。拿不到原图也可以看预览和缩略图。看清六项就评分，看不清的部分标为待复核。

## 拿不到原图怎么办

**有图就先给图。** 不用提前登录所有网站。只在 X、微博、小红书、Pixiv、ArtStation 上找图，还可以查画师个人网站和游戏官方网站。只指定一个平台时就只查这一个。

| 遇到的情况 | 你会得到什么 |
| --- | --- |
| 大图打不开，网页还能看到图 | 展示预览或缩略图，标明版本和出处。能看清六项就可以评分。 |
| 小图只能看清构图和颜色 | 仍展示图片，指出能看清的内容，其余待复核。 |
| 网站要求登录或验证 | 跳过受限入口，继续查允许的其他来源。定时任务不等人登录。 |
| 能看图，不能下载或没有 Eagle | 提供可用预览或作品页，说明未保存或未入库。 |
| 工具能展示图卡，但 AI 自己读不到画面 | 给你看图卡，并标「未目视」。不编评价，不给分。 |
| 确实没有图可以展示 | 明示可展示 0 张，给已核链接或可复制的站内搜索词。正式任务保留未查完的位置。 |

比如只有 Pixiv 需要登录时，可以先看其他渠道的结果。想补查时，你可以在自己的浏览器完成登录，也可以直接给助手一张预览图。不要发送密码或 Cookie。

## 每周复盘

把你从 Eagle 再挑出来的图放进一个文件夹。复盘会把它们和最近七天的采集记录逐张对照，区分新作、旧图与后来补选的图。你可以在本机图册里对比日更原分与复评分，点开画师名字查看代表作。下一轮日更会参考本次总结的检索建议。没有选中的作品不会被扣分。

```text
用 $aesthetic-daily 复盘北京时间前 7 个完整自然日。Eagle 根目录为「审美日更」，我的二筛文件夹是「替换为本机路径」。按采集日去重，列出这周收集的图和我后来留下的图。逐张复评新画师作品，给代表作、来源、理由和观察建议。更新本机周图册和下周检索建议，报告缺口。未选中不扣分，不改原图、图库、核心名单或定时。
```

需要本机 Eagle 和 Python 3.9 以上。手动运行或自行设置周计划，周一运行可回看完整上周。详见[复盘步骤和命令](skills/aesthetic-daily/references/weekly-review.md)。

## 下载与安装

1. [下载 aesthetic-daily.zip](https://github.com/XwenQing/aesthetic-daily/releases/latest/download/aesthetic-daily.zip)，完整解压。校验文件见 [SHA256SUMS.txt](https://github.com/XwenQing/aesthetic-daily/releases/latest/download/SHA256SUMS.txt)。
2. macOS 双击 `install-macos.command`，Windows 双击 `install-windows.cmd`。脚本离线复制技能到当前用户的 `.agents/skills/aesthetic-daily`。有同名技能时停止，不覆盖，也不注册定时。请按系统提示检查来源。也可直接手动复制下方列出的目录。
3. 在 Codex 输入 `$aesthetic-daily`。若未识别，重启 Codex。Dot 用户需在 ChatGPT 桌面应用中另行允许 Dot 访问这台电脑，并保持电脑在线、应用打开。参见 [本机技能说明](https://learn.chatgpt.com/docs/build-skills) 和 [Dot 连接电脑](https://help.openai.com/zh-hans-cn/articles/20001530-getting-started-with-your-dot)。

**核对版本**　在实际安装的技能目录运行 `python3 -B scripts/check.py --version`，本版输出 `aesthetic-daily 0.4.0`。Windows 可用 `py -3`。预览、版本检查和周复盘不需要 Pillow。运行 `--manifest` 解码正式入选文件需要已有 Pillow 的 Python 环境。安装脚本不联网安装依赖。

**也可让 Codex 从 GitHub 安装**，以下方式和双击安装任选一种即可。

```text
请用 $skill-installer 安装 https://github.com/XwenQing/aesthetic-daily/tree/main/skills/aesthetic-daily
```

手动安装时，将 [skills/aesthetic-daily](skills/aesthetic-daily) 整个文件夹复制到用户主目录的 `.agents/skills/`，确认 `aesthetic-daily/SKILL.md` 存在。升级前将旧文件夹备份到技能搜索目录外，再安装新版本。回退时恢复备份。卸载只需移出对应技能文件夹。保留个人偏好、运行记录与图库。

## 第一次使用

```text
请用 $aesthetic-daily 试收最多 5 张幻想场景插画。想看小人与巨大生物的尺度对比、林间逆光和横构图。每张附作品页和一个具体构图理由。只预览，不入库。
```

| 想做什么 | 可以这样说 |
| --- | --- |
| 追新作 | 只查 Jonny Sun 和清井fen 最近一周的原帖，日期不明的单列，不下载。 |
| 找相似画师 | 参考 Demon·張 暗部里的一点亮光，推荐 3 位画师，各给一张代表作和出处。 |
| 研究构图 | 找山梨醇作品里那种小人与巨兽的距离感，排除只有相似配色的普通风景。 |
| 控制规模 | 这次只查 ArtStation，最多看 12 张图，选满 5 张就停。 |
| 整理图库 | 按指定范围给原条目追加用途，保留原分区和手选记录，逐项回查。只想核对时说「只读核对指定场次」。 |

## 它能做什么

- **按画面找图。** 仅使用上述五个平台及两类辅助网站。提供 [25 位画师和 10 个官方检索示例](skills/aesthetic-daily/references/artists.md)，按需选用，也能完全按你的题目搜索。
- **逐张解释。** 主选、技法和画师复评使用六维线。主体、环境、光线、情绪、构图与视角、画风各 0–5 分。总分至少 18，至少三项达 3，且光线、构图、画风里至少两项达 3。看见具体细节再给理由。
- **按需归档。** 可沿用 00–07 八个内容分区，按需增加三个用途目录，保留同一条目。默认预览，不需要安装 Eagle。可选的正式场次清单、观察名单和 [Eagle 核对流程](skills/aesthetic-daily/references/eagle.md) 需本机文件权限。只读检查脚本可用 Python 3.9 及以上运行。

## 使用边界

这是给 AI 助手执行的技能。搜索、访问原图和保存文件取决于助手工具、平台权限和当前环境。平台受限时会报告缺口。安装脚本只复制文件，检查工具只读，周复盘工具只在本机工作目录写入统计、缓存和图册。实际评审、导入和回查需要具备相应能力的助手。定时由用户另外配置。

首次试收默认最多展示 5 张，优先审看至多 12 张图片。数量限制只控制任务规模，无法保证固定用量或节省倍数。使用前请了解 [模型与用量](https://help.openai.com/zh-hans-cn/articles/20001625-understanding-chatgpt-and-codex-usage-limits)。

欢迎下载、安装和使用。技能安装包不包含展览图片、个人收藏、登录信息或现成图库 ID。第三方作品的使用范围由权利人决定，请保留出处和署名。提交问题时请先移除私人路径、访问凭据和素材。
