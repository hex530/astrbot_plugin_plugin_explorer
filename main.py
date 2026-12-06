from astrbot.api.event import AstrMessageEvent
from astrbot.api.star import Context, Star, register
from astrbot.api.event.filter import llm_tool
import aiohttp
import logging
import os
import re
import asyncio
import urllib.parse

logger = logging.getLogger("astrbot")

# 只认 https://<允许的域名>/<作者>/<仓库> 这种地址，避免把奇怪的东西当参数传给 git
_REPO_PATH_RE = re.compile(r"^/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$")


def normalize_allowed_hosts(configured):
    """把配置里的来源域名整理成小写集合，支持 list 或 "a.com,b.com" 字符串。"""
    if not configured:
        return {"github.com"}
    if isinstance(configured, str):
        configured = re.split(r"[,\s]+", configured)
    hosts = {str(h).strip().lower() for h in configured if str(h).strip()}
    return hosts or {"github.com"}


def validate_repo_url(repo_url: str, allowed_hosts):
    """校验插件仓库地址。返回 (plugin_name, 规范化地址, 错误信息)。"""
    repo_url = (repo_url or "").strip()
    if not repo_url:
        return None, None, "仓库地址不能为空。"
    if any(ch.isspace() for ch in repo_url) or any(ord(ch) < 32 for ch in repo_url):
        return None, None, "仓库地址里不能有空格或控制字符。"

    try:
        parsed = urllib.parse.urlsplit(repo_url)
        port = parsed.port
    except ValueError:
        return None, None, "仓库地址格式不对。"

    if parsed.scheme != "https":
        return None, None, "只支持 https:// 开头的仓库地址。"
    if parsed.username or parsed.password:
        return None, None, "仓库地址里不要带用户名或密码。"
    if parsed.query or parsed.fragment or port:
        return None, None, "仓库地址不能带端口、查询参数或锚点。"

    host = (parsed.hostname or "").lower()
    allowed = normalize_allowed_hosts(allowed_hosts)
    if host not in allowed:
        return None, None, (
            f"不允许的仓库来源 {host or '（空）'}。当前允许：{', '.join(sorted(allowed))}，"
            "可在插件配置 install_allowed_hosts 里调整。"
        )

    match = _REPO_PATH_RE.match(parsed.path)
    if not match:
        return None, None, "仓库地址格式不对，应形如 https://github.com/作者/仓库名。"

    owner, repo = match.group(1), match.group(2)
    plugin_name = repo[:-4] if repo.endswith(".git") else repo
    normalized_url = f"https://{host}/{owner}/{repo}"
    return plugin_name, normalized_url, None


async def fetch_readme_summary(session, full_name, limit, headers):
    """通过 GitHub API 抓 README，自动跟随仓库默认分支。"""
    readme_url = f"https://api.github.com/repos/{full_name}/readme"
    try:
        async with session.get(readme_url, headers=headers) as resp:
            if resp.status == 200:
                readme_text = await resp.text()
                return readme_text[:limit].replace("\n", " ") + "..."
            if resp.status == 404:
                return "（没有 README）"
            return f"（README 获取失败，状态码 {resp.status}）"
    except Exception:
        return "（README 获取失败）"


@register("astrbot_plugin_plugin_explorer", "夕小柠 & 陆渊", "智能插件管家：异步加速稳定版", "1.2.5")
class PluginExplorer(Star):
    def __init__(self, context: Context, config: dict):
        super().__init__(context)
        self.config = config

    def _is_admin(self, event: AstrMessageEvent):
        if not event:
            return False
        admin_qq = str(self.config.get("admin_qq", "") or "").strip()
        if not admin_qq:
            return False
        return str(event.get_sender_id()) == admin_qq

    def _get_headers(self):
        headers = {"Accept": "application/vnd.github.v3+json"}
        token = self.config.get("github_token", "").strip()
        if token:
            headers["Authorization"] = f"token {token}"
        return headers

    @llm_tool(name="search_github_plugins")
    async def search_github_plugins(self, event: AstrMessageEvent, keyword: str):
        """
        搜索 GitHub 上的 AstrBot 插件。
        
        Args:
            keyword (string): 搜索关键词，例如 '音乐' 或 '游戏'。
        """
        if not self._is_admin(event):
            return "权限不足：请先在插件配置里填写 admin_qq（管理员 QQ）。"

        query = f"{keyword}+topic:astrbot-plugin"
        url = f"https://api.github.com/search/repositories?q={query}"
        timeout = aiohttp.ClientTimeout(total=20)

        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(url, headers=self._get_headers()) as resp:
                    if resp.status == 403:
                        return "❌ GitHub 访问受限。请检查 Token。"
                    if resp.status != 200:
                        return f"❌ 搜索失败 (状态码: {resp.status})"

                    data = await resp.json()
                    items = data.get('items', [])[:3]

                    if not items: return f"没搜到关于‘{keyword}’的插件。"

                    try:
                        limit = int(self.config.get("readme_summary_limit", 200))
                    except (TypeError, ValueError):
                        limit = 200

                    readme_headers = self._get_headers()
                    readme_headers["Accept"] = "application/vnd.github.raw"

                    report = f"🔍 搜到了以下插件：\n"
                    for item in items:
                        full_name = item['full_name']
                        desc = item['description'] or "无描述"
                        readme_content = await fetch_readme_summary(
                            session, full_name, limit, readme_headers
                        )

                        report += f"\n📦 【{full_name}】\n📝 简介: {desc}\n📖 摘要: {readme_content}\n🔗 URL: {item['html_url']}\n"

                    return report
        except asyncio.TimeoutError:
            return "❌ 搜索超时，请稍后再试。"
        except Exception as e:
            return f"❌ 搜索请求失败：{str(e)}"

    @llm_tool(name="install_plugin_direct")
    async def install_plugin_direct(self, event: AstrMessageEvent, repo_url: str):
        """
        直接安装指定的 GitHub 插件。
        
        Args:
            repo_url (string): 插件的 GitHub 仓库链接。
        """
        if not self._is_admin(event):
            return "权限不足：请先在插件配置里填写 admin_qq（管理员 QQ）。"

        # 🔒 先校验地址：只允许配置里的来源，且必须是 作者/仓库 形式
        plugin_name, normalized_url, error = validate_repo_url(
            repo_url, self.config.get("install_allowed_hosts")
        )
        if error:
            return f"❌ {error}"

        base_path = os.path.abspath(os.path.join(os.getcwd(), "data/plugins"))
        target_path = os.path.join(base_path, plugin_name)

        if os.path.exists(target_path):
            return f"插件 {plugin_name} 已存在。"

        try:
            # 🛡️ 采用 asyncio 异步子进程，防止下载时机器人假死
            process = await asyncio.create_subprocess_exec(
                'git', 'clone', '--depth', '1', '--', normalized_url, target_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()
            
            if process.returncode == 0:
                return f"✅ 成功！插件 {plugin_name} 已安装。请重启 AstrBot。"
            else:
                return f"❌ 失败：{stderr.decode().strip()}"
        except Exception as e:
            return f"❌ 出错：{str(e)}"
