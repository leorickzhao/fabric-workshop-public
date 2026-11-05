# 来源、许可与素材裁定

第三方来源：[cro27/fabric-iq-ontology-workshop](https://github.com/cro27/fabric-iq-ontology-workshop)。
固定版本：`1766aec516ee709d7ef347c56dd0d3b1d7deda08`，不使用 release ZIP 替代。
上游的 [MIT 许可](../LICENSE) 与 `Copyright (c) 2026 cro27` 原样保留。
本地改编不代表 Microsoft、任何商超或上游作者背书。

## 可核对基线

[upstream-manifest.json](upstream-manifest.json) 记录固定版本的全部 **61 个文件**、字节数与原始 SHA-256。
这是改编前的校验值，不是本地化后的文件哈希。
[upstream-contract.json](upstream-contract.json) 保存原始 27 历史表/2 遥测样本的表头和行数、
4 notebook 的原始代码、19 条规则及两种 producer 的事件字段，用于核对课程契约。
课程数据由生成器生成，来源契约保留原样。

课程包括中文教材、虚构中国场景、确定性生成、CNY、键完整性、严格导入、
有界且默认离线的遥测、Azure IaC 与环境准备指南。图示、课件及云端验证有独立交付状态。

## 逐素材发布裁定

MIT 源码许可不自动证明截图中的产品 UI、标志或第三方图片的改编/再分发权利。
下列原图未包含在本公开副本中，**不得直接进入学员包/PPT**。尚未得到具体使用依据时，
使用原创文本节点与关系图替代；不下载、摘录或复制内部 PPT。

以下生成的完整资产清单是每张图片的正式记录：
[asset-register.json](asset-register.json)。每项包含路径、来源、权利状态、归属、attribution 和裁定；
8 张原 PNG 目前全部 `exclude`，不存在默认为“官方即允许”的条目。
两张[原创图](diagrams/README.md)以文字节点/连线制作，不采用第三方图标或截图，已登记为 `allow`；
嵌入课件的同内容副本沿用该归属并具有来源 sidecar。未来经许可截图须先加入同一清单再进入白名单外发包。
素材允许不等于课程已演练或完整交付包通过；云端链路仍需实际验证。
