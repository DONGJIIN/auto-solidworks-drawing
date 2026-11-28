# 二维排版 Job

几何由当前模型/已验证原生投影取得，不能从图片量取。顶层 {"sheets":[...]}，每页坐标是纸上毫米；构建器目前仅1:1。其他比例走父技能原生路线。

页字段：

- origin：合并文件中图框左下角，如四页 [0,0]/[624,0]/[0,-450]/[624,-450]。
- size：默认[594,420]。示例图框只用于A2或更大，其他模板重新提取或原生创建。
- title/number/material/quantity/scale/date：明确填写；scale必须1:1，date取用户当前日期，不用模板旧值。quantity为去重后的总数量。
- tolerance：明确非负对称线性公差，null表示不自动指定；不推断为0.02。
- entities：局部坐标。LINE(start/end)、ARC(center/radius/start_angle/end_angle，CCW)、CIRCLE(center/radius)、RECT(origin/size)；可选layer，轮廓默认OUTLINE，中心线CENTER。
- baselines：每组origin/axis(x或y)/side(below/above/left/right)/first_offset/spacing/points。点是真实孔/槽定位点；同基准同方向放一组，自动合并同坐标并从小到大排。不同基准不能强行混入一组。
- dimensions：linear(p1/p2/base/angle)，diameter或radius(center/radius/location)，可选text如4x<>。局部尺寸另选位置，R引线必须对应真实圆弧。
- notes：text/position，可选height。模板含技术要求标题与首条清除锐边，其余注释放在不重叠的位置。

先按同一投影基准排好视图再提交entities；排序器不修复视角。manifest记录图框、尺寸实体句柄、数值和有序组，review检查实际实体布置而不是只看JSON。

review --native 接受原生DWG导出的回读DXF，比较尺寸、公差及平移后的轮廓。render --native 用外图框求平移后逐页裁切，保留物理图幅。文字框是保守几何边界，可能需要目视处理字体误报；不能删掉实际加工尺寸来消除检查项。
