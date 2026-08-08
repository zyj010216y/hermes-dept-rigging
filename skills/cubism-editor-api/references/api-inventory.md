# Cubism 外部 API 全清单（5.4 alpha1，2026-08 实测）

三重交叉验证：官方手册（编辑层）+ 官方函数清单页（基础层）+ 对运行中编辑器实测。

## 基础层（官方函数清单页 21 + jar 发现 2 = 23）

| 方法 | 文档 | cubism-mcp | cubism-mcp-full | 备注 |
|---|---|---|---|---|
| RegisterPlugin | ✓ | 内部 | 内部 | token 复用免弹窗 |
| GetIsApproval | ✓ | ✓ | ✓ | 读授权 |
| GetIsEditApproval | ✓ | 内部 | ✓ | 写授权 |
| GetAPIVersion | ✗(jar) | ✗ | ✓ | 实测返回 1.1.0 |
| GetCurrentModelUID | ✓ | ✓ | ✓ | 无模型报 InvalidModel |
| GetCurrentDocumentUID | ✓ | ✗ | ✓ | 无文档打开时挂起→必须超时 |
| GetDocuments | ✓ | ✓ | ✓ | 建模/物理/动画三类 |
| GetDocument | ✓ | ✓ | ✓ | 按 DocumentUID |
| GetCurrentEditMode | ✓ | ✓ | ✓ | Modeling/Physics/Animation/... |
| GetParameters | ✓ | ✓ | ✓ | 含 Keyform 列表 |
| GetParameterGroups | ✓ | ✓ | ✓ | |
| GetParameterValues | ✓ | ✓ | ✓ | Ids 可省=全部 |
| SetParameterValue(单数) | ✓(4.2遗留) | ✗ | ✗ | **5.4 alpha 返回 MethodNotFound** |
| SetParameterValues | ✓ | ✓ | ✓ | 临时缓冲 0.5s 丢弃 |
| ClearParameterValues | ✓ | ✓ | ✓ | |
| GetPhysicsInfo | ✓ | ✗ | ✓ | 无物理数据报 "Physics data is not available" |
| SetPhysicsInfo | ✗(jar) | ✗ | ✓ | 同上，方法存在 |
| SetGlobalVersion | ✓ | ✗ | ✓ | 返回 {} |
| SendCubismLog | ✓ | ✗ | ✓ | LogLevel+Message，实测写入 Editor 日志 |
| NotifyChangeEditMode | ✓(事件) | ✗ | ✓(轮询) | Event |
| NotifyMocFileExported | ✓(事件) | ✗ | ✓(轮询) | Event |
| NotifyMotionFileExported | ✓(事件) | ✗ | ✓(轮询) | Event |
| NotifyMotionSyncFileExported | ✓(事件) | ✗ | ✓(轮询) | Event |
| NotifyPhysicsFileExported | ✓(事件) | ✗ | ✓(轮询) | Event |

## 编辑层（官方 5.4 alpha1 手册 36，服务器全部实现）

公共：GetIsEditApproval / EditBegin(Silent?) / EditEnd(Cancel?) / EditSendLog(Message) /
EditSendProgress(Value) / NotifyUndoCancel(Enabled?, 事件)

键操作：AddParameterKey(ModelUID,ObjectId,ParameterId,KeyValue) /
DeleteParameterKey(...,ObjectId?,ParameterId?,Strict?,KeyValue?) /
MoveParameterKey(...,ObjectId?,ParameterId?,FromValue,ToValue,Strict?,ForceOverwrite?) /
GetParameterKeys(ModelUID,ObjectId,Parameters?) / GetObjectsByParameterKeys(ModelUID,ParameterId,KeyValue) →
响应 {Ids:[...]} / GetParameterStructure(ModelUID)

参数/组：AddParameter / EditParameter / DeleteParameter / AddParameterGroup /
EditParameterGroup / DeleteParameterGroup / MoveParameter(Id,GroupId,InsertIndex?) /
MoveParameterGroup(Id,InsertIndex)

选择：GetSelectedObjects(ModelUID) → 响应是**数组** /
AddSelectedObjects(ModelUID,Ids) — 需 EditBegin / ClearSelectedObjects(ModelUID) — 需 EditBegin

结构：GetPartStructure / GetDeformerStructure / GetObject(ModelUID,Id,Parameters?)

对象：DeleteObject / MoveObjectOnPartsPalette(Id,ParentId?,InsertId?,InsertIndex?) /
AddPart(Name?,Id?,DrawOrder?,Ids?,IsNested?) / EditPart / EditArtMesh / EditGlue /
AddRotationDeformer(Name?,Id?,ParentId?,TargetObjectIds?,Mode?) /
AddWarpDeformer(...,WarpDivH/V,BezierDivH/V,ConsiderChildKeyforms?,SnapCenter?) /
EditRotationDeformer / EditWarpDeformer

## keyform 实验数据（DefHead / C17Girl.cmo3）

- GetParameterKeys(DefHead) → ParamAngleX/Y/Z 各有键 [-30, 0, 30]
- GetObject @各键位 → Angle 全 6.0（键位查询返回当前状态，无键位差异）
- EditRotationDeformer {Parameters:[{AngleX:30}], Angle:8}（默认精确）→ **No keyform found**
- EditRotationDeformer {Parameters:[{AngleX:30},{AngleY:30},{AngleZ:30}], Angle:8} → 成功，键位落 8.0
- EditRotationDeformer {IsExactMatch:false, Parameters:[{AngleX:30}], Angle:8} → 成功
- EditRotationDeformer {Parameters:[]} → 成功（基础状态）
- DefEyeLidR@ParamEyeLOpen 连模糊匹配也失败 → 该变形器确实无此参数 keyform（眼睑由 ArtMesh 键驱动）
- 结论：keyform 由完整参数签名定义；写已有键可行，创建新键不可行（协议无 AddKeyform）

## 行为要点

- GetObject 响应双层嵌套：`{"Data":{"Data":{...},"Result":true,"Type":"RotationDeformer"}}`
- GetSelectedObjects 响应是裸数组 `["DefHead"]`
- 事件（Type=Event）会携带 Method 名，客户端按 Method 分发
- Version 字段：注册响应回 0.9.x，普通请求回 1.1.0，不影响调用
