# egern-all

个人 Egern / Loon 规则中台仓库：

- `rules/`：由 GitHub Actions 每天北京时间 **09:00** 自动从上游同步并做防空/防污染校验的 Egern 原生 `.yaml` 规则集（数据源：`Valiumlove/MultiClientProxyCore`、`SukkaW`、`luoxmc`）。
- `loon/`：与 `rules/` 同源清洗、同步生成的 Loon 原生 `.list` 规则集（含 `Amazon`、`Apple`、`AppStore`、`China`、`Anthropic`、`Grok`、`AI_Common`、`AntiReqStorm`、`Pixiv`、`Binance` 等，每天 09:00 自动同步）。
- `custom/`：个人手工维护的 Egern 原生 `.yaml` 规则集（`Muse.yaml`、`linuxdo.yaml`、`whatsapp.yaml`、`lan.yaml`），不会被自动同步脚本覆盖。
- 根目录 `.list` / `whatsapp.yaml`：兼容旧配置与 Loon 自定义规则（`Muse.list`、`linuxdo.list`、`whatsapp.list`、`lan.list`）。
