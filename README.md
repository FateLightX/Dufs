# Dufs for OpenWrt

[`JunWan666/dufs`](https://github.com/JunWan666/dufs) v1.1.0 的 OpenWrt 25.12 / 24.10 打包与 LuCI 界面。中文 Web UI、WebDAV、网页首次初始化管理员。

## 安装

从 [Releases](https://github.com/FateLightX/Dufs/releases/latest) 下载对应架构的包。

### OpenWrt 25.12（apk）

```sh
apk add --allow-untrusted ./dufs-1.1.0-r1_x86_64.apk ./luci-app-dufs-1.1.0-r1_x86_64.apk
```

aarch64_cortex-a53 将文件名中的 `x86_64` 换成 `aarch64_cortex-a53`。

### OpenWrt 24.10（ipk）

```sh
opkg install ./dufs_1.1.0-r1_x86_64.ipk ./luci-app-dufs_1.1.0-r1_x86_64.ipk
```

安装后在 LuCI 的「服务 → Dufs」中启用并配置。

## 配置说明

- `认证用户`（`auth`，对应 `-a`）留空时，首次打开 Dufs Web 界面会要求设置管理员密码；密码以哈希保存在 `<挂载路径>/.dufs-admin.json`，该文件自动隐藏且直接请求返回 404。
- 配置任意 `认证用户` 后，网页首次初始化与网页改密自动禁用（`-a` 优先）。
- `挂载路径` 必须可写且持久（网页初始化要写入 `.dufs-admin.json`），默认 `/mnt`。
- 首次初始化在服务开放期间任何能访问端口的人都能抢先设置；建议先配好账号，或只监听内网。
- `允许查询文件哈希` 对应 `--allow-hash`；`允许所有操作` 会包含哈希权限。

## 构建

建议在 Linux x86_64 构建服务器上使用 `~/.cargo/bin/cargo-zigbuild` 编译 musl 静态二进制：

```sh
git clone --branch v1.1.0 https://github.com/JunWan666/dufs.git dufs-src
sh scripts/build-dufs.sh dufs-src artifacts/bin
```

生成安装根目录并打包（需要 apk-tools 3）：

```sh
python3 scripts/build-root.py build/root-dufs-x86_64 --package dufs \
  --binary artifacts/bin/dufs-x86_64
python3 scripts/pack.py dufs build/root-dufs-x86_64 dist/x86_64/dufs-1.1.0-r1.apk \
  --arch x86_64 --apk /path/to/apk-tools-3/apk
python3 scripts/build-root.py build/root-luci --package luci-app-dufs
python3 scripts/pack.py luci-app-dufs build/root-luci dist/x86_64/luci-app-dufs-1.1.0-r1.apk \
  --arch x86_64 --apk /path/to/apk-tools-3/apk
```

用 ImageBuilder 生成包含两个包的固件：

```sh
sh scripts/build-image.sh /path/to/openwrt-imagebuilder-25.12.6-x86-64.Linux-x86_64 \
  dist/x86_64 luci-app-dufs
```

## 验证

```sh
sh scripts/check.sh
```

覆盖：JS 语法与 Node 桩运行、PO 翻译覆盖、UCI/init 一致性、`--allow-hash`/默认端口检查。

已完成的构建验证：

- x86_64 / aarch64 musl 静态二进制（6.4 MB / 5.1 MB）。
- ImageBuilder 25.12.6 x86_64 generic 构建成功，manifest 含 `dufs 1.1.0-r1` 与 `luci-app-dufs 1.1.0-r1`。
- apk db 属主 `0:0`，`luci-app-dufs` 依赖 `dufs luci-base`。
- 二进制功能：health 200、网页初始化 200、`.dufs-admin.json` 直接访问 404、带认证 200、无认证 401。
- 已在 OpenWrt SNAPSHOT x86_64（apk-tools 3）上实际安装，LuCI 文件与开机链接正常。

## 许可与来源

本仓库包含不同许可的组件，详见 [`LICENSES.md`](LICENSES.md)：

- `dufs` 服务源码：[`JunWan666/dufs`](https://github.com/JunWan666/dufs)（MIT OR Apache-2.0），基于 [`sigoden/dufs`](https://github.com/sigoden/dufs)。
- LuCI 视图与翻译：基于 [`immortalwrt/luci`](https://github.com/immortalwrt/luci) 的 `luci-app-dufs`（Apache-2.0）。
- init / UCI 配置：基于 [`openwrt/packages`](https://github.com/openwrt/packages) 的 `net/dufs`（GPL-2.0-only）。
- 打包脚本：MIT。

## 注意

`JunWan666/dufs` v1.1.0 基于上游 0.46.0，未包含上游 0.47.0 的若干安全修复（路径 ACL 绕过、panic 等）。公网或多用户环境请评估风险。

另：fork 的 `Cargo.toml` 已是 `1.1.0`，但 `Cargo.lock` 里 `dufs` 仍是 `0.46.0`，`cargo build --locked` 会失败；本仓库构建时不加 `--locked`。

