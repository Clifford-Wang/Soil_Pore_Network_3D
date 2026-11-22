# Pore-network model | 数值验证

本页保留已通过的三维二值孔隙图像提取、孔体—喉道几何和网络连通性检验，以及已知解析解的理想化数值单元测试。理想化数值测试不构成真实复杂 CT 孔隙结构水力学或溶质运移预测的定量验证。

## 1. Image-based extraction and geometry

采用由两个孔腔及一条狭窄通道构成的 **11 × 5 × 5** 体素模型，总体积 275 体素，其中孔隙为 59 体素。两种提取方法均保留全部孔隙体积，并得到 3 个孔体、2 条连接喉道及 1 个连通簇。孔隙结构仅沿 X 方向贯通，因此 Y 和 Z 方向的贯通孔数及网络通量均为零。

![Binary pore partition with two extraction methods](partition_reference.png)

| Check | Reference | Numerical result |
|:--|--:|--:|
| Pore-volume conservation | 59 voxel³ | 59 voxel³ |
| Porosity | 59/275 = 0.214545 | 0.214545 |
| Pore / throat count | 3 / 2 | 3 / 2 (both methods) |
| Spanning directions | X only | X only |
| Squared Euclidean distance, centre of fully porous 3³ cube | 4 voxel² | 4 voxel² |
| One-voxel channel section shape factor | 1/16 = 0.0625 | 0.0625 |

对四种矩形喉道截面（1 × 1、1 × 3、3 × 3、3 × 5 体素），截面形状因子按 **G = A/P²** 计算。两种提取方法的测量值均与矩形解析值一致，最大绝对偏差为 **4.16 × 10⁻¹⁷**。这里验证的是与孔隙中心连线正交、以半体素网格采样的截面面积与周长计算，不代表任意不规则喉道的形状因子不存在体素化误差。

## 2. Flow, drainage and transport

流动采用两个等半径圆柱喉道串联的三孔网络（总长 1 mm、半径 10 μm、水动力黏度 0.001 Pa s）。在 20–100 Pa 的压差范围内，计算流量与 Hagen–Poiseuille 解一致，最大相对误差 **1.29 × 10⁻¹⁶**；中间节点压力为施加压差的一半，且进出口流量守恒。

排水算例从高坐标端进入，设置不同的入口孔体及喉道半径。理论空气进入阈值依次为 **3.6、4.8、14.4 kPa**。数值饱和度在相应阈值处依次从 1.0 降至 0.8、0.4 和 0.0；未满足进入压力的喉道不发生侵入。完全饱水和完全侵入的相对渗透率端点也通过检查。

有效扩散系数采用两段串联圆柱扩散通道，给定自由扩散系数 1 × 10⁻⁹ m² s⁻¹。解析有效扩散系数为 **3.14159265359 × 10⁻¹¹ m² s⁻¹**，网络计算值与之一致，相对误差 **4.11 × 10⁻¹⁶**。

溶质运移采用无弥散、无反应的单一混合孔体穿透算例，并与指数响应解析解比较。数值穿透曲线的 RMSE 为 **4.90 × 10⁻⁴**，最大绝对偏差 **7.23 × 10⁻⁴**。该检验覆盖所采用的迎风对流离散，不代表已经验证任意三维弥散或反应动力学。

![Analytical references for flow, shape factor, drainage and breakthrough](analytical_reference_cases.png)

| Quantitative test | Error metric | Result |
|:--|:--|--:|
| Cylindrical Poiseuille flow | Maximum relative error | 1.29 × 10⁻¹⁶ |
| Rectangular cross-section shape factor | Maximum absolute error | 4.16 × 10⁻¹⁷ |
| Serial-tube effective diffusion | Relative error | 4.11 × 10⁻¹⁶ |
| Pure-advection breakthrough | RMSE (C/Cin) | 4.90 × 10⁻⁴ |
| Pure-advection breakthrough | Maximum absolute error (C/Cin) | 7.23 × 10⁻⁴ |

## 3. 真实 CT 几何与连通性验证

使用 TU Hamburg 三相砂样 CT 的配准分割图像：共 **869,855 个孔隙体素**，两种提取算法均完整保留。原始二值图像与两种孔网的连通分量数均为 **2**，且 X/Y/Z 三方向的贯通状态一致。数据来源及逐项复核结果见[公开 CT 数据几何验证](Public_Datasets.md)，原始统计见 [`real_ct_geometry.csv`](real_ct_geometry.csv)。

## 4. 结果适用范围

通过的检验限于三维孔隙几何、六邻域连通性、方向贯通判定和理想化解析算例。复杂真实 CT 结构的绝对渗透率未获得满足要求的定量一致性，真实 CT 的毛管压力曲线、相对渗透率和溶质运移也缺乏独立定量验证，因此这些结果**不列入当前有效验证成果**。

旧版 Windows CUDA 可执行文件包含历史求解模块，尚未完成代码级剔除和重新编译；不能将本次资料清理理解为二进制程序已同步移除上述功能。真实 GPU 性能及 72 小时试用期到期行为仍需独立检查。
