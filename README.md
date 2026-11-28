# Auto SolidWorks Drawing

简体中文 | [English](README.en.md)

A Codex skill for SolidWorks engineering drawings: aligned views, sorted dimensions, and verified DWG/DXF/PDF delivery.

面向 Codex 的机械工程图 Skill：把 SolidWorks 出图中反复需要确认的模板、视图、标注、尺寸排序与交付检查整理成可复用流程，并提供可运行的 Python 工具。

适合方管框架、孔槽板件和钣金零件的工程图创建、模型更新后重出图，以及 DWG、DXF、PDF 制造交付。默认中文说明，优先沿用使用者指定的图框。

![虚构测试零件的尺寸排序演示](docs/images/demo.png)

> 图片为虚构测试件，展示排版和检查流程，不是可用于加工的零件图。

## 能做什么

- **直接标注**：孔径、孔位、槽尺寸和圆角直接放在视图上，默认不用坐标表替代。
- **尺寸从小到大排列**：同一基准的孔与槽定位尺寸合并、去重后排序，小尺寸靠近视图，大尺寸依次向外；局部槽宽等另选位置。
- **投影视图规则**：GB/T 风格默认第一角，要求主视、俯视和侧视对齐；不会把独立摆放视图当作投影对齐。
- **模型更新和相同件处理**：要求重新读取当前几何，按完整轮廓与孔槽关系判断相同件，汇总数量，不仅按长度去重。
- **钣金交付边界**：区分成形图、展开下料图及原件转换；支持“展开由加工厂核算”的成形图工作流。
- **交付复核**：比较原生 DWG 回读的尺寸、公差和轮廓，检查尺寸顺序及文字边界，生成与图幅物理尺寸一致的逐页 PDF。

## 能力边界

这不是安装后独立运行的 SolidWorks 插件，也不是从任意图片一键生成加工图的识图软件。Skill 为 AI 助手提供执行规则，助手负责读取模型、选择视图、提取几何并组织参数。

附带的二维构建器支持毫米制、1:1、A2 及更大示例图框、直线/圆弧/圆/矩形，以及线性、直径和半径尺寸。更复杂模型、其他比例及特种视图应使用 SolidWorks 原生工程图工具，并按目标版本验证。

原生导出脚本已在 **Windows + SolidWorks 2024** 验证；其他版本会明确停止此导出路线，不代表整个 Skill 无法使用。无头排版和检查可不运行 SolidWorks。自动检查不能替代工程师的制造审图。

## 环境与依赖

- Codex 或能读取 `SKILL.md` 的兼容助手。
- Python 3.10+；依赖见 [requirements.txt](requirements.txt)。
- 原生 DWG 导出：Windows、已启动的 SolidWorks 2024，以及已安装的 [solidworks-automation](https://github.com/wzyn20051216/solidworks-automation-skill) 技能。
- 复用前请核对父技能版本、安装路径和能力清单；本仓库不内置它的代码或 SolidWorks 软件。

开发时验证过的 Python 包：ezdxf 1.4.5、matplotlib 3.10.9、pywin32 312。

## 快速安装（Skills CLI）

电脑安装 Node.js、npm 和 Git 后运行：

```bash
npx skills add DONGJIIN/auto-solidworks-drawing
```

指定 Codex、在当前项目内安装并跳过交互：

```bash
npx skills add DONGJIIN/auto-solidworks-drawing --agent codex --yes --copy
```

已在独立测试目录实测：CLI 识别到 1 个 Skill，并成功复制到项目内 `.agents/skills/auto-solidworks-drawing`，未覆盖现有全局技能。基础命令会进入安装选择流程。

CLI 仅安装 Skill 文件；Python 依赖、SolidWorks 和父技能仍需按下文配置。

[skills.sh 展示入口](https://skills.sh/DONGJIIN/auto-solidworks-drawing/auto-solidworks-drawing) · [官方安装与收录说明](https://skills.sh/docs/faq)。目录展示及统计可能异步更新，不承诺即时收录或排名。

## 安装到 Codex

将仓库克隆到技能目录，文件夹命名为 `auto-solidworks-drawing`。以下命令安装本仓库：

```powershell
git clone https://github.com/DONGJIIN/auto-solidworks-drawing.git "$env:USERPROFILE\.codex\skills\auto-solidworks-drawing"
python -m pip install -r "$env:USERPROFILE\.codex\skills\auto-solidworks-drawing\requirements.txt"
```

若设置了 `CODEX_HOME`，使用其 `skills` 子目录。已有同名目录时先比较版本并备份，不要覆盖个人修改。安装父技能后，确认其目录中存在 `scripts/sw_connect.py`。

## 对助手这样使用

```text
用 $auto-solidworks-drawing 给当前框架出工程图。
沿用我提供的 DWG 模板，尺寸直接标注，同基准尺寸从小到大排列。
材料、公差和数量按本次确认要求；相同零件不要重复出图。
输出 DWG、DXF、PDF 到我指定的目录。
```

模型更新：

```text
用 $auto-solidworks-drawing 按当前模型重新出图。
先确认装配体实际引用的零件路径和配置，更新孔位与尺寸，核对通过再替换旧图。
```

钣金成形图：

```text
用 $auto-solidworks-drawing 给这些钣金件出成形尺寸图。
不改变我的成形尺寸，材料与数量按本次提供的信息。
折弯展开由加工厂核算，不输出未经确认的展开下料图。
```

任务中应提供模型/装配体、模板、材料、数量、公差、加工要求及输出目录。先前项目的牌号、公差或厚度不会成为新项目默认设计参数。

## 运行附带工具

工具输入为助手从模型提取的二维参数，格式见 [Job 说明](references/job-spec.md)。原生导出需要实际进程号，不应照抄别人的 PID。

```powershell
python -X utf8 scripts/drawing_toolkit.py build job.json --dxf work/source.dxf --manifest work/manifest.json

python -X utf8 scripts/export_solidworks.py --pid 12345 --input work/source.dxf --dwg work/final.dwg --roundtrip work/native.dxf

python -X utf8 scripts/drawing_toolkit.py review work/source.dxf --manifest work/manifest.json --native work/native.dxf --report work/review.json

python -X utf8 scripts/drawing_toolkit.py render work/native.dxf --manifest work/manifest.json --native --pdf work/final.pdf --previews work/previews
```

`12345` 仅为占位示例，运行前必须替换。导出器默认不覆盖已有文件；授权更新工作区输出时可显式使用 `--overwrite`。父技能不在默认位置时，用 `--automation-scripts <父技能的scripts目录>` 指定。

`review` 发现顺序错误、尺寸改变或文字碰撞时返回非零退出码。只有检查通过并目视确认后，才将工作区结果复制到最终交付目录。临时文件、测试图和检查报告不混入制造交付。

## 测试

```powershell
python -X utf8 scripts/test_drawing_toolkit.py
```

无头测试覆盖孔/槽混合排序、重复定位列、错误基准、尺寸错排、尺寸值及公差被改动、零宽度单行文字处理。GitHub Actions 执行这些测试；托管 CI 不安装 SolidWorks，不能视为原生 CAD 测试。

初始开发另做过本机 SolidWorks 2024 原生导出回读：11 项尺寸的虚构测试件，以及 4 张实际图纸、54 项尺寸的排版检查。实际项目模型、加工图和本机凭据不包含在仓库。

## 文件结构

```text
SKILL.md                         助手入口与出图规则
agents/openai.yaml               Codex 显示与调用信息
assets/a2-template.json          参数化示例图框
references/                     参数格式、原生运行与钣金说明
scripts/drawing_toolkit.py       排版、检查、PDF/预览
scripts/export_solidworks.py     SolidWorks 2024 原生 DWG 导出
scripts/test_drawing_toolkit.py  无头回归测试
```

## 常见问题

**为什么用同一个基准而不拼成闭合尺寸链？**
从小到大指排版顺序，不是改变设计基准、补重复封闭尺寸或擅自引入累积公差。

**为什么 DWG 中 ModelSpace 为空？**
SolidWorks 导出可能把内容放到图纸布局。工具会检查含 DIMENSION 的实际布局，并根据外图框求整体平移后复核。

**为什么装配体中的零件还没更新？**
先核对 SolidWorks 进程、真实引用路径和配置，防止改到了副本或另一个实例；原件只读保存失败也必须先处理，不能把导出成功当作原件同步成功。

**为什么仍要检查引线？**
文字框不相交并不意味着引线不穿越孔、视图或其他尺寸。逐页预览和制造审图仍然必要。

## 相邻面投影与公差审查

出图规则现覆盖方管相邻面的孔壁投影、钣金三视图中孔槽在板厚方向的对应表达、对称尺寸与逐项公差范围，并增加模型空间导出检查。详见 [投影与公差审查](references/view-projection-review.md) 和 [SolidWorks 运行说明](references/solidworks-runtime.md)。

这些更新是助手的执行与验收规则：孔槽投影仍须从当前模型的真实几何推导，复杂遮挡使用原生视图；附带脚本并未新增任意三维模型的自动隐藏线识别功能。模型空间导出选项需由执行器显式配置，不能仅设置源 DXF 的 `$TILEMODE`。
