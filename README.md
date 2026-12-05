# 轮换向量集 v0.1.0：密钥与注册策略同时轮换后的可复现性

**回答的问题**：一个透明服务同时更换签发密钥与注册策略之后，离线审计员还能不能判定某个 Signed Statement 当时用的是哪一版策略、能不能重放当时的签发者认证检查；不能重放时，结论必须说"不可复现"，而不是默认通过。

对应出处：RFC 9943 §5.1.1.2 要求服务让审计员能复现注册检查；SCITT 名单 2026-12-05 有作者（VAP 草案）就这一点公开索要实现与测试向量。

## 怎么跑

```
python check_vectors.py                       # 逐条打印判定
python check_vectors.py --json out.json       # 另存结果
python build_vectors.py                       # 从固定种子重建整份向量集（应逐字节一致）
```

依赖：Python 3.11+，`cryptography`（仅 Ed25519 验签）。其余为标准库。

## 四种判定，没有第五种

| 判定 | 含义 |
|---|---|
| `reproducible` | 审计员能重新算出当时使用的策略版本与摘要，并在有密钥快照时重放签发者认证 |
| `not-reproducible` | 材料不足，**明确报不可复现**（本集里就是缺公钥快照那条） |
| `rejected` | 有一条硬检查没过：策略摘要不绑定、包含路径不成立、签名不成立、轮换记录与审计记录矛盾 |
| `untested` | 该时段没有轮换记录，规则无法执行——报"未测"，不得算通过 |

## 12 条向量

| ID | 场景 | 期望 |
|---|---|---|
| V01 | 轮换前的包含性 | reproducible |
| V02 | 轮换后日志继续增长，旧回执仍可验包含（原根与新根都验） | reproducible |
| V03 | 轮换后指出当时使用的策略版本与摘要 | reproducible |
| V04 | 轮换后重放签发者认证（密钥快照在档） | reproducible |
| V05 | 轮换后无密钥快照 | **not-reproducible** |
| V06 | 伪造策略摘要（声称 1.0.0，摘要为 2.0.0） | rejected |
| V07 | 包含路径被篡改 | rejected |
| V08 | 包含性成立、但签名来自未登记密钥（只靠签名关拦下） | rejected |
| V09 | 轮换记录缺失 | **untested** |
| V10 | 轮换记录与审计记录对轮换后策略不一致 | rejected |
| V11 | 轮换后按新策略注册的新陈述 | reproducible |
| V12 | 策略对象改一个字节，摘要即变（绑定有效性） | rejected |

自跑结果：12/12 与期望一致，见 `run_log_selfrun.json`（含整份向量集 sha256）。

## 边界（照实写）

- 这是**同操作者自跑**的参考实现与参考结果，不是外人回执；任何人跑出不同结论，以他的环境与日志为准。
- 不对任何其他实现（含 SCITT/RATS 草案配套实现）的行为作断言；本集只规定"什么样的输入应得什么判定"。
- 密钥由固定种子派生，只为可复现；**不得用于任何生产环境**。
- 未覆盖：真实 TS 注册接口、跨日志一致性、策略的语义版本回滚。

## 文件

- `vectors/rollover_vector_set.json` — 向量集（只含公开材料：公钥、策略、陈述、轮换记录、审计记录）
- `check_vectors.py` — 独立检查器（不 import 生成脚本）
- `build_vectors.py` — 确定性重建脚本
- `run_log_selfrun.json` — 本次自跑记录
## 机器可读的一层（v0.1.3 新增）

包内现在有 `manifest.json` + `schema/*.json` + `validate_manifest.py`，目的是让"包说的是不是包本身"变成机器判断，而不是读者比对文档：

```
python validate_manifest.py
```

它检查五件事：manifest 列的每个文件都在、字节数与 sha256 都对；磁盘上不存在 manifest 未列的文件；映射与向量集一对一；`coverage` 声明的计数等于逐条数出来的计数；映射里引用的向量集 sha256 等于磁盘上那份的 sha256。全部通过退 0，任一不符退 3 并逐条打印。

`manifest.json` 不在自己的 `files` 数组里——它没法给自己算 digest。它的摘要在外部记录（runlog 与投稿正文）里，这一条写在 manifest 的 `note` 字段里，不靠口头约定。

schema 是 draft-07，三份：`schema/manifest.schema.json`、`schema/vector_set.schema.json`、`schema/mapping.schema.json`。校验器不依赖 jsonschema 包，枚举与一对一关系是手写的，这样在无网络的裸环境里也能跑。
