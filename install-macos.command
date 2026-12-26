#!/bin/sh
# Install from an extracted copy, offline, for the current user only.
set -eu
umask 077
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
source_dir="$base/skills/aesthetic-daily"
parent="$HOME/.agents/skills"
target="$parent/aesthetic-daily"
cd "$source_dir"
files='SKILL.md agents/openai.yaml references/artists.md references/eagle.md references/scoring.md references/search.md references/workflow.md scripts/check.py scripts/weekly.py scripts/weekly_view.py references/weekly-review.md references/weekly-view.html'
for file in $files; do
    if [ ! -f "$file" ] || [ -L "$file" ]; then
        printf '安装文件缺失或不是普通文件，请重新解压。\n' >&2
        exit 1
    fi
done
for path in "$target" "$HOME/.codex/skills/aesthetic-daily"; do
    if [ -e "$path" ] || [ -L "$path" ]; then
        printf '已存在同名技能，未覆盖。升级方法见 README.md。\n' >&2
        exit 2
    fi
done
mkdir -p "$parent"
mkdir "$target"
mkdir "$target/agents" "$target/references" "$target/scripts"
for file in $files; do
    cp "$file" "$target/$file"
done
printf '审美日更已安装。请在 Codex 中输入 $aesthetic-daily 试用。未创建定时任务。\n'
