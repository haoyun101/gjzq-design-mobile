#!/usr/bin/env python3
"""国金DS skill 校验脚本 v1 (v3.7.1)
用法: python3 validate.py [skill根目录]      # 校验 skill 包
      python3 validate.py --site [站点目录]           # 部署包对账 · 整包模式:页面可引用包内共享 js/css,文件在包内、路径不出包即可
      python3 validate.py --site --single [站点目录]  # 部署包对账 · 单文件模式:每页必须自包含,不许外链本地 js/css
P0 规则违例 exit 1。"""
import re,sys,os,glob
errs=[];warn=[]
def E(m):errs.append("P0 ✗ "+m)
def W(m):warn.append("P1 ⚠ "+m)
_REQ=["SKILL.md","VERSION","CHANGELOG.md","MANIFEST.txt","scripts/validate.py","scripts/check-page.py","assets/design-tokens.css","assets/library-index.json","assets/figma-codes.json","references/components.md"]
def check_skill(root):
    # 先汇总必需文件:缺了就报 P0 并停在这里,不往下读(否则直接抛 FileNotFoundError、没有摘要)(v5.32.0)
    _gone0=[f for f in _REQ if not os.path.isfile(f"{root}/{f}")]
    if _gone0:
        E("必需文件缺失:"+" / ".join(_gone0)+" → 包不完整(疑似升级中断或新旧混装),整包重装;其余检查依赖这些文件,本次跳过");return
    sk=open(f"{root}/SKILL.md",encoding="utf-8").read()
    ver=open(f"{root}/VERSION",encoding="utf-8").read().strip()
    cl=open(f"{root}/CHANGELOG.md",encoding="utf-8").read()
    top=re.search(r'^## v([\d.]+)',cl,re.M).group(1)
    if not re.fullmatch(r'\d+\.\d+\.\d+',ver):E(f"VERSION 不是三段数字版本:{ver!r}")
    if ver!=top:E(f"版本不一致 VERSION={ver} CHANGELOG={top}")
    _fm=re.search(r'^\s*version:\s*"?([^"\s]+)"?\s*$',sk,re.M)
    if not _fm or _fm.group(1)!=ver:E(f"版本不一致 VERSION={ver} SKILL.md 头部 version={_fm.group(1) if _fm else '缺'}")
    # 文件清单:MANIFEST.txt(build-index.py 生成)列出的每个文件都必须在
    _mf=f"{root}/MANIFEST.txt"
    if not os.path.exists(_mf):E("缺 MANIFEST.txt(整包文件清单),请重跑 scripts/build-index.py")
    else:
        # v5.30.0:与 check-update.sh 同口径双向核——列出的都在、MD5 都对、不重复登记,包里也没有清单外的文件。
        # 自动升级中断或旧版脚本装坏(新旧混装)时,版本号三处照样一致,只有这里查得出来。
        import hashlib
        _rows=[l for l in open(_mf,encoding="utf-8").read().splitlines() if l.strip() and not l.startswith("#")]
        _listed=[l.split("  ")[0] for l in _rows]
        # 必需文件与 check-update.sh 同一组:缺了或没登记都报 P0(自检脚本自己缺了就跑不起来,那种情况按 INSTALL.md 整包重装)(v5.31.0)
        _req=["SKILL.md","VERSION","scripts/validate.py","scripts/check-page.py","assets/design-tokens.css","assets/library-index.json","assets/figma-codes.json","references/components.md"]
        _rmiss=[f for f in _req if f not in _listed or not os.path.isfile(f"{root}/{f}")]
        if _rmiss:E("必需文件缺失或没登记进 MANIFEST.txt:"+" / ".join(_rmiss)+" → 整包重装")
        _dup=sorted({f for f in _listed if _listed.count(f)>1})
        if _dup:E("MANIFEST.txt 重复登记:"+" / ".join(_dup[:8]))
        _gone=[f for f in _listed if not os.path.isfile(f"{root}/{f}")]
        if _gone:E(f"包不完整:MANIFEST.txt 列出的 {len(_gone)} 个文件不在:"+" / ".join(_gone[:8])+(" …" if len(_gone)>8 else ""))
        _bad=[]
        for l in _rows:
            _p=l.split("  ");_f=_p[0];_m=_p[1].strip() if len(_p)>1 else ""
            if os.path.isfile(f"{root}/{_f}") and hashlib.md5(open(f"{root}/{_f}","rb").read()).hexdigest()!=_m:_bad.append(_f)
        if _bad:E(f"{len(_bad)} 个文件与 MANIFEST.txt 登记的 MD5 不符(疑似新旧混装或被改过):"+" / ".join(_bad[:8])+(" …" if len(_bad)>8 else "")+" → 整包重装;改过资产的重跑 scripts/build-index.py")
        _act=[]
        for _dp,_dns,_fns in os.walk(root):
            _dns[:]=[d for d in _dns if d not in ("__pycache__",".git")]
            for _n in _fns:
                _r=os.path.relpath(os.path.join(_dp,_n),root).replace(os.sep,"/")
                if _r!="MANIFEST.txt" and _n!=".DS_Store":_act.append(_r)
        _extra=sorted(set(_act)-set(_listed))
        if _extra:E(f"{len(_extra)} 个文件不在 MANIFEST.txt 里(疑似旧版残留或混装):"+" / ".join(_extra[:8])+(" …" if len(_extra)>8 else "")+" → 整包重装;自己加的资产重跑 scripts/build-index.py")
    _bn=os.path.basename(os.path.abspath(root))
    if not re.match(r"^[A-Za-z0-9_-]+$",_bn):E(f"顶层目录名须纯ASCII〔Claude.ai上传要求〕:{_bn}")
    _vu="v"+ver.replace(".","_")
    if _vu not in _bn and ("v"+ver) not in _bn:W(f"目录名未含版本 {_vu}(建议 <name>_{_vu},便于解压后溯源)")
    for _dp,_dns,_fns in os.walk(root):
        for _n in _dns+_fns:
            if not all(ord(_c)<128 for _c in _n):E(f"非ASCII文件/目录名〔Claude.ai上传拒收〕:{_n}")
    for f in glob.glob(f"{root}/references/**/*.md",recursive=True)+glob.glob(f"{root}/assets/**/*.css",recursive=True)+glob.glob(f"{root}/assets/components/*.html"):
        s=open(f,encoding="utf-8").read();b=os.path.relpath(f,root)
        if re.search(r'CL2@71%|71%/2px(?!.*已更正)',s) and "已更正" not in s:E(f"{b}: 71% 旧值残留")
        for _m in re.finditer(r'÷\s*2',s):  # ÷2 逐处判定(v3.7.6:豁免红线表述与胶囊几何,只揪真750缩放)
            _pre=s[max(0,_m.start()-4):_m.start()]; _win=s[max(0,_m.start()-14):_m.end()+10]
            if "不" in _pre: continue                      # 「不÷2」= 750红线表述本身,豁免
            if re.search(r'高度|胶囊|半径|曾假设|已废|已更正|历史',_win): continue   # 胶囊几何(圆角=高度÷2)/历史说明(曾假设÷2已废),与现行750红线无关,豁免
            W(f"{b}: 含÷2表述(疑750缩放),核对是否违反唯一基准红线: …{_win.strip()}…")
        for tk in ["--r-xl","--r-lg"]:
            if tk+":" in s or tk+")" in s:E(f"{b}: 引用已删圆角档 {tk}(v3.7.0 删除)")
        if re.search(r'#[0-9a-fA-F]{6}',s) and "design-tokens" not in b and b.endswith(".html"):
            pass # 参考实现允许内联hex(带token注释),不卡
    for f in glob.glob(f"{root}/assets/**/*",recursive=True):
        if os.path.isfile(f) and not all(ord(c)<128 for c in os.path.basename(f)):W(f"assets 非ASCII文件名: {os.path.basename(f)}")
    # 涨跌反检查:CS1 必须红 CS2 必须绿
    tok=open(f"{root}/assets/design-tokens.css",encoding="utf-8").read()
    # 按最终取值核(白肤、黑肤各解析一遍,防深色覆盖反绑)
    _li=tok[tok.index(":root"):tok.index('[data-theme="dark"] {')]
    _L=dict(re.findall(r"(--[A-Za-z][\w-]*):\s*([^;]+);",_li));_D=dict(_L)
    _D.update(re.findall(r"(--[A-Za-z][\w-]*):\s*([^;]+);",tok[tok.index('[data-theme="dark"] {'):]))
    def _rv(d,n,k=0):
        v=d.get(n,"").strip();m=re.fullmatch(r"var\((--[\w-]+)\)",v)
        return _rv(d,m.group(1),k+1) if m and k<6 else v.upper()
    for _mode,_d in (("白肤",_L),("黑肤",_D)):
        if _rv(_d,"--CS1")!="#F93838":E(f"{_mode} CS1(涨)最终值不是红 #F93838:{_rv(_d,'--CS1')}")
        if _rv(_d,"--CS2")!="#05B063":E(f"{_mode} CS2(跌)最终值不是绿 #05B063:{_rv(_d,'--CS2')}")
    # Canonical SP/RD values, all current asset uses and hardcoded matching values.
    from spatial_tokens import EXPECTED, LEGACY, audit
    from pathlib import Path
    expected = {"--"+k: str(v) for k,v in EXPECTED.items()}
    for name, value in expected.items():
        found = re.findall(re.escape(name)+r"\s*:\s*([^;{}]+)", tok)
        if found != [value+"px"]: E(f"{name} 定义必须唯一且为 {value}px: {found}")
    for path in Path(root).rglob("*"):
        if not path.is_file() or path.suffix not in (".html", ".css", ".md", ".json"): continue
        if "fonts" in path.parts or "case-studies" in path.parts or path.name == "CHANGELOG.md": continue
        body = path.read_text(encoding="utf-8")
        rel = str(path.relative_to(root))
        for old in LEGACY:
            if re.search(re.escape(old)+r"(?![\w-])",body): E(f"{rel}: 旧间距/圆角引用 {old}")
        if path.suffix in (".html", ".css"):
            for line, prop, value in audit(body,path.suffix == ".html"):
                E(f"{rel}:{line}: 标准值须用SP/RD: {prop}: {value}")
            _copy = re.findall(r"(--(?:SP|RD)\d+)\s*:\s*([^;{}]+)", body)
            for name, value in _copy:
                if name not in expected or value.strip() != expected[name]+"px": E(f"{rel}: token副本不一致 {name}: {value}")
            # 副本须齐全:只要定义了任一 SP/RD,就必须 22 个全有(防 sandbox-header 漏档 → var() 失效算成 0)
            _missing = sorted(set(expected) - {n for n, _ in _copy}, key=lambda k: (k[:4], int(k[4:])))
            if _copy and _missing: E(f"{rel}: token副本不全,缺 {' '.join(_missing)}")
            for name in re.findall(r"var\(\s*(--(?:SP|RD)\d+)",body):
                if name not in expected: E(f"{rel}: 未定义token {name}")
    # 参考实现自包含:用到的 token 必须在本文件定义(注释里的不算);片段 status-bar 由宿主页提供
    for path in Path(root, "assets").rglob("*.html"):
        if path.name in ("status-bar.html",): continue
        body = path.read_text(encoding="utf-8")
        if re.search(r"<link[^>]+design-tokens\.css", body): continue
        body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
        used = set(re.findall(r"var\(\s*(--[\w-]+)\s*\)", body))
        defined = set(re.findall(r"(--[\w-]+)\s*:", body)) | set(re.findall(r"setProperty\(\s*'(--[\w-]+)'", body))
        miss = sorted(n for n in used - defined if re.match(r"--(?:[A-Z]{1,2}\d+|s-\d+)$", n))
        if miss: E(f"{path.relative_to(root)}: 引用了未定义的 token {' '.join(miss)}(var() 会失效)")
    # 可靠性三层:索引/脚本存在 + 索引新鲜度
    import json as _j
    for need in ["assets/library-index.json","scripts/build-index.py","scripts/check-page.py","assets/icons/icon-palette.html"]:
        if not os.path.exists(f"{root}/{need}"):E(f"可靠性三层缺文件: {need}")
    _idx=f"{root}/assets/library-index.json"
    if os.path.exists(_idx):
        _d=_j.load(open(_idx,encoding="utf-8"))
        _ncss=len(re.findall(r'\.icf_[A-Za-z0-9_+-]+:before',open(f"{root}/assets/icons/fonts/iconfont.css",encoding="utf-8").read()))
        _nidx=len(_d.get("icons",{}).get("iconfont",{}))
        if _ncss!=_nidx:E(f"library-index 过期:iconfont 类 css={_ncss} 索引={_nidx},请重跑 build-index.py")
        # 组件索引(components.md「## 组件索引」)↔ library-index Cxx 一致性;任一边为空也算错
        _cm=open(f"{root}/references/components.md",encoding="utf-8").read()
        _m=re.search(r'^## 组件索引\n(.*?)(?=\n## |\n---)', _cm, re.S|re.M)
        _reg=set(re.findall(r'\bC\d\d\b', _m.group(1))) - {"C21"} if _m else set()
        _idxC=set(re.findall(r'\bC\d\d\b', " ".join(_d.get("components",{}).keys())))
        if not _reg:E("components.md 缺「## 组件索引」或其中没有 Cxx")
        elif _reg!=_idxC:E(f"组件索引↔library-index Cxx 不一致:只在章节 {sorted(_reg-_idxC)} / 只在索引 {sorted(_idxC-_reg)}")
        # 索引里写的变量名必须在 design-tokens.css 里有定义(防小写 --cs1 这类取不到值)
        _defs=set(re.findall(r"(--[A-Za-z][\w-]*)\s*:", tok))
        _used=set(re.findall(r"var\((--[A-Za-z][\w-]*)\)", _j.dumps(_d.get("tokens",{}),ensure_ascii=False)))
        _bad=sorted(_used-_defs)
        if _bad:E("library-index tokens 引用了 design-tokens.css 里没有的变量:"+" ".join(_bad))
        # 组件参考实现文件必须存在(防索引指向已删/改名的 html)
        for _ck,_cv in _d.get("components",{}).items():
            _ch=_cv.get("html")
            if _ch and not os.path.exists(f"{root}/{_ch}"):E(f"组件 {_ck} 参考实现缺失: {_ch}")
    # 参考实现 750 守卫(精准):注释文档化的尺寸 NN 若 CSS 改用 NN/2,即 375 ÷2 残留(组件本体被改坏,非 demo 文字误报)
    import glob as _g
    _resid=[]
    for _f in sorted(set(_g.glob(f"{root}/assets/components/*.html")+_g.glob(f"{root}/assets/components/**/*.html",recursive=True))):
        _txt=open(_f,encoding="utf-8").read()
        _cmt=" ".join(re.findall(r'<!--(.*?)-->',_txt,re.S))
        _doc={int(x) for x in re.findall(r'(?:高度?|宽|图标|icon)\s*(\d{2,3})',_cmt)}|{int(a) for a,b in re.findall(r'(\d{2,3})\s*[×x]\s*(\d{2,3})',_cmt)}|{int(b) for a,b in re.findall(r'(\d{2,3})\s*[×x]\s*(\d{2,3})',_cmt)}
        _css={int(x) for x in re.findall(r'(?:height|width|font-size):\s*(\d+)px',_txt)}
        # d 写成「d = a + b」的组合总值(如 整体高176=88+88)不是减半残留,跳过;真减半(如"高度88(实现44)")无此加号,仍会报
        _hit=sorted(d for d in _doc if d>=40 and d%2==0 and d not in _css and d//2 in _css
                    and not re.search(rf'{d}\s*[=＝][^。;\n]*[＋+]', _cmt))
        if _hit:_resid.append(f"{os.path.relpath(_f,root)}(注释 {','.join(map(str,_hit))} 但 CSS 用了 {','.join(str(d//2) for d in _hit)})")
    if _resid:
        E("参考实现 375 ÷2 残留(组件本体尺寸被减半):"+" / ".join(_resid)+" → 改回 750 标注值")
    # 参考实现里整份内嵌的 design-tokens 副本必须与 assets/design-tokens.css 一致(:root + 深色覆盖两块原样)
    _tk=open(f"{root}/assets/design-tokens.css",encoding="utf-8").read().rstrip()
    _tb=_tk[_tk.index(":root {"):]
    _stale=[]
    for _f in sorted(glob.glob(f"{root}/assets/components/**/*.html",recursive=True)):
        _s=open(_f,encoding="utf-8").read()
        if ("design-tokens.css(数值真源)" in _s or "/* —— design tokens —— */" in _s) and _tb not in _s:
            _stale.append(os.path.relpath(_f,root))
    if _stale:
        E("内嵌 token 副本与 design-tokens.css 不同步:"+" / ".join(_stale)+" → 用 design-tokens.css 的 :root 与深色覆盖两块整段替换")
    # 部分内嵌的 token(组件 :root 里只抄了用到的几个):解析到底后值须与真源一致(v5.24.0 起;抓 --font-sans 回退链缩水、--line 取错色这类漂移)
    # v5.25.0:先取出 <style> 再去注释(HTML 里的 footer/*.svg 之类不会被当注释起点);块内末条声明没有分号也认;
    # 深色覆盖块([data-theme="dark"]{…})同样核。
    def _vars(css,sel=r':root'):
        d={}
        for b in re.findall(r'(?:^|[}\s,])'+sel+r'\s*\{([^{}]*)\}',css):
            for k,v in re.findall(r'(--[\w-]+)\s*:\s*([^;{}]+?)\s*(?:;|$)',b.strip()):d[k]=v.strip()
        return d
    _DK=r'\[data-theme="dark"\]'
    _tkc=re.sub(r'/\*.*?\*/','',_tk,flags=re.S)
    _ref=_vars(_tkc); _refd=_vars(_tkc,_DK)
    def _res(v,d,n=0,base=None):
        base=base or _ref
        if n>8 or 'var(' not in v:return v
        return _res(re.sub(r'var\((--[\w-]+)\)',lambda m:d.get(m.group(1),base.get(m.group(1),m.group(0))),v),d,n+1,base)
    _nm=lambda v:re.sub(r'\s+','',v.lower()).replace('0.','.').replace('"','').replace("'",'')
    _drift=[]
    for _f in sorted(glob.glob(f"{root}/assets/components/**/*.html",recursive=True)):
        _css=re.sub(r'/\*.*?\*/','',"\n".join(re.findall(r'<style[^>]*>(.*?)</style>',open(_f,encoding="utf-8").read(),re.S|re.I)),flags=re.S)
        _v=_vars(_css); _vd=_vars(_css,_DK)
        _bad=[k for k in _v if k in _ref and _nm(_res(_v[k],_v))!=_nm(_res(_ref[k],_ref))]
        _darkbase={**_ref,**_refd}
        _bad+=[k+"(黑肤)" for k in _vd if k in _refd and _nm(_res(_vd[k],{**_v,**_vd},base=_darkbase))!=_nm(_res(_refd[k],_refd,base=_darkbase))]
        if _bad:_drift.append(f"{os.path.relpath(_f,root)}({','.join(_bad[:4])})")
    if _drift:
        E("组件里抄的 token 值与 design-tokens.css 不一致:"+" / ".join(_drift)+" → 改成真源的值")

def check_site(root,single=False):
    # v5.25.0:目录不存在 / 没有页面直接报错;递归找页面(扩展名不分大小写);单双引号引用都认;本地图片也核存在
    if not os.path.isdir(root):
        E(f"站点目录不存在:{root}");return
    pages=sorted(p for p in glob.glob(f"{root}/**/*",recursive=True) if os.path.isfile(p) and p.lower().endswith((".html",".htm")))
    if not pages:
        E(f"站点目录里没有页面(.html / .htm):{root}");return
    print(f"站点页面:{len(pages)} 个")
    rootr=os.path.realpath(root)
    for p in pages:
        s=open(p,encoding="utf-8").read();b=os.path.basename(p)
        if not all(ord(c)<128 for c in b):E(f"页面非ASCII名 {b}")
        refs=[r for r in re.findall(r'[\s](?:src|href)=["\']([^"\'#?]+\.(?:js|css))(?:[?#][^"\']*)?["\']',s) if not re.match(r'(?:[a-z]+:)?//',r,re.I)]
        imgs=[r for r in re.findall(r'[\s]src=["\']([^"\'#?]+\.(?:png|jpe?g|gif|svg|webp))(?:[?#][^"\']*)?["\']',s,re.I) if not re.match(r'(?:[a-z]+:)?//|data:',r,re.I)]
        if single:
            if refs:E(f"{b}: 单文件模式不许外链本地 js/css({', '.join(refs[:3])})")
            continue
        for r in refs:
            t=os.path.realpath(os.path.join(os.path.dirname(p),r))
            if not (t==rootr or t.startswith(rootr+os.sep)):E(f"{b}: 引用路径出了部署包 {r}")
            elif not os.path.isfile(t):E(f"{b}: 引用的包内文件不存在 {r}")
        for r in imgs:
            if not os.path.isfile(os.path.join(os.path.dirname(p),r)):W(f"{b}: 引用的本地图片不存在 {r}")
        if not re.search(r'v\d+\.\d+\.\d+',s):W(f"{b}: 未见版本徽标")
    for z in glob.glob(f"{root}/assets/*.zip"):
        import zipfile
        n=zipfile.ZipFile(z).namelist()[0]
        m1=re.search(r'v([\d.]+)\.zip',z);m2=re.search(r'v([\d.]+)',n)
        if m1 and m2 and m1.group(1)!=m2.group(1):E(f"下载包名实不符 文件名v{m1.group(1)} 内容v{m2.group(1)}")
if __name__=="__main__":
    a=sys.argv[1:]
    if a and a[0]=="--site":
        single="--single" in a[1:];rest=[x for x in a[1:] if x!="--single"]
        check_site(rest[0] if rest else ".",single)
    else:check_skill(a[0] if a else ".")
    for m in errs+warn:print(m)
    print(f"结果: {len(errs)} P0 / {len(warn)} P1")
    sys.exit(1 if errs else 0)
