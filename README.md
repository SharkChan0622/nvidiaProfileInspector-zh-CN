# NVIDIA Profile Inspector 简体中文界面（自动构建）

非官方社区汉化仓库，基于 [Orbmu2k/nvidiaProfileInspector](https://github.com/Orbmu2k/nvidiaProfileInspector) 的 MIT 源码。

> 和官方英文版相比，这个仓库只做三件事：
> 1. 用 `translations/` 里的翻译表把界面和常用设置改成简体中文；
> 2. 把程序内的更新源改到本仓库；
> 3. 用 GitHub Actions 自动跟随上游版本构建并发布新的 Release。

## 下载 / 首次安装

到本仓库的 **Releases** 下载 `nvidiaProfileInspector.zip`，退出旧程序后解压覆盖到
你之前的 `nvidiaProfileInspector_zh-CN` 目录即可。不要覆盖官方英文原版。

首个中文构建（`v3.0.2.4`，基于上游 `v3.0.2.3`）把更新地址改成了本仓库。
之后在程序内勾选「启动时检查可用更新」，就能像官方版一样检查并安装后续中文版。

## 版本号说明

本仓库的**上游版本始终是 Orbmu2k 的 Release 版本**；例如首个中文包的上游版本是
`v3.0.2.3`。Release 标签和 exe 文件版本里的 `v3.0.2.4` 是给 NPI 自动更新器用的
**中文构建号**，不是上游版本号：

- NPI 自带的更新检查只认四段数字的 `System.Version`，并且只有 `最新版本 > 当前版本`
  才会提示更新；如果中文版沿用 `v3.0.2.3`，程序会永远认为已经是最新，拉不到中文包。
- 所以自动构建会在上游版号基础上把最后一段 +1（`3.0.2.3` → `3.0.2.4`），并在
  Release 标题和正文里标明真正的上游标签。请以 Release 的 **Upstream tag** 为准。

## 自动更新怎么工作

- 上传到 `main` 分支、每天 UTC 03:17 的定时任务、以及手动运行 `workflow_dispatch`
  都会执行 `.github/workflows/build-release.yml`。
- 脚本读取 Orbmu2k 的最新 Release 标签，与最近一次中文版 Release 正文里的
  `Upstream tag:` 对比。
- 上游有更新时：下载该标签的源码 → 套用 `translations/` → 修改更新地址和版本号
  → 在 Windows runner 上编译 → 发布一个**非预发布**的 GitHub Release，资产名为
  `nvidiaProfileInspector.zip`。
- 中文构建号使用纯数字四段，例如上游 `v3.0.2.3` 对应的首个中文包是 `v3.0.2.4`，
  保证 NPI 自带的 `System.Version` 比较能识别；这不是上游的新版本号。
- 上游没变化时脚本直接退出；如需强制重新生成中文包，在 Actions 页面手动运行
  workflow 并把 `force` 设为 true。
- 从 `v3.0.2.5` 起，程序内更新检查读取仓库根的 `latest.json` 原始文件，不再调用
  `api.github.com` 的 Release 接口。这样不会碰到 GitHub 未登录 API 的
  **60 次/小时/IP** 限额，也就不会因此显示 `Unavailable / 无法读取发布信息`。
  工作流在发布新 Release 后会更新这个清单。

## 汉化范围

- 界面 XAML 文本与约 180 条 C# 消息
- “常用 (CSN)”设置名 115/117 项、7 个分组
- 分组名（`Reference.xml` 的 11 个）和常见枚举值
- 术语参考官方 NVIDIA App 简体中文，例如：
  垂直同步 / 电源管理模式 / 最高性能优先 / 低延迟模式 / 各向异性过滤 /
  纹理过滤 - 质量 / 最高帧率设置 / 着色器缓存

**未汉化：** 长篇英文 Description、`Reference.xml` 中底层/隐藏设置名、大多数选项值；
`Smooth Motion - Flip Metering 0/1` 两项保留英文避免误译。
新版本新增的英文文本如果不在翻译表里会保留英文，需要补译。

## 文件

| 文件 | 用途 |
| --- | --- |
| `translations/*.json` | 界面、消息、常用设置名的翻译表 |
| `scripts/build_release.py` | 下载上游标签源码、套翻译、编译、发布 |
| `.github/workflows/build-release.yml` | 自动/手动触发构建 |
| `latest.json` | 由工作流维护的中文版更新清单（更新检查读取它） |

## 说明

本项目不是 NVIDIA 或 Orbmu2k 的官方发布；原始版权归 Orbmu2k 及贡献者所有，
遵循 [LICENSE](LICENSE)（MIT）。翻译改动同样以 MIT 许可提供。

## 许可

- 上游源码和设备配置说明按 **MIT License** 发布，版权为 `Copyright (c) 2016 Orbmu2k`；
  本仓库保留完整的 [LICENSE](LICENSE) 文件。
- MIT 允许使用、修改、再发布，条件是随副本附带版权声明和许可声明。因此每个
  Release 的中文压缩包也包含完整 `LICENSE` 文件和 README。
- NVIDIA、NVIDIA Profile Inspector 等名称仅用于说明这个非官方汉化所基于的项目，
  不表示 NVIDIA 或原作者对本仓库的认可或背书。
