# SolidWorks 2024 本机出图经验

执行 COM 前通过父技能 sw_api_lookup.py 查目标版本和实际进程；未封装接口不凭记忆猜参数。

- ROT 连接实际 SolidWorks_PID_<pid>，Dispatch 前 QueryInterface(IID_IDispatch)。进程号从本轮盘点取得。GetActiveObject 曾选到另一实例，只修改副本而装配体没更新。
- sw_connect.get_com_member 处理无参方法/属性兼容。核对路径与配置，失败时不能盲取 ActiveDoc。
- 读取修剪圆弧时，仅算端点角度可能选错270°大弧或把槽底半圆翻到上方。构造两个候选圆弧中点，用 IEdge.GetClosestPointOn 验证真实边，保留原半径。GetCurveParams2 的 SenseFlag 需要正确处理。
- 方管孔按内部圆柱轴、面包络判定实际穿壁面；同轴不等于四面都有孔。仅正旋转可用于合并，反射会误合镜像件。
- DXF 使用 GetImportFileData 的索引属性 ImportMethod('',1) 指定工程图导入。当前机通过 InvokeTypes 属性设置已验证；之后检查 GetType()==3，选择 Model 图纸。不能导成零件草图。
- 用户可能中途切换活动文档。每次 SaveAs 前 ActivateDoc3 激活本轮工程图并核对类型。对象正确但非活动文档时 DWG 导出曾返回错误1。
- Extension.SaveAs 使用当前版本0、静默1及 BYREF I4 错误/警告；空 ExportData 为 DISPATCH。DWG 必须原生导出，不能改后缀。
- 临时把 swDxfOutputFonts（2024枚举值1）设为1输出TrueType，在 finally 恢复；标准字体输出曾全部映成TXT并压缩字宽。
- 直径尺寸导入后可能重复 Ø：剥除显式前缀 Ø/Φ/⌀/%%c，保留数量及自动直径符号；**不要剥掉半径R**。回读检查文字与符号，不只核对数字。
- 原生 DXF 可能几何在 SW_Model_1、ModelSpace为空。选 DIMENSION 最多的布局，根据真实外图框估算整体平移后比较，不能把空模型空间当成功。
- 原生文字可能混合汉字和 DXF Unicode 转义，算边界前先解码；否则会把转义串长度当文字宽度误报。当前 ezdxf 对含空格、零宽度的简单单行 MTEXT 可能换行；工具在内存中按同字号单行 TEXT 解释这种特定注释。富文本、多行、旋转注释保留原语义并目视检查。
- 只关闭本轮新建工程图，不用 CloseAllDocuments 修复失败。不退出用户软件，不保存无关文档。
- 导出后核对源模型保存标志/几何指纹，中途有修改则刷新输入，不能用快照反向覆盖用户修改。

## 去掉DWG白色纸张背景（模型空间）

用户要求无限画布或去掉白色纸张背景时，先区分CAD图纸空间、应用背景颜色与PDF页面。CAD图框不是白纸背景，不应删除图框或放大到无穷。

本机SW2024从安装的swconst互操作程序集核实过：Toggle `swDxfAllSheetsToPaperSpace=456`、`swDxfExportAllSheetsToPaperSpace=484`，Integer `swDxfMultiSheetOption=253`；`swDxfActiveSheetOnly=0`。本次单个合并Model图纸导出时，临时将两项Toggle设False、253设0，在finally恢复原设置。其他版本先查枚举；多张原生图纸不能盲用“仅活动页”导致漏页，应按实际交付组织导出。

不能只在源DXF设置`$TILEMODE=1`便宣布DWG已改模型空间；原生导出还会受SW导出偏好影响。回读原生导出的DXF，核对`$TILEMODE==1`、ModelSpace有本轮实际几何和全部尺寸，且未将主体留在图纸布局。一般图纸空间交付仍允许按DIMENSION最多的布局复核；用户明确要求模型空间时，主体留在布局即不满足要求。PDF仍按真实图幅分页。

COM setter返回值不能一概作为布尔成功标志：某些调用返回None/False但设置有变化。保存原值、设置后用getter回读确认目标值，失败即诊断，并保证finally恢复。附带export_solidworks.py不会自动配置这些模型空间选项，需由本轮执行器显式处理。
