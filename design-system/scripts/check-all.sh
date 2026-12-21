#!/usr/bin/env bash
# 合规一键校验 —— 把"可靠性三层"的第三层(确定性校验)落到"自动执行"。
# skill 完整性自检(validate.py) + 生成页面合规校验(check-page.py)。
# 用法:
#   bash scripts/check-all.sh [页面.html | 页面目录 ...]
#   - 不给参数:递归扫当前目录所有 .html(自动跳过 skill 自身与 node_modules)
#   - 由 CI / pre-commit 调用;**P0>0 或自检失败即退出 1**,用于阻断交付/提交。
set -uo pipefail
SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILL_BASE="$(basename "$SKILL_DIR")"
fail=0

echo "[1/2] skill 完整性自检 (validate.py)"
python3 "$SKILL_DIR/scripts/validate.py" "$SKILL_DIR" || fail=1

echo ""
echo "[2/2] 页面合规校验 (check-page.py)"
targets=()
missing=()
if [ "$#" -gt 0 ]; then
  for a in "$@"; do
    if [ -d "$a" ]; then
      while IFS= read -r f; do targets+=("$f"); done \
        < <(find "$a" \( -iname '*.html' -o -iname '*.htm' \) -not -path '*/node_modules/*' -not -path "*/$SKILL_BASE/*")
    elif [ -f "$a" ]; then
      targets+=("$a")
    else
      missing+=("$a")
    fi
  done
else
  while IFS= read -r f; do targets+=("$f"); done \
    < <(find . \( -iname '*.html' -o -iname '*.htm' \) -not -path '*/node_modules/*' -not -path "*/$SKILL_BASE/*")
fi

if [ "${#missing[@]}" -gt 0 ]; then
  for m in "${missing[@]}"; do echo "  ✗ 指定的目标不存在:$m(路径写错?)"; done
  fail=1
fi
page_ran=0
if [ "${#targets[@]}" -eq 0 ]; then
  if [ "$#" -gt 0 ]; then
    echo "  ✗ 指定的目标里没有 .html 页面,页面检查未执行"; fail=1
  else
    echo "  (当前目录下没有待检页面,页面检查未执行)"
  fi
else
  python3 "$SKILL_DIR/scripts/check-page.py" "${targets[@]}"
  rc=$?
  page_ran=1
  if [ "$rc" -eq 2 ]; then echo "  ✗ check-page.py 执行失败(检查器问题,不是页面违规)"; fail=1
  elif [ "$rc" -ne 0 ]; then fail=1; fi
fi

echo ""
if [ "$fail" -ne 0 ]; then
  echo "✗ 未通过(有 P0、指定目标不存在、检查器失败,或 skill 自检失败)——已阻断。修完再试。"
  exit 1
fi
if [ "$page_ran" -eq 1 ]; then
  echo "✓ skill 自检通过,页面检查未检出 P0(P1 仍需逐条复核)。"
else
  echo "✓ skill 自检通过。页面检查未执行(没有待检页面)。"
fi
