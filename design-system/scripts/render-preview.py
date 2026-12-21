#!/usr/bin/env python3
# 参考实现可视化冒烟:把组件参考实现、场景示例、页面外壳渲染成 PNG 供人工眼检(白肤 + 黑肤各一张)。
# 用 playwright 真 Chromium(现代引擎:flex gap / woff2 / 绝对居中都正确;wkhtmltoimage 老 WebKit 会失真)。
# 依赖:pip install playwright && playwright install chromium。静态 validate 查不出 CSS 层叠 / 两态切换 / 间距这类视觉 bug,需此渲染兜底。
#
# 用法:
#   python3 scripts/render-preview.py                 # 全部:components/*.html + components/scenarios/** + page-shells/*.html
#   python3 scripts/render-preview.py 路径 [路径…]     # 只渲染指定文件或目录(相对包根或绝对路径)
#   选项:--out 目录(默认 /tmp/skill-preview)  --theme light|dark|both(默认 both)
#
# v5.24.0 起:直接打开原文件渲染(不再把组件拆出来套进 div——参考实现的样式带 :where(.gj-cNN) 作用域,
# 类名在原文件的 body 上,拆出来会失效);没有 <html> 的片段文件(底导 / 顶导 / 底部信息栏)才补一层 token + iconfont 外壳;
# 截图前把动画和过渡冻结在第 0 帧,两次渲染结果可直接比对,不会因动画出现伪差异。
import re, os, sys, glob, base64, pathlib, argparse, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:
    from playwright.sync_api import sync_playwright
except Exception:
    sys.exit("需要 playwright:pip install playwright && playwright install chromium")

ap = argparse.ArgumentParser()
ap.add_argument("paths", nargs="*")
ap.add_argument("--out", default="/tmp/skill-preview")
ap.add_argument("--theme", choices=["light", "dark", "both"], default="both")
a = ap.parse_args()

def collect(paths):
    if not paths:
        paths = ["assets/components", "assets/page-shells"]
    files = []
    for p in paths:
        q = p if os.path.isabs(p) or os.path.exists(p) else os.path.join(ROOT, p)   # 先按当前目录找,找不到再按包根
        if os.path.isdir(q):
            files += glob.glob(os.path.join(q, "**", "*.html"), recursive=True)
        elif os.path.isfile(q):
            files.append(q)
        else:
            print("跳过(不存在):", p)
    return sorted(set(os.path.abspath(f) for f in files))

tok = open(f"{ROOT}/assets/design-tokens.css", encoding="utf-8").read()
ico = open(f"{ROOT}/assets/icons/fonts/iconfont.css", encoding="utf-8").read()
woff2 = base64.b64encode(open(f"{ROOT}/assets/icons/fonts/iconfont.woff2", "rb").read()).decode()
ico = re.sub(r'src:[^;]+;', f'src:url("data:font/woff2;base64,{woff2}") format("woff2");', ico, count=1)
FREEZE = """() => { for (const x of document.getAnimations()) { try { x.pause(); x.currentTime = 0; } catch (e) {} }
  const s = document.createElement('style'); s.textContent = '*,*::before,*::after{transition:none!important;caret-color:transparent!important}';
  document.head.appendChild(s); }"""

themes = ["light", "dark"] if a.theme == "both" else [a.theme]
os.makedirs(a.out, exist_ok=True)
files = collect(a.paths)
if not files:
    sys.exit("没有可渲染的文件(路径不存在或目录里没有 .html)")
ok = 0
with sync_playwright() as p:
    try:
        b = p.chromium.launch()
    except Exception:                                          # 没装 playwright 自带的 chromium 时,退回本机 Chrome
        b = p.chromium.launch(channel="chrome")
    pg = b.new_page(viewport={"width": 750, "height": 1334}, device_scale_factor=2)
    for f in files:
        src = open(f, encoding="utf-8").read()
        url = pathlib.Path(f).as_uri()
        if not re.search(r'<html\b|<body\b', src, re.I):           # 片段:补 token + iconfont 外壳,放在原目录旁,相对路径不变
            # 临时页放在原目录旁(相对路径不变);名字由 mkstemp 排他创建,不会覆盖或删掉任何已有文件(v5.25.0)
            fd, tmp = tempfile.mkstemp(prefix=".gjpv-", suffix=".html", dir=os.path.dirname(f))
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(f"<!doctype html><meta charset=utf-8><style>{tok}\n{ico}\nbody{{margin:0;width:750px}}</style>{src}")
            url = pathlib.Path(tmp).as_uri()
        else:
            tmp = None
        rel = os.path.relpath(f, ROOT)
        rel = (os.path.basename(f) if rel.startswith("..") else rel).replace(os.sep, "__")[:-5]   # 包外文件只用文件名
        try:
            for t in themes:
                pg.goto(url); pg.wait_for_timeout(300)
                if t == "dark":
                    pg.evaluate("() => document.documentElement.setAttribute('data-theme','dark')")
                pg.evaluate("() => document.fonts.ready"); pg.evaluate(FREEZE); pg.wait_for_timeout(50)
                png = f"{a.out}/{rel}.{t}.png"
                pg.screenshot(path=png, full_page=True)
                print("rendered:", os.path.basename(png)); ok += 1
        finally:
            if tmp: os.remove(tmp)
    b.close()
print(f"共渲染 {ok} 张({len(files)} 个文件 × {len(themes)} 种皮肤)")
if ok == 0: sys.exit(1)
print(f"→ 打开 {a.out}/*.png 人工眼检(白肤 / 黑肤、两态切换、图标、间距、居中、是否压字)。交互需另开页面手点。")
