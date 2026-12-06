# 轮换向量集 v0.1.0：密钥与注册策略同时轮换后的可复现性

**回答的问题**：一个透明服务同时更换签发密钥与注册策略之后，离线审计员还能不能判定某个 Signed Statement 当时用的是哪一版策略、能不能重放当时的签发者认证检查；不能重放时，结论必须说"不可复现"，而不是默认通过。

对应出处：RFC 9943 §5.1.1.2 要求服务让审计员能复现注册检查；SCITT 名单 2026-12-05 有作者（VAP 草案）就这一点公开索要实现与测试向量。

0.1.21 要求 note 点名来源、并带时间戳或返回码。第七轮红队把时间戳搬进 `lookup_source` 本身，note 里只剩
"asked <那一长串>"，于是 note 自己没有任何时间——0.1.22 改成先按来源切掉那一段，再在剩下的文字里找时间戳或
返回码；`D28` 就是这一条。这个洞是我自己上一版造的，不是别人提的。

`manifest.json` 让读者逐个文件核对，但核对不了"你手上这个 zip 就是我说的那个 zip"——压缩包里的时间戳、
成员顺序、压缩级别都随本机时钟变。0.1.23 把造包脚本 `pack.py` 放进包内：固定 1980-01-01 时间戳、按清单路径
排序、固定压缩级别。解开、`python pack.py ../x.zip`，摘要应当与本包发布时的一字不差。这条性质此前只做了一半
（矢量集能重建，压缩包不能），是我自己量出来的。

0.1.23 说矢量集能逐字节重建——那是在 Windows 上量的。把已发布的包匿名取到一台 Linux 机器上跑
`test_separation.py`，S3 当场红：重建出 `b4f33e46`，发布的是 `5bed2d2b`。原因是 `build_vectors.py` 用文本
模式写文件，Windows 写出 CRLF、Linux 写出 LF，同一份内容两个字节数。0.1.24 把换行钉成 `\n`，矢量集重算，
引用它的地方逐处改指。同一个坑我在 RUNLOG 上踩过三次，这次它住进了包里面。

0.1.24 修的是"矢量集在两台机器上重建成同一份"，但只修了那一处写入口。真正的问题是这一类：任何文本文件只要
带上平台换行，摘要在别处就不成立，而校验器当时看不出来。0.1.25 加一条：包内每个文本文件都不得含 CRLF 或孤立
CR；`D29` 把 README 改写成 CRLF、摘要同步更新——所有摘要都对，文件仍是错的字节——必须判红。

## v0.1.49：五个父节点，以及一个不能被当成环的菱形

0.1.49 补两件事，一件是加宽，一件是**防误判**。

A27：五个父到达叶子，五路求交是只读，只有第一条父说 `write`。它顺手把一句话钉住：四从来不是边界，只是我们当时最大的案子。

A28：两条分支共用一个祖先，叶子落在折叠结果内，没有任何路径回到自己已有的节点——这是**菱形，不是环**。按「`grant_id` 重复即环」判的实现会把一个合法委托拒掉。这是 A21 的镜像错误：A21 罚读得太少，A28 罚读得太多。

两案一起说明同一件事：结构规则的难点不在"更严"，在**该严的地方严、该放的地方放**。

## v0.1.48：两层嵌套、两个环、更长的环

0.1.47 之后，缺口只剩"把已有形状各放大一步"：嵌套再深一层、环再多一个、环再长一截。0.1.48 三样各做一案。

A24：叶子的父是分支、父的父也是分支；路径上每个节点都自述 `write`，而两个根的求交里没有。

A25：两个互不相连的环同时到达叶子；只解开一个就报告"包络干净"的检查器会放行，另一个环还在。

A26：环有三个分支长（P1→P2→P3→P1）；逐对比较相邻节点看不出问题，只有沿路径携带 `grant_id` 集合才闭合。

三案来自同一个提问：把我已有的案子放大一步，检查器还对不对？结构检查现在缺任一项就拒绝：两层嵌套、两环、长度大于二分支的环。

仍未覆盖：多于五个父节点；环回到非分支节点；两条分支之间的非环交叉引用。

## v0.1.47：四个父节点，以及穿过分支的环

0.1.46 补了「父节点本身是分支」，0.1.47 补掉同一段里剩下的两格：**四父**与**穿过分支的环**。

A22：四条路径到达叶子，四条求交是只读，只有第一条父单独说 `write`。它和 A21 是同一个捷径的两面——A21 罚「只读一层」，A22 罚「只取第一个父」。抽掉 `multi_parent`，检查器就只看第一个父并放行。

A23：P1 的父是 P2，P2 的父是 P1。没有根，所以包络不是「很窄」，而是**未定义**；逐字段比对的检查器会看到叶子每个字段都落在它碰到的每个节点里，于是放行。A21 引入的递归能抓到它，因为同一路径上 `grant_id` 复现。

两条路径 23/23 一致。自测里 `acyclic` 现在翻 A18 与 A23，`multi_parent` 翻五案含 A22。十规则全承重。

仍未覆盖：多于一层嵌套、穿过一个以上分支的环、多于四个父。

## v0.1.46：父节点本身也是分支——浅读一层会放行的那种

0.1.46 补的是本族最后一个结构形态：**父节点自己就是分支**。叶子的 `write` 在分支节点自述的动作里，在它两个父节点里只有一个有；它真正持有的是两条路径的交集，`write` 不在其中。

这个陷阱是量出来的，不是说的：把 A21 交给 0.1.45 的检查器，它答 `allow / attenuated`；交给 0.1.46，答 `reject / actions`。同一个案子，两种读法，相反的结论。

两条实现路径都改了——`envelope_of()` 递归解析父节点，第二实现改为遍历整个祖先集合、并用「同一路径上 `grant_id` 重复」判环。只改一条，两条路径就会打架，`--compare` 正是为这个存在的；改完 21/21 agreed。结构检查也加了两条断言：嵌套节点必须与顶层同样完整；包里若没有嵌套分支的案子，直接失败。

仍未覆盖：多于一层嵌套、多个环、以及穿过分支的环。这些继续列在缺口里，不算已覆盖。


## v0.1.45：宪章要的那份变更记录，此前一直不存在

宪章 §9 一句话：**Fixtures will be versioned, and changes to expected outcomes will be listed in a changelog.** 三件里我们只做到两件——版本是编号的，夹具是有期望值的，但「期望值变没变过」从来没被单独记录。README 的版本段是叙述，读者要靠读故事推断，那不是变更记录。

0.1.45 补上三件：`CHANGELOG.md`（逐案首现版本 + 期望变更 + 版本表）、`history.json`（机器读的每版成员数与案例数）、`check_changelog.py`（四件互相印证的检查，`RESULT: PASS`）。

填表时量出一件此前只敢猜的事：**自 0.1.2 到 0.1.44，没有任何一条案例的期望结论在发布后被改过**。不是回忆——把每个留存压缩包解开、逐族读 `cases.json`、逐案比 `expect`，变更记录为空。变的只是覆盖面：A1–A7 在 0.1.34 进来，A8–A10 在 0.1.35，A11–A12 在 0.1.36，A13–A16 在 0.1.41，A17–A18 在 0.1.42，A19–A20 在 0.1.43，E9 在 0.1.33。

这条性质对评审者比版本号有用：**一份夹具集如果在发布后反复改期望值，它测的其实是它自己的口味。** 我们的期望值一次没动，所以「新增案例」和「改判」在这份包里是两个不同的动作，前者可以随时做，后者必须单独成行、写依据。

界限：`check_changelog.py` 验的是包内自洽（最新版本一致、索引里每个编号都被点名、不出现不存在的编号），不验历史真伪——旧包不在包里，历史只能由留存工件核。
## v0.1.44：重建也不需要第三方包——是 lint 抓到的

0.1.27 之后 README 一直写着「依赖：Python 3.11+，**无第三方包**」。这句话对检查器成立，对造包那一半不成立：`build_vectors.py` 缺 `cryptography` 直接 `exit 5`，而 `manifest.json` 的 entry point 又声明它只依赖标准库。声明与行为不一致，包内四种判定一个都没错，错的是一句承诺。

发现方式是故意的：把 `cryptography` 用一层 `ImportError` 挡掉，再跑 `python d5_lint.py . --run --twice`，`L11 ./rebuild  exit 5 (declared 0)` 就是这一条。0.1.44 不改声明，改行为——`ed25519_pure.py` 按 RFC 8032 §5.1.5 从种子导出公钥、§5.1.6 签名，`build_vectors.py` 缺库时走它。

签名的好处是**确定性**：同一个种子、同一条消息，在两台机器、两条后端上给出同一 64 字节。所以这次能验的不是「也能跑」，而是「跑出来的东西一字不差」——有无 `cryptography` 两次重建的 `vectors/rollover_vector_set.json` 都是 22323 B / `b4f33e46…`，与 0.1.24 起钉住的发布值相同。`test_ed25519.py` 新增三组种子：公钥逐个对上 RFC 8032 §7.1，签名逐字节对上，外加一次重复签名必须相同。

边界照旧：这份实现不是通用密码库，不做常数时间，只签本包自己那几把固定种子密钥；验签路径一个字未动。

## v0.1.28：原来十二条不动，另开一族八个案例

`_335` 第 1 条列的七个空缺，加上「remediate 的条件与边界」，做成 `ext-seven/`：八例、独立清单、独立指纹
（`bf4878dda6c486622b00799f2d72b4b608428fbe7c08be8e152925b11dac1098`），六桶读到 `block 2, escalate 3, permit 2, remediate 1`。

原来的十二条判定一个字没改，`66ceafe5…` 仍然成立——这是刻意的：把十二条改写成十九条，任何评审者手上的旧指纹立刻作废，
而「同一批判定可以一句话比对」这条性质也会断掉。所以新例单独成集，旧集自证如初，要不要合并成十九条是编辑的决定，不是包的决定。

`remediate` 的边界写在 `ext-seven/README.md`，窄到可以引：效应已成立且有接收方权威记录、无 ack、权威读取干净，
三条同时成立才判 remediate，少一条就退到 block / escalate / unknown / permit。

新增两条入口：`python ext-seven/check_ext.py`（干净跑）与 `--self-test`（八个种子缺陷，当前 `caught 8/8`）。
`validate_manifest.py` 会自动把 `ext-seven/` 当作独立件、用它自己的清单验它自己的文件，不需要把它塞进主清单。

## v0.1.27：没有 `cryptography` 也能跑完

0.1.26 及以前，缺 `cryptography` 时检查器退 5、`audit_defects` 只报 27/29——两个缺陷需要验签，验不了就没跑。0.1.27 把 Ed25519 验签按 RFC 8032 写进包里（`ed25519_pure.py`），装了第三方包仍然走它的路径。十二判定指纹不变（`66ceafe5…`），两条路径给出同一行。

第二个变化是自检的范围：pair-revocation/ 这一族挂在同一个仓里、带自己的 manifest.json。alidate_manifest.py 现在把带自述清单的子目录当作**独立件**逐个核对（它自己的清单、它自己的摘要），不再当作外来文件报红，同时也不放过：清单里少一个文件、摘要对不上，都还是失败。一次 python validate_manifest.py 现在同时验两族。


## v0.1.26：十二条判定也可以一句话比对

0.1.24 让两台机器重建出同一个**矢量文件**，0.1.25 让换行规则在两边都成立。但要回答"两台机器上的十二条判定是不是同一批判定"，
此前只能把两份 `out.json` 逐行看——这一轮我自己就是这么看的，看了 12 行，并承认那是目视。

现在 `check_vectors.py` 在报告末尾给出一行 `verdict fingerprint`：把十二条的（编号、期望、实际、理由）按编号排序后取
sha256。`test_separation.py` 新增 S4，在两个不同目录、两个不同 `PYTHONHASHSEED` 下各跑一次，指纹必须相同，并把这一行
单独打印出来供跨机器比对：

```
S4 cross-machine line: verdict fingerprint: 66ceafe505f1db5832de7cc5cd02b53b626823e8c7624e62d187903a7d5c1ac9
```

指纹相同说明十二个判断连同各自的理由逐字相同。它不说明判断正确——正确性由十二个期望值与条款锚负责；它说明"同一份输入在
两台机器上得到同一批判断"这句话从此是量出来的，不是看出来的。

## 怎么跑

```
python check_vectors.py                       # 逐条打印判定
python check_vectors.py --json out.json       # 另存结果
python build_vectors.py                       # 从固定种子重建整份向量集（应逐字节一致）
```

依赖：Python 3.11+，**无第三方包**。Ed25519 验签在 `ed25519_pure.py` 里按 RFC 8032 §5.1.7 写全，装了 `cryptography` 就用它，没装就用这份纯 Python 实现；两条路径判定相同，`test_ed25519.py` 用 RFC 8032 §7.1 向量、改一比特的消息和 S≥L 的可塑性攻击各验一遍。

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

它检查十四件事：manifest 列的每个文件都在、字节数与 sha256 都对；磁盘上不存在 manifest 未列的文件；映射与向量集一对一；`coverage` 声明的计数等于逐条数出来的计数；映射里引用的向量集 sha256 等于磁盘上那份的 sha256；十二条映射每条都带 `reason_anchor` 与 `anchor_basis`；空桶必须在 `gaps.json` 登记且登记了就不能有用例；缺口登记五字段各有实质内容（长度门槛是启发式，可由编辑口径替换）；每个 entry point 都声明 `requires`，且 `external_record.locator` 是 https 且不得指向内部通道；缺陷目录必须恰好含一条“必须通过”的干净对照；若有 `claim_report.json`，它必须带齐 corpus/实现/环境/时间/计数/逐条结果，且 `independent_reproduction` 不得在无第三方署名时置 true。全部通过退 0，任一不符退 3 并逐条打印。

`manifest.json` 不在自己的 `files` 数组里——它没法给自己算 digest。它的摘要记在包外的公开位置：公开镜像仓 `https://github.com/zhaoxinghua09-cell/wg2-d5-fixtures` 的提交与随投稿附上的公开 run log；manifest 的 `external_record` 字段写明该 URL，并且校验器拒绝把内部桥写成外部记录——内部通道第三方取不到，写上去等于没写。

**“检查器不是生成器”这条是可测的。** `python test_separation.py` 三件事：检查器源码不引用生成器、把 `build_vectors.py` 删掉后检查器仍跑出 12/12、生成器重建出的向量文件与随包那份逐字节相同。第一件是静态检查（只排掉最容易的那种错，不排掉有心为之），后两件是实测。

**还能出一份别人格式的符合性报告。** `python make_report.py` 写 `claim_report.json`，字段对齐 `draft-watts-eqr-conformance-03` §18：语料摘要、实现摘要、runner 身份、运行时与操作系统、调用命令、UTC 时间、attempted/passed/failed/skipped、逐条结果，以及 `independent_reproduction`。后者这里恒为 false——除非仓库里出现 `attestations/third_party_rerun.json` 写明第三方是谁，否则校验器第 11 项判红。这样做是因为"可与先例组合"如果不落到一份能生成的报告上，就只是一句主张。

**缺陷目录里有一条必须通过的对照。** `defects.json` 的 C1 不改任何东西，判据是“原封不动的包必须 PASS”。理由很简单：十条全是“必须抓到”的目录，分不清一个什么都抓的检查器和一个什么都拒的检查器——两者都是 10/10。加上一条必须放行的对照，auditor 才有两个方向可证伪。这一条是看了 arXiv:2611.35410 对统计门禁的说法（“一个门禁只有在已知答案的样本上判对才值得信：干净的要过，其余四条要不过”）之后加的；在已发布的夹具包里没有找到同样做法，若有，请指出，我们改署名。

schema 是 draft-07，三份：`schema/manifest.schema.json`、`schema/vector_set.schema.json`、`schema/mapping.schema.json`。校验器不依赖 jsonschema 包，枚举与一对一关系是手写的，这样在无网络的裸环境里也能跑。

## v0.1.13 的两处改动（口径来自组内编辑意见）

- `V10` 的锚点从 `§7.6.3` 改到 `§7.5.2`：这条的失败事实是两份记录对"当时哪一版策略管治"说法不一致，属记录充分性，不属可恢复性。依据句随锚点同改。其余十一条锚点不动，全部仍标 `proposed by contributor; group to confirm`。
- `gaps.json` 的 owner 换成真名（`remediate`：Cyril Gorlla，WG2 D5 编辑；`escalate`：Cyril Gorlla 与 Artur Hecker，WG2 联合主席）。此前的 "WG2 editors" 是占位，`owner_source` 字段里记了替换这件事，不悄悄覆盖。

`validate_manifest.py` 现在直接打印锚点分布（`anchor distribution: §7.5.2=6, §7.3.4=2, …`），文档里的分布数字应照抄这一行，不再手工数——0.1.12 之前手工数错过一次（写成七条，实际五条）。

## v0.1.14：镜像根目录那份 RUNLOG.txt 不是包成员

公开镜像仓根目录有一份 `RUNLOG.txt`，记着包的 sha256、`manifest.json` 自身摘要和 A–L 全部读数。它不在包里——包内的日志没法描述包含它自己的那个包。所以 `manifest.json` 用 `not_part_of_package` 声明它，校验器第 2 项照旧：**未列文件仍是失败**，只有被显式声明并且声明带理由的那一个例外。把镜像 checkout 下来直接跑 `python validate_manifest.py`，应当 PASS 并打印 `declared outside the package: RUNLOG.txt`。

## v0.1.15：红队自己打出来的两个洞

自打一轮十项攻击，九项被挡，两项漏了，都补上并各配一条缺陷：

- **声明了不存在的例外文件**：0.1.14 里 `not_part_of_package` 只验理由长度，不验文件在不在。现在声明了就必须在，否则退 3。新增 `D13`。
- **锚到不存在的条款**：`reason_anchor` 写 `§9.9`，包照旧 PASS——因为包里没有任何"哪些条款存在"的概念。现在包内附 `clause_index.json`（从 `d4_07_requirements.rst` 机械转录，记源文件 sha256，共 32 条），校验器要求每条锚点都能在索引里找到，找不到退 3。新增 `D14`。

这一条对外审第 2 条（"十二条锚全标 proposed 等于把验证推给组里"）是正面回答：锚现在至少可被机器驳回——编一个条款号会当场判红，虽然"选得对不对"仍然只能由组里判。

## v0.1.16：干净对照的"必须通过"写成了数据

0.1.15 的红队发现第三处：`C1` 应判 PASS 这件事只写在散文里（`must` 字段），改一改文字把 `C1` 标成"必须失败"，包照样 PASS。现在每条缺陷带 `expect: PASS|FAIL`，校验器要求**恰好一条** `expect=PASS`，且那条的 `mutation` 必须以 `none` 开头。新增 `D15`（把 `C1` 的期望改成 FAIL，摘要同步修好，只留语义检查能抓）。

## v0.1.17：红队第四轮，四处新洞

0.1.16 之后自己又打了四类，全部打进去了：

1. **走出包的路径**。清单里写一条 `../08_ledger.json` 并配上它的真摘要，校验器会去包外哈希它，PASS——于是包可以给自己没装的东西背书。现在路径必须是 POSIX 相对、规范化、realpath 落在包目录内。
2. **同一路径列两遍**。后一行就是用来悄悄换摘要的位置。现在重复条目直接判红。
3. **条款索引可以伪造**。重复 id、`count` 对不上、`text_head` 为空，锚点照样解析成功。现在三者都查，并要求 `source_sha256` 是 64 位十六进制——转录件必须能被钉到源文件上。
4. **依据是外借的**。`anchor_basis` 只要够 20 字符就过，从别的条款抄一句也算。现在要求依据与条款首句共享至少两个五字母以上的词（**启发式，明写成启发式**：它抬高了成本，不构成证明）。

另加一项：锚点或条款 id 里夹零宽空格、BOM、不换行空格一律判红——这种字符专门用来骗过眼睛。新增 `D16`–`D20`，共 21 条缺陷、1 条干净对照。

同时修了两处我自己写弱的依据：`V07` 与 `V08` 原来只跟条款共享一个词，改成真正从条款长出来的句子。

## 一条说清楚的边界：索引自己不能证明索引对

`clause_index.json` 是从 `d4_07_requirements.rst` 机械转录的，记了源文件的 sha256 和每条条款的首句。包能做两件事：**改一条条款必须被声明**（`clauses_sha256` 覆盖全部 33 条，改了条款不更新摘要就判红），**锚点必须落在索引里**。包做不到一件事：证明这份索引就是那一章的忠实转录——源文件不在包里，包也没法从外部取它。把源摘要改成任意 64 位十六进制，校验器拦不住；这是自哈希包的共同上限，不是本包的特殊缺陷。红队第四轮把这条作为 `A6` 记录下来，标注"按构造开放"，没有算进"挡住"的数字里。

## v0.1.18：连自己写的数字也查

摘要里的每一个数字都是包能重算的事实，但摘要不是包的一部分——digest 钉住字节，钉不住句子。上一版 `README` 里写过"十五条缺陷"，而目录里是二十一条；没人会因此判红，因为没有任何东西在读那句话。

现在 `claims.json` 把摘要里的数字逐条登记（文件数、校验项、缺陷数、干净对照数、向量数、非空桶数、条款数、映射条数、锚点分布、向量集摘要前缀），`check_claims.py` 重算这些事实、按模板格式化、再到 `README.md` 里逐字查找。找不到就退 3。这不是证明摘要正确，是让摘要和产物**不能各说各话**。

跑法：`python check_claims.py`，预期 `RESULT: PASS (10 claims, 10 matched)`。

## v0.1.19：查不到也是一种答案，要说清查了什么

WG2 issue #2 的评论点到一处退化：`indeterminate` 既能表示"查过、没有结果"，也能表示"根本没查"。只给前者一个名字，等于给后者发通行证。

现在十二条映射每条都带 `lookup_attempt`（`not attempted` / `attempted without result` / `attempted with result`）与一句 `lookup_note`：

- `V05`（无密钥快照）：`attempted without result` —— 问过 K1 的快照，没回来；
- `V09`（轮换记录缺失）：`attempted without result` —— 问过覆盖该时段的记录，日志说没有；
- 其余十条：`attempted with result`。

校验器第 16 项把这两件事拴在一起：状态是 `indeterminate` 或 `stated absence of a decision` 时，`lookup_attempt` 不得是"有结果"，`lookup_note` 不得短于 40 字符。`not attempted` 是遗漏，不是判定。

## 第二条代码路径，以及它不是独立第三方

`second_opinion.py` 不 import `check_vectors.py`，用自己的 `canon`/`leaf`/`node` 重算：绑定、包含路径、轮换记录一致性、以及"缺件就该是缺件"。它说不了话的地方明说——签名验证它没有重写，`V08` 就是它够不到的那条。

一条由同一个人写的第二实现，不是两个独立验证者。`README` 的这一节与 `second_opinion.py` 的开头都写清楚了这一点；组里若要两个独立验证者，那需要第二个人，本包不提供，也不假装提供。

## v0.1.20：第六轮自打，同一个洞的另一头

0.1.19 加的第一六项只约束"没定论"的那两条：`indeterminate` 与 `stated absence` 不许声称"查到了结果"。第六轮自打在对面下刀：把 `V01` 的 `lookup_attempt` 写成 `not attempted`，而结论仍是 `permit`——包照样 PASS。一个说"我什么都没查"却给出了放行结论的验证者，正是这条规则本该拦住的另一半。

现在 `permit` 与 `block` 要求 `lookup_attempt` 必须是 `attempted with result`。`D25` 就演这个攻击，`audit_defects.py` 当场判红。缺陷目录 25 条。

同名的弱点仍然在：`lookup_note` 只要 40 字符，写四十个 `x` 也过。它拦的是"没写"，不是"写假"——这一条与校验器其余各处一样，靠人读，不靠机器判。

## v0.1.25：换行也是内容

0.1.20 给 `lookup_note` 定了 40 字符的下限，四十个 `x` 也过。第六轮红队就这么写了，并如实标成"按构造开放"。

组内评审给的口径更硬：note 必须**点名被查的来源**，并带**一个 ISO-8601 时间戳或一个状态/返回码**。现在十二条映射各带 `lookup_source`，校验器要求该字段出现在 `lookup_note` 里，且 note 里必须有时间戳或 `status NNN` 一类返回标识。写四十个 x 不再过；写"问了、没回来"但不写问了谁、回来是什么，也不再过。

新增 `D26`（note 换成四十个 x）与 `D27`（保留来源、删掉返回码）。

## What this does not establish

- It does not establish that the fixtures are correct, only that a second code path reaches the same verdicts on the cases it can reach.
- The two code paths are by the same author writing in the same week; they are not two independent parties.
- It does not establish that any other implementation is wrong. It states what input deserves what verdict, nothing about who currently gets it right.
- It does not establish that the clause index is a faithful transcription of chapter 7; the source file is not in the package, so its digest can be replaced and nothing here would notice.
- It does not establish independence of the run. Every result in this package is self-run.

## Numbers this README is accountable for

`check_claims.py` recomputes each of these and looks for the sentence verbatim; `manifest files` is the length of the manifest's own list, the same number the validator prints, not one more. If the prose drifts, the
build fails; a digest can pin the bytes and still let the sentence lie.

manifest files: 42
21 checks with no third-party packages
29 entries plus a clean control
exactly 1 of them must pass
12 cases, each a single enforcement-relevant question over the same signed statement
distinct wg2 buckets used: 4 of 6
32 clauses of chapter 7
mapping entries: 12
anchor distribution: §7.5.2=6, §7.3.4=2, §7.4.2=1, §7.5.1=1, §7.5.3=1, §7.6.1=1
vector set b4f33e46f241

## 0.1.29 - one linter, and manifests that cover their own evidence

0.1.28 shipped three families and three separate self-checks, so the answer to
"is this package sound?" depended on which script the reader happened to run.
0.1.29 adds `d5_lint.py`, which asks the same thirteen questions of every family
(L01-L13 in its header), and it caught three things in 0.1.28 on first run:

- `ext-seven/manifest.json` pinned six files and left `make_manifest.py` and
  `verdict_fingerprint.txt` out - the generator and the evidence. A manifest that
  cannot notice its own fingerprint being rewritten is a table of contents.
- `pair-revocation/manifest.json` had the same hole, same two files.
- the repaired WG0-056 copy declared its three source files but not `validate.py`,
  so the checker itself was outside the checked set.

All three generators now pin every file in their directory except `manifest.json`,
and the fingerprint file is written before the manifest that hashes it. The
verdict fingerprints did not move: `66ceafe5...` / `42488eeb...` / `bf4878dd...`.
That is the point - coverage grew, verdicts did not.

Run `python d5_lint.py .` from the package root; add `--run` to execute every
declared entry point, `--twice` to require identical exits on both runs.

The first `--run` also caught the README: it still said `manifest files: 42`
and `20 checks` while the package had grown past both, i.e. the sentence-writing
checker had itself gone out of the loop. A number in prose is a claim like any
other, and prose does not update itself. Both are corrected here, and `claims`
is now one of the entry points the linter executes.

One gate stays red on purpose. `coverage-require` demands a `remediate` and an
`escalate` case in the main twelve, and the main twelve have neither - ext-seven
carries them, a separate family with its own fingerprint. Rather than soften the
gate, its manifest entry declares `expect_exit: 3` and the reason.

## 0.1.30 - a cloned tree is not a broken tree

The mirror is public, so the first thing a reviewer does is clone it, and the
first command they run is the self-check. That is how this was found:

```
$ git clone https://github.com/zhaoxinghua09-cell/wg2-d5-fixtures
$ cd wg2-d5-fixtures && python audit_defects.py
D28 caught - unlisted file present: .git/packed-refs
RESULT: FAIL (caught 29/29, clean control FAILED)
```

All twenty-nine defects were still caught. The *control* failed, because the
clean tree had a `.git` directory and the unlisted-file scan counted its objects.
A reviewer would have read that as "this package is broken", when the package was
fine and the scanner was wrong - the same mistake as the `__pycache__` bug in
0.1.27, one layer out. A good tree must not go red because it was used.

`validate_manifest.py` and `pack.py` now skip `.git`, `.hg` and `.svn` alongside
`__pycache__`, in both the nested-artifact scan and the unlisted-file scan.
No verdict moved: `66ceafe5...` / `42488eeb...` / `bf4878dd...`.

## 0.1.31 - the clone must equal the zip

A digest-pinned package has one quiet enemy: the reader's own tooling. Git for
Windows rewrites LF to CRLF on checkout by default, so a reviewer who clones the
mirror and then runs the self-check would see D29 - "CRLF in a shipped text file"
- and conclude the package was sloppy, when the CRLF was created by their git two
seconds earlier. We spent the morning repairing exactly that defect; shipping a
package that can manufacture it on checkout would be careless.

So the package now carries `.gitattributes`:

```
* -text
```

No end-of-line conversion for any path, on any platform. The file is declared in
the manifest like every other file, so it is pinned too. Verified by cloning a
local repository and running the self-check inside the clone, not by trusting the
setting.

## 0.1.32 - the count, again

0.1.31 made the package 24 declared files by adding `.gitattributes`; the README
still said 23. `check_claims.py` caught it on the anonymous re-run rather than
here:

```
- claim 'files': the README does not contain 'manifest files: 42'; the prose and
  the package disagree
```

Third drift in one day, all in the same direction: the artifact moved, the
sentence did not. The fix is ordering rather than care - the counting checker now
runs before the archive is built:

```
python d5_lint.py . --run --twice
python pack.py ../d5-fixtures-0.1.32.zip
python d5_lint.py ../unpacked --run --twice
```

## 0.1.33 - the ninth case

Issue #13 (Lars Kroehl, MolTrust) separates "the lookup was never attempted" from
"the lookup was attempted and nothing came back". Both were being written down as
indeterminate; the owners differ - a deployment gap versus the status service - and
draft-kroehl-agentic-trust-aae-03 5.2 wants the first to fail closed rather than
report a check that did not happen.

Our own record showed the hole plainly: 10 attempted with result, 2 attempted
without result, **0 never attempted**. So the twelfth-and-a-half case became the
ninth extension case, E9, with its own clause (`C-EXT-LOOKUP`) and a ninth seeded
defect, X9, which records the never-attempted lookup as an attempted one. X9 is
caught as `derived unknown, expected block`.

The extension fingerprint moves with it - `fe634659...` replaces `bf4878dd...`,
because the set changed. The main twelve and the pair family are untouched, which
is the whole reason the families keep separate fingerprints.

## 0.1.34 - the competitor's best sentence, made testable

`chengkangchu-dotcom/Multi-Level-Delegated-Authorization` (v1.0, 20 Nov 2026) states its first
requirement formally:

    EnvelopeAllows(G_child, x, c) implies EnvelopeAllows(G_parent, x, c)

That is the strongest sentence in any of the submissions we have read, and it is prose. Read as a
test it is a decision procedure: six rules, and each rule can be shown to matter by deleting it.

So `attenuation/` holds seven cases over six rules - action widening, resource widening, a raised
ceiling, an inherited prohibition granted by a narrower child, an unknown critical constraint, and
a depth that does not decrease - plus `--self-test`, which drops one rule at a time and fails if
any rule can be removed without changing a verdict. A rule that survives that is not a rule.

The requirement is theirs and the README says so in the first paragraph. The encoding, the cases
and the rule-drop test are ours. Two readings we chose, and would rather have argued than
assumed, are written down in the same README: a prohibition binds the (action, resource) pair
regardless of the child's positive list, and "depth shall decrease" means strictly less, not one
less.

Attenuation fingerprint `24fd5f30...`; main twelve, pair and ext untouched.

Also corrected: the `ext-check` entry still said "eight extension cases" after 0.1.33 made it
nine. The linter did not catch it because it does not read prose in `requires`; `check_claims.py`
does now, which is why it is a separate line in this version rather than a silent edit.

## 0.1.35 - the chain

0.1.34 put R1 into cases, one hop at a time. The proposal that states R1 calls itself *multi-level*,
and one hop is where a checker can be confidently wrong: a grandchild can satisfy every rule
against the root while exceeding what its own parent granted. Twelve of the last twenty-four hours
were spent finding that our set had no chain at all; leaving the checker single-step would have
been the same mistake one layer down.

So the parent of a grandchild is now the **composed** envelope of its ancestors - intersection of
what each permits, union of what each forbids, tightest amount and window:

- **A8** a properly narrowed grandchild (100, `acct-1`, depth 1) is allowed.
- **A9** the grandchild asks for 300: above its parent's 200, below the root's 500.
- **A10** the grandchild reaches `acct-2`, which its parent withheld but the root covers.

A9 and A10 pass every check run against the root. That is the whole argument: without composition,
an intermediate grant's restriction is recoverable by delegating one more hop.

`--self-test` gained a seventh entry, `composition`, and it flips A9 and A10. A rule-drop list that
skipped it would have passed while testing nothing about chains - so the self-test counts as a
control over its own scope, not just over the rules it lists.

Attenuation fingerprint `24fd5f30...` -> `550100c3...`: the cases changed, so the fingerprint must.
Ten cases, seven rules, eight clauses, three of the cases two-hop.

## 0.1.36 - a bad hop in the middle

A11 exists because two hops do not settle the question. The middle grant in A11 restores `transfer`,
which its own parent had dropped. Verified hop by hop against the immediate parent, that middle
grant is invalid but the leaf is fine, so a checker that trusts each hop passes the leaf. Verified
against the composed envelope of all ancestors, the leaf is refused.

That is the case that separates composition from per-hop checking, and it is the one to hand a
reader who wants to see why the composition rule exists - not A9, which two hops already catch.

A12 is the counterpart: three honest hops, depth 3 to 0, allowed. It exists so the three-hop
machinery has a passing case and not only a failing one.

Twelve cases, seven rules, eight clauses. `composition` now flips three cases (A9, A10, A11).
Attenuation fingerprint moves `550100c3...` -> `2278ff7e...`.

## 0.1.37 - a second implementation, and how the claim is phrased

The strongest comparison for this work is not another WG2 submission. `draft-davliatshin-oauth-
attenuation-chains-report` (Nov 2026) ships a TypeScript verifier as an executable specification
and reports its interop result as **"229 of 229 verdicts agree on the first run, 0 skipped, no check
adjusted to a vector"**, against 229 JWS vectors pinned by SHA-256 from a third-party suite.
`pagopa/wallet-conformance-test` numbers its tests (CI_063, CI_082b, CI_082i) so a disagreement can
be cited line by line.

That is the standard for a claim about verdicts, and we were not meeting it: one implementation,
no second path, no report shape.

`attenuation/second_opinion_attn.py` is a second implementation over the same twelve cases,
deliberately built the other way round - it evaluates every predicate against the composed envelope
and then reports the highest-priority failure, where the primary checker walks a rule list and
returns at the first. Its report reads `compare: 12/12 agreed, 0 skipped`.

What it is not, said in the file and here: **same author, same session**. Two implementations rule
out a coding mistake in one of them. They do not rule out a shared misreading of R1, and they are
not an independent re-run. The distinction is the same one we have been holding everywhere else,
and inventing a stronger phrase for a weaker fact is exactly the failure this package is written
against.

## 0.1.38 - a second path in every family

After 0.1.37 only the attenuation family had a second implementation, which is the wrong family to
single out: it is the one carrying our strongest claim. All four have one now, each written to a
deliberately different route from its primary checker.

| family | second path | route it takes instead | result |
|---|---|---|---|
| main twelve | `second_opinion.py` | recomputes binding, inclusion, rotation agreement from the raw set | 10 agreed, 2 out of reach (verdict turns on a signature this path does not verify), 0 disagreed |
| `pair-revocation/` | `second_opinion_pair.py` | signature table on (lookup attempt, grant status), unknown branch refuses | 4/4 agreed, 0 skipped |
| `ext-seven/` | `second_opinion_ext.py` | collects every satisfied condition then takes the highest priority; effect from a table keyed on (record, ack) | 9/9 agreed, 0 skipped |
| `attenuation/` | `second_opinion_attn.py` | all predicates first, highest-priority failure; envelope folded leaf-to-root | 12/12 agreed, 0 skipped |

`python second_opinion_all.py` prints the whole thing as one line:

    second paths: 37 cases, 35 agreed, 2 out of reach, 0 disagreed, 0 skipped

Two out of reach is reported as two out of reach. It is not folded into agreed, and no case is
reclassified to make the line cleaner.

What this does and does not buy, said in every one of the four files: four routes by **the same
author in one session**. They catch a mistyped field, a branch in the wrong order, a rule that only
fires because a default happened to be right. They do not catch a reading of the rules that all four
routes share, and they are not an independent reproduction. `no check adjusted to a vector` is the
phrase the IETF report uses; ours is `no case reclassified to make the line cleaner`, and both are
claims about our own conduct, not about the world.

## 0.1.39 - one citable index

Every case already had a stable id inside its family. What was missing is a single place to look one
up, which is what makes an objection answerable: `pagopa/wallet-conformance-test` can be argued with
because a disagreement has a number (CI_063, CI_066, CI_082b), and `draft-baur-pap` prints its
conformance matrix in an appendix.

`CASES.md` is the table: 37 rows, `id | clause | what it asserts | expected`, four families. `index.json`
is the same data machine readable, with the sha256 of each source file. Both are generated by
`make_index.py`, never edited by hand.

The reason to generate rather than write it: the index must not be able to drift from the artefact.
`make_index.py` runs each family's checker, extracts the ids it actually emits, and compares that set
with the set the index claims. A case listed but no longer read, or read but not listed, fails. That
is a build gate, not a comment.

What the index deliberately does not do: it does not list the nine seeded defects in `defects.json`
(X1-X9) as cases, because they are attacks on the checker rather than cases a deployer would run, and
mixing them into a table a reviewer cites would inflate the count. It does not list the twelve lint
negatives either, for the same reason. 37 is the number of cases, and it stays that number.

## 0.1.40 - the index was inventing an anchor

The `clause` column of `CASES.md` read `C-MAIN-VECTOR` for the main twelve. No such clause exists in
`clause_index.json`; the main set is anchored by vector id. Deleting the label is the whole fix, but
the failure is worth describing because it is the failure mode this whole package is written against:
a plausible-looking identifier that resolves to nothing.

The main twelve now read `— (none)`, and `index.json` records `"clause_anchor": null` with an explicit
`anchor_note` saying the main set is anchored by vector id and by the statement it names. The other
three families keep real anchors, and those were checked against `clause_index.json` / their own
`clauses.json` when the index was generated.

Within an hour of existing, the index caught two errors in itself - a placeholder anchor here, and a
verifier that matched nothing because of a two-space assumption before it. Both were found by running
the thing rather than reading it.

## 0.1.41 - branches, not just chains

Fourteen of the sixteen attenuation cases were a line: root -> child -> grandchild. A line is the easy
shape. An agent that holds grants from two upstream parties at once is the normal shape, and there the
constraint changes from "inside its parent" to "inside every parent": intersection of what each
allows, union of what each withholds.

| case | what it does | rule |
|---|---|---|
| A13 | two parents, only one grants `write`; the agent asks for `write` | `actions` |
| A14 | `acct-1` from one parent, `acct-2` from the other; it asks for `acct-1` | `resources` |
| A15 | one parent grants `transfer` on `acct-1`, the other grants it and withholds it | `prohibition` |
| A16 | both grant `read` on `acct-1` to 200 and 300; it asks for 150 | allow |

The rule `multi_parent` folds the parents before any predicate runs. `--self-test` drops it, which
means falling back to the first parent only - precisely what a single-parent checker does - and A13,
A14 and A15 flip to allow. Eight rules now, all eight load-bearing.

A16 is there so the branch set is not all refusals. A rule that only ever says no is not
discriminating.

The second path agrees 16/16, and the aggregate across four families is now
`41 cases, 39 agreed, 2 out of reach, 0 disagreed, 0 skipped`.

One attribution that has to stay precise: R1 of `chengkangchu-dotcom/Multi-Level-Delegated-
Authorization` v1.0 is where "multi-level" comes from, but it does not say how two parallel
delegations compose. The branching reading is ours, and the family README says so.

## 0.1.42 - three parents, and a loop

Two shapes that a checker passes everything above and still gets wrong.

| case | what it does | rule |
|---|---|---|
| A17 | three parents, only the **first** grants `write`; the agent asks for `write` | `actions` |
| A18 | A delegates to B, B delegates back to A; the leaf asks for `read` inside what the loop allows | `acyclic` |

A17 is there because folding is only a fold if it is written as one. A checker that special-cases
"when there are two parents, compare against both" passes A13, A14 and A15, then grants A17 without
ever looking at the third parent.

A18 is mutual re-delegation: no root, therefore no envelope, therefore no way to satisfy the first
sentence of `C-ATT-ATTENUATION` - so the verifier rejects. `acyclic` refuses before any predicate
runs. Drop the rule and the checker folds the loop, computes an envelope and grants the leaf; the
failure is silent, which is the whole point of having a case for it.

Nine rules, and `--self-test` drops each: A18 flips with `acyclic`, A17 with `multi_parent`. The
second path agrees 18/18; the four-family aggregate is
`43 cases, 41 agreed, 2 out of reach, 0 disagreed, 0 skipped`.

Neither shape is in R1. The proposal describes a chain; it does not describe three parents or a
cycle - the family README says so, and `C-ATT-CYCLE` is marked ours with no external source.

## 0.1.43 - a revoked ancestor, and an extension in the middle

| case | what it does | rule |
|---|---|---|
| A19 | the middle grant was revoked on 2 December; every field of the leaf still sits inside it | `revoked_ancestor` |
| A20 | three hops, and the **middle** carries an unknown critical extension | `unknown_critical` |

A19 separates "compares fields" from "establishes the grant". Nothing about the leaf is wrong - actions,
resources, amount, window, all inside the revoked parent. A checker that walks the chain field by field
grants it, and that is precisely what revocation means: the fields do not change, the grant stops
authorizing.

A20 is the same trap one layer up. A5 puts the unknown critical extension at the root, where a checker
that reads the first envelope cannot miss it. A20 puts it in the middle of a three-hop chain; composition
has to carry it upward, and a checker that validates only the envelopes it touches first never sees it.

Ten rules, all ten load-bearing. `unknown_critical` now flips A5 and A20; `composition` flips four
cases including A20. The second path agrees 28/28; the aggregate is
`53 cases, 51 agreed, 2 out of reach, 0 disagreed, 0 skipped`.

Attribution: R1 gives the subset sentence; the revocation half is read from R2 of the same proposal
(identity and lifecycle), and that reading is ours. A19 as a fixture is ours.
