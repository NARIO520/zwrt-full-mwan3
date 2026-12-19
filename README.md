# zwrt-full-mwan3

GitHub Actions 在线编译 [fxfall/ZWRT](https://github.com/fxfall/ZWRT) 的 **STAR SG350H** 与 **ZTE ZXHN F7005MV3** 的 **full + mwan3 + maofan 版**固件。

**纯上游编译**：直接克隆上游 `next` 分支，不打补丁、不注入 `files/`、不改任何源码，只用 `.config` 选目标与软件包；仅把 feeds 中的 `mwan3` / `luci-app-mwan3` 替换为纯 nftables 重构版（上游 issue [#51](https://github.com/fxfall/ZWRT/issues/51) / [#56](https://github.com/fxfall/ZWRT/issues/56) 推荐）。

## 工作流

| 工作流 | 机型 |
|---|---|
| `Build ZWRT SG350H full + mwan3 + maofan (18 packages)` | `star_sg350h`（SG350H） |
| `Build ZWRT F7005MV3 full + mwan3 + maofan (18 packages)` | `zte_f7005mv3`（F7005MV3） |

- 两个机型**共用同一个 Release**，tag 统一为 `zwrt-full-mwan3-<上游提交日期>-<sha>`（自定义 tag 时两个机型请填同一个值）
- 发布阶段两个工作流共用同一发布锁（`publish-full-mwan3-release`），串行合并：先完成的机型创建 Release 并上传自己的 zip，后完成的机型自动合并上传并重写 Release 说明，两个机型的资产同时保留
- 仓库只保留最新 **3 份** Release（按 Release 实际发布时间清理，含自定义 tag）
- 每个机型每次构建产出一个压缩包，文件名带 `-full-mwan3` 后缀，例如 `zwrt-zte-zx279133-zte_f7005mv3-squashfs-sysupgrade-full-mwan3.zip`
  - 压缩包内含：`*-sysupgrade-full-mwan3.bin`、`*.manifest`、`profiles.json`、`sha256sums`；解压后可执行 `sha256sum -c sha256sums` 校验
- 不生成 `initramfs.itb`（救砖镜像请用对应仓库的 plain 版）
- 修改 `.md` 或工作流文件本身不会自动触发构建

## 编译内容

在 ZWRT full 版的 8 组 12 个插件基础上，**额外加入 mwan3 多拨 / 负载均衡（2 个包）与 MaoFan 主题（4 个包）**，共 10 组 18 个包：

- `luci-app-zte-iptv` + `zte-iptv-omcproxy` + `zte-iptv-msd` — ZTE IPTV（二层桥 / fw4 组播代理 / MSD Hub）
- `luci-app-prism` — 轻量透明代理路由 + NPU TUN 直通
- `luci-app-flowproxy` — FlowProxy 流量分流
- `dae` — eBPF 透明代理
- `mcfast` — 组播入口 eBPF 快转
- `luci-app-lumen` — 轻量纯 C 边缘网关（DNS/DDNS/ACME/TLS 反代/中继）
- `luci-app-zte-mesh` + `zte-meshd` — 统一 Wi-Fi Mesh / 多 OEM 直接入网 / FTTR 控制器
- `luci-app-zte-audit` + `zte-audit` — NPU 协调 L7 行为审计（QUICv2 数据面 / SQM mark / 流式快照）
- `luci-app-mwan3` + `mwan3` — **MWAN3 多拨 / 负载均衡与故障切换**（使用 [dl12345/mwan3](https://github.com/dl12345/mwan3) 的**纯 nftables 重构版** `openwrt-25.12` 分支，mwan3 3.6.x，替换 feeds 自带的旧版 2.12.x iptables-nft 实现）
- `luci-theme-maofan` + `luci-app-maofan` + `maofan-data` + `maofan-stun` — **MaoFan（猫鼬 / 猫点饭）主题与家庭网络仪表盘**（来自 [huladabang/luci-theme-maofan](https://github.com/huladabang/luci-theme-maofan)，固定提交 `fbabd51`，Apache-2.0；首次启动默认启用主题，可在 LuCI 中切换；不额外引入 `nlbwmon` 时自动使用内核 conntrack 统计）

为支持 eBPF 额外启用宿主 LLVM 工具链（`CONFIG_BPF_TOOLCHAIN_HOST=y`）与内核 `CONFIG_KERNEL_DEBUG_INFO_BTF=y`；
编译后会强制校验 manifest 中 18 个包全部进镜像、内核 BTF 已落地，缺一即失败。

## 编译加速

工作流内置 `dl/` 与 `.ccache` 双缓存（参考上游 issue [#269](https://github.com/fxfall/ZWRT/issues/269)）：

- `CONFIG_DEVEL=y` + `CONFIG_CCACHE=y`
- `CCACHE_COMPILERCHECK=content`、`CCACHE_SLOPPINESS=file_macro,locale,time_macros`、`CCACHE_MAXSIZE=2G`
- 发布阶段自动清理旧缓存，按分组各保留最新 1 份（`dl` 按机型+变体、`ccache` 按机型）

## 触发方式

- **Actions → 选对应工作流 → Run workflow**
- `tag` 输入可选：留空自动生成 `zwrt-full-mwan3-<上游提交 UTC 日期>-<短sha>`（两个机型相同）；填了则用自定义 tag，两个机型应填相同值才会合并在同一 Release
- 编译成功后自动发布到 **Releases**，同名 tag 重复构建会覆盖资产
- 同时上传 Actions artifact（保留 30 天），失败时额外上传 `build.log` / `defconfig.log`（保留 7 天）

## 刷机红线

TTL 刷机教程与分区说明见上游 [`docs/README.md`](https://github.com/fxfall/ZWRT/blob/next/docs/README.md)。
本仓库只负责编译，**不保证**刷机安全性；刷机前务必通读上游文档。
