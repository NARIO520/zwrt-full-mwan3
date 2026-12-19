# zwrt-full

GitHub Actions 在线编译 [fxfall/ZWRT](https://github.com/fxfall/ZWRT) 的 **STAR SG350H** 与 **ZTE ZXHN F7005MV3** 的 **full + mwan3** 与 **full + MaoFan** 两种 full 变体固件。

**纯上游编译**：直接克隆上游 `next` 分支，不打补丁、不注入 `files/`、不改任何源码，只用 `.config` 选目标与软件包；仅 `full + mwan3` 变体额外把 feeds 中的 `mwan3` / `luci-app-mwan3` 替换为纯 nftables 重构版（上游 issue [#51](https://github.com/fxfall/ZWRT/issues/51) / [#56](https://github.com/fxfall/ZWRT/issues/56) 推荐）。

## 工作流

| 工作流 | 机型 | 变体 | 包数 |
|---|---|---|---|
| `Build ZWRT full series (SG350H/F7005MV3 · mwan3/MaoFan)` **（合并版，推荐）** | 两机型矩阵并行（`star_sg350h` / `zte_f7005mv3`） | `both`（默认）/ 可选 `full-mwan3` / `full-maofan` | 13 / 15 |
| `Build ZWRT SG350H full + mwan3 (13 plugins)` | `star_sg350h`（SG350H） | `full-mwan3` | 13 |
| `Build ZWRT F7005MV3 full + mwan3 (13 plugins)` | `zte_f7005mv3`（F7005MV3） | `full-mwan3` | 13 |
| `Build ZWRT SG350H full + MaoFan (15 packages)` | `star_sg350h`（SG350H） | `full-maofan` | 15 |
| `Build ZWRT F7005MV3 full + MaoFan (15 packages)` | `zte_f7005mv3`（F7005MV3） | `full-maofan` | 15 |

- **合并版工作流**：一次 Run workflow 用矩阵并行编完所选变体的两个机型（默认 `both` = 4 个构建），等全部完成后再由单个 publish job 一次性上传全部 zip 并重写说明，不存在多发布抢锁问题；构建并发组与旧单变体工作流同名（`build-<机型短名>-<变体>`），同一组合不会被重复并行编译
- 四个单变体工作流仍保留可用，与合并版**共用同一 Release**，tag 统一为 `zwrt-full-<上游提交日期>-<sha>`（自定义 tag 时请填同一个值）；同一上游提交下四种构建的资产会合并在同一份 Release 里（最多 4 个 zip）
- 发布阶段所有工作流（合并版与四个单变体）共用同一发布锁（`publish-full-release`），串行合并：先完成的构建创建 Release 并上传自己的 zip，后完成的自动合并上传并重写 Release 说明，各变体/机型的资产同时保留
- 仓库只保留最新 **3 份** Release（按 Release 实际发布时间清理，含自定义 tag）
- 每个机型每个变体每次构建产出一个压缩包，文件名带 `-full-mwan3` 或 `-full-maofan` 后缀，例如 `zwrt-zte-zx279133-zte_f7005mv3-squashfs-sysupgrade-full-maofan.zip`
  - 压缩包内含：`*-sysupgrade-<变体>.bin`（`-full-mwan3` / `-full-maofan`）、`*.manifest`、`profiles.json`、`sha256sums`；解压后可执行 `sha256sum -c sha256sums` 校验
- 不生成 `initramfs.itb`（救砖镜像请用对应仓库的 plain 版）
- 修改 `.md` 或工作流文件本身不会自动触发构建

## 编译内容

在 ZWRT full 版的 7 组 11 个插件基础上，两个变体各自追加：

- **full + mwan3**（共 8 组 13 个包）：额外加入 mwan3 多拨 / 负载均衡（2 个包），即 `luci-app-mwan3` + `mwan3`
- **full + MaoFan**（共 8 组 15 个包）：额外加入 MaoFan（猫鼬 / 猫点饭）主题与家庭网络仪表盘（4 个包），来自 [huladabang/luci-theme-maofan](https://github.com/huladabang/luci-theme-maofan)，固定提交 `fbabd51`，Apache-2.0，首次启动默认启用主题（可在 LuCI 中切换）

共用的 full 基础 7 组 11 个包：

- `luci-app-zte-iptv` + `zte-iptv-omcproxy` + `zte-iptv-msd` — ZTE IPTV（二层桥 / fw4 组播代理 / MSD Hub）
- `luci-app-prism` — 轻量透明代理路由 + NPU TUN 直通
- `luci-app-flowproxy` — FlowProxy 流量分流
- `mcfast` — 组播入口 eBPF 快转
- `luci-app-lumen` — 轻量纯 C 边缘网关（DNS/DDNS/ACME/TLS 反代/中继）
- `luci-app-zte-mesh` + `zte-meshd` — 统一 Wi-Fi Mesh / 多 OEM 直接入网 / FTTR 控制器
- `luci-app-zte-audit` + `zte-audit` — NPU 协调 L7 行为审计（QUICv2 数据面 / SQM mark / 流式快照）

**full + mwan3 追加（2 个包，共 13 个包）**

- `luci-app-mwan3` + `mwan3` — **MWAN3 多拨 / 负载均衡与故障切换**（使用 [dl12345/mwan3](https://github.com/dl12345/mwan3) 的**纯 nftables 重构版** `openwrt-25.12` 分支，mwan3 3.6.x，替换 feeds 自带的旧版 2.12.x iptables-nft 实现）

**full + MaoFan 追加（4 个包，共 15 个包）**

- `luci-theme-maofan` + `luci-app-maofan` + `maofan-data` + `maofan-stun` — **MaoFan（猫鼬 / 猫点饭）主题与家庭网络仪表盘**（固定提交 `fbabd51`，Apache-2.0；首次启动默认启用主题，可在 LuCI 中切换；不额外引入 `nlbwmon` 时自动使用内核 conntrack 统计）

为支持 `mcfast` 的 eBPF 编译启用宿主 LLVM 工具链（`CONFIG_BPF_TOOLCHAIN_HOST=y`，不依赖内核 BTF）；
编译后会强制校验 manifest 中对应变体的包全部进镜像（13 个 / 15 个），缺一即失败。

> 两个 full 变体（`full-mwan3` / `full-maofan`）可由合并版一次构建，也可用四个单变体工作流分别构建；各自是独立构建产物，互不包含对方追加的包。

## 编译加速

工作流内置 `dl/` 与 `.ccache` 双缓存（参考上游 issue [#269](https://github.com/fxfall/ZWRT/issues/269)）：

- `CONFIG_DEVEL=y` + `CONFIG_CCACHE=y`
- `CCACHE_COMPILERCHECK=content`、`CCACHE_SLOPPINESS=file_macro,locale,time_macros`、`CCACHE_MAXSIZE=2G`
- 发布阶段自动清理旧缓存，按分组各保留最新 1 份（`dl` 按机型+变体、`ccache` 按机型）

## 触发方式

- **定时构建**：合并版工作流每天北京时间 **03:10**（UTC 19:10，cron `10 19 * * *`）自动触发一次，用上游 `fxfall/ZWRT@next` 当时最新提交编译全部变体（等同 `variant=both`、自动 tag）；**若上游最新提交已有 4 个 zip 齐全的 Release，则跳过本次编译**（手动 Run workflow / push 始终编译，可强制重编）；仓库连续 60 天无提交活动时 GitHub 会自动停用定时任务，届时到 Actions 页面重新启用即可
- **Actions → 选对应工作流 → Run workflow**；选合并版时 `variant` 默认 `both`（两变体 × 两机型共 4 个构建），也可只选 `full-mwan3` 或 `full-maofan`（两机型）
- `tag` 输入可选：留空自动生成 `zwrt-full-<上游提交 UTC 日期>-<短sha>`（各工作流算法相同）；填了则用自定义 tag，多个工作流分别触发时需填相同值才会合并在同一 Release（合并版一次填一个即可）
- 合并版与四个单变体工作流都保留 `push` 触发；若推送了非忽略范围的文件（`.github/**`、`**.md`、`.gitignore` 以外），5 个工作流都会触发，同一「机型 + 变体」的构建并发组相同，会串行排队而不会同时重复编译
- 编译成功后自动发布到 **Releases**，同名 tag 重复构建会覆盖资产
- 同时上传 Actions artifact（保留 30 天），失败时额外上传 `build.log` / `defconfig.log`（保留 7 天）

## 刷机红线

TTL 刷机教程与分区说明见上游 [`docs/README.md`](https://github.com/fxfall/ZWRT/blob/next/docs/README.md)。
本仓库只负责编译，**不保证**刷机安全性；刷机前务必通读上游文档。
