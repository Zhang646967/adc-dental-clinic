# 私有二进制存储与恢复校验

本次覆盖网页扫码图、门店与医师图片、医保目录原件、对账单原件、归档 PDF 和病历副本 PDF。网页和小程序维持原有角色、工作区、患者与门店授权。已有 URL 继续由原视图输出内容。数据库仅向既有业务模型增加与源摘要绑定的对象键、SHA-256 和长度。

`ADC_OBJECT_STORAGE_ENABLED=1` 开启新对象写入。默认保留双写，可在验证恢复和回读后设置 `ADC_OBJECT_STORAGE_DUAL_WRITE=0`。有对象键的记录始终从私有存储读取，校验异常立即返回失败。无对象键的历史记录仍从其字段读取。直连 G4 提供本项目的私有对象卷，挂载到同一 Web、PDF 工人和维护进程，目录与文件分别为 0700 与 0600。教师隧道沿用独立配置。

S3 兼容后端使用专用桶、HTTPS 与头部签名。设置 `ADC_OBJECT_STORAGE_BACKEND=s3_compatible`、`ADC_OBJECT_STORAGE_ENDPOINT`、`ADC_OBJECT_STORAGE_ALLOWED_HOSTS`、`ADC_OBJECT_STORAGE_BUCKET`、`ADC_OBJECT_STORAGE_REGION` 并提供私有访问凭据。私网解析还需明确列出获准的 `ADC_OBJECT_STORAGE_PRIVATE_CIDRS`。客户端不签发下载直链，不跟随重定向，条件写入禁止覆盖既有对象。Web、PDF 工人和维护服务需取得同一工作存储配置，恢复目标需使用独立对象副本。

维护账号可运行 `migrate_binaries_to_storage` 补写引用。使用 `--verify` 检查每笔对象，`--purge-legacy` 在逐笔复核后清空冗余字节。该变化释放可复用的数据库空间，磁盘文件的回收时点由后续 PostgreSQL 维护决定。数据库提交失败时可能保留未引用的内容地址对象。孤立对象的保留、回收和备份期限由独立维护流程管理。

恢复回执核对业务表行摘要、结构和引用对象的清单摘要。操作日志只记录类别。缓存、短期租约只保留结构摘要；逻辑备份排除其临时内容。物理备份及 WAL 使用加密仓库。按时间点恢复时使用对应对象快照核对，独立恢复实例在校验前保持暂停。实际 RPO 由 WAL 切段、归档完成和对象备份可用性共同决定。
