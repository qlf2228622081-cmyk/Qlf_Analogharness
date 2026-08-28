# Stage3 11 条 fresh L6：raw PEX 寄生电容边表（回答版 v2）

生成日期：2026-08-15  
source commit：18c06298da3431ae5a3287c86e20fe66c8c808cd  
source run：stage3_full_regression_20260813_v1

## 这次回答的重点

上一版只核对了证据完整性，没有给出寄生建模所需的逐条 node-edge 数据，因此不满足“数据更精细”的要求。本版直接从 11 个 fresh run 的 *_extracted.raw.spice 读取全部寄生电容，展开为可复制、可解析的网表式边表。

统一格式：

~~~text
cap_id node_1 node_2 capacitance_fF
~~~

第四列统一为 fF，并保留 f 后缀。例如：

~~~text
C1 vout net043 0.12f
C2 vdda gnda 33.4f
~~~

每行可直接解释为寄生图中的一条无向电容边：

~~~text
node_1 <--- capacitance_fF ---> node_2
~~~

## 数据集总览

- 设计数：11
- raw PEX 电容记录数：1360
- 正值电容边：1196
- 零值记录：164
- 电阻寄生记录：0（这些 raw PEX netlist 当前只列出电容寄生）
- 所有设计：cand_0001
- 所有设计：closure_level=L6_post_layout_pvt
- 所有设计：DRC 0、connectivity LVS yes、pre/post PVT 3/3

零值记录来自原始 Magic PEX 输出。本版保留它们以维持 raw edge identity；构建加权图时通常应过滤 capacitance_fF == 0 的边。

| design_id | 节点数 | 全部 C 记录 | 正值边 | 零值记录 | 总电容 fF |
|---|---:|---:|---:|---:|---:|
| alfio_raffc_pin_3 | 18 | 130 | 111 | 19 | 99.323080 |
| hoilee_affc_pin_3 | 21 | 156 | 131 | 25 | 272.484690 |
| leung_dfcfc1_pin_3 | 19 | 142 | 121 | 21 | 1351.171550 |
| leung_dfcfc2_pin_3 | 19 | 106 | 101 | 5 | 513.117190 |
| leung_nmcnr_pin_3 | 18 | 118 | 106 | 12 | 274.778410 |
| peng_acbc_pin_3 | 19 | 127 | 112 | 15 | 251.969470 |
| qu2017_azc_pin_3 | 21 | 124 | 101 | 23 | 162.417580 |
| ramos_pfc_pin_3 | 18 | 114 | 101 | 13 | 1758.084400 |
| sau_cfcc_pin_3 | 18 | 99 | 92 | 7 | 227.912730 |
| tan_clia_pin_3 | 18 | 130 | 116 | 14 | 134.280590 |
| yan_az_pin_3 | 18 | 114 | 104 | 10 | 135.359900 |

说明：表中的“总电容”是逐条边值相加，每条耦合电容只计一次；按节点汇总时同一条边会同时计入两个端点，因此节点电容之和通常约为这里的两倍。

## 单位归一化审计

原始 netlist 大多数值使用 f，另有 7 条使用 p。本版统一换算为 fF：

| design_id | cap_id | 原始值 | 本版值 |
|---|---|---:|---:|
| leung_dfcfc1_pin_3 | C79 | 0.23965p | 239.65f |
| leung_dfcfc1_pin_3 | C127 | 0.22013p | 220.13f |
| leung_dfcfc1_pin_3 | C141 | 0.27218p | 272.18f |
| ramos_pfc_pin_3 | C35 | 0.1917p | 191.7f |
| ramos_pfc_pin_3 | C102 | 0.23711p | 237.11f |
| ramos_pfc_pin_3 | C112 | 0.11694p | 116.94f |
| ramos_pfc_pin_3 | C113 | 0.29336p | 293.36f |

## 11 条设计的完整寄生电容边表

### 1. alfio_raffc_pin_3

- candidate：cand_0001
- raw PEX：generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/alfio_raffc_pin_3/cand_0001/layout/alfio_raffc_pin_3_extracted.raw.spice
- raw PEX SHA256：90290965a98b824e8239dce195fe6e09d8097edebfbd0076cf0420f237472cea
- 节点数：18
- 电容记录：130（正值 111，零值 19）
- 总电容：99.323080 fF

~~~text
cap_id node_1 node_2 capacitance_fF
C0 net043 DM_2 0.2232f
C1 net1 vinn 0.15896f
C2 vdda net050 1.3789f
C3 DM_1 net050 0.00125f
C4 net043 net54 0.47941f
C5 net56 vdda 0.01914f
C6 DM_1 net56 0.17944f
C7 net050 net063 0.17188f
C8 vdda VOUTN 7.40578f
C9 DM_1 VOUTN 0f
C10 vinp net050 0.01524f
C11 net013 net043 0.23676f
C12 VOUTN net063 0.00631f
C13 vdda DM_2 0.10779f
C14 vinp VOUTN 0.01724f
C15 DM_1 DM_2 0f
C16 VB4 net043 0.33187f
C17 net043 VB3 0.48075f
C18 DM_2 net063 0.02777f
C19 vdda net54 0.05059f
C20 vinp DM_2 0f
C21 net54 net063 0f
C22 net013 vdda 0.4563f
C23 DM_1 net013 0f
C24 net56 net050 0f
C25 net013 net063 0.06935f
C26 VB4 vdda 0.53998f
C27 vdda VB3 0.31051f
C28 DM_1 VB4 0.00543f
C29 net013 vinp 0.00367f
C30 DM_1 VB3 0.26929f
C31 VOUTN net050 0.69733f
C32 VB3 net063 0.49346f
C33 VB4 net063 0.95347f
C34 VB4 vinp 0.00255f
C35 net050 DM_2 0.19688f
C36 net56 DM_2 0.00893f
C37 VOUTN DM_2 0.16268f
C38 net54 net050 0f
C39 net56 net54 0.03959f
C40 net013 net050 0.26717f
C41 net1 net31 0.21227f
C42 net54 DM_2 0.13148f
C43 net013 VOUTN 0.06844f
C44 VB4 net050 0.04939f
C45 net050 VB3 0.14685f
C46 net56 VB4 0.22333f
C47 net56 VB3 1.05867f
C48 VB4 VOUTN 0.06006f
C49 VOUTN VB3 0.08693f
C50 net013 DM_2 0.01481f
C51 VB4 DM_2 0.89745f
C52 DM_2 VB3 0.66451f
C53 VB4 net54 0.87045f
C54 net54 VB3 1.13315f
C55 net1 net043 0.00784f
C56 net013 VB4 0.52368f
C57 net013 VB3 0.18485f
C58 VB4 VB3 0.61367f
C59 net31 vinn 0.17278f
C60 net1 vdda 2.13782f
C61 DM_1 net1 0.18535f
C62 net1 net063 0f
C63 net1 vinp 0.00326f
C64 net043 vout 0.18558f
C65 net043 vinn 0f
C66 vdda vout 0.09503f
C67 DM_1 vout 0.00825f
C68 net1 net050 0.0411f
C69 net56 net1 0f
C70 net1 VOUTN 0.15107f
C71 net1 DM_2 0.04575f
C72 vdda vinn 0.01126f
C73 DM_1 vinn 0f
C74 net1 net54 0f
C75 vinn net063 0f
C76 vinp vinn 0f
C77 net013 net1 0.05294f
C78 net050 vout 0.12547f
C79 VOUTN vout 0f
C80 VB4 net1 0.25484f
C81 net1 VB3 0.13092f
C82 DM_2 vout 0.00155f
C83 vinn net050 0f
C84 vinn VOUTN 0.04856f
C85 net013 vout 0f
C86 vinn DM_2 0.08559f
C87 net043 net31 0f
C88 VB4 vout 0.04384f
C89 vout VB3 0.00351f
C90 vinn net54 0f
C91 net31 vdda 0.49962f
C92 VB4 vinn 0.00125f
C93 vinn VB3 0.00246f
C94 net31 net063 0.07558f
C95 net31 vinp 0.18546f
C96 net043 vdda 0.21035f
C97 DM_1 net043 0.05284f
C98 net31 net050 0.07137f
C99 net043 net063 0.01413f
C100 net31 VOUTN 0.29348f
C101 net31 DM_2 0.06558f
C102 DM_1 vdda 0.2172f
C103 vdda net063 0.06836f
C104 vdda vinp 0.01252f
C105 net013 net31 0.00179f
C106 net043 net050 0.19663f
C107 net1 vout 0.0011f
C108 vinp net063 0.09206f
C109 net56 net043 0.02085f
C110 VB4 net31 0.00977f
C111 net31 VB3 0.00293f
C112 net043 VOUTN 0.01276f
C113 vinp gnda 0.10741f
C114 vinn gnda 0.07716f
C115 net1 gnda 0.8388f
C116 net050 gnda 0.96937f
C117 VOUTN gnda 2.82832f
C118 vout gnda 0.34168f
C119 net013 gnda 1.02505f
C120 DM_1 gnda 0.60298f
C121 net56 gnda 0.43621f
C122 net043 gnda 3.7837f
C123 VB3 gnda 3.52644f
C124 net063 gnda 1.50251f
C125 DM_2 gnda 1.2608f
C126 net54 gnda 0.80653f
C127 VB4 gnda 17.5575f
C128 net31 gnda 1.63596f
C129 vdda gnda 33.4134f
~~~

### 2. hoilee_affc_pin_3

- candidate：cand_0001
- raw PEX：generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/hoilee_affc_pin_3/cand_0001/layout/hoilee_affc_pin_3_extracted.raw.spice
- raw PEX SHA256：67e90e8d6f8306029bb6e32321df4a4789fb6a4ed03e8dd3ea8a0f512ef6186d
- 节点数：21
- 电容记录：156（正值 131，零值 25）
- 总电容：272.484690 fF

~~~text
cap_id node_1 node_2 capacitance_fF
C0 net3 DM_2 0.00649f
C1 VB3 net050 1.8311f
C2 net56 VB4 1.13928f
C3 net050 net56 0.03992f
C4 DM_2 net013 0.17517f
C5 DM_2 net063 0.48955f
C6 DM_1 net1 0f
C7 net31 VB4 0f
C8 net54 vdda 0.06497f
C9 net050 net31 0f
C10 vdda VB4 1.51347f
C11 net050 vdda 4.32184f
C12 net54 net3 0f
C13 VB3 net049 0.76828f
C14 net3 VB4 1.32347f
C15 DM_1 vout 0.00127f
C16 net54 net063 0.05286f
C17 net3 net050 0f
C18 net56 net049 0.12528f
C19 VB3 net56 4.02672f
C20 DM_2 net043 0.02958f
C21 VB4 net013 0.33347f
C22 net063 VB4 2.60833f
C23 net050 net013 0.25636f
C24 net050 net063 0.96568f
C25 net049 net31 0f
C26 VB3 net31 0.01714f
C27 vdda net049 0.38176f
C28 DM_2 VOUTN 0.8776f
C29 VB3 vdda 1.05993f
C30 net56 vdda 0.03918f
C31 net049 vinn 0f
C32 VB3 vinn 0.04234f
C33 net3 net049 0.14646f
C34 net3 VB3 1.0396f
C35 net043 VB4 0.00397f
C36 vdda net31 0.98432f
C37 net3 net56 0f
C38 net049 net013 0.35043f
C39 net050 net043 0.49776f
C40 net049 net063 0f
C41 VB3 net013 0.40304f
C42 VB3 net063 4.48383f
C43 net31 vinn 1.56351f
C44 net56 net063 0.06462f
C45 VB4 VOUTN 0.09927f
C46 vdda vinn 0.0904f
C47 net050 VOUTN 1.32803f
C48 net3 vdda 0.0606f
C49 net31 net013 0.6645f
C50 net31 net063 0.30785f
C51 vdda net013 12.838f
C52 vdda net063 0.11293f
C53 net049 net043 0.2804f
C54 net2 DM_2 0.33351f
C55 VB3 net043 0.81902f
C56 net013 vinn 0.08092f
C57 net56 net043 0f
C58 net3 net063 0f
C59 net049 VOUTN 0.02415f
C60 net063 net013 0.00225f
C61 VB3 VOUTN 1.12325f
C62 net56 VOUTN 0f
C63 vdda net043 0.39717f
C64 net54 net2 0f
C65 net31 VOUTN 0.00205f
C66 net2 VB4 0.00143f
C67 net2 net050 0.57047f
C68 net3 net043 0.03226f
C69 DM_2 net1 0.00689f
C70 vdda VOUTN 4.13008f
C71 net043 net013 0f
C72 DM_2 DM_1 0.02532f
C73 net3 VOUTN 0f
C74 DM_2 vout 0.02092f
C75 net013 VOUTN 0.3012f
C76 net063 VOUTN 0.00223f
C77 net54 net1 0f
C78 net2 net049 0.03884f
C79 VB3 net2 0.32309f
C80 net1 VB4 1.55164f
C81 net050 net1 0.1758f
C82 DM_1 VB4 0.01267f
C83 DM_1 net050 0.12866f
C84 net2 net31 0.0013f
C85 net043 VOUTN 0.0327f
C86 net2 vdda 4.35608f
C87 vout VB4 0.34172f
C88 net050 vout 0.32121f
C89 net2 vinn 0f
C90 net3 net2 0.17438f
C91 net049 net1 0f
C92 VB3 net1 1.15671f
C93 net56 net1 0.03233f
C94 net2 net013 0.21008f
C95 VB3 DM_1 1.78028f
C96 DM_1 net56 0.84622f
C97 vout net049 0.28696f
C98 VB3 vout 0.14121f
C99 vdda net1 0.02645f
C100 DM_1 net31 0f
C101 vout net56 0.02303f
C102 DM_1 vdda 0.35573f
C103 net2 net043 0.30854f
C104 net1 net063 0.04219f
C105 vout vdda 0.34221f
C106 net2 VOUTN 0.0207f
C107 DM_1 net013 0.32109f
C108 DM_1 net063 0.08268f
C109 net3 vout 0f
C110 net31 vinp 1.56441f
C111 vout net013 0.04332f
C112 vout net063 0f
C113 vdda vinp 0f
C114 net013 vinp 0.00349f
C115 net063 vinp 0.31604f
C116 vout net043 0f
C117 DM_1 VOUTN 0.08077f
C118 net54 DM_2 0.05617f
C119 DM_2 VB4 2.99784f
C120 DM_2 net050 0.05306f
C121 vout VOUTN 0.04849f
C122 net54 VB4 2.74677f
C123 net54 net050 0f
C124 DM_2 net049 0.05016f
C125 net050 VB4 0.21442f
C126 VB3 DM_2 4.26636f
C127 DM_2 net56 0.04111f
C128 DM_2 net31 0.3076f
C129 net2 vout 0f
C130 DM_2 vdda 0.35054f
C131 net54 VB3 3.74873f
C132 net049 VB4 0.19162f
C133 DM_2 vinn 0.31501f
C134 net050 net049 0.02428f
C135 VB3 VB4 1.87764f
C136 vinp gnda 0.65365f
C137 vinn gnda 0.45325f
C138 net013 gnda 3.04545f
C139 VOUTN gnda 1.19885f
C140 DM_1 gnda 0.7906f
C141 net043 gnda 4.15196f
C142 net050 gnda 2.32777f
C143 vout gnda 0.58905f
C144 net2 gnda 1.21214f
C145 net049 gnda 2.70123f
C146 net56 gnda 1.75274f
C147 net1 gnda 1.64996f
C148 net3 gnda 1.80371f
C149 net54 gnda 1.57044f
C150 VB3 gnda 19.1025f
C151 DM_2 gnda 6.03059f
C152 net063 gnda 6.45136f
C153 VB4 gnda 61.45211f
C154 net31 gnda 6.03862f
C155 vdda gnda 61.0927f
~~~

### 3. leung_dfcfc1_pin_3

- candidate：cand_0001
- raw PEX：generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/leung_dfcfc1_pin_3/cand_0001/layout/leung_dfcfc1_pin_3_extracted.raw.spice
- raw PEX SHA256：bc895472b5e945d5be0772a34cf195a1222f28f58e0c780cc1b1daef67e09b87
- 节点数：19
- 电容记录：142（正值 121，零值 21）
- 总电容：1351.171550 fF

~~~text
cap_id node_1 node_2 capacitance_fF
C0 vinn net050 1.15581f
C1 DM_2 net56 0f
C2 net013 VB4 0.22881f
C3 net013 vinn 0.03587f
C4 net1 vdda 0.30609f
C5 net56 net043 0.04318f
C6 net050 vout 33.1306f
C7 net013 DM_1 0.23302f
C8 net31 VB4 0f
C9 VB4 vinp 0f
C10 vinn net31 38.6972f
C11 vinn vinp 0.00512f
C12 net31 DM_1 0f
C13 DM_1 vinp 0f
C14 net013 vout 0f
C15 net013 net050 0.06737f
C16 net31 vout 0.00424f
C17 net31 net050 1.18292f
C18 net050 vinp 1.06126f
C19 VB4 net56 1.77069f
C20 vdda VB3 1.61331f
C21 net1 net063 0.00663f
C22 net013 net31 2.20385f
C23 net013 vinp 0.1484f
C24 DM_1 net56 0.88631f
C25 vdda net54 0.00323f
C26 net31 vinp 38.6972f
C27 vdda net049 0.38399f
C28 DM_2 net1 0.00253f
C29 net013 net56 0f
C30 net1 VOUTN 0.00319f
C31 net063 VB3 3.79188f
C32 net56 vinp 0f
C33 net063 net54 0.03192f
C34 net063 net049 0.42469f
C35 DM_2 VB3 3.81851f
C36 net1 VB4 0.01997f
C37 VB3 net043 0.39671f
C38 VOUTN VB3 1.34629f
C39 net1 DM_1 0f
C40 net54 net043 0.03681f
C41 DM_2 net049 0.69388f
C42 net049 net043 0.2848f
C43 VOUTN net049 0.04654f
C44 VB4 VB3 1.87835f
C45 net013 net1 0.23601f
C46 vinn VB3 0.02418f
C47 DM_1 VB3 1.84182f
C48 net31 net1 0f
C49 net54 VB4 2.44641f
C50 net1 vinp 0f
C51 net54 DM_1 0.00155f
C52 net049 VB4 1.01298f
C53 net050 VB3 1.27903f
C54 net54 vout 0f
C55 net049 DM_1 0f
C56 net013 VB3 0.71304f
C57 net1 net56 0.00175f
C58 net049 vout 29.288f
C59 net063 vdda 0.50827f
C60 net31 VB3 0.09389f
C61 VB3 vinp 0.02908f
C62 net013 net54 0f
C63 net013 net049 0.26888f
C64 DM_2 vdda 0.0309f
C65 net31 net049 0.00311f
C66 net049 vinp 0f
C67 vdda net043 16.5443f
C68 vdda VOUTN 3.89281f
C69 net56 VB3 3.85103f
C70 net54 net56 0.10195f
C71 net049 net56 0.03294f
C72 DM_2 net063 0.05733f
C73 vdda VB4 0.30055f
C74 vinn vdda 1.62765f
C75 net063 net043 0.38705f
C76 vdda DM_1 0.29196f
C77 net063 VOUTN 0.15468f
C78 vdda vout 33.4221f
C79 vdda net050 239.65f
C80 DM_2 net043 0.29038f
C81 DM_2 VOUTN 1.09753f
C82 net013 vdda 13.818f
C83 net063 VB4 2.90724f
C84 net1 VB3 0.10012f
C85 VOUTN net043 0.27125f
C86 vinn net063 0f
C87 net063 DM_1 0f
C88 net31 vdda 1.74723f
C89 vdda vinp 1.96656f
C90 net063 vout 0f
C91 net1 net049 0.24355f
C92 DM_2 VB4 2.54047f
C93 net063 net050 0.92391f
C94 DM_2 vinn 7.26342f
C95 VB4 net043 0.20713f
C96 VOUTN VB4 0.06964f
C97 vinn net043 2.01674f
C98 net013 net063 0.32437f
C99 vinn VOUTN 0.00329f
C100 vdda net56 0.00492f
C101 DM_1 net043 0.00357f
C102 DM_2 vout 0f
C103 net31 net063 10.5328f
C104 net063 vinp 7.29904f
C105 net54 VB3 3.70694f
C106 vout net043 0f
C107 DM_2 net050 0.05474f
C108 net050 net043 14.9001f
C109 net049 VB3 0.41448f
C110 VOUTN net050 0.33633f
C111 DM_2 net013 0.02727f
C112 net013 net043 0.16688f
C113 net54 net049 0.57048f
C114 DM_2 net31 10.3694f
C115 net013 VOUTN 0.07983f
C116 DM_1 VB4 0.03428f
C117 vinp net043 2.2048f
C118 net31 net043 1.89847f
C119 net31 VOUTN 0.15676f
C120 VOUTN vinp 0.00438f
C121 VB4 vout 0f
C122 vinn vout 0.00896f
C123 net050 VB4 0.07739f
C124 net54 gnda 1.82883f
C125 net56 gnda 1.90445f
C126 VOUTN gnda 1.33359f
C127 net049 gnda 220.13f
C128 net1 gnda 0.28919f
C129 VB4 gnda 45.195f
C130 DM_1 gnda 0.47023f
C131 VB3 gnda 16.1031f
C132 net013 gnda 1.99644f
C133 DM_2 gnda 6.18212f
C134 vinn gnda 4.19123f
C135 net063 gnda 5.35093f
C136 vinp gnda 3.97851f
C137 net043 gnda 8.13916f
C138 vout gnda 77.289f
C139 net050 gnda 40.3783f
C140 net31 gnda 82.8544f
C141 vdda gnda 272.18f
~~~

### 4. leung_dfcfc2_pin_3

- candidate：cand_0001
- raw PEX：generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/leung_dfcfc2_pin_3/cand_0001/layout/leung_dfcfc2_pin_3_extracted.raw.spice
- raw PEX SHA256：58ec2c55b87adfc11043ca5a95913aab35f1cf02b8c38c4e4fc3fbde838c482e
- 节点数：19
- 电容记录：106（正值 101，零值 5）
- 总电容：513.117190 fF

~~~text
cap_id node_1 node_2 capacitance_fF
C0 vout net2 0.00826f
C1 vdda DM_1 0.34817f
C2 net049 net54 0.00121f
C3 net063 net2 0.01735f
C4 VOUTN net050 0.26626f
C5 net54 net063 0f
C6 VB4 net2 1.26025f
C7 DM_1 net56 1.02237f
C8 net1 net31 4.28136f
C9 vdda net2 0.46025f
C10 VB4 net54 2.23892f
C11 VB4 VOUTN 1.5731f
C12 VB3 net31 0.22592f
C13 vdda VOUTN 3.59623f
C14 VOUTN DM_2 0.92054f
C15 net31 vinn 38.6944f
C16 net54 net56 0.16698f
C17 VB3 net1 0.36724f
C18 net31 net050 0f
C19 net049 net31 0f
C20 net31 net063 10.5023f
C21 net31 vinp 38.6944f
C22 VB3 net043 1.23554f
C23 VB4 net31 0.02109f
C24 net1 net050 0f
C25 DM_1 net2 0.08016f
C26 net049 net1 0.24042f
C27 net1 vout 0f
C28 vdda net31 2.47226f
C29 net31 DM_2 10.5044f
C30 net1 net063 0.10601f
C31 DM_1 VOUTN 0.01389f
C32 VB3 net050 2.80572f
C33 VB3 net049 0.20208f
C34 VB3 vout 0.0831f
C35 net043 net050 0.91114f
C36 net049 net043 0.44441f
C37 VB4 net1 0.46356f
C38 net043 vout 0.00239f
C39 VB3 net063 4.6503f
C40 vdda net1 11.9458f
C41 net043 net063 0.3659f
C42 VOUTN net2 0.00227f
C43 VB3 VB4 3.73142f
C44 net049 net050 0.00542f
C45 VB3 vdda 0.64184f
C46 VB3 DM_2 3.73315f
C47 VB4 net043 0.66798f
C48 vout net050 2.29971f
C49 net049 vout 0.31602f
C50 vdda vinn 0.59994f
C51 DM_2 vinn 7.29103f
C52 vdda net043 0.3407f
C53 net050 net063 1.05775f
C54 net049 net063 0.3663f
C55 vout net063 0.06038f
C56 VB3 net56 3.69615f
C57 VB4 net050 0.26303f
C58 VB4 net049 0.75599f
C59 vinp net063 7.29103f
C60 VB4 vout 1.52726f
C61 net043 net56 0.07748f
C62 vdda net050 5.66413f
C63 net049 vdda 0.3094f
C64 vdda vout 0.37787f
C65 VB4 net063 2.74355f
C66 vdda net063 0.21522f
C67 vdda vinp 0.62171f
C68 net050 net56 0.00209f
C69 DM_1 net1 0.22237f
C70 VB4 vdda 1.31128f
C71 VB4 DM_2 2.56412f
C72 vdda DM_2 0.08015f
C73 net31 VOUTN 0.02004f
C74 VB3 DM_1 1.18659f
C75 VB4 net56 1.21169f
C76 DM_1 net043 0.29852f
C77 net1 net2 0.13959f
C78 vdda net56 0.01338f
C79 VB3 net2 3.22386f
C80 DM_1 net050 0.16771f
C81 net043 net2 0.01209f
C82 VB3 net54 3.6041f
C83 net54 net043 0.03471f
C84 VB3 VOUTN 1.40339f
C85 VB4 DM_1 0.19006f
C86 net050 net2 0.35997f
C87 net049 net2 0.17055f
C88 net54 gnda 3.1105f
C89 net56 gnda 2.81342f
C90 net043 gnda 5.95782f
C91 VOUTN gnda 3.82933f
C92 DM_1 gnda 2.56604f
C93 net050 gnda 2.95393f
C94 vout gnda 1.03121f
C95 net2 gnda 3.31369f
C96 VB4 gnda 55.2309f
C97 VB3 gnda 20.124f
C98 net049 gnda 2.69239f
C99 net1 gnda 3.12539f
C100 DM_2 gnda 6.06371f
C101 vinn gnda 9.15954f
C102 net063 gnda 4.63391f
C103 vinp gnda 9.15954f
C104 vdda gnda 81.8011f
C105 net31 gnda 93.4841f
~~~

### 5. leung_nmcnr_pin_3

- candidate：cand_0001
- raw PEX：generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/leung_nmcnr_pin_3/cand_0001/layout/leung_nmcnr_pin_3_extracted.raw.spice
- raw PEX SHA256：1d98164042b59992f4a1a8c5265b0a00173d3f009a6f1f1226d2611998927e66
- 节点数：18
- 电容记录：118（正值 106，零值 12）
- 总电容：274.778410 fF

~~~text
cap_id node_1 node_2 capacitance_fF
C0 DM_2 net54 0f
C1 vdda net063 0.26655f
C2 net063 net54 0.04828f
C3 vinn VOUTN 0.00565f
C4 vinp net063 0.31502f
C5 net050 vdda 2.10973f
C6 net049 net050 0.18487f
C7 net56 DM_1 0.84606f
C8 net050 net54 0f
C9 VB4 vdda 1.36107f
C10 vdda VB3 1.06682f
C11 net049 VB4 0.02357f
C12 net049 VB3 0.03498f
C13 vout DM_1 0.01922f
C14 net56 vout 0f
C15 VB3 net54 4.24782f
C16 VB4 net54 2.04682f
C17 DM_1 DM_2 0.1782f
C18 net56 DM_2 0.1481f
C19 net063 DM_1 0f
C20 vout DM_2 0.04014f
C21 net56 net063 0.19757f
C22 vout net063 0.02936f
C23 net050 DM_1 0.03478f
C24 net050 net56 0.05096f
C25 net013 net31 1.72375f
C26 net063 DM_2 0.0329f
C27 net050 vout 0.32743f
C28 VB4 DM_1 0.01989f
C29 DM_1 VB3 1.12852f
C30 net56 VB4 1.16853f
C31 net56 VB3 4.43592f
C32 VB4 vout 0.06615f
C33 vout VB3 0.05545f
C34 net050 DM_2 0.08449f
C35 net050 net063 0.91708f
C36 VB4 DM_2 2.28706f
C37 DM_2 VB3 3.86254f
C38 VB4 net063 3.01029f
C39 net063 VB3 4.18039f
C40 net31 VOUTN 0.01094f
C41 net013 net043 0.05996f
C42 net050 VB4 0.02734f
C43 net050 VB3 1.97829f
C44 VB4 VB3 2.43998f
C45 net31 vinn 1.56437f
C46 net013 vdda 31.5291f
C47 net049 net013 0.45288f
C48 net013 vinp 0.05892f
C49 vdda VOUTN 3.95886f
C50 net013 DM_1 0.8027f
C51 net56 net013 0f
C52 vinp VOUTN 0.00687f
C53 net013 vout 3.06718f
C54 net013 DM_2 0.19296f
C55 vdda vinn 0.11857f
C56 net013 net063 0.14288f
C57 net050 net013 0.20852f
C58 vout VOUTN 0.21401f
C59 VB4 net013 0.39503f
C60 net013 VB3 0.4215f
C61 DM_2 VOUTN 0.87401f
C62 vinn DM_1 0f
C63 net063 VOUTN 0.11701f
C64 vinn vout 0.06941f
C65 net050 VOUTN 0.3643f
C66 vinn DM_2 0.31535f
C67 VOUTN VB3 1.10415f
C68 net050 vinn 0.00127f
C69 net31 vdda 1.66667f
C70 VB4 vinn 0.00149f
C71 vinn VB3 0f
C72 net31 vinp 1.56441f
C73 net043 vdda 0.54865f
C74 net049 net043 0.37581f
C75 net31 DM_1 0f
C76 net31 vout 0.10167f
C77 net31 DM_2 0.30931f
C78 net049 vdda 0.58765f
C79 net31 net063 0.30834f
C80 vdda net54 0.06382f
C81 net049 net54 0f
C82 vdda vinp 0.09269f
C83 net050 net31 0.00333f
C84 net013 VOUTN 0.47289f
C85 net56 net043 0f
C86 VB4 net31 0.00333f
C87 net31 VB3 0f
C88 net043 vout 0.05082f
C89 net013 vinn 0.0809f
C90 vdda DM_1 0.53201f
C91 net043 net063 0.07296f
C92 net56 vdda 0.03992f
C93 net049 net56 0f
C94 vdda vout 3.59858f
C95 net049 vout 0.33301f
C96 net050 net043 0.353f
C97 vdda DM_2 0.2317f
C98 vinp vout 0.07893f
C99 VB4 net043 0.03074f
C100 net043 VB3 0.76166f
C101 vinp gnda 0.24096f
C102 vinn gnda 0.24476f
C103 net013 gnda 7.7065f
C104 DM_1 gnda 1.4523f
C105 vout gnda 1.90038f
C106 VOUTN gnda 1.83397f
C107 net050 gnda 1.30944f
C108 net049 gnda 2.5287f
C109 net56 gnda 1.52647f
C110 net043 gnda 4.50834f
C111 VB3 gnda 16.3893f
C112 net54 gnda 1.45137f
C113 DM_2 gnda 5.5135f
C114 net063 gnda 5.01275f
C115 VB4 gnda 49.0282f
C116 net31 gnda 5.02536f
C117 vdda gnda 69.7895f
~~~

### 6. peng_acbc_pin_3

- candidate：cand_0001
- raw PEX：generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/peng_acbc_pin_3/cand_0001/layout/peng_acbc_pin_3_extracted.raw.spice
- raw PEX SHA256：501a04aae5c0190d2347de972bf81707a2cd835594d26ed864af0a24a82d2f85
- 节点数：19
- 电容记录：127（正值 112，零值 15）
- 总电容：251.969470 fF

~~~text
cap_id node_1 node_2 capacitance_fF
C0 vdda VB4 1.28119f
C1 net049 net063 0.02219f
C2 net049 net013 0.34617f
C3 net56 vdda 0.03632f
C4 VB3 vout 0.00117f
C5 net050 net1 0.17055f
C6 net013 net063 0f
C7 net043 VB3 0.63263f
C8 VB3 DM_1 1.39613f
C9 net31 vdda 1.1982f
C10 vdda net54 0.06584f
C11 net050 vinp 0.00204f
C12 VB3 DM_2 4.86792f
C13 net050 VOUTN 0.33158f
C14 net049 vout 0.24061f
C15 VB3 VB4 2.26717f
C16 net049 net043 0.52275f
C17 vout net063 0.0039f
C18 net013 vout 0.07779f
C19 net043 net063 0.02191f
C20 net043 net013 0f
C21 vdda vinn 0.11722f
C22 net56 VB3 4.37669f
C23 DM_1 net063 0.15752f
C24 net013 DM_1 0.56104f
C25 net049 DM_2 0.00485f
C26 net31 VB3 0.00239f
C27 VB3 net54 4.09597f
C28 DM_2 net063 1.29997f
C29 net013 DM_2 0.32821f
C30 VB4 net063 2.32612f
C31 net013 VB4 0.2737f
C32 net049 net56 0f
C33 net043 vout 0f
C34 net56 net063 0.00139f
C35 vinp VOUTN 0.05037f
C36 net56 net013 0f
C37 net043 DM_1 0f
C38 VB3 vinn 0f
C39 net31 net063 0.42848f
C40 net54 net063 0f
C41 net31 net013 0.79289f
C42 vout DM_2 0f
C43 net043 DM_2 0.03934f
C44 DM_1 DM_2 0.16647f
C45 net043 VB4 0.00648f
C46 DM_1 VB4 0.08462f
C47 net56 net043 0.002f
C48 net050 vdda 4.34339f
C49 vinn net063 0f
C50 VB4 DM_2 2.82117f
C51 net56 DM_1 0.84606f
C52 net013 vinn 0.06269f
C53 net043 net54 0f
C54 net31 DM_1 0.00896f
C55 net56 DM_2 0.0517f
C56 net56 VB4 1.18759f
C57 net31 DM_2 0.4204f
C58 DM_2 net54 0.07925f
C59 net31 VB4 0.02761f
C60 VB4 net54 2.03183f
C61 vdda net1 2.64763f
C62 net050 VB3 1.23631f
C63 DM_1 vinn 0.00138f
C64 vdda vinp 0.03449f
C65 DM_2 vinn 0.26346f
C66 vdda VOUTN 3.68357f
C67 VB4 vinn 0.05675f
C68 net049 net050 0.13131f
C69 net050 net063 0.85717f
C70 net050 net013 0.22838f
C71 VB3 net1 0.21211f
C72 net31 vinn 1.56579f
C73 VB3 VOUTN 1.10258f
C74 net049 net1 0.99842f
C75 net050 vout 0.25899f
C76 net043 net050 0.39944f
C77 net1 net063 0.01537f
C78 net013 net1 0.47256f
C79 net050 DM_1 0.04173f
C80 vinp net063 0.2672f
C81 vinp net013 0f
C82 net050 DM_2 0.33292f
C83 net050 VB4 0.02343f
C84 VOUTN net063 0.17231f
C85 net013 VOUTN 0.12506f
C86 vout net1 0.03887f
C87 net043 net1 0.36867f
C88 DM_1 net1 0f
C89 net31 net050 0.09626f
C90 vinp DM_1 0f
C91 net050 vinn 0.08888f
C92 VOUTN DM_2 0.90667f
C93 VB3 vdda 0.9347f
C94 VOUTN VB4 0f
C95 net31 vinp 1.56652f
C96 net049 vdda 0.51287f
C97 net31 VOUTN 0.34418f
C98 vdda net063 0.13794f
C99 vdda net013 14.4659f
C100 vinp vinn 0.00512f
C101 VOUTN vinn 0.04598f
C102 net049 VB3 0.1443f
C103 vdda vout 0.42279f
C104 net043 vdda 0.40445f
C105 VB3 net063 5.0566f
C106 vdda DM_1 0.46329f
C107 VB3 net013 0.48039f
C108 vdda DM_2 0.37428f
C109 vinp gnda 0.34833f
C110 vinn gnda 0.15605f
C111 net013 gnda 3.31593f
C112 VOUTN gnda 2.47708f
C113 net050 gnda 2.07079f
C114 vout gnda 1.63943f
C115 DM_1 gnda 1.32813f
C116 net1 gnda 1.24328f
C117 net56 gnda 1.49879f
C118 net049 gnda 3.63907f
C119 net043 gnda 6.64349f
C120 VB3 gnda 17.8037f
C121 net54 gnda 1.78882f
C122 net063 gnda 7.20411f
C123 DM_2 gnda 6.33966f
C124 VB4 gnda 50.8225f
C125 net31 gnda 4.34966f
C126 vdda gnda 56.8312f
~~~

### 7. qu2017_azc_pin_3

- candidate：cand_0001
- raw PEX：generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/qu2017_azc_pin_3/cand_0001/layout/qu2017_azc_pin_3_extracted.raw.spice
- raw PEX SHA256：a502c8cd4abb24e036ab59862f72af2d99966e2ad13beaf9c96683bc01fc1398
- 节点数：21
- 电容记录：124（正值 101，零值 23）
- 总电容：162.417580 fF

~~~text
cap_id node_1 node_2 capacitance_fF
C0 net082 vinp 0f
C1 net057 net063 0f
C2 net055 net082 0f
C3 net057 net019 0f
C4 DM_2 net077 1.25566f
C5 net057 vdda 0.89246f
C6 net077 VB1 0f
C7 net082 net077 0.00475f
C8 net049 vinp 0.0035f
C9 net063 vinp 0.316f
C10 DM_2 net051 0f
C11 net055 net043 0.02198f
C12 net049 net055 0.10657f
C13 net082 net051 0f
C14 net055 net063 0f
C15 net019 vinp 1.6193f
C16 vdda vinp 0.1186f
C17 net055 net019 0f
C18 net077 net063 0f
C19 net055 vdda 5.49309f
C20 vinn vinp 0.00387f
C21 net055 net094 0.43566f
C22 vinp net050 0f
C23 net077 vdda 0.03226f
C24 net055 net050 0.01995f
C25 net063 net051 0.00132f
C26 vinn net077 0f
C27 vdda net051 0.60385f
C28 net094 net051 1.23991f
C29 net055 vout 0.02445f
C30 vinp VOUTN 0f
C31 net050 net051 0.12795f
C32 DM_2 VB4 1.09793f
C33 VB4 VB1 0.68154f
C34 net077 VOUTN 0.27198f
C35 vout net051 0.00111f
C36 DM_2 VB1 0f
C37 DM_2 net082 0f
C38 VOUTN net051 0.20164f
C39 net082 VB1 0f
C40 net049 VB4 0.25903f
C41 VB4 net063 1.09465f
C42 net057 net055 0.72728f
C43 VB4 net019 0.02171f
C44 VB4 vdda 1.09234f
C45 DM_2 net049 0f
C46 net043 VB1 0.00326f
C47 DM_2 net063 0.07981f
C48 net049 VB1 0.54093f
C49 vinn VB4 0.00895f
C50 net049 net082 0f
C51 net063 VB1 0f
C52 net082 net063 1.25566f
C53 DM_2 net019 0.48062f
C54 VB4 net078 0.00131f
C55 net019 VB1 0.5552f
C56 DM_2 vdda 0.0407f
C57 vdda VB1 20.9925f
C58 net082 vdda 0.04453f
C59 DM_2 vinn 0.316f
C60 net049 net043 0.00738f
C61 vinn VB1 0.03587f
C62 net063 net043 0f
C63 net049 net063 0.14359f
C64 VB4 vout 0.00102f
C65 net078 VB1 1.93142f
C66 net082 net050 0.24124f
C67 net049 net019 0.07217f
C68 vdda net043 0.05923f
C69 net063 net019 0.47998f
C70 net049 vdda 0.81983f
C71 net055 net051 0.00252f
C72 net063 vdda 0.11189f
C73 net077 net051 0.00215f
C74 vdda net019 0.76308f
C75 net082 vout 0.0086f
C76 net043 net078 0.02707f
C77 net049 net050 0.06782f
C78 DM_2 VOUTN 0.1992f
C79 net063 net050 0.18882f
C80 vinn net019 1.6193f
C81 vdda net094 0.39588f
C82 net082 VOUTN 0.0473f
C83 vinn vdda 0.11998f
C84 net019 net050 0.00223f
C85 vdda net050 4.02879f
C86 vdda net078 1.94966f
C87 net049 vout 0.23371f
C88 net050 net094 0.25983f
C89 net063 vout 0.01237f
C90 net063 VOUTN 0.02396f
C91 vdda vout 0.44182f
C92 net019 VOUTN 0.00125f
C93 vout net094 0f
C94 net057 VB1 0f
C95 VB4 vinp 0.00513f
C96 vdda VOUTN 3.59151f
C97 vout net050 0.51796f
C98 VOUTN net094 0.00129f
C99 vinn VOUTN 0f
C100 net050 VOUTN 0.41298f
C101 net057 net043 0.89744f
C102 net049 net057 0.2731f
C103 vinp VB1 0.0378f
C104 net051 gnda 8.06021f
C105 net094 gnda 5.06091f
C106 net050 gnda 1.0002f
C107 VOUTN gnda 1.1059f
C108 net055 gnda 1.9881f
C109 vout gnda 0.4312f
C110 net082 gnda 1.1465f
C111 net077 gnda 1.16909f
C112 net057 gnda 3.35218f
C113 net043 gnda 5.69934f
C114 net063 gnda 2.96075f
C115 vinp gnda 0.1617f
C116 vinn gnda 0.17893f
C117 DM_2 gnda 3.15633f
C118 net049 gnda 4.46625f
C119 VB4 gnda 9.31418f
C120 net078 gnda 0.44712f
C121 VB1 gnda 3.782f
C122 net019 gnda 3.87381f
C123 vdda gnda 42.9369f
~~~

### 8. ramos_pfc_pin_3

- candidate：cand_0001
- raw PEX：generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/ramos_pfc_pin_3/cand_0001/layout/ramos_pfc_pin_3_extracted.raw.spice
- raw PEX SHA256：f63f8c0a9dd4b4ae89576d1fd5635386155fd9c8d0eab8347885ff20cf65d595
- 节点数：18
- 电容记录：114（正值 101，零值 13）
- 总电容：1758.084400 fF

~~~text
cap_id node_1 node_2 capacitance_fF
C0 VB3 net043 0.03613f
C1 net31 DM_2 11.9392f
C2 VB3 vinp 0.13736f
C3 net31 net049 0f
C4 net56 vdda 0.02603f
C5 vdda net043 6.91361f
C6 vdda vinp 0.15966f
C7 VOUTN net31 0.00164f
C8 VB3 net063 18.1221f
C9 net54 VB4 13.5227f
C10 DM_1 VB3 7.33432f
C11 VB3 DM_2 18.3532f
C12 net050 net31 0.02568f
C13 net31 net1 5.2812f
C14 VB3 net049 0.02461f
C15 net54 vinn 0.15955f
C16 vdda net063 0.00703f
C17 VB3 vout 0.00287f
C18 DM_1 vdda 1.64595f
C19 net56 DM_1 4.49529f
C20 net063 net043 0f
C21 vdda DM_2 0.01823f
C22 net56 DM_2 0.02199f
C23 vinp net063 10.931f
C24 VOUTN VB3 6.77684f
C25 vinp DM_2 0f
C26 vdda net049 8.84548f
C27 net050 VB3 6.35566f
C28 VB3 net1 3.99001f
C29 net049 net043 0.42111f
C30 vdda vout 33.1372f
C31 vout net043 0f
C32 vinn VB4 3.58785f
C33 VOUTN vdda 16.1122f
C34 VOUTN net043 0.24052f
C35 net050 vdda 191.7f
C36 vdda net1 65.681f
C37 net56 net050 0f
C38 net56 net1 0.06701f
C39 DM_2 net063 0.22757f
C40 DM_1 DM_2 0.00156f
C41 net050 net043 5.95858f
C42 net1 net043 0.51033f
C43 net050 vinp 0.2226f
C44 vinp net1 0.19598f
C45 net063 net049 0.00402f
C46 DM_1 net049 0f
C47 DM_1 vout 0f
C48 VOUTN net063 0.00176f
C49 VOUTN DM_1 0.00103f
C50 net54 net31 0.11775f
C51 vout net049 20.1725f
C52 VOUTN DM_2 4.58054f
C53 net050 net063 4.51098f
C54 net063 net1 0.04381f
C55 DM_1 net1 1.7957f
C56 DM_2 net1 0.03831f
C57 net050 DM_2 0f
C58 VOUTN net049 0.31374f
C59 net050 net049 4.3873f
C60 net049 net1 1.59907f
C61 net050 vout 31.4858f
C62 vout net1 0.37141f
C63 net31 VB4 3.89584f
C64 net54 VB3 18.095f
C65 VOUTN net1 1.22428f
C66 VOUTN net050 1.44432f
C67 net050 net1 1.33773f
C68 net31 vinn 57.4979f
C69 net54 vdda 0.00117f
C70 net56 net54 0f
C71 VB3 VB4 8.54897f
C72 VB3 vinn 1.89798f
C73 vdda VB4 2.00621f
C74 net56 VB4 5.87488f
C75 net54 net063 0f
C76 DM_1 net54 0f
C77 vinp VB4 0.37613f
C78 net54 DM_2 0.06166f
C79 vdda vinn 0.17103f
C80 net56 vinn 0f
C81 vinp vinn 0.00387f
C82 net063 VB4 13.07f
C83 DM_1 VB4 0.13035f
C84 DM_2 VB4 14.8151f
C85 net54 net1 0f
C86 vinn DM_2 10.9338f
C87 VOUTN VB4 1.64048f
C88 VB3 net31 0.90031f
C89 VB4 net1 1.51512f
C90 VOUTN vinn 0.00389f
C91 net31 vdda 5.73088f
C92 vinn net1 0.19686f
C93 net31 vinp 57.4979f
C94 VB3 vdda 5.68126f
C95 net56 VB3 21.2704f
C96 net31 net063 11.9157f
C97 vinp gnda 13.6361f
C98 vinn gnda 9.41139f
C99 net54 gnda 7.44268f
C100 net063 gnda 31.6787f
C101 DM_2 gnda 29.9028f
C102 VB4 gnda 237.11f
C103 VOUTN gnda 4.87351f
C104 net56 gnda 7.41957f
C105 DM_1 gnda 3.16017f
C106 VB3 gnda 75.545f
C107 net1 gnda 10.7425f
C108 net043 gnda 3.15999f
C109 net049 gnda 82.572f
C110 vout gnda 29.3445f
C111 net050 gnda 41.4319f
C112 net31 gnda 116.94f
C113 vdda gnda 293.36f
~~~

### 9. sau_cfcc_pin_3

- candidate：cand_0001
- raw PEX：generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/sau_cfcc_pin_3/cand_0001/layout/sau_cfcc_pin_3_extracted.raw.spice
- raw PEX SHA256：fb484df078767e195d9d185cc373e42d45050c1e2e320376f3a3cfdfdab0a36b
- 节点数：18
- 电容记录：99（正值 92，零值 7）
- 总电容：227.912730 fF

~~~text
cap_id node_1 node_2 capacitance_fF
C0 net31 net050 0f
C1 VB3 net050 0.54429f
C2 vout net049 0.36368f
C3 net050 net063 0.3999f
C4 net043 net050 0.65543f
C5 vout DM_2 0f
C6 VB3 DM_1 1.28141f
C7 net049 net050 0.19931f
C8 net013 net050 0.00111f
C9 DM_2 net050 0.0014f
C10 net013 DM_1 0.2313f
C11 DM_1 net56 0.86609f
C12 VOUTN net050 0.76864f
C13 vinp vdda 0.0569f
C14 VB4 net050 0f
C15 DM_1 net54 0f
C16 vdda net31 0.88105f
C17 VB3 vdda 1.54771f
C18 VB4 DM_1 0f
C19 vdda net063 0.42776f
C20 vdda net043 0.93488f
C21 vinp net31 1.56652f
C22 VB3 vinp 0.00191f
C23 vdda net049 0.49387f
C24 net013 vdda 10.3361f
C25 vinp net063 0.22719f
C26 vdda net56 0.10546f
C27 vdda DM_2 0.21698f
C28 VB3 net31 0.17791f
C29 vdda net54 0.16673f
C30 net31 net063 0.3513f
C31 VB3 net063 2.02999f
C32 VB3 net043 0.1135f
C33 VOUTN vdda 5.27858f
C34 vout net050 0.5566f
C35 net013 vinp 0.04774f
C36 VB4 vdda 1.43276f
C37 vdda vinn 0.06211f
C38 VB3 net049 0.00161f
C39 vinp net54 0.0348f
C40 net013 net31 1.01621f
C41 VB3 net013 0.7894f
C42 VB3 net56 3.853f
C43 net013 net063 0.37417f
C44 net043 net049 2.34552f
C45 net31 DM_2 0.35537f
C46 VB3 DM_2 1.86048f
C47 VB4 vinp 0.01752f
C48 vinp vinn 0.00512f
C49 DM_2 net063 0.03796f
C50 net31 net54 0.02862f
C51 VB3 net54 3.6516f
C52 net54 net063 0.05031f
C53 VOUTN net31 0.00121f
C54 VB3 VOUTN 0.68441f
C55 VOUTN net063 0.01401f
C56 VB4 net31 0.0773f
C57 net31 vinn 1.56652f
C58 VB3 VB4 1.54376f
C59 VB3 vinn 0.00394f
C60 VOUTN net043 0.01426f
C61 net013 net56 0.21933f
C62 VB4 net063 2.80748f
C63 net013 DM_2 0.17698f
C64 net013 net54 0.3055f
C65 VOUTN net049 0.23156f
C66 VOUTN net013 0.00138f
C67 vout vdda 0.68271f
C68 net54 DM_2 0f
C69 net013 VB4 0.66033f
C70 net013 vinn 0.03647f
C71 VB4 net56 1.10142f
C72 VOUTN DM_2 0.44748f
C73 DM_2 vinn 0.22866f
C74 VB4 DM_2 2.49526f
C75 VB4 net54 2.38486f
C76 net54 vinn 0.03486f
C77 vdda net050 7.47774f
C78 VB4 vinn 0.03501f
C79 vdda DM_1 0.29927f
C80 vout net043 0.1359f
C81 vinp net050 0f
C82 net043 gnda 17.2847f
C83 DM_1 gnda 0.98813f
C84 vout gnda 0.6758f
C85 net049 gnda 4.77615f
C86 net56 gnda 1.84673f
C87 net050 gnda 1.54691f
C88 VOUTN gnda 1.8436f
C89 VB3 gnda 13.8193f
C90 net013 gnda 1.89298f
C91 vinp gnda 0.27235f
C92 vinn gnda 0.26121f
C93 net063 gnda 4.44749f
C94 DM_2 gnda 5.14082f
C95 net54 gnda 3.75134f
C96 VB4 gnda 49.3664f
C97 vdda gnda 45.8137f
C98 net31 gnda 3.76971f
~~~

### 10. tan_clia_pin_3

- candidate：cand_0001
- raw PEX：generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/tan_clia_pin_3/cand_0001/layout/tan_clia_pin_3_extracted.raw.spice
- raw PEX SHA256：39ba825f889d6cb2491139ad855e289285083745420a5f49bf5412731c19ed70
- 节点数：18
- 电容记录：130（正值 116，零值 14）
- 总电容：134.280590 fF

~~~text
cap_id node_1 node_2 capacitance_fF
C0 net3 vdda 0.18027f
C1 net31 net5 0.18823f
C2 net3 DM_2 0.00202f
C3 net31 vout 0.15251f
C4 net31 net8 0.05621f
C5 VOUTN vdda 0.8165f
C6 vdda DM_2 0.09977f
C7 VOUTN DM_2 0.39555f
C8 vdda net1 9.21096f
C9 VOUTN net1 0.01756f
C10 net050 net31 0.32215f
C11 net3 net5 0.3395f
C12 vinn DM_1 0f
C13 net1 DM_2 0f
C14 net7 net3 0.07176f
C15 net3 vout 0.03911f
C16 net31 VB3 0.02822f
C17 net3 net8 0.01412f
C18 vinn vinp 0f
C19 vdda net5 1.14387f
C20 VOUTN net5 0.03303f
C21 net3 net6 0.04376f
C22 net7 vdda 0.00877f
C23 VOUTN net7 0.01179f
C24 net5 DM_2 0.02297f
C25 vdda vout 0.55579f
C26 VOUTN vout 0.08848f
C27 net7 DM_2 0.09315f
C28 net1 net5 0.16515f
C29 net050 net3 0.14521f
C30 net7 net1 0f
C31 vout DM_2 0.14828f
C32 vdda net8 0.23569f
C33 net1 vout 0f
C34 VOUTN net8 0f
C35 VB4 net3 0.73392f
C36 net3 VB3 0.21017f
C37 net8 DM_2 0.31782f
C38 vdda net6 0.0151f
C39 net1 net8 0.0076f
C40 vinp DM_1 0.00793f
C41 net050 vdda 2.9243f
C42 VOUTN net050 0.22697f
C43 net7 net5 0.00262f
C44 net050 DM_2 0.02427f
C45 VB4 vdda 0.74095f
C46 vdda VB3 0.82406f
C47 VOUTN VB4 0f
C48 VOUTN VB3 0.50192f
C49 net050 net1 0.18653f
C50 vout net5 0.1882f
C51 net7 vout 0.01881f
C52 VB4 DM_2 0.81457f
C53 VB3 DM_2 1.90295f
C54 VB4 net1 0.34366f
C55 net1 VB3 0.44054f
C56 net5 net8 0.11364f
C57 vout net8 0f
C58 net050 net5 0.17009f
C59 net050 net7 0f
C60 vinn net31 0.18328f
C61 net6 net8 0.14892f
C62 net050 vout 0.36346f
C63 VB4 net5 0.0316f
C64 net5 VB3 0.06386f
C65 net7 VB4 0.15319f
C66 net7 VB3 1.09373f
C67 vout VB3 0.01094f
C68 VB4 vout 0f
C69 net050 net8 0.41404f
C70 VB4 net8 0.82796f
C71 net8 VB3 1.97528f
C72 net6 VB3 0.81921f
C73 VB4 net6 0.39819f
C74 net31 DM_1 0.02269f
C75 vinn net3 0f
C76 net050 VB3 0.44947f
C77 net050 VB4 0.00143f
C78 VB4 VB3 0.69548f
C79 net31 vinp 0.18368f
C80 vinn vdda 0.00342f
C81 VOUTN vinn 0.00287f
C82 vinn DM_2 0.12352f
C83 vinn net1 0.00543f
C84 net3 DM_1 0.00102f
C85 vdda DM_1 7.22756f
C86 VOUTN DM_1 0.01646f
C87 vinn net5 0.03116f
C88 DM_1 DM_2 0.07505f
C89 net1 DM_1 0.1992f
C90 vinn vout 0.04669f
C91 vdda vinp 0.05059f
C92 VOUTN vinp 0f
C93 net1 vinp 0.01723f
C94 net5 DM_1 1.02503f
C95 net050 vinn 0f
C96 net7 DM_1 0.1915f
C97 vout DM_1 0.42684f
C98 vinn VB3 0.01365f
C99 net8 DM_1 0.14494f
C100 vinp net5 0.03893f
C101 net050 DM_1 0.2333f
C102 net3 net31 0.00159f
C103 vinp net8 0.12462f
C104 DM_1 VB3 0.4006f
C105 VB4 DM_1 0.15325f
C106 net050 vinp 0.00443f
C107 net31 vdda 1.05137f
C108 VOUTN net31 0.10433f
C109 VB4 vinp 0f
C110 vinp VB3 0.00357f
C111 net31 DM_2 0.05218f
C112 net31 net1 0.89601f
C113 net1 gnda 2.40537f
C114 vinp gnda 0.05668f
C115 vinn gnda 0.08242f
C116 net5 gnda 3.05557f
C117 vout gnda 1.2322f
C118 DM_1 gnda 1.95229f
C119 net050 gnda 1.6644f
C120 VOUTN gnda 0.81217f
C121 net7 gnda 0.61997f
C122 net3 gnda 3.5078f
C123 VB3 gnda 6.89894f
C124 DM_2 gnda 2.20845f
C125 net8 gnda 1.90753f
C126 net6 gnda 1.04564f
C127 VB4 gnda 19.3268f
C128 net31 gnda 2.05131f
C129 vdda gnda 39.6033f
~~~

### 11. yan_az_pin_3

- candidate：cand_0001
- raw PEX：generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/yan_az_pin_3/cand_0001/layout/yan_az_pin_3_extracted.raw.spice
- raw PEX SHA256：af65be4ba5a62e5a2bd4c5455572f3cd72ee462768b3568a01f76d5789b6e198
- 节点数：18
- 电容记录：114（正值 104，零值 10）
- 总电容：135.359900 fF

~~~text
cap_id node_1 node_2 capacitance_fF
C0 vinn VOUTN 0.04136f
C1 net050 VOUTN 0.50372f
C2 vinp net082 0f
C3 net063 VOUTN 0.14729f
C4 VB1 vinn 0.02053f
C5 VB4 VOUTN 0.20404f
C6 VB1 net050 0.05891f
C7 vout VOUTN 0.00813f
C8 VB1 net063 0.04325f
C9 DM_2 VOUTN 0.40077f
C10 VOUTN net082 0f
C11 VB1 VB4 0.36168f
C12 vout VB1 0.04886f
C13 net019 vdda 1.08652f
C14 DM_2 VB1 0.0439f
C15 net019 net077 0f
C16 net019 net078 0.00156f
C17 net094 vdda 0.60859f
C18 net057 net094 0.34904f
C19 net019 vinn 1.56648f
C20 net094 net077 0.1008f
C21 net019 net050 0.18414f
C22 net019 net063 0.31094f
C23 net057 vdda 0.50326f
C24 net019 VB4 0.15989f
C25 vdda net077 0.07719f
C26 net057 net077 0.04615f
C27 vdda net078 1.20703f
C28 vout net019 0.01504f
C29 vinp VOUTN 0.09907f
C30 net051 net094 0.27926f
C31 net019 net082 0f
C32 net094 net050 0.28881f
C33 DM_2 net019 0.29768f
C34 net094 net063 0.15086f
C35 vinp VB1 0.02808f
C36 vdda vinn 0.093f
C37 net094 VB4 0.29437f
C38 net051 vdda 0.02747f
C39 vinn net077 0f
C40 vdda net050 3.97737f
C41 net057 net050 0.00216f
C42 vout net094 0.0022f
C43 net050 net077 0.00206f
C44 vdda net063 0.30429f
C45 DM_2 net094 0.15026f
C46 net094 net082 0.17558f
C47 net063 net077 0.0021f
C48 vdda VB4 0.64883f
C49 net057 VB4 0.03081f
C50 net078 net063 0f
C51 VB4 net077 0.22107f
C52 VB1 VOUTN 0.00437f
C53 vout vdda 0.44023f
C54 net057 vout 0.24545f
C55 DM_2 vdda 0.29336f
C56 vdda net082 0.067f
C57 net057 DM_2 0.08899f
C58 net050 vinn 0.09849f
C59 DM_2 net077 1.46464f
C60 net082 net077 0.00613f
C61 vinn net063 0.00133f
C62 net051 net063 0.05157f
C63 VB4 vinn 0.08628f
C64 net050 net063 0.34314f
C65 net051 VB4 0.00717f
C66 net050 VB4 0.16548f
C67 vout vinn 0.00405f
C68 vinp net019 1.56652f
C69 VB4 net063 0.46085f
C70 vout net050 0.35917f
C71 DM_2 vinn 0.3115f
C72 net051 net082 0.04117f
C73 DM_2 net050 0.04697f
C74 net050 net082 0.28899f
C75 vout VB4 0.02275f
C76 net063 net082 1.4723f
C77 DM_2 net063 0.05015f
C78 DM_2 VB4 0.78861f
C79 VB4 net082 0.12777f
C80 net019 VOUTN 0.06603f
C81 vout DM_2 0.09444f
C82 DM_2 net082 0f
C83 net019 VB1 1.16274f
C84 vinp vdda 0.12144f
C85 net094 VOUTN 0.07113f
C86 net094 VB1 0f
C87 vdda VOUTN 5.6094f
C88 net057 VOUTN 0.33844f
C89 vinp vinn 0.00512f
C90 VOUTN net077 0.28535f
C91 vinp net050 0f
C92 vinp net063 0.31832f
C93 vdda VB1 13.5081f
C94 net057 VB1 0f
C95 vinp VB4 0.00544f
C96 net078 VB1 1.12846f
C97 net078 gnda 0.51098f
C98 VB1 gnda 3.73662f
C99 vinp gnda 0.18024f
C100 vinn gnda 0.17554f
C101 net050 gnda 1.17615f
C102 VOUTN gnda 0.85926f
C103 vout gnda 1.28604f
C104 net057 gnda 2.48653f
C105 net051 gnda 1.91609f
C106 net094 gnda 3.50396f
C107 net082 gnda 1.285f
C108 net077 gnda 1.31234f
C109 net063 gnda 3.04808f
C110 VB4 gnda 6.62024f
C111 DM_2 gnda 2.83773f
C112 net019 gnda 4.41856f
C113 vdda gnda 53.2133f
~~~

## 建模使用建议

1. 以 design_id 作为图样本 ID，不能把不同设计中同名的 net1、vout 等节点直接合并。
2. 每一行作为无向边，边权为 capacitance_fF。
3. 训练数据通常过滤 164 条零值记录；若需要与 raw PEX 行号/编号一一对应，则保留并增加 is_zero=true。
4. gnda、vdda 是高连接度电源节点。做完整寄生网络建模时保留；只做 signal-to-signal coupling 时可以另建排除电源节点的派生数据，但不要改写本 raw 表。
5. 电容编号 C0... 只在单个设计内唯一，跨设计主键应使用 (design_id, cap_id)。
6. 这里的节点是 extracted flat net 名，不是器件端口语义标签。若需要 transistor-pin-to-net 图，还应联合 raw PEX 中的 X... MOS 行解析。
7. 这 1360 条记录是 mos_only_projection 的抽取寄生。源电路中的 R/C passives 没有作为 native GDS 器件进入物理 LVS，而是在 post-layout simulation 中通过 hybrid_passive_overlay 恢复；不得把本表声称为 native-passive full-GDS signoff 数据。
8. connectivity_lvs=yes 不是 property-level LVS。11 条 Netgen 未归一化结果仍有 MOS property mismatch。
9. performance_feasible=null，这些数据只证明 fresh physical-flow closure 和寄生观测，不证明性能达标。

## 完整性验证结果

- 11/11 个 raw PEX 文件存在且非空。
- 从文件中解析到 1360/1360 条 C<number> node_1 node_2 value 记录。
- 归一化后总电容与各自 state.json / pex_summary.md 的值一致，仅存在 summary 显示精度造成的末位舍入差异。
- 7 条 p 单位记录已按 1 pF = 1000 fF 转换，其余 f 单位保持原数值。
- 未发现 R<number> 寄生电阻记录。
- 本次未重跑 layout、DRC、LVS、PEX 或仿真，也未修改原始证据。
