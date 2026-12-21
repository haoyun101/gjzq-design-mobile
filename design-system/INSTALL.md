# INSTALL · 团队接入指南

## 它是什么
一份喂给 AI 的设计规则说明书。把它作为上下文 / 系统提示提供给 AI,AI 生成证券类页面时按本设计系统取色、取尺寸、复用组件。**能做到哪一步取决于给了 AI 多少文件、能不能跑脚本**,见下方「三档能力」。

## 三档能力(先看手上的环境属于哪一档)

| 档 | 给 AI 的文件 | 能做什么 | 做不了 / 要在交付时说明 |
|---|---|---|---|
| ① 规范咨询 | `SKILL.md` + `assets/design-tokens.css` | 回答取色、字号、间距规则;粗略选组件 | 没有组件参考实现、索引和编码,**出不了 BOM、不能复用组件**;页面只能当草图 |
| ② 可生成 | 整个 skill 文件夹(含 `assets/`、`references/`) | 按 BOM 复用组件、标 Figma 编码、按场景装配页面 | 不能跑脚本时,闸门 B 写「校验未执行」,不能说「已通过」 |
| ③ 可校验 | 整个文件夹 + 能运行 Python 3 / bash | 以上全部 + 交付前跑 `check-page.py`、接提交钩子 / CI | 未提供原稿时不能说「与原稿一致」;没在真机上看过不能说「真机通过」 |

## 三种接入方式

**A. 临时单次使用(最快)**
1. 新建 AI 对话(Claude / GPT / Gemini)。
2. 上传 `SKILL.md` + `assets/design-tokens.css`(只够上表 ① 档;要复用组件就把整个文件夹给它)。
3. 描述要生成的页面,例如:「按本设计系统生成一个持仓列表页的移动端 HTML」。
4. 拿到代码存成 `.html` 用浏览器打开;不满意继续对话迭代。

**B. 长期挂载(推荐团队用)**
- Claude Projects:把整个 skill 文件夹作为「项目知识」上传(② 档)。
- 自定义 GPT:把 `SKILL.md` 内容写入系统提示;知识文件至少放 `design-tokens.css`、`library-index.json`、`figma-codes.json`、`references/` 下各文件和要用的组件参考实现,否则只到 ① 档。

**C. 编码工具**
- Claude Code / Cursor:把 skill 文件夹放进仓库,让 AI 写界面时参照;`design-tokens.css` 可直接 import 进项目。

## 给 AI 的标准开场白(可复制)

**① 档(只上传了 `SKILL.md` + `design-tokens.css`)**——只能咨询,先用这句:
```
请按所附 SKILL.md 与 design-tokens.css 解释相关设计规则(取色、字号、间距、涨跌色),并列出要生成页面还缺哪些资产(组件参考实现、索引、编码表)。不要直接生成页面。
```

**② / ③ 档(已提供整个 skill 文件夹)**:
```
请严格按照本设计系统 skill(见所附 SKILL.md 与 design-tokens.css)生成页面。
取色只用 var(--) 变量、涨红跌绿、尺寸用 750 基准原值(不 ÷2)、字号取中文 S1–S8-CN / 数字 S1–S13-NUM(引用带后缀,如 S5-CN、S7-NUM);做业务场景页面先声明场景(用 SKILL.md「组件全限定命名」里的业务域受控词,子域带二级前缀,如 行情、基础/首页、端外/微信小程序),按场景→通用→基础顺序取用。
动手前先列 BOM(用料清单)、核对组件形态与变体;完成后对照 SKILL.md 的自检清单逐条核对,并如实报告校验状态(通过 / 未通过 / 未执行 / 待核)。
现在请生成:【在此描述你的页面需求】
```

## 验收
对照 `SKILL.md` 的自检清单逐条核对。不符合的条目,即本 skill 需要加强之处——反馈以迭代。

## 合规校验接入(让使用者稳定产出符合规范的页面)

写在文档里的规则,模型不一定执行。要稳定合规,靠"可靠性三层"(详见 SKILL.md「操作顺序」)。其中**唯一硬保证是确定性校验,它必须被"自动执行"才有效**——别指望谁记得手动跑。skill 已自带接入件:

**① 一键校验(本地/CI 通用)**

```bash
# skill 自检 + 扫当前目录所有页面;有 P0、指定的路径不存在、检查器出错都退出 1
bash <skill 目录>/scripts/check-all.sh .
# 也可只校验指定页面/目录
bash .../scripts/check-all.sh path/to/页面.html src/pages/
```

**② git 提交钩子(提交前自动挡)** —— 推荐,零记忆成本

```bash
# 先看仓库是否已有钩子:git config --get core.hooksPath;ls .git/hooks/pre-commit .githooks/pre-commit 2>/dev/null
# 已有钩子 → 把下面这个检查接进现有流程(在现有 pre-commit 里调用它),不要直接改 hooksPath / 覆盖同名文件。
# 只有空白仓库才直接按下面装:
# 在你的项目仓库根执行(把 skill 目录路径按需调整):
export GJZQ_SKILL_DIR="$(pwd)/<skill 目录>"   # 可写进 shell profile
git config core.hooksPath .githooks
mkdir -p .githooks
cp "$GJZQ_SKILL_DIR/scripts/hooks/pre-commit" .githooks/pre-commit
chmod +x .githooks/pre-commit
# 之后每次 commit 自动检查暂存区里的 .html / .htm(扩展名不分大小写;检查的是暂存快照,不是工作区);只改了 CSS 时查快照里全部页面;有 P0 阻断提交。
# 没设 GJZQ_SKILL_DIR 时会在仓库里自动找 skill 目录;找不到会提示,但不阻断。
```

**③ CI(PR/push 自动挡)**

```bash
# 复制 CI 模板到仓库根的 .github/workflows/,在模板里的 GJZQ_SKILL_DIR 写上 skill 路径(不写就自动找)。
# 先建目录、并确认没有同名文件:
mkdir -p .github/workflows && ls .github/workflows/design-compliance.yml 2>/dev/null
cp <skill 目录>/scripts/ci-templates/github-actions-design-compliance.yml \
   .github/workflows/design-compliance.yml
```

**配套日常命令**
- 出图前:让模型按**闸门 A** 产出《用料清单 BOM》(图标/组件/token → `assets/library-index.json` 库内引用)。
- 资产(图标/组件)有增改:重跑 `python3 scripts/build-index.py` 刷新索引,再 `python3 scripts/validate.py` 自检。

> ① 可以随时手动跑;要**自动**执行就接 ② 提交钩子或 ③ CI(已有流水线也可以直接调用 ①),至少接一个。check-page 的 P0 = 手画图标、未定义变量、间距圆角没走档位等硬违规;P1 = 需人工复核项(裸色、Figma 编码未登记、数字字体 / 等宽等)。**「未检出 P0」只说明写法没问题,颜色用途、组件选得对不对、渲染效果还要人看。**

## 升级机制(`scripts/check-update.sh`)

版本源优先取 GitHub 发布仓 `haoyun101/gjzq-design-mobile` 的 `design-system/VERSION`;仓库取不到时改取**备用源**——可视化站 `https://gjzq-design-mobile.netlify.app` 首页下载区的 skill 包:先读下载链接上的 `data-version`(v5.24.0 起),没有再看包名 `guojin-ds-skill-vX.Y.Z.zip` 里的版本号(固定下载地址的包名可能是 `latest`,所以优先认 `data-version`)。版本源比本地新,就从那里取包;**装之前先核整包**(版本号三处一致;`MANIFEST.txt` 与包里实际文件双向一致、内容全对、必需文件都在列;包自带 `validate.py` 能跑且通过——本机没有 md5sum / md5 / python3 任一摘要工具、或没有 python3 跑自检时都不装),不全就不装、本地保持原样;核过才先用 rsync 复制到旁边的暂存目录,再整目录换入,换入失败换回原目录(本机缺 rsync 时提示后不更新)。**版本源不比本地新时脚本静默退出,不报错也不更新——属正常。** 无 bash / 无网 / widget 沙盒等环境直接跳过,自检永不阻断。

**从旧版本升级**:真正执行升级的是**本地已装的那份**脚本,新包里改进的核验要等装上之后才生效。按本地版本分三档:

| 本地版本 | 本地脚本做到哪 | 怎么升 |
|---|---|---|
| v5.21.0 及更早 | 不核清单、不先写暂存目录,包有问题照装,中途断了会新旧混装 | **整包替换**:下载新版 zip,把整个 skill 目录换掉(不要覆盖式解压到旧目录上) |
| v5.22.0 – v5.24.0 | 只核清单里列出的文件在不在、MD5 对不对,本地脚本不主动查清单外多出的文件(候选包自带的自检可能拒装);不先写暂存目录,中途断了会新旧混装 | 同上,**整包替换** |
| v5.25.0 及以后 | 双向核清单、先写暂存目录再整目录换入,失败还原(v5.29.0 起又补了子目录清单、重复登记、`data-version` 写法几处) | 自动升级即可 |

**升级中途断了**(提示失败、网络断、进程被杀):不管本地是哪一档,直接整包替换,别重试自动升级。

**已经自动升级过的**(尤其是从前两档升上来的),按这个顺序核:
1. **先核内容指纹**,与发布方公布的该版指纹对一下。目录里的自检脚本本身可能就是旧的或残缺的,所以这一步不靠它。在 skill 根目录先删掉 `scripts/__pycache__`,再跑:`find . -type f | sed 's#^\./##' | LC_ALL=C sort | while read f; do echo "$f  $(md5sum < "$f" | cut -d' ' -f1)"; done | md5sum`。
2. 指纹对上,再跑 `python3 scripts/validate.py .`:v5.30.0 起它逐文件核 `MANIFEST.txt`(缺文件、MD5 不符、清单外多出、重复登记都报 P0);v5.31.0 起另核必需文件是否齐全并已登记,v5.32.0 起必需文件缺失时直接汇总报 P0、不再中途出错。
3. 指纹对不上、自检跑不起来(如缺 `scripts/validate.py`)或报 P0,一律整包重装。

**页面里内嵌过旧版字体的**:v5.27.0 起 iconfont 换了新字形(新增结果页图标,复用了旧字体里两个未公开的码位 E65E / E65F)。**v5.28.0 及更早**的沙盒头、参考实现里内嵌的都是旧字体(v5.29.0 才换),用它们生成的页面与新版 `iconfont.css` 同名;两份同时加载、且新字体先到时,结果页「失败 / 处理中」图标会显示成别的图案。认法:页面里 iconfont 的 base64 以 `d09GMgABAAAAACYc` 开头(旧字体,9756 字节)就是旧的;新字体以 `d09GMgABAAAAACTA` 开头(9408 字节)。这类页面请换上新版沙盒头,或全页只保留一份字体来源。

## 资产服务的 MIME 类型(分发链路提醒)
本 skill 以 zip 内嵌二进制资产(`.svg`/`.woff2`/`.ttf`)。**消费方解包后,静态服务器须按扩展名重设 content-type**,否则浏览器解码失败、图标/字体全空白:
- `.svg` → `image/svg+xml`(常见坑:被当 `image/png` 返回 → SVG 整片渲染失败)
- `.woff2` → `font/woff2`;`.ttf` → `font/ttf`

(widget / 沙盒场景不走 HTTP、改用 base64 内嵌,见 SKILL.md 第 0 步「③ 输出渠道」。)


## 从3.x迁移到4.0.0

间距和圆角改用SP/RD编号，编号不等于像素值。完整取值见 `assets/design-tokens.css`、用途见 `references/foundations.md` §4–§5。

| 原值名 | 新引用 |
|---|---|
| 间距4/8/12/16/20/24/32/40px | `--SP1` / `--SP2` / `--SP3` / `--SP4` / `--SP5` / `--SP6` / `--SP7` / `--SP8` |
| 圆角4/8/12/16/20/24/32px | `--RD1` / `--RD2` / `--RD3` / `--RD4` / `--RD5` / `--RD6` / `--RD7` |
| 圆角6px / 胶囊999px | `--RD10` / `--RD9` |

代码使用 `var(--SP4)` 等引用。既有非标准值保持原值；6px间距无对应SP，不能改成圆角RD10。更新嵌入的token定义与组件参考实现，不能只替换文档名称。
