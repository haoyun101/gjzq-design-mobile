#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
页面校验器(可靠性三层·第三层「确定性兜底」)。
用法:python3 scripts/check-page.py <生成的页面.html> [更多.html ...]
P0 = 硬违规(退出码 1,不准交付);P1 = 需复核(退出码仍 0,但必须逐条确认)。
v3.24.0:加 ① 模块间距漂移检测 ② 误报白名单(库片段值免计)③ 漏用库·底导(B1 保守)。
v3.29.5:加 AI 易用性 P1 复核:缺 BOM、疑似未套 page-shell、相对资产可能 404、数字未声明 tabular-nums。
v5.22.0:相对资产只按交付目录解析(不再回落到 skill 目录);同时检查页面引用的本地 CSS;未定义变量(如小写 --cs1、--S99-CN、--SP99)
        与 SP / RD 串用记 P0;属性名大小写不再能绕过;Figma 编码对 figma-codes.json 核登记与名称;BOM 只写字样不算;
        标了 data-dir / data-role 的涨跌、买卖用错色记 P1(v5.25.0 起 P0);v5.27.0 起没标的带正负号数字按符号推断、错色记 P1;证券代码等数字用了文案字体、画布非 750、font 简写重字重、
        SVG 路径被破坏记 P1;二级页 C19 吸底不再误报缺底导;纯中文只定义数字字体不再误报等宽。
退出码:0 = 未检出 P0;1 = 有 P0;2 = 检查器自身执行失败(与页面违规分开)。
"""
import sys, re, json, pathlib, glob
from spatial_tokens import audit as audit_spatial, LEGACY

ROOT = pathlib.Path(__file__).resolve().parent.parent
IDX = ROOT/"assets"/"library-index.json"

# 载入 token 十六进制(裸色检测用)
token_hex = {}
if IDX.exists():
    d = json.load(open(IDX, encoding="utf-8"))
    for sem, val in d.get("tokens", {}).items():
        for h in re.findall(r'#[0-9a-fA-F]{6}', val):
            token_hex[h.lower()] = sem

# Figma 编码登记表:Key → 规范名(变体表首列是「规范名」时才有名字)
FIGMA_KEYS = {}
try:
    _fc = json.load(open(ROOT/"assets"/"figma-codes.json", encoding="utf-8"))
    for _comp in _fc.get("components", {}).values():
        for _set in (_comp.get("sets") or [_comp]):
            if _set.get("setKey"): FIGMA_KEYS.setdefault(_set["setKey"], "")
            _cols = _set.get("variantColumns", [])
            for _row in _set.get("variants", []):
                FIGMA_KEYS[_row[-1]] = _row[0] if _cols and _cols[0] == "规范名" else ""
    for _k in re.findall(r'"([0-9a-f]{40})"', json.dumps(_fc)):
        FIGMA_KEYS.setdefault(_k, "")
except Exception:
    pass
TOKEN_CSS = (ROOT/"assets"/"design-tokens.css").read_text(encoding="utf-8") if (ROOT/"assets"/"design-tokens.css").exists() else ""
TOKEN_DEFS = set(re.findall(r'(--[A-Za-z][\w-]*)\s*:', TOKEN_CSS))
DIR_OK = {"up": {"--CS1"}, "down": {"--CS2"}, "flat": {"--CS3"}}
# 买卖按交易类型(data-trade)细分;没标交易类型时按普通交易 + 两融 + 期权的合集放行(v5.25.0)
ROLE_OK = {"buy": {"--CN1", "--CN7"}, "sell": {"--CN3", "--CN9", "--CN5"}}
TRADE_ROLE_OK = {("normal", "buy"): {"--CN1"}, ("normal", "sell"): {"--CN3"},
                 ("margin", "buy"): {"--CN7"}, ("margin", "sell"): {"--CN9"},
                 ("option", "sell"): {"--CN5"}}
COLOR_PROPS = ("color", "background", "background-color", "border-color", "fill", "stroke")
SEMANTIC_FAMILY = re.compile(r'--C[SN]\d+')

# 官方原值集:参考实现 / tokens 自带的 raw 值;页面复用库片段时这些值不算违规(误报白名单)
OFFICIAL_HEX = set(); OFFICIAL_ODD = set()
for _f in glob.glob(str(ROOT/"assets"/"components"/"*.html")):
    try: _t = open(_f, encoding="utf-8", errors="ignore").read()
    except Exception: continue
    for _h in re.findall(r'#[0-9a-fA-F]{6}', _t): OFFICIAL_HEX.add(_h.lower())
    for _n in re.findall(r'(\d+)px', _t):
        if int(_n) % 2: OFFICIAL_ODD.add(_n)
try:
    for _h in re.findall(r'#[0-9a-fA-F]{6}', (ROOT/"assets"/"design-tokens.css").read_text(encoding="utf-8")):
        OFFICIAL_HEX.add(_h.lower())
except Exception: pass
DEMO_STYLE = re.compile(r'<style\b[^>]*\bdata-demo\b[^>]*>.*?</style>', re.S | re.I)   # 参考实现里只为演示的样式块,不算规格、不进检查
OFFICIAL_FS = set()   # 参考实现自带字号(图标字号 48 等),复用时免计;演示块里的不算
for _f in glob.glob(str(ROOT/"assets"/"components"/"*.html")):
    try: _t = DEMO_STYLE.sub('', open(_f, encoding="utf-8", errors="ignore").read())
    except Exception: continue
    for _n in re.findall(r'font-size:\s*(\d+)px', _t): OFFICIAL_FS.add(_n)
# 组件专属例外(foundations §3 表「组件专属例外」的「类名」一栏):这些类的规则里,表外字号 / 字重 B 放行
EXC_CLASSES = set()
try:
    _fd0 = (ROOT/"references"/"foundations.md").read_text(encoding="utf-8")
    _sec = _fd0.split("**组件专属例外**", 1)[1].split("\n\n- ", 1)[0] if "**组件专属例外**" in _fd0 else ""
    for _row in re.findall(r'^\|\s*C\d\d.*$', _sec, re.M):
        EXC_CLASSES.update(re.findall(r'`\.([\w-]+)`', _row.split('|')[-2]))
except Exception: pass
if not EXC_CLASSES: EXC_CLASSES = {"gj-sb-time"}
def strip_exc_rules(css):
    """去掉选择器里带例外类名的整条规则(只用于字号 / 字重检查)。"""
    # (?<![^{}]):只从文本开头或花括号后起匹配——结果与原写法相同,大页面从约 60 秒降到 1 秒级(v5.25.0)
    pat = r'(?<![^{}])[^{}]*(?:' + '|'.join(r'\.' + re.escape(c) + r'(?![\w-])' for c in EXC_CLASSES) + r')[^{}]*\{[^{}]*\}'
    return re.sub(pat, '', css)

EMOJI = re.compile("[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF\u2190-\u21FF\u2B00-\u2BFF]")
EMOJI_WL = set("★☆●◆▲▼→←↑↓")  # 文档锚点/示意符号/文本分隔箭头,非图标用途,免报(真图标用库内 iconfont icf_* 或 SVG)
MOD_GAPS = {"8","16","24","32","40","48"}  # 模块级间距候选值
ASSET_RE = re.compile(r'(?<![\w-])(?:src|href)=["\']([^"\']+)["\']|url\((?!data:)([^)]+)\)')

def strip_noise(html):
    html = re.sub(r'url\(data:[^)]+\)', 'url(DATA)', html)
    html = re.sub(r'base64,[A-Za-z0-9+/=]+', 'base64,DATA', html)
    return html

def css_blocks(html):
    return re.findall(r'\{([^{}]*)\}', html)

def is_remote_or_special(path):
    path = path.strip().strip('"\'')
    return (
        not path or path.startswith("#") or path.startswith("data:") or
        re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:', path) or
        path.startswith("//")
    )

def local_ref(base, ref):
    """本地引用 → 文件路径(v5.34.0):先去掉 #片段 与 ?查询串,再按浏览器把 %20 等转义解码一次,以 base 为基准目录。
    资产存在性检查、local_css()、层叠取色三处共用,免得同一个文件一处读得到、一处读不到。"""
    import urllib.parse
    ref = ref.strip().strip('"\'').split("#", 1)[0].split("?", 1)[0]
    return pathlib.Path(base) / urllib.parse.unquote(ref)

def asset_exists(page, ref):
    ref = ref.strip().strip('"\'')
    if is_remote_or_special(ref):
        return True
    if not ref.split("#", 1)[0].split("?", 1)[0]:
        return True
    # 只按交付目录(页面所在目录)解析;不回落到 skill 目录——交付时 skill 不会跟着走
    return local_ref(pathlib.Path(page).resolve().parent, ref).exists()

def import_refs(css_text):
    """@import 的路径:带引号的读到配对引号为止(路径里的空格保留),url(...) 同理,不带引号的到空白 / 分号为止;转义由 local_ref() 统一解码一次(v5.34.0)。
    外链样式与页面内 <style> 两处展开导入都用这一个函数。"""
    import urllib.parse
    out = []
    for m in re.finditer(r'@import\s+(?:url\(\s*(?:"([^"]*)"|\'([^\']*)\'|([^)\s]*))\s*\)|"([^"]*)"|\'([^\']*)\'|([^\s;]+))', css_text, re.I):
        ref = next((g for g in m.groups() if g is not None), "").strip()
        if ref: out.append(ref)   # 不在这里解码:统一交给 local_ref() 解码一次(v5.34.0)
    return out

_JS_TYPES = {"", "text/javascript", "application/javascript", "module", "text/ecmascript", "application/ecmascript", "text/jscript", "text/livescript", "application/x-javascript"}

def js_code_spans(src):
    """简易 JavaScript 词法(v5.38.0):区分 '…' / "…" / `…`(含转义)与 // 、/* */ 注释。
    返回 (把注释换成空格后的源码, [字符串字面量的 (起, 止)])——字符串里的 // 不再被当成注释开头。"""
    out, spans, i, n = [], [], 0, len(src)
    while i < n:
        c = src[i]
        if c in "'\"`":
            j = i + 1
            while j < n and src[j] != c:
                if src[j] == "\\": j += 1
                elif c != "`" and src[j] == "\n": break
                j += 1
            j = min(j + 1, n); spans.append((i, j)); out.append(src[i:j]); i = j
        elif src.startswith("//", i):
            j = src.find("\n", i); j = n if j < 0 else j; out.append(" " * (j - i)); i = j
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2); j = n if j < 0 else j + 2; out.append(re.sub(r'[^\n]', ' ', src[i:j])); i = j
        else:
            out.append(c); i += 1
    return "".join(out), spans

def js_set_props(src):
    """真正执行的 setProperty('--x', …):调用本身不在字符串或注释里,第一个参数是字符串字面量(v5.38.0)。"""
    code, spans = js_code_spans(src)
    found = set()
    for m in re.finditer(r'setProperty\(\s*(["\'`])(--[\w-]+)\1', code):
        if any(a <= m.start() < b for a, b in spans): continue
        found.add(m.group(2))
    return found

IMPORT_CAP = 200   # 每页累计展开本地 @import 的上限(<link> 直接引用的不计);超出时明确提示「分析未完成」,不静默截断

def expand_imports(text, at, chain=(), budget=None):
    """把一段 CSS 连同它的 @import 按层叠顺序展开(v5.36.0):被导入的文件排在导入它的那段前面;
    只在**当前导入链**上出现过的文件才算循环、跳过,不同分支里重复引用照常展开;不再用固定深度截断。
    返回 ([(引用, 去掉导入语句前的原文)], 是否触达上限)。"""
    budget = budget if budget is not None else [IMPORT_CAP]
    out, capped = [], False
    clean = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
    for ref in import_refs(clean):
        if is_remote_or_special(ref): continue
        f = local_ref(at, ref)
        if not f.is_file(): continue
        key = str(f.resolve())
        if key in chain: continue
        if budget[0] <= 0: capped = True; break
        budget[0] -= 1
        try: t = f.read_text(encoding="utf-8", errors="ignore")
        except Exception: continue
        sub, c2 = expand_imports(t, f.parent, chain + (key,), budget)
        out.extend(sub); out.append((ref, t)); capped = capped or c2
    return out, capped

def mask_inactive(html):
    """把 HTML 注释与未挂载 <template> 的内容换成等长空白(换行保留),行号与偏移不变(v5.36.0)。
    间距检查、变量检查里的 style 属性、裸色检查都在它上面做,与生效样式表同一口径。"""
    def blank(m): return re.sub(r'[^\n]', ' ', m.group(0))
    html = re.sub(r'<!--.*?-->', blank, html, flags=re.S)
    prev = None
    while prev != html:   # 由内向外,嵌套模板也清掉
        prev = html
        html = re.sub(r'<template\b[^>]*>(?:(?!<template\b).)*?</template\s*>', blank, html, flags=re.S | re.I)
    return html

def effective_css(page, html):
    """页面真正生效的样式(v5.35.0):按 HTML 解析——注释里的 <link> / <style>、未挂载 <template> 里的、带 disabled 属性(按属性名判断,
    文件名或 class 里出现 disabled 不算)的、rel="alternate stylesheet" 的样式表都不收。
    返回 (页面内 <style> 正文列表, [(外链或导入的引用, 文本)], 导入是否触达上限)。
    未定义变量、间距、裸色检查与层叠取色用同一份清单(v5.36.0 导入改按导入链判循环)。"""
    p = _TreeP()
    try: p.feed(html); p.close()
    except Exception: pass
    base = pathlib.Path(page).resolve().parent
    inline, out, capped, budget = [], [], False, [IMPORT_CAP]
    for kind, node, body in p.sheets:
        if kind == "style":
            inline.append(body); sub, c = expand_imports(body, base, (), budget); out.extend(sub); capped = capped or c
        elif not is_remote_or_special(body):
            f = local_ref(base, body)
            if f.is_file():
                try: t = f.read_text(encoding="utf-8", errors="ignore")
                except Exception: continue
                key = str(f.resolve())
                sub, c = expand_imports(t, f.parent, (key,), budget); out.extend(sub); out.append((body, t)); capped = capped or c
    return inline, out, capped

def local_css(page, html):
    """页面引用的本地 CSS 文本(只算生效的外链与导入,见 effective_css)。"""
    return effective_css(page, html)[1]

def classes_of(tag):
    m = re.search(r'class=["\']([^"\']*)["\']', tag)
    return m.group(1).split() if m else []

def css_for_classes(css, classes):
    """取选择器里含这些类名的规则块正文(粗粒度,够用来查颜色 / 字体)。"""
    body = []
    for sel, blk in re.findall(r'([^{}]+)\{([^{}]*)\}', css):
        if any(re.search(r'\.' + re.escape(c) + r'(?![\w-])', sel) for c in classes):
            body.append(blk)
    return ";".join(body)

from html.parser import HTMLParser
VOID = {"area","base","br","col","embed","hr","img","input","link","meta","source","track","wbr"}
class _Dom(HTMLParser):
    """极简 DOM:每个元素记 (标签, 类集合, 父元素下标, 属性);跳过 script / style 正文。"""
    def __init__(self):
        super().__init__(convert_charrefs=True); self.els = []; self.stack = []
    def _add(self, tag, attrs, push):
        a = dict(attrs); cls = set((a.get("class") or "").split())
        self.els.append((tag, cls, self.stack[-1] if self.stack else -1, a))
        if push: self.stack.append(len(self.els) - 1)
    def handle_starttag(self, tag, attrs): self._add(tag, attrs, tag not in VOID)
    def handle_startendtag(self, tag, attrs): self._add(tag, attrs, False)
    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.els[self.stack[i]][0] == tag:
                del self.stack[i:]; break
def parse_dom(html):
    d = _Dom()
    try: d.feed(re.sub(r'<!--.*?-->', '', html, flags=re.S)); d.close()
    except Exception: pass
    return d.els
def ancestors(els, i):
    j = els[i][2]
    while j >= 0:
        yield j; j = els[j][2]

# ===== 层叠取色(v5.30.0):极简 DOM + 选择器匹配 + 优先级 / !important / 行内 / 继承 / 局部变量 =====
class _Node:
    __slots__ = ("tag", "attrs", "cls", "parent", "kids", "text", "tpl", "idx")
class _TreeP(HTMLParser):
    """保留父子、兄弟顺序与文字;<template> 里的节点标 tpl(未挂载,不显示)。"""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = self._mk("#root", {}, None); self.cur = self.root; self.n = 0; self.skip = 0
        self.sheets = []                                       # 按文档顺序:('style', 节点, 正文) / ('link', 节点, href);未挂载模板里的不算(v5.31.0)
        self.scripts = []                                      # 生效 <script> 的正文(注释、未挂载模板里的不算)(v5.37.0)
    def _mk(self, tag, attrs, parent):
        n = _Node(); n.tag = tag; n.attrs = attrs; n.cls = set((attrs.get("class") or "").split())
        n.parent = parent; n.kids = []; n.text = []; n.tpl = bool(parent and (parent.tpl or parent.tag == "template")); n.idx = 0
        return n
    def handle_starttag(self, tag, attrs):
        if self.skip: return
        n = self._mk(tag, {k.lower(): (v or "") for k, v in attrs}, self.cur); self.n += 1; n.idx = self.n
        self.cur.kids.append(n); self.cur.text.append(n)
        if tag == "link" and re.search(r'(?:^|\s)stylesheet(?:\s|$)', n.attrs.get("rel", ""), re.I) and not re.search(r'(?:^|\s)alternate(?:\s|$)', n.attrs.get("rel", ""), re.I) and not n.tpl and n.attrs.get("href") and "disabled" not in n.attrs:   # 带 disabled 的样式表不生效(v5.32.0)
            self.sheets.append(["link", n, n.attrs["href"]])
        if tag in ("script", "style", "textarea"):
            self.skip = tag
            if tag == "style" and not n.tpl: self.sheets.append(["style", n, ""])
            # 只收可执行的脚本:type 缺省或为 JavaScript / module;JSON 数据块、text/plain 等不算(v5.38.0)
            self.js_ok = tag == "script" and not n.tpl and (n.attrs.get("type") or "").strip().lower() in _JS_TYPES and not n.attrs.get("src")
            if self.js_ok: self.scripts.append("\n")
            return
        if tag not in VOID: self.cur = n
    def handle_startendtag(self, tag, attrs):
        if self.skip: return
        n = self._mk(tag, {k.lower(): (v or "") for k, v in attrs}, self.cur); self.n += 1; n.idx = self.n
        self.cur.kids.append(n); self.cur.text.append(n)
        if tag == "link" and re.search(r'(?:^|\s)stylesheet(?:\s|$)', n.attrs.get("rel", ""), re.I) and not re.search(r'(?:^|\s)alternate(?:\s|$)', n.attrs.get("rel", ""), re.I) and not n.tpl and n.attrs.get("href") and "disabled" not in n.attrs:   # 带 disabled 的样式表不生效(v5.32.0)
            self.sheets.append(["link", n, n.attrs["href"]])
    def handle_endtag(self, tag):
        if self.skip:
            if tag == self.skip: self.skip = 0
            return
        c = self.cur
        while c is not None and c.tag != tag: c = c.parent
        if c is not None and c.parent is not None: self.cur = c.parent
    def handle_comment(self, d):
        # 明确标为 BOM / 用料清单的注释保留成文字,清单容器里用注释登记的条目也算(v5.33.0);其余注释不显示,不收
        # v5.34.0:只认去掉前导空白后以独立的 BOM / 用料清单 开头的登记;注释掉的旧标题(以标签开头)不算,注释里的标签与样式属性也去掉
        if not self.skip and re.match(r'\s*(?:BOM(?![\w-])|用料清单)', d, re.I):
            d = re.sub(r'<(h[1-6]|title)\b[^>]*>.*?</\1\s*>', ' ', d, flags=re.S | re.I)   # 登记里夹的标题连内容一起去掉(v5.35.0)
            self.cur.text.append(" " + re.sub(r'<[^>]*>', ' ', d) + " ")
    def handle_data(self, d):
        if not self.skip: self.cur.text.append(d)
        elif self.skip == "style" and self.sheets and self.sheets[-1][0] == "style" and self.sheets[-1][1].parent is self.cur:
            self.sheets[-1][2] += d
        elif self.skip == "script" and getattr(self, "js_ok", False):
            self.scripts[-1] += d

def _split_top(s, seps):
    out, depth, buf, q = [], 0, "", None
    for ch in s:
        if q:
            buf += ch; q = None if ch == q else q; continue
        if ch in "\"'": q = ch; buf += ch; continue
        if ch in "([": depth += 1
        elif ch in ")]": depth -= 1
        if depth == 0 and ch in seps: out.append(buf); buf = ""; continue
        buf += ch
    out.append(buf); return out

_COMB = re.compile(r'\s*([>+~])\s*|\s+')
def _parse_complex(sel):
    """'.a > .b .c' → [(None, '.a'), ('>', '.b'), (' ', '.c')];括号内不切。"""
    parts, buf, depth, i, comb = [], "", 0, 0, None
    sel = sel.strip()
    while i < len(sel):
        ch = sel[i]
        if ch in "([": depth += 1
        elif ch in ")]": depth -= 1
        if depth == 0 and (ch.isspace() or ch in ">+~"):
            m = _COMB.match(sel, i)
            if buf: parts.append((comb, buf)); buf = ""
            comb = m.group(1) or " "; i = m.end(); continue
        buf += ch; i += 1
    if buf: parts.append((comb, buf))
    return parts

_SIMPLE = re.compile(r'(::?[\w-]+(?:\((?:[^()]|\([^()]*\))*\))?)|(\[[^\]]*\])|(#[\w-]+)|(\.[\w-]+)|(\*|[a-zA-Z][\w-]*)')
def _spec_compound(c):
    a = b = d = 0
    for ps, at, idd, cl, tg in _SIMPLE.findall(c):
        if idd: a += 1
        elif cl or at: b += 1
        elif tg and tg != "*": d += 1
        elif ps:
            nm = re.match(r'::?([\w-]+)', ps).group(1).lower()
            if ps.startswith("::"): d += 1
            elif nm == "where": pass
            elif nm in ("is", "not", "has"):
                inner = re.search(r'\((.*)\)$', ps)
                if inner: sp = max((_spec(x) for x in _split_top(inner.group(1), ",")), default=(0, 0, 0)); a += sp[0]; b += sp[1]; d += sp[2]
            else: b += 1
    return a, b, d
def _spec(sel):
    t = [0, 0, 0]
    for _, c in _parse_complex(sel):
        s = _spec_compound(c); t = [t[0] + s[0], t[1] + s[1], t[2] + s[2]]
    return tuple(t)

def _sibs(n):
    return [k for k in n.parent.kids] if n.parent else [n]
def _match_compound(n, c):
    if n is None or n.tag == "#root": return False
    for ps, at, idd, cl, tg in _SIMPLE.findall(c):
        if tg:
            if tg != "*" and tg.lower() != n.tag: return False
        elif cl:
            if cl[1:] not in n.cls: return False
        elif idd:
            if n.attrs.get("id") != idd[1:]: return False
        elif at:
            # 值可带引号(引号内空白保留)或不带引号(到空白为止);末尾可带 i / s 标志(v5.31.0)
            m = re.match(r'\[\s*([\w:-]+)\s*(?:([~^$*|]?=)\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s\]"\']+))\s*([iIsS])?)?\s*\]$', at)
            if not m: return False
            k, op = m.group(1).lower(), m.group(2)
            v = m.group(3) if m.group(3) is not None else (m.group(4) if m.group(4) is not None else m.group(5))
            if m.group(6) and m.group(6).lower() == "i": v = (v or "").lower(); _ci = True
            else: _ci = False
            if k not in n.attrs: return False
            av = n.attrs[k]
            if _ci: av = av.lower()
            if op == "=" and av != v: return False
            if op == "~=" and v not in av.split(): return False
            if op == "^=" and not av.startswith(v): return False
            if op == "$=" and not av.endswith(v): return False
            if op == "*=" and v not in av: return False
            if op == "|=" and not (av == v or av.startswith(v + "-")): return False
        elif ps:
            if ps.startswith("::"): return False            # 伪元素不是元素本身
            nm = re.match(r':([\w-]+)', ps).group(1).lower()
            inner = re.search(r'\((.*)\)$', ps); arg = inner.group(1) if inner else ""
            if nm in ("where", "is"):
                if not any(_match(n, x) for x in _split_top(arg, ",")): return False
            elif nm == "not":
                if any(_match(n, x) for x in _split_top(arg, ",")): return False
            elif nm == "root":
                if n.tag != "html": return False
            elif nm in ("first-child", "last-child", "only-child", "first-of-type", "last-of-type"):
                el = [k for k in _sibs(n)]
                if "of-type" in nm: el = [k for k in el if k.tag == n.tag]
                if nm.startswith("first") and el[0] is not n: return False
                if nm.startswith("last") and el[-1] is not n: return False
                if nm == "only-child" and len(el) != 1: return False
            elif nm in ("nth-child", "nth-of-type"):
                el = _sibs(n) if nm == "nth-child" else [k for k in _sibs(n) if k.tag == n.tag]
                i = el.index(n) + 1; a_ = arg.replace(" ", "").lower()
                a_ = {"odd": "2n+1", "even": "2n"}.get(a_, a_)
                m = re.fullmatch(r'(?:([+-]?\d*)n)?([+-]?\d+)?', a_)
                if not m: return False
                A = m.group(1); B = int(m.group(2) or 0)
                if A is None: ok = i == B
                else:
                    A = int(A) if A not in ("", "+", "-") else (-1 if A == "-" else 1)
                    ok = (i - B) == 0 if A == 0 else ((i - B) % A == 0 and (i - B) // A >= 0)
                if not ok: return False
            else:
                return False                                  # :hover / :checked 等动态状态:静态视为不生效
    return True
def _match(n, sel):
    parts = _parse_complex(sel)
    if not parts: return False
    def go(node, k):
        comb, c = parts[k]
        if not _match_compound(node, c): return False
        if k == 0: return True
        if comb == ">": return go(node.parent, k - 1)
        if comb == " ":
            p = node.parent
            while p is not None and p.tag != "#root":
                if go(p, k - 1): return True
                p = p.parent
            return False
        sib = _sibs(node); i = sib.index(node)
        if comb == "+": return i > 0 and go(sib[i - 1], k - 1)
        if comb == "~": return any(go(s, k - 1) for s in sib[:i])
        return False
    return go(n, len(parts) - 1)

class _Cascade:
    INHERIT = {"color", "visibility"}
    def __init__(self, raw, css, page=None):
        p = _TreeP()
        try: p.feed(re.sub(r'<!--.*?-->', '', raw, flags=re.S)); p.close()
        except Exception: pass
        self.root = p.root
        if page is not None:
            # v5.31.0:只收生效的样式——按文档顺序展开 <style> 与 <link rel=stylesheet>(各自的 @import 排在前面);
            # 注释、脚本字符串、未挂载 <template> 里的样式不算
            base = pathlib.Path(page).resolve().parent; parts = []
            # v5.36.0:导入与 effective_css 共用 expand_imports(按导入链判循环,不再固定深度截断)
            def _drop(t):   # 已展开的 @import 与 @charset / @namespace 语句从本层去掉,否则会被拼进下一条规则的选择器(v5.32.0)
                return re.sub(r'@(?:import|charset|namespace)\b[^;{}]*;', ' ', re.sub(r'/\*.*?\*/', '', t, flags=re.S), flags=re.I)
            _budget = [IMPORT_CAP]
            for kind, node, body in p.sheets:
                if kind == "style":
                    sub, _c = expand_imports(body, base, (), _budget); parts.extend(_drop(t) for _, t in sub); parts.append(_drop(body))
                elif not is_remote_or_special(body):
                    f = local_ref(base, body)
                    if f.is_file():
                        try: t0 = f.read_text(encoding="utf-8", errors="ignore")
                        except Exception: continue
                        sub, _c = expand_imports(t0, f.parent, (str(f.resolve()),), _budget); parts.extend(_drop(t) for _, t in sub); parts.append(_drop(t0))
            css = "\n".join(parts)
        self.rules = []                                       # (选择器, 优先级, 顺序, [(属性, 值, important)])
        order = 0
        css = re.sub(r'@(?:import|charset|namespace)\b[^;{}]*;', ' ', re.sub(r'/\*.*?\*/', '', css, flags=re.S), flags=re.I)
        for sel, blk in re.findall(r'([^{}@]+)\{([^{}]*)\}', css):
            decl = self._decls(blk)
            if not decl: continue
            for s in _split_top(sel, ","):
                s = s.strip()
                if not s or re.match(r'^(?:from|to|\d+%)$', s): continue
                order += 1; self.rules.append((s, _spec(s), order, decl))
        self.memo = {}; self.mcache = {}
    @staticmethod
    def _decls(blk):
        out = []
        for k, v in re.findall(r'([\w-]+)\s*:\s*([^;]+)', blk):
            imp = bool(re.search(r'!\s*important\s*$', v, re.I)); v = re.sub(r'!\s*important\s*$', '', v, flags=re.I).strip()   # 大小写不分(v5.31.0)
            out.append((k.lower() if not k.startswith("--") else k, v, imp))
        return out
    def nodes(self):
        st = [self.root]
        while st:
            n = st.pop(); yield n; st.extend(reversed(n.kids))
    def _declared(self, n):
        """该元素上每个属性最终胜出的声明值(未解析 var)。"""
        if id(n) in self.mcache: return self.mcache[id(n)]
        best = {}
        for s, sp, od, decl in self.rules:
            try: ok = _match(n, s)
            except Exception: ok = False
            if not ok: continue
            for k, v, imp in decl:
                key = (imp, 0, sp, od)
                if k not in best or key >= best[k][0]: best[k] = (key, v)
        st = n.attrs.get("style")
        if st:
            for k, v, imp in self._decls(st):
                key = (imp, 1, (0, 0, 0), 10 ** 9)
                if k not in best or key >= best[k][0]: best[k] = (key, v)
        out = {k: v for k, (_, v) in best.items()}; self.mcache[id(n)] = out; return out
    def var(self, n, name):
        """自定义属性按继承取值(局部变量的作用域)。"""
        while n is not None:
            d = self._declared(n) if n.tag != "#root" else {}
            if name in d: return d[name], n
            n = n.parent
        return None, None
    def resolve(self, n, val, depth=0):
        if depth > 8: return val
        def rep(m):
            nm = m.group(1); fb = m.group(2)
            if SEMANTIC_FAMILY.fullmatch(nm): return "var(" + nm + ")"
            v, at = self.var(n, nm)
            if v is None: return self.resolve(n, fb, depth + 1) if fb else m.group(0)
            return self.resolve(at, v, depth + 1)
        return re.sub(r'var\(\s*(--[\w-]+)\s*(?:,\s*((?:[^()]|\([^()]*\))*))?\)', rep, val)
    def get(self, n, prop):
        key = (id(n), prop)
        if key in self.memo: return self.memo[key]
        if n is None or n.tag == "#root": return None
        d = self._declared(n); v = d.get(prop)
        if prop == "color" and v is None: v = d.get("color")
        kw = (v or "").strip().lower()
        if v is None or kw in ("inherit", "unset", "revert", "revert-layer", "initial"):
            # inherit 一律继承;unset / revert 对可继承属性等于继承;initial 回到初始值(无语义色)(v5.31.0)
            if kw == "initial": r = None
            else: r = self.get(n.parent, prop) if (prop in self.INHERIT or kw == "inherit") else None
        else:
            r = self.resolve(n, v)
            if prop == "color" and r.strip().lower() == "currentcolor": r = self.get(n.parent, prop)
        self.memo[key] = r; return r
    def families(self, n, props=("color",)):
        out = set()
        for p in props:
            v = self.get(n, p)
            if v: out |= set(SEMANTIC_FAMILY.findall(v))
        return out
    def hidden(self, n):
        p = n
        while p is not None and p.tag != "#root":
            if p.tpl or p.tag == "template" or "hidden" in p.attrs: return True
            d = self._declared(p)
            if d.get("display") and self.resolve(p, d["display"]).strip().lower() == "none": return True   # display:var(--x) 先按作用域解析(v5.31.0)
            p = p.parent
        v = self.get(n, "visibility")
        return bool(v and v.strip().lower() in ("hidden", "collapse"))
    def in_control(self, n):
        p = n
        while p is not None and p.tag != "#root":
            if p.tag in ("button", "input", "select", "option", "label", "textarea"): return True
            if re.search(r'^(?:button|spinbutton|slider|switch|checkbox|radio)$', p.attrs.get("role", ""), re.I): return True
            if any(re.search(r'(?:^|[-_])(?:btn|button|key|keys|stepper)(?:$|[-_])', c, re.I) for c in p.cls): return True
            p = p.parent
        return False
    def text(self, n):
        out = []
        for t in n.text:
            if isinstance(t, str): out.append(t)
            elif not self.hidden(t): out.append(self.text(t))
        return "".join(out)

def check(path):
    p0, p1, info = [], [], []
    page_path = pathlib.Path(path).resolve()
    raw = page_path.read_text(encoding="utf-8", errors="ignore")
    if not raw.strip():
        return ["页面是空文件 → 没有可交付的内容"], [], []
    _inline_css, linked, _capped = effective_css(path, raw)   # 只算生效的样式(注释 / 模板 / 禁用的不算),与层叠取色同一份(v5.35.0)
    if _capped:
        p1.append(f"本页累计展开的本地 @import 超过 {IMPORT_CAP} 次(<link> 直接引用的不计),其余没有分析 → 本页的变量 / 间距 / 裸色 / 涨跌色检查不完整,请精简导入后重跑")
    raw_live = mask_inactive(raw)   # 注释与未挂载模板换成空白,行号不变(v5.36.0)
    html = strip_noise(raw)
    css_all = "\n".join(_inline_css) + "\n" + "\n".join(c for _, c in linked)
    rel_path = ""
    try:
        rel_path = str(page_path.relative_to(ROOT))
    except Exception:
        rel_path = str(page_path)
    is_library_file = rel_path.startswith("assets/components/") or rel_path.startswith("assets/page-shells/")
    # 页面是否复用了 skill 库片段(参考实现/iconfont/sandbox)——决定误报白名单是否对裸色生效
    # 只认真正摘自库的片段类名;单用 iconfont 不算复用库片段(否则裸色会被整页豁免)
    # v5.37.0:只看真正挂载的节点(注释、未挂载模板里的不算)——class / id / 外链与脚本地址
    _tp = _TreeP()
    try: _tp.feed(raw); _tp.close()
    except Exception: pass
    _live_nodes = []
    _st = [_tp.root]
    while _st:
        _n = _st.pop(); _st.extend(_n.kids)
        if _n.tag != "#root" and not _n.tpl and _n.tag != "template": _live_nodes.append(_n)
    _live_marks = " ".join(" ".join([_n.attrs.get("class", ""), _n.attrs.get("id", ""), _n.attrs.get("href", "") if _n.tag == "link" else "", _n.attrs.get("src", "") if _n.tag == "script" else ""]) for _n in _live_nodes)
    _LIB_RE = r'gj-tnav|gj-bn-|gj-bottomnav|gj-xb|gj-ibnav|gj-ibn-orb|gj-ibn-pill|gj-ibn-tab|gj-ibi-handle|gj-ibi-sig|bottom-info|bottom-nav|sandbox-header'
    # v5.38.0:class 按完整类名匹配(gj-bn- 系列保留前缀);资源地址按文件名核对;不再在拼起来的字符串里找子串
    _LIB_CLS = {"gj-tnav", "gj-bottomnav", "gj-xb", "gj-ibnav", "gj-ibn-orb", "gj-ibn-pill", "gj-ibn-tab", "gj-ibi-handle", "gj-ibi-sig", "gj-bn"}
    _LIB_FILES = re.compile(r'(?:^|/)(?:bottom-info-bar|bottom-nav|top-nav|sandbox-header(?:-skeleton)?)\.(?:html|css|js)$', re.I)
    reuses_lib = any(
        any(c in _LIB_CLS or c.startswith("gj-bn-") for c in _n.cls)
        or (_n.tag in ("link", "script", "iframe") and _LIB_FILES.search((_n.attrs.get("href") or _n.attrs.get("src") or "").split("?")[0].split("#")[0]))
        for _n in _live_nodes)
    # skill 自带的参考实现本身就是官方原值来源(如骨架图脚本里点名保留顶导 / 底导),沿用原判断
    if is_library_file and not reuses_lib: reuses_lib = bool(re.search(_LIB_RE, html))
    # 生效节点上名为 style 的属性(data-style、脚本字符串里的都不算),CSS 注释先去掉(v5.37.0)
    _live_style_attrs = [re.sub(r'/\*.*?\*/', ' ', _n.attrs["style"], flags=re.S) for _n in _live_nodes if _n.attrs.get("style")]
    _live_js = "\n".join(_tp.scripts)

    for line, prop, value in audit_spatial(raw_live):   # 未挂载模板里的 <style> / style 属性不算(v5.36.0)
        p0.append(f"{line}行: {prop}中的标准值应引用SP/RD: {value}")
    for href, css in linked:
        for line, prop, value in audit_spatial(css, False):
            p0.append(f"{href}:{line}行: {prop}中的标准值应引用SP/RD: {value}")

    # --- P0: 引用了不存在的变量(小写 --cs1、--S99-CN、--SP99 等 var() 会失效)---
    # 只看真正生效的 CSS:<style>、style 属性、本地 CSS、脚本里的 setProperty;注释与正文说明不算
    _css_live = re.sub(r'/\*.*?\*/', '', css_all, flags=re.S) + "\n" + "\n".join(_live_style_attrs)   # style 属性只算生效节点上真正的 style(v5.37.0)
    defined = set(re.findall(r'(--[A-Za-z][\w-]*)\s*:', _css_live)) | set().union(*[js_set_props(t) for t in _tp.scripts] or [set()])   # 只认生效脚本里真正执行的 setProperty(v5.38.0 按词法分析)
    used = set(re.findall(r'var\(\s*(--[A-Za-z][\w-]*)', _css_live))
    ghost = sorted(n for n in used - defined - TOKEN_DEFS)
    if ghost and _capped:
        # 导入超过上限时,没读到的文件里可能就有定义:不判 P0,只提示未能核实(v5.37.0)
        p1.append(f"以下变量在已读取的样式里没找到定义,但样式导入超过上限、未能核实:{' '.join(ghost[:8])}")
    elif ghost:
        p0.append(f"引用了 design-tokens.css 与本页都没定义的变量:{' '.join(ghost[:8])} → var() 取不到值(变量名区分大小写,token 一律大写)")
    if not is_library_file and used & TOKEN_DEFS and not (defined & TOKEN_DEFS):
        info.append("页面用了 token 变量,但没引入定义(design-tokens.css 或 sandbox-header)→ 交付前确认宿主会提供,否则 var() 全部失效")

    # --- P0: 摘了带作用域的组件样式,但作用域类没包住对应元素(v5.24.0 起参考实现样式都包在 :where(.gj-…) 里)---
    # v5.25.0 起按实例查:规则 `:where(.gj-X) … .k` 要求每个带 .k 的元素,往上(不含自身)有一个祖先带 gj-X;
    # 类写在兄弟节点、目标自身、只在注释或脚本注释里、两个实例只包一个,都算没包住。
    els = parse_dom(raw)
    _scopes = sorted(set(re.findall(r':where\(\.(gj-[\w-]+)\)', _css_live)))
    _cls = set()
    for e in els: _cls |= e[1]
    _js = re.sub(r'//[^\n]*|/\*.*?\*/', '', "\n".join(re.findall(r'<script[^>]*>(.*?)</script>', raw, re.S | re.I)), flags=re.S)
    _cls |= set(re.findall(r'classList\.add\(\s*["\'](gj-[\w-]+)', _js))
    _miss = [x for x in _scopes if x not in _cls]
    if _miss:
        p0.append(f"摘了带作用域的组件样式,但页面没有对应作用域类:{' '.join(_miss[:8])} → 给该组件的外层容器(或 body)加 class=\"{_miss[0]}\",否则这些样式全不生效")
    key2scope = {}
    for sel in re.findall(r'([^{}]+)\{', _css_live):
        for part in sel.split(","):
            m = re.match(r'\s*:where\(\.(gj-[\w-]+)\)\s+(.+)$', part.strip())
            if not m: continue
            last = re.split(r'[\s>+~]+', m.group(2).strip())[-1]
            for k in re.findall(r'\.([\w-]+)', re.sub(r':[\w-]+(\([^)]*\))?', '', last)):
                key2scope.setdefault(k, set()).add(m.group(1))
    # 页面自己另有不带作用域的规则管这个类(如页面自写的 .info)→ 不是摘来的组件样式,不报
    _own = set()
    for sel in re.findall(r'([^{}]+)\{', _css_live):
        for part in sel.split(","):
            if ':where(.gj-' in part or part.strip().startswith('@'): continue
            _own |= set(re.findall(r'\.([\w-]+)', part))
    for k in list(key2scope):
        if k in _own: del key2scope[k]
    _bad = {}
    for i, (tag, cls, par, at) in enumerate(els):
        for k in cls & set(key2scope):
            need = key2scope[k]
            if not any(els[j][1] & need for j in ancestors(els, i)):
                _bad.setdefault(" / ".join(sorted(need)), []).append(f"<{tag} class=\"{' '.join(sorted(cls))[:40]}\">")
                break
    for sc, items in _bad.items():
        if sc.split(" / ")[0] in _miss: continue
        p0.append(f"{len(items)} 个元素的样式写在 :where(.{sc}) 里,但外层没有带 {sc} 的祖先(如 {items[0]})→ 把作用域类加在该组件实例的外层容器上(加在元素自身或兄弟节点上不生效)")

    # --- P0: SP / RD 串用(间距用了圆角档,圆角用了间距档)---
    for prop, val in re.findall(r'(?<![\w-])((?:padding|margin|gap|row-gap|column-gap)(?:-[\w-]+)?|border(?:-[\w-]+)?-radius)\s*:\s*([^;{}"\']+)', _css_live, re.I):
        is_rad = "radius" in prop.lower()
        if (is_rad and re.search(r'var\(\s*--SP\d', val)) or (not is_rad and re.search(r'var\(\s*--RD\d', val)):
            p0.append(f"SP / RD 串用:{prop}: {val.strip()} → 间距用 SP、圆角用 RD")
    for prop, val in re.findall(r'(?<![\w-])(font-size|line-height)\s*:\s*([^;{}"\'\n]+)', _css_live, re.I):
        if re.search(r'var\(\s*--(?:SP|RD)\d', val):
            p0.append(f"{prop} 用了间距 / 圆角变量:{val.strip()} → 字号用 --S*-CN / --S*-NUM,行高用 --S*-lh")
    for old in LEGACY:
        if re.search(re.escape(old)+r"(?![\w-])", raw):
            p0.append(f"间距/圆角旧引用 {old} → 使用SP/RD")

    # --- P1: 缺 BOM/用料清单(闸门 A 复核) ---
    if not is_library_file:
        _nohd = re.sub(r'<(h[1-6]|title)\b[^>]*>(.*?)</\1>', lambda m: ' 用料清单 ' if re.search(r'BOM|用料清单', m.group(2), re.I) else ' ', raw, flags=re.S | re.I)   # 标题(含网页 title)里的编号不算条目(v5.30.0 / v5.31.0)
        _txt = re.sub(r'<[^>]+>', ' ', re.sub(r'<!--(.*?)-->', r' \1 ', re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', _nohd, flags=re.S | re.I), flags=re.S))   # 写在 HTML 注释里的 BOM 也算
        _bom_at = [m.end() for m in re.finditer(r'BOM|用料清单', _txt, re.I)] + \
                  [m.start() for m in re.finditer(r'data-bom|gj-bom', raw, re.I)]
        _src = [_txt[i:i+800] for i in _bom_at[:4] if i <= len(_txt)] + [_nohd[i:i+1500] for i in [m.start() for m in re.finditer(r'data-bom|gj-bom', _nohd, re.I)][:2]]   # 也从去掉标题的正文里数(v5.31.0)
        _item = re.compile(r'--[A-Z]{1,3}\d|icf_|slice_|\.html|\bC\d\d\b|\[待\]|来自设计稿')
        # data-bom="相对路径" 指向随附清单:按页面所在目录解析,读得到就拿文件内容判断(v5.29.0)
        _ext_ok, _ext_msg = False, None
        def _body(t):   # 去掉标题行再数条目:只有「# 用料清单 C01 + C20」这种标题不算有条目(v5.30.0)
            t = re.sub(r'<(h[1-6]|title)\b[^>]*>.*?</\1>', ' ', t, flags=re.S | re.I)
            return "\n".join(l for l in t.splitlines() if not re.match(r'\s*#{1,6}\s', l))
        for _ref in re.findall(r'data-bom\s*=\s*["\']([^"\']+)["\']', raw, re.I):   # 等号两边可有空格
            if re.match(r'[a-z]+:|/|#', _ref, re.I) or not re.search(r'\.(md|txt|html?|json|csv)$', _ref, re.I):
                continue
            _fp = (pathlib.Path(path).resolve().parent / _ref)
            if not _fp.is_file():
                _ext_msg = f"data-bom 指向的清单 {_ref} 不在页面同目录下 → 随件提供该文件,或把清单写进页面"
            elif len(_item.findall(_body(_fp.read_text(encoding='utf-8-sig', errors='ignore')))) >= 2:   # 带 UTF-8 签名的也先去掉再认标题
                _ext_ok = True
            else:
                _ext_msg = f"data-bom 指向的清单 {_ref} 只有标题、没有条目 → 逐项写组件编号 / 参考实现 / 图标 / token"
        # 页面里有清单容器(带 data-bom 但不指向文件、或 class 含 gj-bom)时,只数容器自己里面的条目,
        # 不跨到相邻区块,也不算样式属性与标题(v5.32.0)
        _bp = _TreeP()
        try: _bp.feed(raw); _bp.close()   # 不先删注释:容器里写成 <!-- BOM … --> 的条目要算(v5.33.0)
        except Exception: pass
        def _ctext(n):
            out = []
            for t in n.text:
                if isinstance(t, str): out.append(t)
                elif t.tag not in ("h1", "h2", "h3", "h4", "h5", "h6", "title"): out.append(_ctext(t))
            return " ".join(out)
        _boxes, _st = [], [_bp.root]
        while _st:
            _n = _st.pop(); _st.extend(_n.kids)
            if _n.tpl or _n.tag == "#root": continue
            _bv = _n.attrs.get("data-bom")
            if ("gj-bom" in _n.cls) or (_bv is not None and not re.search(r'\.(md|txt|html?|json|csv)$', _bv.strip(), re.I)):
                _boxes.append(_n)
        _box_ok = any(len(_item.findall(_ctext(b))) >= 2 for b in _boxes)
        if _ext_ok or _box_ok:
            pass
        elif _ext_msg:
            p1.append(_ext_msg)
        elif _boxes:
            p1.append("用料清单容器(data-bom / gj-bom)里只有标题、没有条目 → 在容器里逐项写组件编号 / 参考实现 / 图标 / token;别的区块里的引用不算")
        elif not _bom_at:
            p1.append("未发现 BOM / 用料清单 → 动手前应列组件 / 图标 / token 的库内引用;若 BOM 在交付说明或随附文件里,确认已随件提供")
        elif not any(len(_item.findall(t)) >= 2 for t in _src):
            p1.append("BOM / 用料清单只有标题、没有条目(没见到组件编号、参考实现路径、icf_ / slice_ 图标或 token 名)→ 逐项写库内引用;清单在随附文件里的,确认已随件提供")

    # --- P1: 页面未保留 Figma 组件编码(组件最外层应标 data-figma-key / data-figma-src) ---
    if not is_library_file and re.search(r'<main\b|gj-module|class=["\'][^"\']*shell', html) \
            and not re.search(r'data-figma-(?:key|src)=', html):
        p1.append("页面里没有 Figma 组件编码 → 每个组件最外层标 data-gj-name + data-figma-key(取自 figma-codes.json);查不到编码的标 data-figma-src=\"design\"")

    # --- P1: Figma 编码对登记表 ---
    if FIGMA_KEYS and not is_library_file:
        for tag in re.findall(r'<[a-zA-Z][^>]*data-figma-key=["\'][^"\']*["\'][^>]*>', raw):
            k = re.search(r'data-figma-key=["\']([^"\']*)["\']', tag).group(1).strip()
            nm = re.search(r'data-gj-name=["\']([^"\']*)["\']', tag)
            if not nm:
                p1.append(f"只标了 Figma 编码、没标组件名:{k[:12]}… → 同一元素补 data-gj-name=\"组件名-变体\"")
            if k not in FIGMA_KEYS:
                p1.append(f"Figma 编码未登记:{k[:12]}… → 从 figma-codes.json 抄确切 Key;查不到就标 data-figma-src=\"design\",不要编")
            elif nm and FIGMA_KEYS[k] and nm.group(1) not in FIGMA_KEYS[k] and FIGMA_KEYS[k] not in nm.group(1):
                p1.append(f"组件名与编码对不上:data-gj-name=「{nm.group(1)}」,该 Key 登记为「{FIGMA_KEYS[k]}」")
        if re.search(r'data-figma-(?:key|src)=', raw):
            mods = re.findall(r'<section\b[^>]*gj-module[^>]*>(.*?)</section>', raw, re.S)
            bare = [i + 1 for i, m in enumerate(mods) if not re.search(r'data-figma-(?:key|src)=', m) and re.search(r'<(?:button|span|div|a|img|i)\b', m)]
            if bare:
                p1.append(f"第 {', '.join(map(str, bare[:6]))} 个模块里的组件没标 Figma 编码 → 每个组件最外层都要标 data-figma-key(或 data-figma-src)")

    # --- P1: 画布不是 750 ---
    if re.search(r'(?:<main|<body|class=["\'][^"\']*shell)[^>]*style=["\'][^"\']*width\s*:\s*375px', raw, re.I) or \
       re.search(r'name=["\']viewport["\'][^>]*width=375', raw, re.I) or re.search(r'(?:body|main|\.shell)\s*\{[^}]*width\s*:\s*375px', css_all, re.I):
        p1.append("画布宽 375 → 本系统唯一基准是 750(750 即实现值,不 ÷2)")

    # --- P0: 标了涨跌方向 / 买卖角色的元素用错色(v5.30.0:按层叠取最终生效的颜色——完整选择器、优先级、!important、行内、继承、局部变量;
    #     <template> 里未挂载的、隐藏的不查;特殊交易用 data-trade)---
    _cas = _Cascade(raw, css_all, path)
    for _n in _cas.nodes():
        if _n.tag == "#root" or not ({"data-dir", "data-role"} & set(_n.attrs)): continue
        if _cas.hidden(_n): continue
        dir_ = _n.attrs.get("data-dir", ""); role = _n.attrs.get("data-role", ""); trade = _n.attrs.get("data-trade", "")
        got = _cas.families(_n, COLOR_PROPS)
        if dir_ in DIR_OK:
            want = DIR_OK[dir_]; what = "涨跌方向 " + dir_
        elif role in ROLE_OK:
            want = TRADE_ROLE_OK.get((trade, role)) if trade else ROLE_OK[role]
            what = "操作角色 " + role + (f"(交易类型 {trade})" if trade else "")
            if want is None:
                p1.append(f"{what}:没有登记的交易类型 → data-trade 用 normal / margin / option"); continue
        else:
            continue
        wrong = got - want
        if wrong:
            p0.append(f"{what} 最终用了 {' '.join(sorted(wrong))} → 应为 {' / '.join(sorted(want))}(涨跌用 CS、买卖用 CN,两组不能互换)")

    # --- P1: 没标 data-dir 的带正负号数字,按符号推断涨 / 跌 / 平后核颜色(v5.27.0 起,启发式,只报不阻断;买卖文字不推断——弹窗主按钮写「卖出」也用 CN1)---
    #     v5.30.0:颜色按层叠取(含从父元素继承);多层小字合并成一段文字;按钮 / 键盘 / 步进器里面的数字跳过,行情链接照查;隐藏的不查
    _sign_up = re.compile(r'^\+\s?\d[\d.,]*%?$'); _sign_dn = re.compile(r'^[-\u2212]\s?\d[\d.,]*%?$')
    _STATE_RE = re.compile(r'(?:is-)?(?:up|down|dn|flat|zero|rise|fall)')
    _guess = 0
    def _cand_colors(cls):
        """只看「要靠状态类(.up / .down …)才命中」的规则里 color 声明给的语义色——脚本切状态后可能是对的,静态判断不了。"""
        out = set()
        for s_, sp_, od_, decl in _cas.rules:
            last = _parse_complex(s_)[-1][1] if _parse_complex(s_) else ''
            need = set(re.findall(r'\.([\w-]+)', last))
            if need and (need - cls) and all(_STATE_RE.fullmatch(c) for c in need - cls):
                for k, v, _imp in decl:
                    if k == "color": out |= set(SEMANTIC_FAMILY.findall(v))
        return out
    _txt = {}
    for _n in _cas.nodes():
        if _n.tag in ("#root", "html", "head", "body") or not _n.text: continue
        _t = re.sub(r'\s+', '', _cas.text(_n))
        if not _t or len(_t) > 24: continue
        if not (_sign_up.match(_t) or _sign_dn.match(_t) or re.fullmatch(r'[+\-\u2212]0(?:[.,]0+)?%?|0(?:[.,]0+)?%', _t)): continue
        if any(re.sub(r'\s+', '', _cas.text(k)) == _t for k in _n.kids): continue   # 整段文字都在某个子元素里 → 由子元素自己查
        if "data-dir" in _n.attrs or "data-role" in _n.attrs: continue
        if _cas.hidden(_n) or _cas.in_control(_n): continue                         # 按钮 / 键盘 / 加减器上的 +100、0.00 不是行情涨跌
        _got = _cas.families(_n)
        if not _got: continue
        if re.fullmatch(r'[+\-\u2212]0(?:[.,]0+)?%?|0(?:[.,]0+)?%', _t): _want, _what = DIR_OK["flat"], f"「{_t}」为零,按平推断"
        elif _sign_up.match(_t): _want, _what = DIR_OK["up"], f"「{_t}」按正号推断为涨"
        else: _want, _what = DIR_OK["down"], f"「{_t}」按负号推断为跌"
        _fam = {c for c in _got if c[:4] == next(iter(_want))[:4]}
        _other = {c for c in _got if c[:4] != next(iter(_want))[:4]}
        if _cand_colors(set(_n.cls)) & _want: continue   # 靠状态类(如 .pct.up)才变对的,静态判断不了,放过
        if (_fam and not (_fam <= _want)) or _other:
            p1.append(f"{_what},颜色却是 {' '.join(sorted(_got))} → 应为 {' / '.join(sorted(_want))};确是这个方向就补 data-dir 让检查按 P0 核")
            _guess += 1
            if _guess >= 5: break

    # --- P1: SVG 路径被破坏(如全局替换数字时误伤 path d)---
    for d in re.findall(r'<path\b[^>]*\sd=["\']([^"\']*)', raw):
        if re.search(r'[^MmLlHhVvCcSsQqTtAaZz0-9eE.,\s+-]', d):
            p1.append(f"SVG path 的 d 含非法字符(疑被文本替换误伤):{d[:40]}… → 只改文本节点,别全局替换"); break
    for seg in re.findall(r'<path\b[^>]*\sd=["\'][^"\']*<', raw):
        p1.append("SVG path 里混进了标签(疑被文本替换误伤)→ 只改文本节点,别全局替换"); break

    # --- P1: 疑似页面未套 page-shell(只对页面级结构保守提示) ---
    page_like = bool(re.search(r'<main\b|gj-module|bottomnav|gj-tnav|gj-ibnav|gj-bottomnav|class=["\'][^"\']*shell', html))
    uses_shell = bool(re.search(r'data-level=["\'][12]["\']|gj-module|assets/page-shells|page-shell|<main\b[^>]*>\s*<section', html))
    if page_like and not uses_shell and not is_library_file:
        p1.append("疑似页面级产物未套 page-shell / gj-module → 页面应优先使用 assets/page-shells,模块间距交给 <main> gap")

    # --- P1: 相对资产路径存在性(防单文件预览/导出 404) ---
    missing_assets = []
    for m in ASSET_RE.finditer(raw):
        ref = (m.group(1) or m.group(2) or "").strip()
        if is_remote_or_special(ref):
            continue
        # CSS url(...) 可能带引号或右括号前空格
        ref = ref.strip().strip('"\'')
        if not asset_exists(path, ref):
            missing_assets.append(ref)
    if missing_assets:
        sample = ", ".join(sorted(set(missing_assets))[:6])
        p1.append(f"相对资产路径可能 404:{sample} → 整包交付需带同级 assets;单文件/widget 应内联或粘 sandbox-header")

    # --- P0: CSS 三角形手画图标(border 拼三角) ---
    for blk in css_blocks(html):
        transp = len(re.findall(r'border-(?:top|bottom|left|right)\s*:[^;]*solid[^;]*transparent', blk))
        colored = len(re.findall(r'border-(?:top|bottom|left|right)\s*:[^;]*solid[^;]*(?:#|rgb|var\()', blk))
        if transp >= 2 and colored >= 1:
            p0.append("CSS 三角形手画图标(border 拼三角)→ 必须改用库内图标(排序三态用 assets/icons/common/icf_func_sort-{def,asc,desc}.svg;其它箭头查 icon-palette.html)")

    # --- P1: 内联 <path>/<polygon> 疑似手画图标 ---
    n_path = len(re.findall(r'<path\s+d=', html)) + len(re.findall(r'<poly(?:gon|line)\s', html))
    if n_path:
        (info if reuses_lib else p1).append(
            f"内联 <path>/<polygon> 共 {n_path} 处 → " + ("页面已复用库片段,内联属正常(免计)" if reuses_lib else "确认是否本应来自库(iconfont/SVG);手搓页面请改引用库"))

    # --- P1: emoji 当图标(★☆ 等文档符号免报) ---
    em = set(EMOJI.findall(html)) - EMOJI_WL
    if em:
        p1.append(f"发现 emoji {' '.join(sorted(em))[:40]} → 若用作图标请换库内图标(emoji 非规范图标)")

    # --- P1: 裸色(命中 token 的十六进制却没走 var);库片段自带的官方原值免计 ---
    # v5.36.0:只查生效的声明——页面(注释与未挂载模板已换成空白,<style> 里的 /* */ 去掉)+ 生效的外链与导入;
    # design-tokens.css 本身是官方定义,不算
    # v5.38.0:不再在剩余 HTML 上匹配——只查生效的 <style>、生效节点的 style 属性(去注释)、SVG / HTML 颜色呈现属性、生效外链与导入
    _PRES = ("fill", "stroke", "stop-color", "flood-color", "lighting-color", "color", "bgcolor")
    _bare_src = "\n".join(re.sub(r'/\*.*?\*/', ' ', t, flags=re.S) for t in _inline_css)
    _bare_src += "\n" + "\n".join(_live_style_attrs)
    _bare_src += "\n" + "\n".join(f"{k}:{_n.attrs[k]}" for _n in _live_nodes for k in _PRES if _n.attrs.get(k))
    _bare_src += "\n" + "\n".join(re.sub(r'/\*.*?\*/', ' ', c, flags=re.S) for h_, c in linked if not re.search(r'(?:^|/)design-tokens\.css$', h_.split("?")[0]))
    hits = {}
    for h, sem in token_hex.items():
        if re.search(r'(?:color|background|fill|stroke|border)[^;{}]*' + re.escape(h), _bare_src, re.I):
            hits[h] = sem
    new_hits = {h: s for h, s in hits.items() if not (reuses_lib and h in OFFICIAL_HEX)}
    off_hits = {h: s for h, s in hits.items() if reuses_lib and h in OFFICIAL_HEX}
    if new_hits:
        sample = "; ".join(f"{h}({s})" for h, s in list(new_hits.items())[:6])
        p1.append(f"裸色命中 token 共 {len(new_hits)} 种:{sample} → 应改用 token 变量 var(--xx)")
    if off_hits:
        info.append(f"裸色 {len(off_hits)} 种来自库片段官方原值(免计):{', '.join(list(off_hits)[:6])}")

    # --- P1: 字号不在 S-CN / S-NUM 两套集合(读 foundations §3 字号表:每行 | S{n} | 中文 字号/行高 | … | 数字 字号/行高 | … |)---
    try:
        _fd = (ROOT/"references"/"foundations.md").read_text(encoding="utf-8")
        _sset = set()
        for _row in re.findall(r'^\|\s*S\d+\s*\|.*$', _fd, re.M):
            _sset.update(re.findall(r'(\d+)\s*/\s*\d+', _row))
    except Exception:
        _sset = set()
    if _sset:
        _fsrc = strip_exc_rules(DEMO_STYLE.sub('', html))
        _bad = sorted({n for n in re.findall(r'font-size:\s*(\d+)px', _fsrc, re.I)
                       if n not in _sset and not (reuses_lib and n in OFFICIAL_FS)}, key=int, reverse=True)
        if _bad:
            p1.append(f"字号不在 S-CN / S-NUM 集合:页面出现 {', '.join(_bad[:8])}px → 应取规范字号({'/'.join(sorted(_sset,key=int,reverse=True))})")

    # --- P1: 字重只用 R 400 / M 500(@font-face 内的字重声明不计;foundations §3「组件专属例外」表列出的类、<style data-demo> 演示块不计)---
    _nf = re.sub(r'@font-face\s*\{[^}]*\}', '', DEMO_STYLE.sub('', html))
    _nf = strip_exc_rules(_nf)
    _heavy = sorted(set(re.findall(r'font-weight\s*:\s*(600|700|800|900|bold|bolder)\b', _nf, re.I))
                    | set(re.findall(r'(?<![\w-])font\s*:\s*(?:[a-z-]+\s+)*(600|700|800|900|bold|bolder)\b', _nf, re.I)))
    if _heavy:
        p1.append(f"字重出现 {'/'.join(_heavy)} → 页面生成只用 R(400)/ M(500)(B 600 仅用户明确要求时)")

    # --- P1: 数字字体只有 GJTypeDisplay 一种(D-DIN / 不带 Display 的 GJType 都不是本系统字体)---
    for blk in re.findall(r'font-family\s*:[^;{}]*', html):
        if re.search(r'D-?DIN|GJType(?!Display)', blk, re.I):
            p1.append("font-family 用了 D-DIN 或 GJType → 数字字体只有 GJTypeDisplay(var(--font-num))"); break

    # --- P1: 数字字体未声明等宽数字 ---
    # 只在「真的用数字字体排了数字」时要求等宽;只定义 --font-num、页面全是中文的不报
    _txt = re.sub(r'<(style|script)[^>]*>.*?</\1>', '', raw, flags=re.S | re.I)
    _txt = re.sub(r'<[^>]+>', ' ', _txt)
    has_digits = bool(re.search(r'\d', _txt))
    uses_num_font = bool(re.search(r'font(?:-family)?\s*:[^;{}]*(?:GJTypeDisplay|var\(\s*--font-num|var\(\s*--num\b|DIN)', html, re.I))
    has_tnum = bool(re.search(r'font-variant-numeric\s*:\s*[^;{}]*tabular-nums|font-feature-settings\s*:\s*[^;{}]*["\']?tnum', html, re.I))
    if uses_num_font and has_digits and not has_tnum:
        p1.append("用数字字体排了数字,但没声明 tabular-nums / tnum → 金额、价格、涨跌幅应开启等宽数字(写在 font 简写之后,否则会被重置)")
    # 数字串用了文案字体(证券代码 / 价格应走 --font-num)
    for tag, text in re.findall(r'(<[a-zA-Z][^>]*class=["\'][^"\']*["\'][^>]*>)([^<]*)', raw):
        if re.fullmatch(r'\s*[+-]?[\d.,%]{3,}\s*', text or ""):
            blk = css_for_classes(css_all, classes_of(tag))
            if re.search(r'font(?:-family)?\s*:[^;]*(?:--font-sans|PingFang|sans-serif)', blk) and not re.search(r'--font-num|GJTypeDisplay', blk):
                p1.append(f"数字串「{text.strip()[:12]}」用了文案字体 → 凡阿拉伯数字串(含证券代码 / 编号)一律 var(--font-num)"); break

    # --- P1: 间距应为偶数(库片段自带的奇数值如 9/33 免计) ---
    odds = set()
    for decl in re.findall(r'(?:padding|margin|gap)(?:-(?:top|right|bottom|left))?:\s*([^;{}]+)', html):
        for n in re.findall(r'(\d+)px', decl):
            if int(n) % 2 and n not in OFFICIAL_ODD: odds.add(n)
    if odds:
        p1.append(f"间距非偶数(应 4 的倍数,特殊 2):{', '.join(sorted(odds,key=int)[:8])}px → 对齐基线粒度")

    # --- ① P1(新):模块间距漂移 —— 多个不同模块级 margin 撑间距 且无容器 gap ---
    mod_margins = {n for n in re.findall(r'margin-(?:top|bottom)\s*:\s*(\d+)px', html) if n in MOD_GAPS}
    has_gap_col = bool(re.search(r'flex-direction\s*:\s*column', html)) and bool(re.search(r'\bgap\s*:', html))
    if len(mod_margins) >= 2 and not has_gap_col:
        p1.append(f"模块垂直间距出现多个值 {', '.join(sorted(mod_margins,key=int))}px 且未用容器 gap → 跨模块间距易漂移,应套 page-shell(<main> flex-column + gap,一级16/二级24),勿每模块各自 margin/height 撑")

    # --- ③ P1(新·B1 保守):漏用库·底导 —— fixed/absolute 吸底栏却无库底导引用 ---
    has_fixed_bottom = bool(re.search(r'position\s*:\s*(?:fixed|absolute)[^{}]*?bottom\s*:\s*0(?:px)?\b', html)) or \
                       bool(re.search(r'bottom\s*:\s*0(?:px)?[^{}]*?position\s*:\s*(?:fixed|absolute)', html))
    uses_lib_nav = bool(re.search(r'gj-bn-|gj-bottomnav|gj-tnav|gj-ibnav|gj-ibn-orb|gj-ibn-pill|gj-ibn-tab|gj-ibi-handle|gj-ibi-sig|bottom-info|bottom-nav|class=["\'][^"\']*\bbob\b|data-gj-name=["\']底部操作栏', html))
    if has_fixed_bottom and not uses_lib_nav:
        p1.append("吸底栏没用库组件 → 一级页底导复用 bottom-info-bar.html / bottom-nav.html;二级页底部操作用 C19 bottom-operation.html;都不要自绘")

    return p0, p1, info

def main():
    files = sys.argv[1:]
    if not files:
        print("用法: python3 scripts/check-page.py <page.html> [...]"); sys.exit(2)
    total_p0 = total_p1 = 0
    for f in files:
        if not pathlib.Path(f).is_file():
            print(f"\n=== {f} ===\n  ✗ 文件不存在(检查器无法执行)"); sys.exit(2)
        try:
            p0, p1, info = check(f)
        except Exception as e:
            print(f"\n=== {f} ===\n  ✗ 检查器执行失败:{type(e).__name__}: {e}(这不是页面违规,检查本身没跑完)"); sys.exit(2)
        total_p0 += len(p0); total_p1 += len(p1)
        print(f"\n=== {f} ===")
        if not p0 and not p1:
            print("  ✓ 通过(无 P0/P1)")
        for x in p0: print(f"  P0 ✗ {x}")
        for x in p1: print(f"  P1 ⚠ {x}")
        for x in info: print(f"  ℹ️ {x}")
    print(f"\n结果: 检查 {len(files)} 个页面 · {total_p0} P0 · {total_p1} P1" + ("  → 有 P0,不准交付,先修" if total_p0 else
          "  → 本次检查未检出 P0。仍需逐条复核 P1,并人工核对颜色用途、组件编码和实际渲染(脚本查不全)"))
    sys.exit(1 if total_p0 else 0)

if __name__ == "__main__":
    main()
