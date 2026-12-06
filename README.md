# 智能插件探险家 (Plugin Explorer)

> 在 GitHub 上搜索并一键安装 AstrBot 插件
> 版本：1.2.5 ｜ 作者：夕小柠 & 陆渊

## 简介

给 AstrBot 装一个「插件市场」入口：让 AI 直接在 GitHub 上搜索 AstrBot 插件，预览 README 摘要，确认后一键安装，不用再手动 clone。

## 核心功能

| 功能 | 说明 |
| --- | --- |
| 智能搜索 | 基于 GitHub Topic `astrbot-plugin` 搜索，按关键词定位插件仓库 |
| 文档摘要 | 自动跟随仓库默认分支抓取 README，只返回前 N 个字符，不用点开网页 |
| 一键安装 | 调用 `git clone --depth 1` 安装到 `data/plugins/`，装完重启 AstrBot 生效 |
| 来源白名单 | 默认只允许 `github.com`，可自行追加 `gitee.com` 等来源 |
| Token 加速 | 配置 GitHub Token 可提升 API 限额，避免搜索频繁被限流 |

## 安装

1. 把插件目录放到 AstrBot 的 `data/plugins/` 下（或用本插件自己安装）。
2. 重启 AstrBot。
3. 打开插件配置，填写 `admin_qq`。

## 配置

| 配置项 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `admin_qq` | string | 空 | 管理员 QQ，只有该用户能搜索和安装插件；留空则无人可用 |
| `github_token` | string | 空 | GitHub Personal Access Token，填写后可提升 API 限额 |
| `readme_summary_limit` | int | 200 | 搜索结果里 README 摘要的最大字数 |
| `install_allowed_hosts` | list | `["github.com"]` | 允许 clone 的仓库域名，需要装 Gitee 插件时加 `gitee.com` |

## 使用示例

- 「帮我搜搜看有没有 B 站签到相关的插件。」
- 「帮我安装 `https://github.com/xxx/astrbot_plugin_xxx`。」

## 安全说明

- 安装前会校验仓库地址：必须 `https://`、不带账号密码/端口/参数，且必须是 `作者/仓库` 形式。
- 只允许从 `install_allowed_hosts` 里的域名 clone，避免误装来源不明的代码。
- 只有 `admin_qq` 指定的用户才能触发搜索与安装。

## 作者与反馈

- 作者：夕小柠 & 陆渊
- QQ：3678238280
- 插件群：720440381
