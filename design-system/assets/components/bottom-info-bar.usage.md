# bottom-info-bar · 轻量用法说明

> 目的:给 AI 生成一级页面时低成本复用 `bottom-info-bar.html`,避免默认全文读取参考实现。真源仍是 `assets/components/bottom-info-bar.html`;本文件只写识别、状态映射和引用边界。

## 什么时候用

做一级页面底部导航时使用:首页 / 自选 / 交易 / 理财 / 我的。

不要把它和通用底导混用:
- 一级页面、有悬浮智能体球(信息栏可隐藏,交易 / 理财没有信息栏)= 用 `bottom-info-bar.html`
- 纯 N 等分白底条、无智能体球 = 用 `bottom-nav.html`

## 状态映射

| active tab | 信息栏 | 高度 | 说明 |
|---|---|---:|---|
| 首页 | 异动通知 | 60 | 实时图标 + 异动文字 |
| 自选 | 个股异动 | 84 | 可展开到盯盘面板 |
| 自选展开 | 盯盘面板 | 356 | 盯异动 / 盯主力 / 新理财等内容 |
| 我的 | 大家都在看 | 60 | 推荐文字 + `dajia-zaikan` 切图 |
| 交易 | 无信息栏 | 0 | 只保留底导 |
| 理财 | 无信息栏 | 0 | 只保留底导 |

Figma 原子「原子-底部公告栏」(编码见 `figma-codes.json` → C03 导航栏)= 上表首页的**异动通知 60**(实时图标 + 异动文字,750×60);它的「皮肤 = 黑肤 / 白肤」即黑肤 / 白肤,取值照 Figma 原名。

## 复用方式

摘样式时(v5.24.0 起):`bottom-info-bar.html` 的样式包在 `:where(.gj-c03-ib)` 作用域里,页面上要保留外层 `<div class="gj-c03-ib">`(或给容器加这个类),否则样式不生效。

整包 / 本地 HTML 交付:
- 在 BOM 中引用 `assets/components/bottom-info-bar.html`
- 资产走相对路径,不要把字体 base64 贴进上下文;智能体球用包内 `assets/avatars/avatar-agent-orb.png`

单文件 / widget:
- 优先判断是否真的需要高保真底导
- 需要时用 `sandbox-header.html` 提供字体、tokens 和 sprite
- 智能体球优先用包内 `assets/avatars/avatar-agent-orb.png`(整包交付);单文件交付且能联网时用发布仓外链 `https://raw.githubusercontent.com/haoyun101/gjzq-design-mobile/main/resources/avatars/avatar-agent-orb.png`;不要 base64 内联。**取不到(离线 / 内网 / 画布不能引用外链)时如实标「智能体球未加载,无法验收」**,⛔ 不能用顶部小宝 `#gj-xb` 顶替(`ICONS.md` 禁止两者互换)

## 常用类名

| 类名 | 用途 |
|---|---|
| `gj-ibnav` | 一级页面底部导航整体 |
| `gj-ibn-orb` | 悬浮智能体球 |
| `gj-ibn-tab` | 底导 tab |
| `gj-ibi60` | 60 高信息栏 |
| `gj-ibi84` | 84 高信息栏 |
| `gj-ibi-handle` | 个股异动 / 盯盘拖动条 |

## AI 读取边界

默认不要全文读取 `bottom-info-bar.html`。

只在以下情况读全文:
- 要修改 `bottom-info-bar.html` 本身
- 要排查该组件内部 bug
- 本文件、`component-quickcards.md`、`library-index.json` 都无法回答具体结构问题
- 需要像素级自检且必须确认内部实现细节

选型阶段读本说明即可;装配时复用 `bottom-info-bar.html` 的结构、组件样式和所需交互,保留外层 `gj-c03-ib` 及依赖,按需定位片段,不必默认通读全文。BOM 钉到该文件只是第一步,不等于已经复用。
