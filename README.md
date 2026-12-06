# 成都台商燃气 · Home Assistant 集成

把「成都台商燃气微网厅」的账户余额、欠费和最近抄表数据接入 Home Assistant。

> 本项目为非官方逆向实现，仅用于个人在家用 HA 中查看自己的燃气数据，与燃气公司无任何关联。

## 功能

- 在 HA 界面里输入手机号、密码和缴费户号完成登录，**不需要改 `configuration.yaml`**
- token 约 30 分钟过期，集成会自动重新登录，无需手工维护 token
- token 会缓存在 HA 本地，重启 HA 不会重复登录，降低触发服务端风控的概率
- 默认每 24 小时刷新一次（即每天登录一次），可在选项里调整（1–168 小时）。燃气服务端有登录频率限制，不建议调得太短

### 传感器

| 实体 | 说明 | 单位 |
| --- | --- | --- |
| `sensor.account_balance` | 账户余额 | ¥ |
| `sensor.arrears` | 欠费金额 | ¥ |
| `sensor.last_balance` | 上期余额 | ¥ |
| `sensor.last_mr_num` | 上次抄表底数 | m³ |
| `sensor.last_amount` | 上次用气量 | m³ |
| `sensor.last_mr_date` | 上次抄表日期 | — |
| `sensor.bill_month` | 账单月份 | — |
| `sensor.meter_code` | 表具编号 | — |
| `sensor.raw` | 接口原始响应（排查用） | — |

## 安装

### 方式一：HACS

1. HACS → 右上角菜单 → 自定义仓库 → 添加本仓库，类别选 `Integration`
2. 搜索「成都台商燃气」并安装
3. 重启 HA

### 方式二：手动

把 `custom_components/cd_taishang_gas` 整个目录复制到 HA 配置目录的 `custom_components/` 下，然后重启 HA。

## 配置

设置 → 设备与服务 → 添加集成 → 搜索「成都台商燃气」：

- **名称**：设备名称，默认「台商燃气」
- **手机号 / 密码**：微网厅登录凭据
- **缴费户号**：微网厅「我的」页面中显示的户号
- **域 ID**：成都台商燃气为 `2124`，其他燃气公司可能需要调整
- **更新间隔**：默认 2 小时

提交时会先用接口校验账号；校验失败会提示「账号或密码错误」或「接口请求失败」。

密码只保存在 HA 的 `.storage/core.config_entries` 中，不会写入本仓库或任何日志文件。

## 实现说明

接口来自 H5 站点 `http://wx.xycdts.qjcode.com/`：

- 登录 `/login/doLoginByPwd`：手机号和密码用 AES-128-ECB（PKCS7、Base64）加密后作为 query 参数，密钥来自前端构建常量
- 余额 `/gascard/findCode?code=<户号>`
- 欠费 `/topInfoShow/findUserTopicInfo?userCode=<户号>`
- 抄表 `/readMeter/lastNum?payCode=<户号>`

请求头固定带 `part: WECHAT` 和 `domainId`。token 有效期从 JWT 的 `exp` 字段读取，剩余不足 2 分钟时提前续期。

## 已知限制

- 账单明细接口 `/ongas/bill` 对部分账号返回「查询失败」，疑似需要微信 OAuth 绑定，因此本集成不提供历史账单列表
- 燃气公司服务端有登录频率限制。短时间内多次登录（例如反复重启 HA、频繁修改配置）可能返回「登录异常」，此时请暂停一段时间再试，或在微信微网厅里确认账号状态
- 燃气公司若修改前端接口或密钥，集成需要跟进适配

## 许可证

MIT
