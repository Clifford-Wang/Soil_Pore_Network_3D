# Soil Pore Network 3D | 孔隙网络提取与多物理过程模拟

**模块入口：[Pore_Network/](Pore_Network/README.md)。** 按 Soil_LBM 发布结构组织：`Pore_Network/release/` 只放 EXE、配置及 BAT。验证材料仍在 `Validation/`。

面向三维 X-ray micro-CT 分割图像的 Windows 原生孔隙网络模型。提供孔隙网络提取、几何与拓扑表征、单相绝对渗透率、毛管排水、两相相对渗透率、网络扩散及溶质运移。公开发行文件为 EXE、配置及使用说明；不公开 C++/CUDA 求解源码。

## 最新：PNM v2（试验版，72 小时）

**[下载 SoilPoreNetworkCUDA_v2.exe](Pore_Network/release/SoilPoreNetworkCUDA_v2.exe)** · [v2 发布页](https://github.com/Clifford-Wang/Soil_Pore_Network_3D/releases/tag/pnm-v2-experimental-72h) · [v2 配置](Pore_Network/release/config_pnm_v2.txt) · [说明与验证范围](Pore_Network/PNM_V2.md)

新增分段孔喉串联阻力、喉道收缩比、第二种形状因子，以及**活塞式近似反向渗吸**。保留原有流动、排水、相对渗透率与溶质运移功能。角隅液膜、snap-off、协同孔体充填仍未实现，v2 不构成完整 pnflow 物理模型。

## 完整功能版（CUDA，推荐需要渗透率与输运计算的用户）

**[下载 SoilPoreNetworkCUDA.exe](Pore_Network/release/SoilPoreNetworkCUDA.exe)**（或 [GitHub Release](https://github.com/Clifford-Wang/Soil_Pore_Network_3D/releases/tag/native-cuda-72h)）

[完整功能版下载页：EXE、config_pnm.txt、run_pnm.bat](https://github.com/Clifford-Wang/Soil_Pore_Network_3D/releases/tag/native-cuda-72h)

完整版功能包括：

| 模块 | 核心计算 |
| --- | --- |
| 孔隙网络提取 | `watershed` 与 `maximal_sphere` 两种标记分区，可单独或同时运行 |
| 孔体几何 | 孔隙体积、质心、内切及等效半径、形状因子、表面积、主轴 |
| 喉道几何 | 喉道连接、截面面积及周长、形状因子、有效长度和方向 |
| 孔隙网络拓扑 | 配位数、连通簇、X/Y/Z 贯通性、末端孔、割点、环、瓶颈及路径指标 |
| 单相流 | 基于孔喉导流能力的网络压力求解与内禀渗透率（`K_abs_m2`） |
| 毛管排水 | Young–Laplace 入口压力、准静态气相侵入和饱和度–毛管压力关系 |
| 两相相对渗透率 | 孔隙网络水相/气相导流能力计算，输出 `kr_water`、`kr_air` |
| 扩散 | 网络管道扩散模型及有效扩散系数等指标 |
| 溶质运移 | 网络内溶质穿透过程及浓度响应 |

完整版采用原生 CUDA，Windows x64 上需要兼容 NVIDIA GPU。CUDA 主要用于入口压力计算，**不能将全部模块描述为 GPU 加速**。每个样品生成一个 XLSX 文件，其中几何、拓扑、排水、相对渗透率和运移结果分别保存在对应工作表中。

### 完整版配置

`config_pnm.txt` 设置输入、体素分辨率及功能选择：

- `extraction_method=both`：同时进行两种孔网提取。
- `direction=z`：流动/边界分析方向。
- `run_drainage=true`：启用排水及毛管压力相关计算。
- `run_relative_permeability=true`：配置中保留该开关，具体输出与排水计算的实现关系须参考发布版行为。
- `run_transport=true`：启用溶质运移。

注意：`run_drainage` 和 `run_transport` 在历史配置中默认关闭；**开启前需要自行确认输入网络、物理单位及边界参数**。单相渗透率计算在旧完整版中可能默认执行。

## 几何与拓扑专用版（CPU）

如果只需要可靠性边界更清晰的结构分析，可使用新编译的 CPU 专用版：

[下载 SoilPoreNetworkGeometry.exe（72 小时）](https://github.com/Clifford-Wang/Soil_Pore_Network_3D/releases/download/geometry-only-72h/SoilPoreNetworkGeometry.exe) · [几何版下载页](https://github.com/Clifford-Wang/Soil_Pore_Network_3D/releases/tag/geometry-only-72h)

几何版已在源码计算路径中移除渗透率、排水、相对渗透率、扩散和溶质计算，和完整版是**两个不同的 EXE**，不能仅通过修改配置文件将几何版变为完整版。

## 输入及运行

1. 下载所选版本的 EXE、TXT 配置文件和 BAT 脚本，并放到同一目录。
2. 把 `soil_sample_1.txt` 等分割后的三维二值数据放入 `input/`。
3. 修改 `nx`、`ny`、`nz`、`voxel_um`、`input_order` 和所需物理参数。默认 `0=孔隙`、`1=固相`，x 方向最快（`F` 顺序）。
4. 双击对应 BAT 脚本，在 `output/` 查看 XLSX。

## 验证结论与适用范围

[全部验证说明](VALIDATION.md) · [验证图与解析算例](Validation/README.md) · [TU Hamburg 真实 CT 几何核对](Validation/Public_Datasets.md)

已通过的检验包括几何体素守恒、孔体/喉道提取、连通性与方向贯通、理想圆管 Poiseuille 流、理想化排水和扩散/穿透单元测试等。**这些合成案例不能替代真实复杂 CT 的定量实验验证。**

目前没有充分证据证明复杂真实 CT 上的绝对渗透率、毛管压力曲线、相对渗透率及溶质运移均达到可接受的实验拟合精度。保留完整计算功能是为了研究与开发，不代表这些模块已完成全面验证。论文中不得把缺少独立对照的预测描述为已验证结果。

## 有效期与源码

两种 EXE 均采用首次运行起连续 **72 小时**的本地试用限制。公开仓库不提供独立源码。Windows 编译通过及合成测试通过不意味着在所有 NVIDIA GPU、全部真实 CT 样品上完成测试。
