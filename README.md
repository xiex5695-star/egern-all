# egern-all

个人 Egern 规则中台仓库：

- `rules/`：由 GitHub Actions 每天北京时间 **09:00** 自动从上游同步并做防空/格式校验的 Egern 原生 `.yaml` 规则集（数据源：`Valiumlove/MultiClientProxyCore`、`SukkaW`、`luoxmc`）。
- `custom/`：个人手工维护的 Egern 原生 `.yaml` 规则集（`Muse.yaml`、`linuxdo.yaml`、`whatsapp.yaml`、`lan.yaml`），不会被自动同步脚本覆盖。
- 根目录 `.list` / `whatsapp.yaml`：兼容旧配置的已修复规则文件。
