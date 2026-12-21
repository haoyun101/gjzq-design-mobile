#!/usr/bin/env bash
# 国金证券C端客户端设计组件系统 · 升级自检
# ------------------------------------------------------------------
# 版本源(按优先级):
#   1) GitHub 发布仓 {REPO} 分支 {BRANCH} 下 {SUBDIR}/VERSION(首选)
#        仓库:https://github.com/haoyun101/gjzq-design-mobile
#   2) Design 站下载区的 skill 包(仓库取不到时的备用):先读下载链接上的 data-version,
#      没有再看包文件名 {SITE_PKG}-vX.Y.Z.zip
#        站点:https://gjzq-design-mobile.netlify.app/index.html
# 规则:
#   - 仓库读得到版本 → 以仓库为准:不比本地新就静默结束,不再看站点;
#     比本地新就从仓库取包,取包失败才改从站点取。
#   - 仓库读不到版本(网络 / 仓库不可达 / 内容异常)→ 改看站点。
#   - 任一来源装包前都核对:包内 VERSION、SKILL.md 版本 = 声称版本;MANIFEST.txt 与包内文件双向一致、
#     MD5 全对、必需文件在列;包自带 validate.py 通过。任一不过(含本机核不了)就不装,本地保持原样。
#   - 安装先复制到暂存目录再整目录换入,失败换回原目录。
# 设计原则:失败永不阻断 skill 本体(任何异常都 exit 0 让本体继续)。
# ------------------------------------------------------------------
set -uo pipefail

# ===== 配置(可用环境变量覆盖)=====
REPO="${GJDS_UPDATE_REPO:-haoyun101/gjzq-design-mobile}"
BRANCH="${GJDS_UPDATE_BRANCH:-main}"
SUBDIR="${GJDS_UPDATE_SUBDIR:-design-system}"   # 本包在发布仓里的子目录
RAW_BASE="${GJDS_UPDATE_RAW_BASE:-https://raw.githubusercontent.com}"
ARCHIVE_BASE="${GJDS_UPDATE_ARCHIVE_BASE:-https://codeload.github.com}"
SITE_BASE="${GJDS_UPDATE_SITE_BASE:-https://gjzq-design-mobile.netlify.app}"
# 站点下载区包名前缀(按子目录给默认值;为空 = 不用站点备用)
case "$SUBDIR" in
  design-system) _site_pkg="guojin-ds-skill" ;;
  *)             _site_pkg="" ;;
esac
SITE_PKG="${GJDS_UPDATE_SITE_PKG-$_site_pkg}"
PROXY="${GJDS_UPDATE_PROXY-}"                  # 公网直连即可;需要时传入,如 http://127.0.0.1:7897

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOCAL_VERSION_FILE="$SKILL_DIR/VERSION"

local_ver="$(tr -d '[:space:]' < "$LOCAL_VERSION_FILE" 2>/dev/null || echo 0)"
[ -z "$local_ver" ] && local_ver=0

curl_opts=(-fsSL --max-time 15)
[ -n "$PROXY" ] && curl_opts+=(--proxy "$PROXY")

tmp="$(mktemp -d)"; trap 'rm -rf "${tmp}"' EXIT

# ===== 工具函数 =====
valid_ver() { printf '%s' "$1" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+$'; }   # 只认三段数字(5..25 之类一律不认)
# $1 是否严格新于 $2(sort -V,semver 正确比大小)
is_newer() {
  [ "$1" != "$2" ] && [ "$(printf '%s\n%s\n' "$1" "$2" | sort -V | tail -n1)" = "$1" ]
}
# 只用 rsync 安装,没有就不装(不回退 cp -rf:它不删文件、还会原地截断正在运行的本脚本)。
# v5.25.0 起先 rsync 到旁边的暂存目录、核完再整目录换入,失败换回原目录。
need_rsync() {
  if ! command -v rsync >/dev/null 2>&1; then
    echo "SKILL-UPDATE: 本机缺 rsync,本次不更新(本地 ${local_ver} 继续)。装上 rsync 后会自动更新。"
    exit 0
  fi
}
# install_dir <包目录> <声称版本> <来源名>:核对通过则安装并结束脚本;核对不过返回 1
install_dir() {
  local src="$1" ver="$2" label="$3" got
  if [ -z "$src" ] || [ ! -f "$src/SKILL.md" ]; then
    echo "SKILL-UPDATE: ${label}的包结构异常(未找到 SKILL.md)"
    return 1
  fi
  got="$(tr -d '[:space:]' < "$src/VERSION" 2>/dev/null || true)"
  if [ "$got" != "$ver" ]; then
    echo "SKILL-UPDATE: ${label}的包内版本(${got})与声称版本(${ver})不符"
    return 1
  fi
  # 装之前核整包:三处版本一致 + MANIFEST.txt 列的文件全在且内容对 + 包自带 validate.py 通过。
  # 任一不过就不装(rsync --delete 会让本地与新包完全一致,残缺包装上去会删掉本地资产)。
  local fmv; fmv="$(grep -m1 -E '^[[:space:]]*version:' "$src/SKILL.md" | sed -E 's/.*version:[[:space:]]*"?([^"[:space:]]+)"?.*/\1/')"
  if [ "$fmv" != "$ver" ]; then
    echo "SKILL-UPDATE: ${label}的包 SKILL.md 版本(${fmv:-缺})与声称版本(${ver})不符,不装"; return 1
  fi
  if [ ! -f "$src/MANIFEST.txt" ]; then
    echo "SKILL-UPDATE: ${label}的包缺 MANIFEST.txt(整包文件清单),无法确认完整,不装"; return 1
  fi
  # v5.25.0 起更严:① 能核内容才装(md5sum / md5 / python3 任一可用,都没有就不装);
  # ② 清单与包里实际文件双向一致(缺的、多出未登记的都不装);③ 必需文件必须在清单里;
  # ④ 包自带 validate.py 必须能跑并通过(没有 python3 或缺 validate.py 都不装);
  # ⑤ 先复制到旁边的暂存目录,再整目录换入,换入失败就换回原目录(本地文件逐字节不变)。
  local hashcmd=""
  if command -v md5sum >/dev/null 2>&1; then hashcmd="md5sum"
  elif command -v md5 >/dev/null 2>&1; then hashcmd="md5 -q"
  elif command -v python3 >/dev/null 2>&1; then hashcmd="py"
  else echo "SKILL-UPDATE: 本机没有 md5sum / md5 / python3,核不了包内容,不装(本地 ${local_ver} 继续)"; return 1; fi
  _hash() { if [ "$hashcmd" = py ]; then python3 -c 'import hashlib,sys;print(hashlib.md5(open(sys.argv[1],"rb").read()).hexdigest())' "$1"; else $hashcmd < "$1" | cut -d' ' -f1; fi; }
  local bad=0 n=0 f sum real listed="$tmp/listed.txt" actual="$tmp/actual.txt"
  : > "$listed"
  while IFS= read -r line || [ -n "$line" ]; do   # 末行没有换行也要读到(v5.30.0)
    line="${line%$'\r'}"
    case "$line" in ''|'#'*) continue ;; esac
    f="${line%  *}"; sum="${line##*  }"; n=$((n+1)); printf '%s\n' "$f" >> "$listed"
    if [ ! -f "$src/$f" ]; then bad=$((bad+1)); continue; fi
    real="$(_hash "$src/$f")"
    [ "$real" = "$sum" ] || bad=$((bad+1))
  done < "$src/MANIFEST.txt"
  # 只排除根目录那一份 MANIFEST.txt(子目录里冒出来的同名文件算清单外多出);清单里重复登记的路径也不装(v5.29.0)
  (cd "$src" && find . -type f ! -path './MANIFEST.txt' ! -path '*/__pycache__/*' ! -name '.DS_Store' | sed 's#^\./##') | LC_ALL=C sort > "$actual"
  local extra; extra="$(LC_ALL=C sort "$listed" | comm -13 - "$actual" | head -n 3 | tr '\n' ' ')"
  local dup; dup="$(LC_ALL=C sort "$listed" | uniq -d | head -n 3 | tr '\n' ' ')"
  local req miss=""
  for req in SKILL.md VERSION scripts/validate.py scripts/check-page.py assets/design-tokens.css assets/library-index.json assets/figma-codes.json references/components.md; do
    grep -qxF "$req" "$listed" || miss="$miss $req"
  done
  if [ "$n" -lt 50 ] || [ "$bad" -gt 0 ] || [ -n "$extra" ] || [ -n "$miss" ] || [ -n "$dup" ]; then
    echo "SKILL-UPDATE: ${label}的包不完整(清单 ${n} 个文件,缺失 / 不符 ${bad} 个${extra:+;清单外多出:$extra}${miss:+;清单缺必需文件:$miss}${dup:+;清单重复登记:$dup}),不装"; return 1
  fi
  if ! command -v python3 >/dev/null 2>&1; then
    echo "SKILL-UPDATE: 本机没有 python3,跑不了包自检,不装(本地 ${local_ver} 继续)"; return 1
  fi
  if ! (cd "$src/scripts" && PYTHONDONTWRITEBYTECODE=1 python3 validate.py "$src" >/dev/null 2>&1); then
    echo "SKILL-UPDATE: ${label}的包自检(validate.py)未通过,不装"; return 1
  fi
  local stage="${SKILL_DIR}.gjupd-new.$$" old="${SKILL_DIR}.gjupd-old.$$"
  rm -rf "$stage" 2>/dev/null
  if ! rsync -a "${src}/" "${stage}/" 2>/dev/null; then
    rm -rf "$stage" 2>/dev/null; echo "SKILL-UPDATE: 写入暂存目录失败,本地未改动,保留本地继续"; exit 0
  fi
  if ! mv "$SKILL_DIR" "$old" 2>/dev/null; then
    rm -rf "$stage" 2>/dev/null; echo "SKILL-UPDATE: 换入失败(原目录移不动),本地未改动,保留本地继续"; exit 0
  fi
  if ! mv "$stage" "$SKILL_DIR" 2>/dev/null; then
    mv "$old" "$SKILL_DIR" 2>/dev/null && echo "SKILL-UPDATE: 换入失败,已换回原目录,保留本地继续" \
      || echo "SKILL-UPDATE: ⚠️ 换入失败且换回也失败——原目录在 ${old},请手动改回 ${SKILL_DIR}"
    rm -rf "$stage" 2>/dev/null; exit 0
  fi
  rm -rf "$old" 2>/dev/null
  chmod +x "${SKILL_DIR}/scripts/"*.sh 2>/dev/null || true
  echo "${ver}" > "${LOCAL_VERSION_FILE}"
  echo "SKILL-UPDATE: 已更新到 ${ver}(来源:${label})✅  请重新触发本 skill 以加载新版"
  exit 0
}

# ===== 1. 首选:GitHub 发布仓 =====
repo_ver="$(curl "${curl_opts[@]}" "${RAW_BASE}/${REPO}/${BRANCH}/${SUBDIR}/VERSION" 2>/dev/null | tr -d '[:space:]' || true)"
if valid_ver "$repo_ver"; then
  is_newer "$repo_ver" "$local_ver" || exit 0   # 仓库为准:已最新或本地更新,静默继续
  echo "SKILL-UPDATE: 发现新版本 ${repo_ver}(本地 ${local_ver}),从仓库更新…"
  need_rsync
  if curl "${curl_opts[@]}" "${ARCHIVE_BASE}/${REPO}/zip/refs/heads/${BRANCH}" -o "${tmp}/repo.zip" 2>/dev/null \
     && unzip -q -o "${tmp}/repo.zip" -d "${tmp}/repo" 2>/dev/null; then
    src="$(find "${tmp}/repo" -maxdepth 2 -type d -name "${SUBDIR}" -print -quit 2>/dev/null || true)"
    install_dir "$src" "$repo_ver" "仓库"
  else
    echo "SKILL-UPDATE: 仓库下载 / 解压失败"
  fi
  echo "SKILL-UPDATE: 仓库取包未成功,改从站点取…"
else
  echo "SKILL-UPDATE: 仓库读不到版本(网络 / 仓库不可达 / 内容异常),改查站点…"
fi

# ===== 2. 备用:Design 站下载区 =====
if [ -z "$SITE_PKG" ]; then
  echo "SKILL-UPDATE: 本包无站点备用源,用本地 ${local_ver} 继续"
  exit 0
fi
html="$(curl "${curl_opts[@]}" "${SITE_BASE}/index.html" 2>/dev/null || true)"
if [ -z "$html" ]; then
  echo "SKILL-UPDATE: 站点也不可达,用本地 ${local_ver} 继续"
  exit 0
fi
# 先认下载链接上的 data-version(v5.24.0 起;固定下载地址的包名可能是 latest,不含版本号)。
# v5.31.0:用 python3 的 HTML 解析逐个 <a> 读完整属性——属性名精确匹配(x-data-version 不算)、不分大小写、等号两边可有空格、
# 值带不带引号都认;写了 data-version 但为空或不合法 → 不从站点更新,也不退回看包名;只有一个 data-version 都没有时才看包名。
if ! command -v python3 >/dev/null 2>&1; then
  echo "SKILL-UPDATE: 本机没有 python3,读不了站点下载链接,用本地 ${local_ver} 继续"; exit 0
fi
site_parse="$(printf '%s' "$html" | SITE_PKG="$SITE_PKG" python3 -c '
import sys, os, re
from html.parser import HTMLParser
pkg = re.escape(os.environ["SITE_PKG"])
class P(HTMLParser):
    def __init__(s): super().__init__(convert_charrefs=True); s.a = []
    def handle_starttag(s, t, at):
        if t == "a": s.a.append(at)
    handle_startendtag = handle_starttag
p = P(); p.feed(sys.stdin.read()); p.close()
links = []
for at in p.a:
    d = {}
    for k, v in at:
        d.setdefault(k.lower(), v)
    h = d.get("href") or ""
    if re.search(pkg + r"-[A-Za-z0-9._-]+\.zip(?:[?#].*)?$", h): links.append((d, h))
# 先核完所有写了 data-version 的链接:任一为空或不合法、或几处版本号不一致,都不从站点更新;全部合法且一致才用第一条(v5.32.0)
marked = [(d, h) for d, h in links if "data-version" in d]
if marked:
    vers = []
    for d, h in marked:
        m = re.fullmatch(r"v?(\d+\.\d+\.\d+)", (d["data-version"] or "").strip())
        if not m: print("BAD"); sys.exit()
        vers.append(m.group(1))
    if len(set(vers)) > 1: print("BAD"); sys.exit()
    print("OK\t" + vers[0] + "\t" + marked[0][1]); sys.exit()
for d, h in links:
    m = re.search(pkg + r"-v(\d+\.\d+\.\d+)\.zip(?:[?#].*)?$", h)
    if m: print("OK\t" + m.group(1) + "\t" + h); sys.exit()
print("NONE")
' 2>/dev/null || echo NONE)"
zip_path=""; site_ver=""
case "$site_parse" in
  BAD) echo "SKILL-UPDATE: 站点下载链接的 data-version 有空值、写法不对或几处不一致,不从站点更新,用本地 ${local_ver} 继续"; exit 0 ;;
  OK*) site_ver="$(printf '%s' "$site_parse" | cut -f2)"; zip_path="$(printf '%s' "$site_parse" | cut -f3-)" ;;
esac
if ! valid_ver "$site_ver"; then
  echo "SKILL-UPDATE: 未能在站点解析到版本号,用本地 ${local_ver} 继续"
  exit 0
fi
is_newer "$site_ver" "$local_ver" || exit 0     # 站点不比本地新,静默继续
echo "SKILL-UPDATE: 站点有新版本 ${site_ver}(本地 ${local_ver}),从站点更新…"
need_rsync
case "${zip_path}" in
  http*) dl_url="${zip_path}" ;;
  /*)    dl_url="${SITE_BASE}${zip_path}" ;;
  *)     dl_url="${SITE_BASE}/${zip_path#./}" ;;
esac
curl "${curl_opts[@]}" "${dl_url}" -o "${tmp}/site.zip" 2>/dev/null \
  || { echo "SKILL-UPDATE: 站点下载失败,保留本地继续"; exit 0; }
unzip -q -o "${tmp}/site.zip" -d "${tmp}/site" 2>/dev/null \
  || { echo "SKILL-UPDATE: 站点包解压失败,保留本地继续"; exit 0; }
skillmd="$(find "${tmp}/site" -maxdepth 3 -name SKILL.md -print -quit 2>/dev/null || true)"
src=""; [ -n "$skillmd" ] && src="$(dirname "$skillmd")"
install_dir "$src" "$site_ver" "站点"
echo "SKILL-UPDATE: 放弃本次更新,用本地 ${local_ver} 继续"
exit 0
