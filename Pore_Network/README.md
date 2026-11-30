# Pore Network | 三维孔隙网络模型

该模块采用与 `Soil_LBM` 相同的发布目录：`release/` 存放 Windows EXE、配置文件和 BAT；说明文档及数值验证单独保存。

## 新功能 v2（试验版）

[下载 PNM v2 Windows EXE](release/SoilPoreNetworkCUDA_v2.exe) · [配置](release/config_pnm_v2.txt) · [BAT](release/run_pnm_v2.bat) · [v2 物理机制和验证范围](PNM_V2.md)

v2 新增可选孔体–喉道–孔体三段水力阻力、两种截面形状因子、孔喉收缩比以及**活塞式近似**排水后反向渗吸；保留完整功能版的单相渗透率、一次排水、相对渗透率、扩散与溶质功能。**尚未实现**角隅液膜、snap-off 和协同孔体充填，也未通过真实 CT 渗吸曲线的独立定量验证。原版 EXE 继续保留。

## 完整功能版

[下载完整功能 EXE（72 小时试用）](release/SoilPoreNetworkCUDA.exe) · [GitHub Release](https://github.com/Clifford-Wang/Soil_Pore_Network_3D/releases/tag/native-cuda-72h)

```text
Pore_Network/
├── README.md
└── release/
    ├── SoilPoreNetworkCUDA.exe
    ├── config_pnm.txt
    └── run_pnm.bat
```

完整功能版保留两种孔网提取、孔体和喉道几何、网络拓扑、单相绝对渗透率、排水及毛管压力、相对渗透率、有效扩散和溶质运移。绝对渗透率、两相及输运功能在复杂 CT 上仍缺少充分的独立定量验证，**不应将功能存在解释为通过验证**。

## 使用

将三份发行文件放在同一目录，`input/` 放置 `soil_sample_1.txt` 等二值图像，修改 `config_pnm.txt` 中网格尺寸、体素尺度和物理参数，然后运行 `run_pnm.bat`。程序在 `output/` 输出每个样品的 XLSX。数据默认 `0=孔隙`、`1=固体`，x 方向最快。

**验证**：[数值验证与局限](../VALIDATION.md) · [参考图及案例](../Validation/README.md)。

## v2 新功能

分段孔喉导流阻力、附加结构指标和试验性反向渗吸正在 `feature-pnm-physics-v2` 私有开发分支上构建。该版本尚未完成 Windows CUDA 构建和独立 CT 定量验证，因此不替代本目录当前 EXE。角隅液膜、snap-off、协同充填尚未完成。
