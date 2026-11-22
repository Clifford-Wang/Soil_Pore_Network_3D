# Pore-network model | 数值验证

本页对三维二值孔隙图像提取、孔体—喉道几何、孔网连通性、单相流动、准静态排水及溶质运移进行独立参考算例检验。验证对象为当前独立编写的图像提取和网络求解程序，不使用第三方孔网提取程序或其输出格式。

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

## 3. Public CT benchmarks

已使用两组公开三维数据开展真实几何验证：TU Hamburg 砂样三相 CT 的 **869,855 个孔隙体素**均被两种孔网提取算法完整保留；原始图像与两种孔网的连通分量数（**2**）以及 X/Y/Z 贯通状态完全一致。

另以 Zenodo 提供的五组 **150³** 中心子域和独立 TRT-LBM 渗透率作为对照，完成 **14 个方向**的定量模型间对比。Watershed 方法的绝对相对误差中位数为 **23.9%**，最大球法为 **73.8%**，其中高孔隙率样本仍存在明显偏差。该结果不能表述为所有材料的绝对渗透率均已通过验证。

![Independent LBM benchmark for real CT pore networks](poreconn_lbm_comparison.png)

数据来源、样本参数、逐方向偏差与复核表见 **[公开 CT 数据验证](Public_Datasets.md)**。

## 4. Verification scope

上述算例验证了已知几何上的离散定义与网络方程求解，以及非贯通方向不产生虚假流量的边界判定。合成参考测试已经在 C++ 主机端通过；最新 Windows CUDA 构建记录见 [Actions](https://github.com/Clifford-Wang/Soil_Pore_Network_3D/actions)。

真实砂样 CT 的几何与连通性已按公开标签完成核对；渗透率已与独立的 LBM 数值结果比较，但尚未满足跨全部样本的一致精度要求。与**实测**渗透率、毛管压力—饱和度曲线、相对渗透率及溶质突破曲线的直接比较仍需补充。真实 GPU 的运行性能、72 小时到期行为和复杂喉道斜截面精度需要另行检验。
