#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
库索引生成器(可靠性三层·第一层「降摩擦」)。
扫描真实文件 → 产出 assets/library-index.json + assets/icons/icon-palette.html。
索引是"语义/中文名 → 库内确切引用(iconfont class / SVG 路径 / 组件参考实现 / token 变量)"的唯一可查清单,
让"用库"比"手画/重写"更省事。任何资产变动后重跑本脚本。
"""
import os, re, sys, json, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
ICONS = ROOT / "assets" / "icons"
COMP = ROOT / "assets" / "components"

# ---- 1. IconFont(单色图标,优先级最高)----
# 中文含义取自 iconfont.css 每行行尾注释(css 由 iconfont 平台 iconfont.json 生成,注释 = Figma 组件描述)
icon_css = (ICONS/"fonts"/"iconfont.css").read_text(encoding="utf-8")
iconfont = {}
for m in re.finditer(r'\.(icf_[A-Za-z0-9_+-]+):before\s*\{\s*content:\s*"\\([a-f0-9]+)";\s*\}\s*(?:/\*\s*(.*?)\s*\*/)?', icon_css):
    cls, uni, gl = m.group(1), m.group(2), m.group(3) or ""
    iconfont[cls] = {"class": cls, "unicode": uni, "gloss": gl}

# ---- 2. SVG 图标(渐变/特效/多态,iconfont 没有的)----
svg = {}
for sub in ["common","market","bottom-nav","gradient"]:
    d = ICONS/sub
    if d.is_dir():
        for f in sorted(d.glob("*.svg")):
            svg[f"{sub}/{f.name}"] = ""
# 组件专用图标(components/{组件}/*.svg):只在一个组件里用,不进通用库;同一份在发布仓库 resources/icons/
CD = ICONS/"components"
if CD.is_dir():
    for f in sorted(CD.glob("*/*.svg")):
        svg[f"components/{f.parent.name}/{f.name}"] = ""

# ---- 3. 组件参考实现(全限定名 → 参考实现 / 文档位 / 形态变体导航)----
# 注:quickcard = 速查卡锚点。形态/变体/辨识的单一真源在 references/component-quickcards.md,
#     index 只存 name→库内引用(ref/html)+ quickcard 指针,不在此重述变体/辨识(避免两处漂移)。
QC = "references/component-quickcards.md"
components = {
 "C01 常规按钮":          {"ref":"references/components.md#一、常规按钮","html":"assets/components/button.html",
    "quickcard":QC+"#C01"},
 "C02 文字按钮":          {"ref":"references/components.md#二、文字按钮","html":"assets/components/text-button.html",
    "quickcard":QC+"#C02"},
 "C03 导航栏-顶部":        {"ref":"references/components.md#三、导航栏","html":"assets/components/top-nav.html",
    "quickcard":QC+"#C03-导航栏-顶部"},
 "C03 导航栏-底部·通用(规则集/可自定义N-tab)": {"ref":"references/components.md#三、导航栏","html":"assets/components/bottom-nav.html",
    "quickcard":QC+"#C03-导航栏-底部"},
 "C03 导航栏-底部·一级页面(智能体球+信息栏;首页/自选/我的/交易/理财用此)": {"ref":"references/components.md#三、导航栏","html":"assets/components/bottom-info-bar.html",
    "usage":"assets/components/bottom-info-bar.usage.md",
    "quickcard":QC+"#C03-导航栏-底部"},
 "C04 标题栏&tab":        {"ref":"references/components.md#四、标题栏","html":"assets/components/title-tab-bar.html",
    "quickcard":QC+"#C04"},
 "C05 开关":              {"ref":"references/components.md#五、开关","html":"assets/components/switch.html",
    "quickcard":QC+"#C05"},
 "C06 Toast":            {"ref":"references/components.md#六、Toast","html":"assets/components/toast.html",
    "quickcard":QC+"#C06"},
 "C07 时间轴":            {"ref":"references/components.md#七、时间轴","html":"assets/components/timeline.html",
    "quickcard":QC+"#C07"},
 "C08 单复选框":          {"ref":"references/components.md#八、单复选","html":"assets/components/radio-checkbox.html",
    "quickcard":QC+"#C08"},
 "C09 进度条":            {"ref":"references/components.md#九、进度条","html":"assets/components/progress.html",
    "quickcard":QC+"#C09"},
 "C10 分页符":            {"ref":"references/components.md#十、分页符","html":"assets/components/pagination.html",
    "quickcard":QC+"#C10"},
 "C11 占位图":            {"ref":"references/components.md#十一、占位图","html":"assets/components/placeholder.html",
    "quickcard":QC+"#C11"},
 "C12 图标宫格":          {"ref":"references/components.md#十二、图标宫格","html":"assets/components/icon-grid.html",
    "quickcard":QC+"#C12"},
 "C13 标签-通用":         {"ref":"references/components.md#十三、标签","html":"assets/components/tag.html",
    "quickcard":QC+"#C13"},
 "C13 标签-个股":         {"ref":"references/components.md#十三、标签","html":"assets/components/stock-tag.html",
    "quickcard":QC+"#C13"},
 "C14 列表表头":          {"ref":"references/components.md#十四、列表表头","html":"assets/components/list-header.html",
    "quickcard":QC+"#C14"},
 "C15 行情卡片":          {"ref":"references/components.md#十五、行情卡片","html":"assets/components/market-card.html",
    "quickcard":QC+"#C15"},
 "C16 红点与气泡":        {"ref":"references/components.md#十六、红点与气泡","html":"assets/components/red-dot-bubble.html",
    "quickcard":QC+"#C16"},
 "C17 链接":              {"ref":"references/components.md#十七、链接","html":"assets/components/link.html",
    "quickcard":QC+"#C17"},
 "C18 分割线":            {"ref":"references/components.md#十八、分割线","html":"assets/components/divider.html",
    "quickcard":QC+"#C18"},
 "C19 底部操作栏":        {"ref":"references/components.md#十九、底部操作栏","html":"assets/components/bottom-operation.html",
    "quickcard":QC+"#C19"},
 "C20 列表":              {"ref":"references/components.md#二十、列表","html":"assets/components/list.html",
    "quickcard":QC+"#C20"},
 "C22 页脚":              {"ref":"references/components.md#二十二、页脚","html":"assets/components/footer.html",
    "quickcard":QC+"#C22"},
 "C23 搜索框": {"ref":"references/components.md#二十三、搜索框","html":"assets/components/search-bar.html",
    "quickcard":QC+"#C23"},
 "C24 输入框": {"ref":"references/components.md#二十四、输入框","html":"assets/components/input.html",
    "quickcard":QC+"#C24"},
 "C25 时间选择": {"ref":"references/components.md#二十五、时间选择","html":"assets/components/time-picker.html",
    "quickcard":QC+"#C25"},
 "C26 通知条": {"ref":"references/components.md#二十六、通知条","html":"assets/components/notification.html",
    "quickcard":QC+"#C26"},
 "C27 空状态": {"ref":"references/components.md#二十七、空状态","html":"assets/components/empty.html",
    "quickcard":QC+"#C27"},
 "C28 贴边控件": {"ref":"references/components.md#二十八、贴边控件","html":"assets/components/welt-button.html",
    "quickcard":QC+"#C28"},
 "C29 弹窗": {"ref":"references/components.md#二十九、弹窗","html":"assets/components/dialog.html",
    "quickcard":QC+"#C29"},
 "C30 半浮层": {"ref":"references/components.md#三十、半浮层","html":"assets/components/sheet.html",
    "quickcard":QC+"#C30"},
 "C31 刷新与加载": {"ref":"references/components.md#三十一、刷新与加载","html":None,
    "quickcard":QC+"#C31"},
 "C32 悬浮入口": {"ref":"references/components.md#三十二、悬浮入口","html":"assets/components/floating-entry.html",
    "quickcard":QC+"#C32"},
 "C33 安全键盘": {"ref":"references/components.md#三十三、安全键盘","html":"assets/components/keyboard.html",
    "quickcard":QC+"#C33"},
 "C34 头像": {"ref":"references/components.md#三十四、头像","html":"assets/components/avatar.html",
    "quickcard":QC+"#C34"},
 "通用-状态栏":           {"ref":"references/components.md#三、导航栏","html":"assets/components/status-bar.html",
    "quickcard":QC+"#通用-状态栏"},
 "行情/自选个股列表项":    {"ref":"references/scenarios/market.md#3.1","html":"assets/components/scenarios/market/stock-list-item.html",
    "quickcard":QC+"#业务组件"},
 "行情/指数行情卡片":      {"ref":"references/scenarios/market.md#3.2","html":"assets/components/scenarios/market/stock-index-card.html",
    "quickcard":QC+"#业务组件"},
 "行情/自选个股列表(装配)": {"ref":"references/scenarios/market.md#3.4","html":"assets/components/scenarios/market/watchlist.html",
    "quickcard":QC+"#业务组件"},
 "页面状态-骨架图":        {"ref":"references/skeleton.md","html":"assets/components/skeleton.html"},
}

# 组件在不同输出渠道下的资产可用性。
# true = 已自包含,可直接用于单文件/widget; partial = 依赖部分外部资产或需人工确认;
# false = 需要 sandbox-header 或整包相对路径资产,不宜直接单文件引用。
self_contained = {
 "C01 常规按钮": {"self_contained":True,"requires":"无(自包含:内联 iconfont woff2 + token 定义)","note":"六档 × 五样式(主色/浅色/线框/灰色/胶囊·仅XL)× 三状态,共 75 变体;Figma 3685:33305,编码见 assets/figma-codes.json;按钮气泡仅留开关未画"},
 "C02 文字按钮": {"self_contained":True,"requires":"无(自包含:内联 iconfont woff2 + token 定义)","note":"5 类型 × 4 字号共 20 变体;Figma 4282:23581,编码见 assets/figma-codes.json"},
 "C03 导航栏-顶部": {"self_contained":"partial","requires":"整包相对路径或粘贴 assets/components/sandbox-header.html","note":"图标字体/小宝资产需就绪"},
 "C03 导航栏-底部·通用(规则集/可自定义N-tab)": {"self_contained":False,"requires":"整包相对路径或粘贴 assets/components/sandbox-header.html","note":"依赖 bottom-nav SVG sprite"},
 "C03 导航栏-底部·一级页面(智能体球+信息栏;首页/自选/我的/交易/理财用此)": {"self_contained":"partial","requires":"优先读 bottom-info-bar.usage.md;整包相对路径;智能体球用包内 assets/avatars/avatar-agent-orb.png(单文件交付可改发布仓外链)","note":"大型参考实现不默认全文读取;智能体球外链,勿 base64 内联"},
 "C04 标题栏&tab": {"self_contained":"partial","requires":"整包相对路径或粘贴 assets/components/sandbox-header.html","note":"图标字体需就绪"},
 "C05 开关": {"self_contained":True,"requires":"无额外资产","note":"可直接复用参考实现"},
 "C06 Toast": {"self_contained":True,"requires":"无额外资产","note":"可直接复用参考实现"},
 "C07 时间轴": {"self_contained":True,"requires":"已内嵌数字字体","note":"竖版 资讯 / 常规 / 带状态 + 横版 原子 / 两步~五步;Figma Timeline 时间轴页"},
 "C08 单复选框": {"self_contained":True,"requires":"无额外资产","note":"可直接复用参考实现"},
 "C09 进度条": {"self_contained":"partial","requires":"整包相对路径; 依赖 assets/fonts/GJTypeDisplay-Medium.ttf","note":"可直接复用参考实现; 进度值使用 GJTypeDisplay Medium"},
 "C10 分页符": {"self_contained":True,"requires":"无额外资产","note":"可直接复用参考实现"},
 "C11 占位图": {"self_contained":True,"requires":"无额外资产","note":"可直接复用参考实现"},
 "C12 图标宫格": {"self_contained":"partial","requires":"整包相对路径或粘贴 assets/components/sandbox-header.html","note":"部分彩色图标仍待补"},
 "C13 标签-通用": {"self_contained":True,"requires":"已内嵌数字字体与直播图标","note":"小标签:常规 / 涨跌 / 排序 / 浅色反白;Figma Tag 标签页"},
 "C13 标签-个股": {"self_contained":True,"requires":"已内嵌图标字体与数字字体","note":"线性标签(曾用名 个股标签)举例;Figma 15287:12678"},
 "C14 列表表头": {"self_contained":False,"requires":"整包相对路径或粘贴 assets/components/sandbox-header.html","note":"依赖 common/market SVG 与图标字体"},
 "C15 行情卡片": {"self_contained":True,"requires":"无额外资产","note":"可直接复用参考实现"},
 "C16 红点与气泡": {"self_contained":"partial","requires":"组件本体已内嵌图标字体与数字字体;演示里的 3 张兜底图按相对路径引用 assets/icons/common/(单独复制本文件会缺图)","note":"复用组件本体即可;要带演示图时整包相对路径或把图内联"},
 "C17 链接": {"self_contained":True,"requires":"已内嵌数字字体","note":"可直接复用参考实现"},
 "C18 分割线": {"self_contained":True,"requires":"无额外资产","note":"可直接复用参考实现"},
 "C19 底部操作栏": {"self_contained":True,"requires":"已内嵌图标字体","note":"可直接复用参考实现"},
 "C22 页脚": {"self_contained":True,"requires":"已内联页脚 SVG","note":"基础样式 6 种 + 组合 1/2/3 + 免责声明;Figma Footer 页脚页"},
 "C23 搜索框": {"self_contained":True,"requires":"已内嵌图标字体","note":"通用 / 综合搜索 × 4 态 + 浮层内 + 顶部标题栏-搜索;Figma Search Bar 搜索框页"},
 "C24 输入框": {"self_contained":True,"requires":"已内嵌图标字体与数字字体","note":"交易输入框 / 左右结构 / 快捷输入 / 交易买卖 / 加减 / 边框居中 / 两列 / 三列 / 弹窗两列 / 登录 / 验证码 / 用户场景;Figma Input Box 输入框页;加减与信息说明见 icons/components/input-box/"},
 "C25 时间选择": {"self_contained":True,"requires":"已内嵌数字字体","note":"时间选择器 + 初始日期外层 / 内层 + 年月日滚轮;Figma 20599:3805"},
 "C26 通知条": {"self_contained":True,"requires":"已内嵌图标字体与中签 / 清算插图","note":"通栏通知 / 公告卡 / 注意事项 / 运营提示;Figma Notification 通知条页"},
 "C27 空状态": {"self_contained":"partial","requires":"缺省图从发布仓库 resources/illustrations/empty/ 逐张引用(需联网)","note":"大 / 小 × 白肤 / 黑肤,元素可开关"},
 "C28 贴边控件": {"self_contained":True,"requires":"已内嵌图标字体","note":"红色 / 灰色 × 右侧箭头 / 左侧图标 / 纯文字;Figma 22807:19734"},
 "C29 弹窗": {"self_contained":True,"requires":"无额外资产","note":"插槽框架 + 常用样式;Figma Dialog 弹窗页"},
 "C30 半浮层": {"self_contained":True,"requires":"已内嵌图标字体","note":"插槽框架 + 顶部标题 5 种 + 列表选择器;Figma Dialog 半浮层页"},
 "C31 刷新与加载": {"self_contained":"partial","requires":"GIF 按 components.md 第三十一章 §4 外部地址引用","note":"只有规则,无参考实现"},
 "C32 悬浮入口": {"self_contained":"partial","requires":"顾问照片 / 运营图为示意;图片上关闭用 icf_gen_bg-close 染 --CB19","note":"投顾浮窗 / 活动入口 / AI 播客浮窗 + 位置规则;播客与播放 / 暂停图标见 icons/components/floating-entry/"},
 "C33 安全键盘": {"self_contained":"partial","requires":"logo / 语音为位图示意,正式用 icons/components/keyboard/ 的 SVG","note":"搜索 / 登录 / 交易 / 信用 / 期权;Figma Keyboard 页右侧原件;键盘图标与 logo 见 icons/components/keyboard/"},
 "C34 头像": {"self_contained":"partial","requires":"图片直连发布仓库 resources/avatars/,需联网","note":"头像母版 80 + AI 投顾形象 100;Figma Avatar 头像页 3615:43430"},
 "C20 列表": {"self_contained":True,"requires":"已内嵌图标字体与数字字体","note":"功能 / 信息 / 数据 / 卡片内 / 资讯 / 自选 / 搜索列表 + 列表元素;Figma List 列表页"},
 "通用-状态栏": {"self_contained":True,"requires":"无额外资产","note":"可直接复用参考实现"},
 "行情/自选个股列表项": {"self_contained":True,"requires":"已内嵌 token 与数字字体","note":"曾用名,已并入 C20 自选列表;本文件只演示一行(v5.25.0 按现行规格重写),整页自选看 scenarios/market/watchlist.html"},
 "行情/自选个股列表(装配)": {"self_contained":True,"requires":"已内嵌 token、图标与数字字体","note":"C14 表头 + N × C20 自选行;打开时按表头标的列排好(涨幅降序),点表头三态排序;整页自选首页的装配见 market.md §2"},
 "行情/指数行情卡片": {"self_contained":True,"requires":"已内嵌字体与核心样式","note":"可直接复用参考实现"},
 "页面状态-骨架图": {"self_contained":True,"requires":"无(复制 <script id=\"gj-skeleton\"> 整块)","note":"页面加载态;非独立组件,对已生成页面调用 GJSkeleton.apply(容器) 转换"},
}
for k, meta in self_contained.items():
    if k in components:
        components[k].update(meta)

# 作用域类(v5.25.0):从参考实现原文件读——<body class> 上的 gj- 类;片段文件(无 body)取最外层 div 的 gj- 类
for k,v in components.items():
    if v.get("html") and (ROOT/v["html"]).exists():
        _t = (ROOT/v["html"]).read_text(encoding="utf-8", errors="ignore")
        _m = re.search(r'<body[^>]*class="([^"]*)"', _t) or re.search(r'^\s*<div class="(gj-[\w-]+)">', _t)
        _sc = [c for c in (_m.group(1).split() if _m else []) if c.startswith("gj-")]
        if _sc and ":where(." + _sc[0] + ")" in _t:
            v["scopeClass"] = _sc[0]
# 校验 html 存在
for k,v in components.items():
    if v["html"] and not (ROOT/v["html"]).exists():
        v["html_missing"] = True

# ---- 4. 核心 token(语义 → 变量)----
# 名字与两肤取值一律从 assets/design-tokens.css 解析,不手抄;收录名在 CSS 里查不到 → 构建失败。
# 只收高频入口;完整 127 个语义色以 design-tokens.css 为准。
spatial_css = (ROOT/"assets"/"design-tokens.css").read_text(encoding="utf-8")
_li = spatial_css[spatial_css.index(":root"):spatial_css.index('[data-theme="dark"] {')]
_dk = spatial_css[spatial_css.index('[data-theme="dark"] {'):]
_L = dict(re.findall(r"(--[A-Za-z][\w-]*):\s*([^;]+);", _li))
_D = dict(_L); _D.update(re.findall(r"(--[A-Za-z][\w-]*):\s*([^;]+);", _dk))
def _resolve(defs, n, d=0):
    v = defs.get(n, "").strip(); m = re.fullmatch(r"var\((--[\w-]+)\)", v)
    return _resolve(defs, m.group(1), d + 1) if m and d < 6 else v
HOT_COLORS = [
 ("涨", "--CS1"), ("跌", "--CS2"), ("平", "--CS3"),
 ("交易买 / 默认主按钮", "--CN1"), ("交易卖(普通)", "--CN3"),
 ("品牌色", "--CP0"), ("错误 / 重要提示 / 结果成功", "--CF1"), ("警示 / 结果失败", "--CF2"), ("链接(功能蓝)", "--CF3"),
 ("主要文本", "--CT1"), ("次要文本", "--CT3"), ("辅助文本", "--CT4"), ("弱文本 / 失效", "--CT5"), ("反白文字", "--CT6"),
 ("弱图标", "--CI4"),
 ("卡片背景", "--CB1"), ("页面背景", "--CB2"), ("二层卡片 / 二级未选中 Tab", "--CB3"),
 ("指数涨背景 5%", "--CB10"), ("指数跌背景 5%", "--CB11"), ("指数平背景 5%", "--CB12"),
 ("红色透明标签背景 8%", "--CB13"), ("蓝色透明标签背景 8%", "--CB14"), ("绿色透明背景 8%", "--CB27"),
 ("一级分割线 / 默认描边", "--CL1"), ("常规分割线", "--CL2"),
 ("红色边框", "--CL3"), ("橙色边框", "--CL4"), ("蓝色边框", "--CL5"),
]
tokens = {}
_missing = [n for _, n in HOT_COLORS if n not in _L]
if _missing:
    sys.exit("✗ build-index: 收录的颜色在 design-tokens.css 里没有定义:" + ", ".join(_missing))
for use, n in HOT_COLORS:
    tokens[use + "/" + n[2:]] = f"var({n}) · 白肤 {_resolve(_L, n)} · 黑肤 {_resolve(_D, n)}"
tokens["数字字体"] = "var(--font-num) = GJTypeDisplay(本系统唯一数字字体;凡阿拉伯数字串含代码 / 编号一律用它)"
tokens["中文字体"] = "var(--font-sans)(跟随系统,iOS 为 PingFang SC)"
tokens["_说明"] = "颜色按用途列高频入口,写法一律照抄表里的 var(...)(变量名大写,小写取不到值);完整语义色与特殊交易色(期权 CN5、融买 CN7、融卖 CN9 等)见 assets/design-tokens.css。"

# SP/RD entries are generated from the numeric source, not duplicated.
for token, value in re.findall(r"--((?:SP|RD)\d+)\s*:\s*(\d+)px", spatial_css):
    tokens[("间距/" if token.startswith("SP") else "圆角/")+token] = "var(--"+token+") "+value+"px"

index = {
 "_说明":"库内资产唯一可查索引。用任何资产前先在此查到确切引用;查不到才占位并标[待]。改资产后重跑 scripts/build-index.py。",
 "_优先级":"图标:单色先查 iconfont,再查 svg;组件:先查 components 参考实现(每条带 quickcard 锚点;形态/变体/辨识单一真源在 references/component-quickcards.md,index 不重述);颜色/字体:先查 tokens。",
 "icons":{"iconfont":iconfont,"svg":svg},
 "components":components,
 "tokens":tokens,
}
out = ROOT/"assets"/"library-index.json"
out.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"✓ library-index.json: {len(iconfont)} iconfont + {len(svg)} svg + {len(components)} 组件 + {len(tokens)} token")

# ---- 5. 图标 palette(人看的可复制清单)----
rows = []
for cls,info in sorted(iconfont.items()):
    rows.append(f'<div class="cell"><i class="iconfont {cls}"></i><code>{cls}</code><span>{info["gloss"]}</span></div>')
spatial_defs = " ".join("--"+k+":"+v+"px;" for k,v in re.findall(r"--((?:SP|RD)\d+)\s*:\s*(\d+)px", spatial_css))
# palette 页用到的颜色 token,值从 design-tokens.css 浅色段解析(不手抄)
_light = spatial_css[spatial_css.index(":root"):spatial_css.index('[data-theme="dark"] {')]
_defs = dict(re.findall(r"(--[A-Za-z][\w-]*):\s*([^;]+);", _light))
def _res(n, d=0):
    v = _defs.get(n, "").strip(); m = re.fullmatch(r"var\((--[\w-]+)\)", v)
    return _res(m.group(1), d + 1) if m and d < 6 else v
color_defs = "".join(n + ":" + _res(n) + ";" for n in ("--CB41", "--CB1", "--CL2", "--CT4", "--H11", "--B6"))
palette = f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>图标库 palette</title>
<link rel="stylesheet" href="fonts/iconfont.css">
<style>:root{{{spatial_defs} {color_defs}}}
body{{font-family:"PingFang SC",system-ui,sans-serif;background:var(--CB41);padding:var(--SP6);margin:var(--SP0)}}
h1{{font-size:18px}}.tip{{font-size:12px;color:var(--CT4);margin-bottom:var(--SP4)}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:var(--SP2)}}
.cell{{background:var(--CB1);border:1px solid var(--CL2);border-radius:var(--RD2);padding:var(--SP3) var(--SP2);text-align:center;display:flex;flex-direction:column;align-items:center;gap:var(--SP1)}}
.iconfont{{font-size:32px;font-style:normal;color:var(--H11)}}
code{{font-size:11px;color:var(--B6);word-break:break-all}}span{{font-size:11px;color:var(--CT4)}}</style></head>
<body><h1>国金证券 · IconFont 图标库({len(iconfont)})</h1>
<p class="tip">用法:<code>&lt;i class="iconfont icf_xxx"&gt;&lt;/i&gt;</code>(类名 = Figma 图标名)。复制下面的 class 即可,别手画。单色图标一律用这里;渐变/多态见 assets/icons/ 下 SVG。</p>
<div class="grid">{"".join(rows)}</div></body></html>'''
(ICONS/"icon-palette.html").write_text(palette, encoding="utf-8")
print(f"✓ icon-palette.html")

# ---- 6. 整包文件清单 MANIFEST.txt(validate.py / check-update.sh 用来核包完整)----
import hashlib
_files = sorted(p for p in ROOT.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store" and p != ROOT/"MANIFEST.txt")   # 只排除根目录那份清单(v5.30.0,与 check-update.sh 同口径)
_lines = ["# 整包文件清单(scripts/build-index.py 生成;每行 = 相对路径 两个空格 MD5)。别手改。"]
_lines += [f"{p.relative_to(ROOT).as_posix()}  {hashlib.md5(p.read_bytes()).hexdigest()}" for p in _files]
(ROOT/"MANIFEST.txt").write_text("\n".join(_lines) + "\n", encoding="utf-8")
print(f"✓ MANIFEST.txt: {len(_files)} 个文件")
