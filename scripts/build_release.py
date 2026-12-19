#!/usr/bin/env python3
"""Build the next Chinese NVIDIA Profile Inspector release on GitHub Actions."""
from __future__ import annotations

import html
import io
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = "Orbmu2k/nvidiaProfileInspector"
REPO = os.environ.get("GH_REPO", "SharkChan0622/nvidiaProfileInspector-zh-CN")
TOKEN = os.environ.get("GH_TOKEN", "")
API_ROOT = "https://api.github.com"
UA = "nvidiaProfileInspector-zh-CN-builder"


def log(*args):
    print(*args, flush=True)


def api(method, path, data=None, *, raw=False):
    url = path if path.startswith("https://") else API_ROOT + path
    headers = {"Accept": "application/vnd.github+json", "User-Agent": UA,
               "X-GitHub-Api-Version": "2022-11-28"}
    if TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    body = None
    if data is not None:
        body = json.dumps(data).encode("utf-8") if not isinstance(data, bytes) else data
        headers["Content-Type"] = "application/json"
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, data=body, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=120) as r:
                out = r.read()
            return out if raw else json.loads(out.decode("utf-8"))
        except urllib.error.HTTPError as e:
            text = e.read().decode("utf-8", "replace")[:1000]
            if e.code in (429, 500, 502, 503, 504) and attempt < 3:
                time.sleep(3 + attempt * 4)
                continue
            raise RuntimeError(f"GitHub API {method} {path} -> {e.code}: {text}") from e
    raise RuntimeError("unreachable")


def all_releases(slug):
    out = []
    for page in range(1, 11):
        batch = api("GET", f"/repos/{slug}/releases?per_page=100&page={page}")
        if not isinstance(batch, list) or not batch:
            break
        out += batch
        if len(batch) < 100:
            break
    return out


def parse_version(tag):
    m = re.fullmatch(r"[vV]?(\d+(?:\.\d+){1,3})", (tag or "").strip())
    if not m:
        return None
    parts = [int(x) for x in m.group(1).split(".")]
    while len(parts) < 4:
        parts.append(0)
    return tuple(parts[:4])


def version_str(v):
    return ".".join(str(x) for x in v)


def download(url, target=None, *, timeout=180):
    log("download", url)
    last = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                if target is None:
                    return r.read()
                with open(target, "wb") as f:
                    shutil.copyfileobj(r, f)
                return target
        except Exception as e:  # retry transient GitHub/CDN errors
            last = e
            time.sleep(2 + attempt * 3)
    raise last


def read_text(p):
    return Path(p).read_text(encoding="utf-8-sig")


def write_text(p, text):
    p = Path(p)
    p.write_text(text, encoding="utf-8-sig" if p.read_bytes().startswith(b"\xef\xbb\xbf") else "utf-8", newline="")


def literal_key(key):
    return key.replace("\r", "\\r").replace("\n", "\\n").replace('"', '\\"')


def literal_value(value):
    return (value.replace("\\", "\\\\").replace('"', '\\"')
            .replace("\r", "\\r").replace("\n", "\\n"))


def apply_xaml(root, tr_dir):
    xaml = json.loads((tr_dir / "xaml_zh.json").read_text(encoding="utf-8"))
    xaml["Version "] = "版本 "
    pat = re.compile(r'(?<![\w.:])(Text|Content|ToolTip|Title|Header)="([^"]*)"')
    n = 0
    for p in root.rglob("*.xaml"):
        raw = read_text(p)
        def rx(m):
            nonlocal n
            key = html.unescape(m.group(2))
            if key in xaml:
                n += 1
                return f'{m.group(1)}="{html.escape(xaml[key], quote=True)}"'
            return m.group(0)
        new = pat.sub(rx, raw)
        if new != raw:
            write_text(p, new)
    log("xaml replacements", n)


def apply_cs(root, tr_dir):
    for name in ("cs_zh.json", "cs_zh_extra.json"):
        raw_tr = json.loads((tr_dir / name).read_text(encoding="utf-8"))
        tr = {literal_key(k): v for k, v in raw_tr.items()}
        pat = re.compile(r'"((?:[^"\\\n]|\\.)*)"')
        n = 0
        for p in root.rglob("*.cs"):
            raw = read_text(p)
            def rc(m):
                nonlocal n
                if m.group(1) in tr:
                    n += 1
                    return '"' + literal_value(tr[m.group(1)]) + '"'
                return m.group(0)
            new = pat.sub(rc, raw)
            if new != raw:
                write_text(p, new)
        log(name, "replacements", n)


def apply_settings(root, tr_dir):
    name_tr = json.loads((tr_dir / "custom_names_zh.json").read_text(encoding="utf-8"))
    groups = {
        "01 - Compatibility": "01 - 兼容性",
        "02 - Sync and Refresh": "02 - 同步与刷新",
        "03 - Antialiasing and Sharpening": "03 - 抗锯齿与锐化",
        "04 - Texture Filtering": "04 - 纹理过滤",
        "05 - Upscaling and Frame Generation": "05 - 超分辨率与帧生成",
        "06 - Rendering Features": "06 - 渲染功能",
        "07 - System, Memory and Compute": "07 - 系统、内存与计算",
        "08 - SLI and NVLINK": "08 - SLI 与 NVLink",
        "09 - Stereo": "09 - 立体视觉",
        "10 - OpenGL": "10 - OpenGL",
        "11 - Unknown Driver Settings": "11 - 未知驱动设置",
    }
    vals = {"Off": "关", "On": "开", "Disabled": "已禁用", "Enabled": "已启用", "Default": "默认",
            "N/A": "不适用", "Custom": "自定义", "Auto": "自动", "Allow": "允许",
            "Use the 3D application setting": "使用 3D 应用程序设置",
            "Use recommended preset": "使用推荐预设", "Performance": "性能", "Quality": "质量",
            "Balanced": "均衡", "Ultra Performance": "超高性能", "DLAA": "DLAA",
            "Recommended": "推荐", "Not Set": "未设置", "Automatic": "自动"}
    for fn in ("CustomSettingNames.xml", "Reference.xml"):
        p = root / fn
        if not p.exists():
            continue
        tree = etree.parse(str(p))
        r = tree.getroot()
        nr = gr = vr = 0
        for c in r.findall("Settings/CustomSetting"):
            el = c.find("UserfriendlyName")
            if el is not None and (el.text or "") in name_tr:
                el.text = name_tr[el.text]; nr += 1
            ge = c.find("GroupName")
            if ge is not None and (ge.text or "") in groups:
                ge.text = groups[ge.text]; gr += 1
            for v in c.findall("SettingValues/CustomSettingValue"):
                ve = v.find("UserfriendlyName")
                if ve is not None and (ve.text or "") in vals:
                    ve.text = vals[ve.text]; vr += 1
        p.write_bytes(etree.tostring(tree, encoding="utf-8", xml_declaration=True))
        log(fn, "names", nr, "groups", gr, "values", vr)


def make_readme(upstream_tag, version):
    return "\r\n".join([
        "NVIDIA Profile Inspector 简体中文界面版",
        "========================================",
        "",
        f"版本：{version}    上游源码：{upstream_tag}",
        "",
        "这是非官方社区汉化。程序本体基于 Orbmu2k/nvidiaProfileInspector 官方源码构建，",
        "源码以 MIT License 发布。",
        "",
        "本包由 GitHub Actions 自动构建：套用本仓库 translations 里的中文翻译表，",
        "并把内置更新源改为本仓库。安装后，检查更新会从本仓库的 Releases 获取中文版。",
        "",
        "汉化范围：主窗口/对话框界面、115/117 个常用设置名称、分组名和基础选项值。",
        "设置页面里的英文 Description、Reference.xml 的底层/隐藏设置名仍是英文。",
        "",
        "安装：退出程序后，将本压缩包内容覆盖到旧中文版所在目录，保持原有文件名。",
        "如果当前是官方英文版，请单独放进新目录，不要覆盖原版。",
        "",
        "提醒：修改设置前请用软件自带功能备份 .nip。该程序无数字签名，",
        "Windows SmartScreen 可能提示，请按需选择“更多信息 → 仍要运行”。",
        "",
        "许可：MIT License。完整版权和许可声明见压缩包内 LICENSE 文件。",
        "原始版权归 Orbmu2k 及贡献者所有；本包不是 NVIDIA 或原作者的官方发布。",
        "",
        "本仓库是非官方汉化项目，与 NVIDIA、Orbmu2k 无隶属关系。",
        "",
    ])


def main():
    force = os.environ.get("FORCE_BUILD", "").strip().lower() in ("1", "true", "yes", "on")

    up_rels = [r for r in all_releases(UPSTREAM) if not r.get("draft")]
    up_candidates = []
    for r in up_rels:
        v = parse_version(r.get("tag_name"))
        if v:
            up_candidates.append((v, r.get("tag_name")))
    if not up_candidates:
        raise SystemExit("could not find upstream version")
    up_ver, up_tag = max(up_candidates)
    log("upstream", up_tag)

    zh_rels = [r for r in all_releases(REPO) if not r.get("draft")]
    zh_candidates = []
    for r in zh_rels:
        v = parse_version(r.get("tag_name"))
        if v:
            zh_candidates.append((v, r))
    zh_latest = max(zh_candidates, default=None, key=lambda x: x[0])
    up_already = None
    zh_ver = (0, 0, 0, 0)
    if zh_latest:
        zh_ver, zr = zh_latest
        m = re.search(r"(?im)^\s*Upstream tag\s*[:：]\s*(v?[^\s]+)", zr.get("body") or "")
        if m:
            up_already = m.group(1).strip()
    log("latest Chinese release", version_str(zh_ver), "built from", up_already)

    if not force and up_already == up_tag and zh_latest:
        log("already built from", up_tag, "-- nothing to do")
        return

    base = list(max(up_ver, zh_ver))
    base[3] += 1
    target = tuple(base)
    target_s = version_str(target)
    log("new Chinese version", target_s)

    work = Path(tempfile.mkdtemp(prefix="npi-zh-build-"))
    try:
        zip_path = work / "upstream.zip"
        download(f"https://codeload.github.com/{UPSTREAM}/zip/refs/tags/{up_tag}", zip_path)
        extract = work / "src"
        extract.mkdir()
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(extract)
        project = next(extract.rglob("nvidiaProfileInspector.csproj"))
        root = project.parent
        log("source root", root)

        tr_dir = ROOT / "translations"
        apply_xaml(root, tr_dir)
        apply_cs(root, tr_dir)
        apply_settings(root, tr_dir)

        # Point the in-app updater at a raw manifest in this repository.  The GitHub
        # REST API has a 60/hour unauthenticated limit shared by the whole egress IP;
        # a raw file does not use that quota and therefore avoids "Unavailable".
        old_url = "https://api.github.com/repos/Orbmu2k/nvidiaProfileInspector/releases"
        new_url = f"https://raw.githubusercontent.com/{REPO}/main/latest.json"
        nurl = 0
        for p in root.rglob("*.cs"):
            s = read_text(p)
            if old_url in s:
                nurl += s.count(old_url)
                write_text(p, s.replace(old_url, new_url))
        log("update URL replacements", nurl)
        if nurl == 0:
            raise SystemExit("update URL was not found in upstream source")

        # Set the numeric version that both .NET and the NPI updater compare.
        ap = root / "Properties" / "AssemblyInfo.cs"
        s = read_text(ap)
        s = re.sub(r'AssemblyVersion\("[^"]*"\)', f'AssemblyVersion("{target_s}")', s)
        s = re.sub(r'AssemblyFileVersion\("[^"]*"\)', f'AssemblyFileVersion("{target_s}")', s)
        s = s.replace("NVIDIA PROFILE INSPECTOR - Driver Profile Settings Editor",
                      f"NVIDIA PROFILE INSPECTOR - 简体中文界面 (上游 {up_tag})")
        write_text(ap, s)

        env = os.environ.copy()
        env.setdefault("DOTNET_CLI_TELEMETRY_OPTOUT", "1")
        env.setdefault("DOTNET_SKIP_FIRST_TIME_EXPERIENCE", "1")
        cmd = ["dotnet", "build", str(project), "-c", "Release", "--nologo", "-v:minimal"]
        log("build:", " ".join(cmd))
        subprocess.run(cmd, check=True, cwd=str(root), env=env)

        out_dir = root / "bin" / "Release" / "net48"
        exe = out_dir / "nvidiaProfileInspector.exe"
        if not exe.exists():
            raise SystemExit("build output exe not found: " + str(exe))
        dist = ROOT / "dist"
        dist.mkdir(exist_ok=True)
        for f in ("nvidiaProfileInspector.exe", "nvidiaProfileInspector.exe.config",
                  "Reference.xml", "nvidiaProfileInspector.pdb"):
            if (out_dir / f).exists():
                shutil.copy2(out_dir / f, dist / f)
        # MIT requires the copyright + permission notice to travel with copies.
        license_src = ROOT / "LICENSE"
        if not license_src.exists():
            raise SystemExit("LICENSE missing from translation repository")
        shutil.copy2(license_src, dist / "LICENSE")
        (dist / "README_zh-CN.txt").write_text(make_readme(up_tag, target_s), encoding="utf-8-sig")
        package = dist / "nvidiaProfileInspector.zip"
        with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted(dist.iterdir()):
                if p.name == package.name and p.name.endswith(".zip"):
                    continue
                if p.is_file() and p.name.lower() != "readme.md":
                    z.write(p, p.name)
        log("package", package, package.stat().st_size, "bytes")

        # Publish a NON-prerelease so the app's default "Release" channel sees it.
        body = "\n".join([
            "NVIDIA Profile Inspector 简体中文界面（非官方社区汉化）。",
            "",
            f"Upstream tag: {up_tag}",
            f"Chinese release: v{target_s}",
            "",
            "自动构建自官方源码并套用本仓库中文翻译表。",
            "更新源已指向本仓库；此版本为后续自动更新的首个中文版基线。",
            "汉化范围：界面文本、115/117 个常用设置名、分组名、基础枚举值；",
            "长篇 Description 和 Reference 底层设置名仍为英文。",
        ])
        release = api("POST", f"/repos/{REPO}/releases", {
            "tag_name": f"v{target_s}",
            "target_commitish": "main",
            "name": f"简体中文 · 上游 {up_tag} · 中文构建 {target_s}",
            "body": body,
            "draft": False,
            "prerelease": False,
        })
        asset_name = "nvidiaProfileInspector.zip"
        upload_url = (f"https://uploads.github.com/repos/{REPO}/releases/"
                      f"{release['id']}/assets?name={urllib.parse.quote(asset_name)}")
        data = package.read_bytes()
        req = urllib.request.Request(upload_url, data=data, method="POST", headers={
            "Authorization": "Bearer " + TOKEN, "User-Agent": UA,
            "Content-Type": "application/zip", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        })
        with urllib.request.urlopen(req, timeout=180) as r:
            asset = json.loads(r.read().decode("utf-8"))
        log("RELEASED", target_s, asset.get("browser_download_url"))

        # Publish the small update manifest used by the patched updater.  A raw
        # file avoids the unauthenticated GitHub REST API quota (60/hour per IP).
        manifest = [{
            "tag_name": f"v{target_s}",
            "prerelease": False,
            "draft": False,
            "html_url": release["html_url"],
            "assets": [{
                "name": asset_name,
                "browser_download_url": asset["browser_download_url"],
            }],
        }]
        text = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
        # Keep a copy in the build workspace for local verification.
        (ROOT / "latest.json").write_text(text, encoding="utf-8")
        contents_path = f"/repos/{REPO}/contents/latest.json"
        sha = None
        try:
            existing = api("GET", contents_path + "?ref=main")
            sha = existing.get("sha")
        except Exception as exc:
            log("latest.json does not exist yet:", str(exc)[:160])
        payload = {
            "message": f"Update update manifest for v{target_s}",
            "content": base64.b64encode(text.encode("utf-8")).decode("ascii"),
            "branch": "main",
        }
        if sha:
            payload["sha"] = sha
        api("PUT", contents_path, payload)
        log("latest.json updated")
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
