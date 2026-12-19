#!/usr/bin/env bash
# 把一个机型（或聚合构建的一组机型/变体）的 zip 发布到 Release（共用 Release，串行合并）。
# 需要 env：GH_TOKEN, REPO, DEVICE, DEVICE_LABEL, VARIANT, UPSTREAM_SHA, TAG_DATE,
#           TAG_PREFIX(统一 tag 前缀), RELEASE_TITLE(统一 Release 标题),
#           CUSTOM_TAG(可空), UPSTREAM, UPSTREAM_REF, RUN_URL, RUN_NUMBER
# 聚合构建（合并工作流，out/ 里有多个机型/变体的 zip 与 meta-*.json）时设 MULTI_VARIANTS=1。
set -euo pipefail

TAG="${CUSTOM_TAG:-}"
if [ -z "$TAG" ]; then
  TAG="${TAG_PREFIX}-${TAG_DATE}-${UPSTREAM_SHA}"
fi
echo "RELEASE_TAG=$TAG" >> "$GITHUB_ENV"

# 标题里省略 tag 前缀，例如 zwrt-full-20261217-7ed52d7 → 20261217-7ed52d7
if [ -n "${TAG_PREFIX:-}" ] && [[ "$TAG" == "${TAG_PREFIX}-"* ]]; then
  SHORT_TAG="${TAG#"${TAG_PREFIX}-"}"
else
  SHORT_TAG="$TAG"
fi

# Release 只上传压缩包：每个机型一个 zip（内含固件、manifest、profiles.json、sha256sums）
FW=$(find out -maxdepth 1 -type f -name '*.zip' | sort)
test -n "$FW" || { echo "::error::未找到固件压缩包"; exit 1; }

if gh release view "$TAG" --repo "$REPO" >/dev/null 2>&1; then
  echo "release $TAG 已存在（另一机型或上次构建已发布），走合并路径"
  gh release upload "$TAG" $FW --repo "$REPO" --clobber
elif gh release create "$TAG" $FW --repo "$REPO" \
  --title "${RELEASE_TITLE:-ZWRT} ${SHORT_TAG}" \
  --target main \
  --latest; then
  echo "release $TAG 已创建"
else
  echo "::warning::create 失败（可能已由另一变体创建），转合并路径"
  gh release upload "$TAG" $FW --repo "$REPO" --clobber
fi

# 清理同一 Release 上的旧散装附件（历史流程发布的 .bin/.itb），避免与 zip 并存
# 按 -<VARIANT> 后缀匹配；共用 Release 时同变体的其它机型旧散件也会一并清掉
# 聚合构建（MULTI_VARIANTS=1）没有单一 VARIANT，跳过此清理（新变体从不产生散装附件）
if [ "${MULTI_VARIANTS:-0}" != "1" ]; then
while read -r asset; do
  [ -n "$asset" ] || continue
  case "$asset" in
    *.bin|*.itb) ;;
    *) continue ;;
  esac
  if [ "$VARIANT" = "plain" ]; then
    case "$asset" in
      *-full.*|*-full-mwan3.*|*-audit.*) continue ;;
    esac
  else
    case "$asset" in
      *-$VARIANT.*) ;;
      *) continue ;;
    esac
  fi
  echo "删除本变体旧散装附件: $asset"
  gh release delete-asset "$TAG" "$asset" --repo "$REPO" --yes
done <<< "$(gh release view "$TAG" --repo "$REPO" --json assets --jq '.assets[].name')"
fi

# 从 Release 拉回全部资产（各机型/变体的 zip），notes 按真实资产生成
mkdir -p reltmp
gh release download "$TAG" --repo "$REPO" --dir reltmp --clobber

# 单变体构建取对应 meta 文件；聚合构建传 out 目录（脚本会读取其中所有 meta-*.json）
if [ "${MULTI_VARIANTS:-0}" = "1" ]; then
  META_ARG="out"
else
  META_ARG="out/meta-${DEVICE}-${VARIANT}.json"
fi

python3 .github/scripts/make_notes.py \
  --meta "$META_ARG" \
  --dist out --other reltmp \
  --device-label "$DEVICE_LABEL" --device "$DEVICE" \
  --tag "$TAG" \
  --upstream "$UPSTREAM" --upstream-ref "$UPSTREAM_REF" --upstream-sha "$UPSTREAM_SHA" \
  --run-url "$RUN_URL" --run-number "$RUN_NUMBER" \
  --output notes.md
NOTES=$(cat notes.md)
gh release edit "$TAG" --repo "$REPO" --notes "$NOTES"
echo "https://github.com/${REPO}/releases/tag/$TAG" >> "$GITHUB_STEP_SUMMARY"
