# Krita Python API 完整清单（5.3.3，krita.pyi 提取）

权威来源：`/Applications/krita.app/Contents/Frameworks/krita-python-libs/PyKrita/krita.pyi`
（SIP 6.10.0 生成，1088 行，覆盖全部类/方法签名。比 docs.krita.org 文档全。）

## 类表（46 类，按方法数排序）

| 类 | 方法+信号数 | 要点 |
|---|---|---|
| Document | 108 | save/saveAs/exportImage/scaleImage/rotateImage/shearImage/crop/resizeImage/flatten/clone/pixelData/projection/thumbnail；lock/unlock/tryBarrierLock/waitForDone；createNode + createColorizeMask/TransformMask/TransparencyMask/SelectionMask/FilterMask/FileLayer/VectorLayer/FillLayer/FilterLayer/CloneLayer/GroupLayer；动画：setFramesPerSecond/setPlayBackRange/setCurrentTime/importAnimation/fullClipRange；guides/annotation/audioTracks/autosave/setColorSpace |
| Node | 65 | 程序化绘制：paintLine/paintRectangle/paintEllipse/paintPolygon/paintPath（strokeStyle/fillStyle）；像素：pixelData/setPixelData/projectionPixelData/pixelDataAtTime；变换：move/rotateNode/scaleNode/shearNode/cropNode；层级：addChildNode/removeChildNode/setChildNodes/findChildNodes/childNodes/parentNode；mergeDown/duplicate/remove；setBlendingMode/setOpacity/alphaLocked/inheritAlpha/locked/colorLabel/collapsed；setLayerStyleFromAsl/layerStyleToAsl；hasKeyframeAtTime/animated/enableAnimation；uniqueId/index |
| GridConfig | 51 | 网格全部配置（cellSize/spacing/offset/angle/subdivision/颜色×3/线型×3/snap/visible/toXml/fromXml） |
| View | 50 | 画笔画刷：setBrushSize/paintingOpacity/paintingFlow/brushRotation/patternSize；颜色：setForeGroundColor/setBackGroundColor；eraserMode/globalAlphaLock/disablePressure；HDRExposure/HDRGamma；currentBrushPreset/currentGradient/currentPattern/currentBlendingMode；selectedNodes；flakeToImageTransform 等变换矩阵 |
| Krita | 37 | 单例：instance()/openDocument/createDocument/openWindow/windows/views/documents/activeDocument/activeWindow；action(name)/actions()（触发内置动作）；resources(type)/addProfile/profiles/filters/filter(name)/filterStrategies/colorModels/colorDepths；readSetting/writeSetting/getAppDataLocation；addExtension/addDockWidgetFactory/notifier()/icon/krita_i18n/krita_i18nc/fromVariant |
| AngleSelector | 34 | 角度控件（flip/flipAngle/closestCoterminalAngleInRange/setRange/setSnapAngle 等） |
| Selection | 32 | select/selectAll/grow/shrink/feather/border/erode/dilate/contract/smooth/invert；add/subtract/intersect/symmetricdifference/replace；copy/cut/paste/move/duplicate/clear/resize |
| Scratchpad | 29 | 草图面板：fillForeground/fillBackground/fillTransparent/fillLayer/fillDocument/fillGradient/fillPattern/loadScratchpadImage/copyScratchpadImageData/scale/pan |
| Palette | 29 | 色板：addGroup/removeGroup/groupNames/addEntry/entryByIndex/colorsCountTotal/slotCount/rowCount/columnCount/comment/save |
| KisCubicCurve | 28 | 曲线工具（画笔动态曲线）：addPoint/setPoint/value/floatTransfer/uint16Transfer/interpolateLinear/isIdentity |
| Shape | 25 | 矢量形状：toSvg/absoluteTransformation/setTransformation/setPosition/boundingBox/select/remove/setVisible/setZIndex（+GroupShape.children） |
| GuidesConfig | 22 | 参考线：setHorizontalGuides/setVerticalGuides/snap/locked/visible/toXml/fromXml/setLineType/setColor |
| ColorizeMask | 21 | 着色蒙版：keyStrokesColors/initializeKeyStrokeColors/removeKeyStroke/setKeyStrokePixelData/edgeDetection/cleanUpAmount/limitToDeviceBounds/updateMask |
| Canvas | 18 | 画布视图：setZoomLevel/zoomLevel/setRotation/rotation/pan/setMirror/wrapAroundMode/levelOfDetailMode |
| SliderSpinBox / DoubleSliderSpinBox | 17+17 | 滑杆控件 |
| FileDialog | 17 | 文件对话框（DialogType 枚举 Open/Import/Save） |
| ManagedColor | 16 | 色彩管理：setColorSpace/setColorProfile/components/componentsOrdered/fromQColor/colorForCanvas/toXML |
| Window | 14 | createAction(id,text,menuLocation)/addView/views/dockers/qwindow/activate/close |
| KisCubicCurvePoint | 13 | 曲线点 |
| Notifier | 12 | 全局信号：configurationChanged/windowCreated/windowIsBeingCreated/viewClosed/viewCreated/imageClosed/imageSaved/imageCreated/applicationClosing |
| Swatch | 12 | 色块：setColor/setName/setSpotColor/setId |
| Channel | 10 | 通道：pixelData/setPixelData/bounds/channelSize/visible |
| Filter | 9 | 滤镜：apply/startFilter/setConfiguration/configuration |
| VectorLayer | 9 | 矢量层：shapes/shapeAtPosition/shapesInRect/addShapesFromSvg/toSvg/createGroupShape/setAntialiased |
| Resource | 8 | 资源：image/name/filename/type |
| PaletteView / IntParseSpinBox / DoubleParseSpinBox | 8+8+8 | 色板视图/解析控件 |
| InfoObject | 7 | 键值配置（滤镜/导出参数载体）：property/setProperty/properties/setProperties |
| FileLayer | 6 | 文件层：path/setProperties/resetCache/scalingMethod/scalingFilter |
| PresetChooser | 5 | 预设选择器 |
| DockWidgetFactoryBase / FillLayer / TransformMask / Extension / GroupLayer / CloneLayer / FilterLayer / FilterMask / SelectionMask / TransparencyMask / Preset / GroupShape / DockWidgetFactory | 1-4 | 各子类/工厂 |

合计：786 方法+信号，顶层函数 qDebug。

## 图层 type() 字符串（Node.type / createNode 用）
'paintlayer' | 'grouplayer' | 'filelayer' | 'filllayer' | 'filterlayer' | 'clonelayer' |
'vectorlayer' | 'transparencymask' | 'filtermask' | 'selectionmask' | 'transformmask' |
'colorizemask'（节点类型按此字符串创建/识别）

## 色彩空间字符串（createDocument/setColorSpace）
colorModel: 'RGBA' | 'XYZA' | 'LABA' | 'CMYKA' | 'GRAY' | 'YCbCrA'
colorDepth: 'U8' | 'U16' | 'F16' | 'F32'

## 关键用法模式
```python
from krita import Krita
app = Krita.instance()  # 或全局 Application / Scripter
doc = app.openDocument("/path/file.kra")   # 或 createDocument(w,h,name,model,depth,profile,resolution)
node = doc.activeNode()
data = node.pixelData(x, y, w, h)          # QByteArray（BGRA 顺序注意）
node.setPixelData(new_bytes, x, y, w, h)
doc.save() / doc.exportImage(path, InfoObject())  # 导出需 InfoObject 配置
```

## 实测要点
- 插件入口：`__init__.py` 里 `Krita.instance().addExtension(MyExtension(Krita.instance()))`
- Extension 子类实现 `setup()`（初始化）和 `createActions(window)`（加菜单项，window.createAction）
- 像素字节序：pixelData 返回 QByteArray，通道序按文档色彩模型（BGRA 常见）；alpha 在
  channels-1 位（krita_live2d_prep/cleaning.py 的 extract_alpha/replace_alpha 是现成参考）
