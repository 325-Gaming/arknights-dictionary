"""校验当前赛季，默认拒绝未完成的数据。"""

import argparse
import json

from pathlib import Path

ROOT = Path(__file__).resolve().parent


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"重复键 {key!r}")
        obj[key] = value
    return obj


def read_object(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
        if not isinstance(data, dict):
            raise ValueError("顶层应为对象")
        return data
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error


def current_season(root):
    index = read_object(root / "index.json")
    season = index["current"]
    if not isinstance(season, str) or not season or season in (".", "..") or Path(season).name != season:
        raise ValueError("current 应为赛季目录名")
    meta = index["seasons"][season]
    if type(meta["version"]) is not int or meta["version"] < 1 or type(meta["ready"]) is not bool:
        raise ValueError("version 应为正整数，ready 应为布尔值")
    return season, meta


def validate(root, draft=False):
    season, meta = current_season(root)
    directory = root / season
    alliances = read_object(directory / "alliance.json")
    operators = read_object(directory / "operator.json")
    categories = {"core": set(), "additional": set()}
    missing = []
    for name, item in alliances.items():
        if not name.strip() or item["type"] not in categories or type(item["ban_allowed"]) is not bool:
            raise ValueError(f"盟约 {name!r} 名称、分类或禁用属性错误")
        categories[item["type"]].add(name)
        levels = item["levels"]
        if levels is None:
            missing.append(name)
        elif (not isinstance(levels, list) or not levels
              or any(type(n) is not int or n < 1 for n in levels)
              or levels != sorted(set(levels))):
            raise ValueError(f"{name} 的 levels 应为严格递增的正整数数组")

        if (item["count_target"] not in ("elite", "distinct_name")
                or item["count_scope"] not in ("field", "field_and_reserve")
                or item["comparison"] not in ("exact", "at_least")
                or type(item["transferable"]) is not bool
                or not isinstance(item["description"], str) or not item["description"].strip()):
            raise ValueError(f"{name} 计数、转职或说明错误")
        for trigger, threshold in item["stacks"].items():
            values = threshold if trigger == "first" else [threshold]
            if (trigger not in ("first", "every", "at") or not isinstance(values, list)
                    or not values or any(type(n) is not int or n <= 0 for n in values)
                    or sorted(set(values)) != values):
                raise ValueError(f"{name} 层数触发条件错误")

    for kind, names in categories.items():
        count = meta["ban_count"][kind]
        if not names or type(count) is not int or not 0 <= count <= sum(alliances[n]["ban_allowed"] for n in names):
            raise ValueError(f"{kind} 的禁用数量不可满足")
    if season == "season-03":
        fixed = {n for n, item in alliances.items() if not item["ban_allowed"]}
        if (len(categories["core"]) != 10 or len(categories["additional"]) != 16
                or fixed != {"投资人", "调和", "协防干员", "独行", "绝技"}
                or not fixed <= categories["additional"]
                or meta["ban_count"] != {"core": 5, "additional": 5}):
            raise ValueError("本期应有 10 个核心、16 个附加，固定五个附加不可禁用，每类禁用五个")

    mechanics = read_object(directory / "mechanics.json")
    validate_mechanics(mechanics, alliances, categories, operators)
    base = read_object(root.parent / "operator.json")
    for name, item in operators.items():
        validate_operator(name, item, base, categories)
    summary = f"{season} v{meta['version']}，盟约 {len(alliances)}，待补等级 {len(missing)}，干员 {len(operators)}"
    if meta["ready"] and (missing or not operators):
        raise ValueError(f"{summary}，数据不完整，不能标记 ready")
    if not meta["ready"] and not draft:
        raise ValueError(f"{summary}，仍为草稿")
    return summary


def validate_mechanics(m, alliances, categories, operators):
    transfer = m["transfer"]
    if (m["max_tier_by_center"] != list(range(1, 7))
            or m["deployment"] != {"default": 8, "人事部文档": 9}
            or m["promotion_copies"] != 3 or m["equipment_slots"] != 2
            or m["core_bonus"] != {"source": "调和", "per_core": 1, "simultaneous": True}
            or transfer["required"] != 1 or transfer["per_other_compatible_item"] != 1
            or transfer["allows_banned"] is not True or transfer["item"] != "变形同构体"
            or m["elite_same_name_stacks"] is not None):
        raise ValueError("本期调度、部署、装备或计数规则不符")
    targets = categories["core"] | set("坚守 不屈 聚合 灵巧 精准 迅捷 奥术 突袭".split())
    if {n for n, a in alliances.items() if a["transferable"]} != targets:
        raise ValueError("转职范围不符")
    if not set(transfer["examples"].values()) <= targets:
        raise ValueError("装备指向不可转职盟约")
    if m["special_units"]["暴躁铁皮"]["slots"] != {"initial": 4, "elite": 6}:
        raise ValueError("暴躁铁皮装备位错误")
    for name, unit in m["special_units"].items():
        if name in operators or not unit["source"]:
            raise ValueError(f"{name} 特殊单位来源或归属错误")
        validate_tags(name, unit, categories)


def validate_operator(name, item, base, categories):
    if not isinstance(item, dict) or type(item.get("tier")) is not int or not 1 <= item["tier"] <= 6:
        raise ValueError(f"{name} 的等阶 tier 必须为 1～6 的整数")
    if not name.strip() or item.get("base_name", name) not in base:
        raise ValueError(f"{name} 无法关联通用干员，请核对 base_name")
    validate_tags(name, item, categories)


def validate_tags(name, item, categories):
    for kind, names in categories.items():
        tags = item[kind + "_alliances"]
        if (not isinstance(tags, list) or any(tag not in names for tag in tags)
                or len(tags) != len(set(tags))):
            raise ValueError(f"{name} 的 {kind} 标签存在未知、错类或重复项")
    if not item["core_alliances"] and not item["additional_alliances"]:
        raise ValueError(f"{name} 至少需要一个盟约")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", action="store_true", help="允许检查未发布的草稿")
    args = parser.parse_args()
    try:
        print(validate(ROOT, args.draft))
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(1, f"校验失败: {error}\n")
