# 站点部署工作流 v1.0
更新日期：2026-12-01。维护目标：haoyun101/gjzq-design-mobile，main，Netlify 项目 gjzq-design-mobile。

## 发布步骤
1. 获取最新 main；保留 design-system/、workflow/、resources/、.github/ 及其他远端改动，不强推。
2. 验证签发 ZIP，解压后取实际站点目录，确保 site/index.html。包根 README 仅作说明，不覆盖仓库 README。
3. 以包内站点文件镜像 site/，允许清理该目录旧文件。提交前逐文件核对路径、数量和内容，普通站点发布不得更改 site/ 外文件。
4. 使用 HTTP/1.1 普通推送，提交信息为“同步最新站点部署包”。远端已一致时不造空提交、不反复推送。
5. 核验 main SHA、提交的 site/ 变更；Netlify 连接目标仓库 main，Publish directory 为 site。
6. 查看对应 SHA 的 production deploy。成功必须同时具备：Netlify 发布成功记录、线上首页与部署包一致、新版页面和关键资源访问正常。GitHub 提交成功或打包任务成功不等于上线。
7. 回报包名、提交 SHA、变更文件数、deploy ID、生产状态和对应 SHA。未获取的字段写“未核实”，不推断成功。

## 自动构建规则
netlify.toml 调用 scripts/netlify-ignore.sh，退出 0 表示跳过，非 0 表示继续构建。
- 有有效且不同的缓存提交：只比较 site/；图片资源、图标、设计系统、工作流等其他目录更新跳过部署。
- 缓存基准缺失、等于当前提交、无法读取或比较失败：继续部署，防止误跳过。
- Netlify 手动清缓存重试可能走无基准分支，这是恢复动作，不应拿它验证普通非站点提交是否跳过。
- 手动部署与 Build Hook 不受普通 Git 忽略规则完整约束；不要用它们代替自动部署验收。

## 故障处理
- Canceled / no content change：查 Initializing 中的 ignore 命令与退出码；核对缓存基准，不能只看 Building Complete。
- 额度耗尽、operational credits、production deploys paused 或锁定：记录页面原文；停止重推、不手动上传、不升级套餐。
- 无部署记录：检查仓库连接、main、自动发布开关和 Publish directory。
- Git 连接失败：不得宣称已推送。允许的备用提交通道须保持 expectedHeadOid 乐观并发检查，不覆盖并行修改。
- 浏览器或授权不可用：保留 Git 核验结果，明确 Netlify 状态待核，不将截图以外原因当成已确认事实。

## 2026-12-01 故障记录
原忽略命令直接比较 CACHED_COMMIT_REF 与 COMMIT_REF。Netlify 无缓存、全新克隆后返回 0，导致 main@64d4c58 的站点更新被取消。已增加缓存基准有效性与相等检查。
本次脚本已通过五种本地实测：无缓存、相同基准、仅非站点变更、站点变更、无效基准。
生产修复结果尚待确认；本节不能作为已成功上线的凭证。
