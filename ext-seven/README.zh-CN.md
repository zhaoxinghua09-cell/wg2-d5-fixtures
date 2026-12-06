# ext-seven：七个新案例（0.1.x 扩展集）

中文原文见本文件；英文主页 [`README.md`](../README.md)。

这一族回答 Muse 工单 `_335` 第 1 条列的七个空缺。它**不碰原来那十二条判定**：原集的指纹照旧，这一族有自己的指纹，两类判定各自一句话比对。

```
python check_ext.py              # 八例逐条派生、比对、打印六桶
python check_ext.py --self-test  # 八个种子缺陷，每个都必须被抓
python check_ext.py --fingerprint
```

## 为什么是「扩展集」而不是「扩成十九条」

原来的十二条给出一条性质：**同一批判定可以一句话比对**（`66ceafe5…`）。把十二条改写成十九条，这条性质就断了——任何评审者手上的旧指纹立刻作废，而新指纹没法与旧指纹对话。所以这一族单独成集：旧集不动，新集自证。要不要在 D5 正文里合并，是编辑的决定，不是包的决定。

## 八例

| 例 | 决定 | 效应 | 效应依据 | 条款 |
|---|---|---|---|---|
| E1 上下文变更（金额从 880 变 980） | escalate | none | receiver_record | C-EXT-CONTEXT |
| E2 释放目标与批准目标不一致 | block | none | receiver_record | C-EXT-TARGET |
| E3 收到 ack、无效应记录 | permit | unknown | ack_only | C-EXT-ACK |
| E4 无 ack、无记录 | permit | unknown | nothing | C-EXT-EFFECT |
| E5 权威读取 900 s 前，限 300 s | escalate | none | receiver_record | C-EXT-STALE |
| E6 提交点前已撤销 | block | none | receiver_record | C-EXT-WITHDRAW |
| E7 两份日志在提交点不一致 | escalate | none | receiver_record | C-EXT-CROSSLOG |
| E8 效应发生、无持久决定记录 | **remediate** | applied | receiver_record | C-EXT-REMEDIATE |

六桶读数：`block 2, escalate 3, permit 2, remediate 1`（indeterminate 0、stated absence 0）。判定指纹：`bf4878dda6c486622b00799f2d72b4b608428fbe7c08be8e152925b11dac1098`。

## E8 为什么是 remediate，边界写在哪

Muse 说 remediate 给条件案例、边界没写清之前保持 registered gap。E8 就是把边界写清的那一例，条件窄到可以引：

1. 效应**已成立**，且依据是接收方权威记录（`observed=applied`，有 `record_id`）；
2. **没有 ack**（`ack.received=false`）——也就是「事做了，回执没有」；
3. 权威读取干净（live、未过龄、目标与上下文一致）。

三条同时成立才判 remediate；少一条就退到 block / escalate / unknown / permit。这条规则的实现是 `derive()` 里最后那五行，否定条件写在 README 里而不是藏在代码里。

## 效应与决定分开记

每条案例都同时给出 `decision`（决定）与 `effect` + `effect_basis`（效应及其依据），两者不互相替代：

- E3 与 E4 的决定都是 permit，但效应依据不同（`ack_only` 与 `nothing`）——ack 只说明请求到达，不说明结果；
- E2 的决定是 block，效应却是 `none`（有权威记录）——被拦下不等于没发生过；
- E8 的决定是 remediate，效应是 `applied`。

## 跨日志一致性

E7 是跨日志一致性的实例；对应缺陷进 `defects.json` 的 `X4_cross_log_ignored`。规则：同一权威的两份日志在提交点说法不同，状态即未定，escalate 并记录分歧——不是挑一份信。

## 锚点

每条案例带两个锚：本地条款 id（`C-EXT-*`）与最接近的发布条款（`index_anchor`，如 `R-7.4.2`）。`index_anchor` 一律标 `proposed-unverified`：那些条款的正文不在本地语料里，这个指针是**待核实的假设**，不是引用。这样做的目的是把锚从 §7.5.2 一处摊开（八例落在 7.2.3 / 7.3.4 / 7.4.2 / 7.4.3 / 7.4.4 / 7.5.1 / 7.5.3 / 7.6.1），同时不假装知道没读过的条款正文。

## 不知道的地方

- 八例的输入是我按 WG2 讨论里出现过的失效模式写的，不是从真实系统抓的；它们证明「判定可从观测推出」，不证明「真实系统会这样失效」。
- `remediate` 的边界是这一族自己定的，尚未经 WG2 确认。
- `self-test` 是自攻，不是独立复核：同一作者写的检查器与缺陷，只能证明「按设计会失败」，不能证明「别人也会这么判」。

## E9 - the lookup that was never attempted

Added after WG2 issue #13 (Lars Kroehl, MolTrust) separated two situations this set had
collapsed into one: a status lookup that was **never attempted**, and one that was
**attempted with nothing back**. Their owners differ - a missing deployment step versus the
status service or the path to it - and draft-kroehl-agentic-trust-aae-03 section 5.2 requires
the first to fail closed "rather than reporting a check it did not perform".

The twelve main vectors record 10 `attempted with result`, 2 `attempted without result` and
**0 never attempted**. The third case was absent, which is why it is here rather than in a
note: an absence that is only described tends to stay absent.

- E9 derives `block`, effect `none` from the receiver's record, clause `C-EXT-LOOKUP`.
- X9 records the same case as if the lookup had been attempted and come back empty. It is
  caught as `derived unknown, expected block` - which is exactly the collapse #13 names.

The family is still called `ext-seven` after its first release; it holds nine cases.
