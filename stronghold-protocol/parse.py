"""将完整干员表解析为当前赛季 operator.json，默认只预览。"""

import argparse
import csv
import json
import re

from pathlib import Path

from validate import ROOT, current_season, read_object, validate_operator


def parse_table(path, directory):
    base = read_object(ROOT.parent / "operator.json")
    alliances = read_object(directory / "alliance.json")
    categories = {
        kind: {name for name, info in alliances.items() if info["type"] == kind}
        for kind in ("core", "additional")
    }
    result = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        header = stream.readline()
        stream.seek(0)
        rows = csv.reader(stream, delimiter="\t" if "\t" in header else ",", strict=True)
        fields = [cell.strip() for cell in next(rows, [])]
        expected = ["干员名称", "等阶", "核心盟约", "附加盟约"]
        if fields not in (expected, expected + ["通用名称"]):
            raise ValueError("表头应为 干员名称,等阶,核心盟约,附加盟约[,通用名称]")
        for row in rows:
            if not any(cell.strip() for cell in row):
                continue
            try:
                if len(row) != len(fields):
                    raise ValueError(f"应有 {len(fields)} 列，实际 {len(row)} 列")
                name, tier, core, extra, *alias = [cell.strip() for cell in row]
                if name in result:
                    raise ValueError(f"重复干员 {name}")
                item = {"tier": int(tier) if tier.isdecimal() else tier}
                for kind, text in (("core", core), ("additional", extra)):
                    item[kind + "_alliances"] = [t.strip() for t in re.split("[、，,]", text)] if text else []
                if alias and alias[0]:
                    item["base_name"] = alias[0]
                validate_operator(name, item, base, categories)
                result[name] = item
            except ValueError as error:
                raise ValueError(f"{path} 第 {rows.line_num} 行：{error}") from error
    if not result:
        raise ValueError("表格没有干员，拒绝生成空名单")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("table", type=Path)
    parser.add_argument("--write", action="store_true", help="用整张表替换当前草稿赛季的干员名单")
    args = parser.parse_args()
    try:
        season, meta = current_season(ROOT)
        target = ROOT / season / "operator.json"
        records = parse_table(args.table, target.parent)
        output = json.dumps(records, indent=4, ensure_ascii=False)
        if args.write:
            if meta["ready"]:
                raise ValueError("赛季已发布，请先切换至草稿状态")
            temporary = target.with_suffix(".json.tmp")
            with temporary.open("x", encoding="utf-8") as stream:
                stream.write(output + "\n")
            temporary.replace(target)
            print(f"已写入 {target}，共 {len(records)} 名干员")
        else:
            print(output)
    except (OSError, ValueError, TypeError, KeyError, csv.Error) as error:
        parser.exit(1, f"解析失败：{error}\n")
