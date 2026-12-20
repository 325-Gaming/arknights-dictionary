# 卫戍协议

每个赛季独立维护。index.json 的 current 指向当前目录，version 是数据修订号，ban_count 记录每局各类禁用数量。season-03 为本期暂用标识。

## 录入

- alliance.json 以中文盟约名为键。type 使用 core（核心）或 additional（附加），ban_allowed 表示游戏能否禁用。levels 按一级起顺序填写点亮人数，例如维多利亚为 [3, 6]。null 表示待补。层数触发与人数分开维护。
- operator.json 以中文干员名为键。没有对应类别的标签也要填写空数组。默认按键名关联字典根目录的 operator.json，名称不同可填 base_name。策略专属单位放在 mechanics.json 的 special_units，不能混入商店名单。以下只演示格式，不是游戏数据。

```json
{
    "示例干员": {
        "tier": 3,
        "core_alliances": ["维多利亚"],
        "additional_alliances": ["精准"]
    }
}
```

## 校验与发布

在本目录用 Python 3.11 执行 `python3 validate.py --draft` 检查录入中的数据。补齐后人工核对完整名单，将 ready 改为 true，执行 `python3 validate.py`。校验器能发现空表、重复键、错类标签等错误，无法推断名单是否漏人。修改已发布数据时递增 version。

游戏禁用只决定干员可用性及游戏状态。随机池开关、分值和权重由使用方维护。

## 从表格导入干员

复制 operator-template.csv 填写完整名单，保存为 UTF-8 CSV 或带表头的制表符文本。等阶 tier 是局内等阶（整数 1～6），与通用星级无关。多个标签用顿号分隔，无标签的类别留空。最后一列通用名称可整列省略，仅在需要 base_name 时填写。

在本目录运行以下命令。默认只打印 JSON。确认预览后使用 --write **整体替换当前草稿的干员表**，未列出的干员不会保留。空表、重复、无效数据及已发布赛季均不会覆盖原表。

```sh
python3 parse.py 我的名单.csv
python3 parse.py 我的名单.csv --write
python3 validate.py --draft
```

## season-03 v2

- 142 名商店干员。levels 只含人数，count_target 区分普通同名去重与精锐状态，comparison 为至少或恰好，count_scope 指在场或包含整备区。stacks 的 every、at、first 分别表示每累积、达到、首次达到指定层数。description 来自本机盟约报告的效果摘要。
- transferable 仅指变形同构体可获得的标签。mechanics.json 记录调度中心等级从 1 起的等阶上限、部署位、装备和特殊单位。装备 examples 仅列已确认配对，不能靠名称推断全部映射。转职可获得本局禁用的盟约。
- 调和同时为多个核心各加一，转职目标还有自身标签贡献。普通盟约同名合并，各自转职的不同标签保留。同名精锐的绝技计数未确认，elite_same_name_stacks 保持 null。其他策略专属单位后续补充。
