# Soil Pore Network 3D | 三维孔隙网络几何与拓扑分析

面向分割后的三维 X-ray micro-CT 孔隙图像，提取孔体、喉道与孔隙网络拓扑参数。公开发行版本仅提供 Windows EXE、配置文件与说明，不提供独立的求解源码。

## 下载：几何与拓扑专用版（推荐）

**[下载 SoilPoreNetworkGeometry.exe](https://github.com/Clifford-Wang/Soil_Pore_Network_3D/releases/download/geometry-only-72h/SoilPoreNetworkGeometry.exe)**

[完整发布页面（包含配置与启动脚本）](https://github.com/Clifford-Wang/Soil_Pore_Network_3D/releases/tag/geometry-only-72h)

| 文件 | 用途 |
| --- | --- |
| `SoilPoreNetworkGeometry.exe` | Windows x64 原生 C++ 主程序 |
| `config_pnm_geometry.txt` | 修改网格尺寸、体素分辨率、输入输出路径和提取方式 |
| `run_pnm_geometry.bat` | Windows 一键启动脚本 |

**运行条件：** Windows x64，几何与拓扑程序使用 CPU，**不需要 NVIDIA GPU**。从首次运行开始连续 72 小时的本地试用期限。

## 提取方法与输出

提供两种独立编写的孔体划分方式：距离变换标记分区（`watershed`）与最大内切球标记分区（`maximal_sphere`）；可以分别运行或同时运行（`both`）。

- 孔体几何：体积、质心、最大内切半径、等效半径、孔–固表面积、形状因子、主轴、包围盒。
- 喉道几何：孔体连接关系、接触面积与周长、正交截面面积与周长、截面形状因子、喉道长度与方向。
- 图拓扑：配位数、连通簇、三方向贯通状态、末端与孤立孔体、桥、割点、网络环及几何最短路径、关键瓶颈。

每个样品生成一个 XLSX。主要工作表包括 `Pores_W/M`、`Throats_W/M`、`PoreGraph_W/M`、`Clusters_W/M`、`DegreeHist_W/M`、`Directions_W/M`、`Indicators_W/M`、`RadiusHist_W/M`、`Summary_W/M`、`Checks_W/M` 和 `Definitions`。

`W` 为 watershed 标记分区，`M` 为最大球标记分区。两种算法不保证与第三方库逐孔一致。

**验证范围限制：** 新版本在可执行计算路径与输出中去除了真实复杂 CT 孔隙结构尚未完成定量验证的绝对渗透率、毛管排水、相对渗透率、扩散与溶质运移预测。旧版 `SoilPoreNetworkCUDA.exe` 属于历史发行版本，仍可能包含这些未经充分验证的模块，**不推荐将其结果作为正式定量证据**。

## 使用方法

1. 从上述 **geometry-only-72h** 发布页下载 EXE、TXT 和 BAT，放在同一目录。
2. 在 `input/` 放入分割后的 `soil_sample_1.txt` 等三维二值图像。默认 `0=孔隙`，`1=固相`，TXT 使用 x 最快顺序（`input_order=F`）。
3. 修改 `config_pnm_geometry.txt` 的 `nx`、`ny`、`nz`、`voxel_um`，按需要调整 `extraction_method`。
4. 运行 `run_pnm_geometry.bat`，在 `output/<sample>.xlsx` 查看结果。

## 已完成的验证

本次 Windows 构建通过原有数值参考测试，并使用 11 × 5 × 5 的合成图像进行独立 EXE 测试。57 个孔隙体素被两种算法完整保留，XLSX 包含几何与拓扑表，没有输出渗透率、排水、相对渗透率与溶质预测表。

既有验证还包括 TU Hamburg 公开砂样 CT 的孔隙体素守恒、连通分量和 X/Y/Z 贯通状态。详见 [几何与拓扑验证](VALIDATION.md) 与 [公开 CT 数据验证](Validation/Public_Datasets.md)。

这些检验不能证明全部真实土壤 CT 图像中的所有形态指标均无误差。孔面六邻域离散及喉道截面采样均受分辨率影响，进行科学分析时需报告体素尺度与算法参数。

## 历史版本

[旧版 Native CUDA 发行页](https://github.com/Clifford-Wang/Soil_Pore_Network_3D/releases/tag/native-cuda-72h) 仅作历史追溯；本页推荐使用已移除未验证水力与溶质计算的新版 `SoilPoreNetworkGeometry.exe`。

源码不在公开发布包中。本地 72 小时限制并非在线授权，不保证无法绕过。
