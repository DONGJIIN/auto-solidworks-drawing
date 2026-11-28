---
name: auto-solidworks-drawing
description: 按用户模板创建或更新 SolidWorks 机械工程图，适用于方管框架及钣金零件的直接尺寸标注、相邻面孔槽投影、尺寸排序、零件去重和 DWG/DXF/PDF 交付。
---

# 自动机械工程图

从用户当前模型生成完整、对齐且可复核的加工图。更新时重新读取当前几何，不复用旧尺寸或仅修改日期。本技能配合本机 `solidworks-automation` 及其工程图子技能执行三维读取/原生导出；先读取它们的能力边界。附带脚本处理参数化二维排版与检查，不是任意三维模型的自动识别器。

## 默认出图规则

- 优先沿用用户 DWG 模板。`assets/a2-template.json` 提供示例横式图框，在用户未指定其他格式且接受此模板时使用；不是所有项目的强制国标模板。
- 尺寸直接标在视图，不用孔槽坐标表替代。右下标题栏填名称、图号、材料、数量、实际比例、日期；设计/校核/批准不能代签。
- 同一基准、同一方向的孔与槽定位尺寸**合并去重后统一排序**，最小靠近视图，较大依次向外，间距一致。不能先排孔位45/95/145，再向外追加槽位20/57.5/132.5/170。
- 不同基准的槽宽、槽长等局部尺寸另选位置，不插入定位尺寸列。水平、竖直方向都检查，小尺寸在内、大尺寸在外。
- 排列成尺寸链的外观不等于增加闭合尺寸链；保留定位基准及原公差含义，不补重复封闭尺寸或擅自改成累积公差。
- GB/T 风格默认第一角：俯视在主视下方、左视在主视右侧；按同一投影基准对齐，不能独立拖放冒充对齐投影。
- 方管四面图、钣金三视图须表达相邻面上的孔槽对应投影，不能只加中心线或保留空白厚度矩形。遇到“孔位破视”等表述，按圈注需要绘制孔壁投影或真正剖视；详见 [投影与公差审查](references/view-projection-review.md)。
- 相同件只出一张，汇总数量。去重须比较孔径、位置、穿壁面、端部、手性和完整轮廓，不能仅按长度/孔数合并；镜像件不自动等同。
- 交付目录通常只留最终 DWG/DXF/PDF。清理只限用户明确指定目录和已授权旧版本；备份/证据放工作区，不清理原模型目录。

材料、公差、数量、厚度、连接/折弯方式及目录按当前任务指定。对称标注需核对实际对称性；板厚、管壁厚及逐项公差按本次要求表达，不能沿用旧项目的数值或遗漏约定。用户要求去掉白色纸张背景时，使用模型空间并保留图框与标题栏；其他交付仍按其要求组织。

## 执行流程

1. 确认模型绝对路径、配置及实际 SW 进程。多实例用 ROT 的 `SolidWorks_PID_<pid>`，不能盲用 GetActiveObject。核对装配体实际引用路径/配置；读取当前未保存修改，不用磁盘旧副本覆盖用户更新。
2. 保存本轮几何证据/快照：包络、全部孔槽、材料、配置。尺寸从模型计算，截图只作版式参考；按完整几何去重。
3. 先选主视方向并对齐视图，建立孔槽跨视图投影和穿壁关系，再布尺寸；按 [投影与公差审查](references/view-projection-review.md) 检查对称性、厚度和逐项公差。每个孔有规格/数量/位置，每个槽有形状/长宽/圆角/位置；半径引线须落在真实修剪圆弧上。
4. 同基准尺寸统一交给 `sorted_baselines()`。需要可控模板排版时用 `scripts/drawing_toolkit.py build`，它创建真 DIMENSION 实体；其他适合原生工程图的需求使用父技能工具。格式见 [job-spec.md](references/job-spec.md)。不要复制旧项目脚本里的固定尺寸、路径、实体编号或 exec 拼接。
5. 原生导出先读 [solidworks-runtime.md](references/solidworks-runtime.md)。`scripts/export_solidworks.py` 将本轮 DXF 导入工程图，导出真实 DWG 和回读 DXF，不改原三维模型、不关闭用户软件。
6. 用 review 比对源与回读的尺寸、公差、轮廓、排序和文字框；另逐页核对全部孔槽的相邻面投影，不把review自动通过当作隐藏线完整性证明。用 render 生成逐页 PDF/PNG，目视检查所有页的引线、短尺寸、Ø/R、标题栏与视图边界。零文字碰撞不等于零线条冲突。
7. PDF 的物理毫米须等于图幅，标题比例与实际视图一致。DWG 可多图框合并，PDF 每图框一页；不能把 A0/A2 全部缩成同尺寸后仍标1:1。验证通过才替换最终文件并核对复制哈希。失败保留旧交付；同一错误连续两次先诊断，不循环覆盖。

## 钣金与原件同步

只在用户要求时修改原件钣金特征，普通出图不隐含改模型。读 [sheet-metal.md](references/sheet-metal.md)。转换前后核对包络及全部孔槽，不能仅查外形。展开须有真实原生证据；若用户选“展开由加工厂核算”，交付成形图并注明，不把临时R/K计算的展开当下料图。

修改原件后，通过装配体组件 GetModelDoc2 核对同一路径/配置的各实例已更新；另一个实例的副本不能作为同步证据。保存失败先检查只读和锁，不能宣称已保存。

## 工具

```powershell
python <skill>/scripts/drawing_toolkit.py build job.json --dxf work/source.dxf --manifest work/manifest.json
python <skill>/scripts/export_solidworks.py --pid <实际进程> --input work/source.dxf --dwg work/final.dwg --roundtrip work/native.dxf
python <skill>/scripts/drawing_toolkit.py review work/source.dxf --manifest work/manifest.json --native work/native.dxf --report work/review.json
python <skill>/scripts/drawing_toolkit.py render work/native.dxf --manifest work/manifest.json --native --pdf work/final.pdf --previews work/previews
```

依赖 ezdxf、matplotlib；原生导出另需 pywin32、运行中的 SW、本机 solidworks-automation/scripts。此构建器覆盖毫米制、1:1 正投影、A2及更大示例图框、LINE/ARC/CIRCLE/矩形、直线/直径/半径尺寸。其他比例或复杂曲面走父技能原生路线，不把不支持几何简化成加工图。
