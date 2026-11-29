# PostgreSQL 时间点恢复

此流程面向持有加密归档仓库和独立恢复环境的运维人员。G4 现有 PostgreSQL 镜像仍可用于逻辑备份。启用连续归档前，须在受审阅的 PostgreSQL 17 环境安装 pgBackRest 并验证其版本、归档目录、权限和容量。

## 启用归档

1. 以 PostgreSQL 运行账号准备独立仓库目录和配置父目录，权限为 `0700`。将高熵随机仓库口令放入该账号的 `0600` 私有文件。密钥和备份仓库分别保全。
2. 用 `python scripts/g4_pitr.py prepare` 生成配置，提供 `--primary-dir`、`--repository`、`--cipher-file`、`--target-dir` 和 pgBackRest 可执行文件的 `--pgbackrest` 绝对路径。在同一运行环境用 `validate --config <配置目录>/pgbackrest.conf` 比较配置和 PostgreSQL include。使用自定义 pgBackRest 路径时，验证也使用同一路径。
3. 经审阅的数据库变更应引用生成的 `postgresql-archive.conf`。在受控环境运行 pgBackRest 的 `stanza-create`、`check` 及首份 `backup --type=full`，共同使用生成的配置、空私有 include 目录及 `adc` stanza。后续按备份保留策略定期执行全量备份并监测归档滞后、失败次数、容量和异地副本。仓库使用 AES-256 加密，默认保留七份全量备份及对应 WAL。

`archive_timeout=300` 将有写入的 WAL 段切换目标设为五分钟。实际恢复点还受归档完成时间、独立仓库可用性和对象保全影响。部署签收需结合实际归档和跨环境恢复结果。[pgBackRest 加密仓库与归档](https://pgbackrest.org/user-guide.html)

## 恢复演练

选取已发生且带时区的恢复时刻，准备该时刻经审核的 V2 双摘要。可在暂停业务写入的演练源上用 `scripts/recovery_facts.py` 采集。数据库快照中的外置对象需通过独立对象备份恢复，或访问已验证的独立私有副本。使用本地存储时，恢复运行账号需要拥有副本的私有目录和文件。

先用 `plan` 核对配置和目标，再用同组参数执行 `restore`。两个命令均要求 `--config`、`--target-dir`、`--target-time`、`--facts`。可用 `--backup-set` 和 `--timeline` 固定经审核的备份和时间线。执行另需 `--pg-ctl` 绝对路径、`--database` 以及该隔离数据库的 `--user`。目标必须是私有目录下从未使用的子目录。

恢复过程通过私有 Unix socket 启动独立实例，在时刻到达后暂停重放，校验业务表及外置对象的大小和 SHA-256，随后停止实例。缺失对象、摘要差异或无法暂停均拒绝生成成功回执。正式环境的服务切换和恢复审批由部署流程负责。[pgBackRest 时间点恢复参数](https://pgbackrest.org/command.html)

共享缓存、令牌刷新租约和 PDF 工作租约的表结构仍参与校验。这些短期内容不参与业务摘要，也不打入逻辑备份。物理 WAL 和快照必须整体保存在加密仓库，演练实例保持暂停且不启动应用。
