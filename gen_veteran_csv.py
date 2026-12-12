# -*- coding: utf-8 -*-
"""生成 L8 老兵卡图 prompt（卡内美术口径 v4）：
- 保留现实国家原型(法国/美国/俄罗斯...)，豆包认得真实国家
- 删掉括号里的具体设定(巴黎/达索/竖蓝白红)、虚构国名(白迁)、稀有度词(顶级/L8/金光)
- 加「现代战争」
- 无真实国家原型的(沿用原设定/无黑相关/合成体) → 退化为纯兵种
"""
import csv

SRC = r"C:\Users\xiaob\Desktop\M4AE\M4_E_豆包L8提示词.csv"
DST = r"C:\Users\xiaob\Desktop\M4AE\M4_E_豆包L8提示词_老兵_v4.csv"

VET = ("战损斑驳的金属涂装，表面有烧焦焦痕与弹孔刮擦，"
       "四周迸溅明亮火花与飞舞火星，硝烟弥漫、历经战火洗礼，")

# 无真实国家原型的标记
NO_COUNTRY = ("合成体", "沿用原设定", "无黑相关")

# 无法从 prototype 推断真实国家的 → 人工补映射（按 country_id）
PROTO_FALLBACK = {
    "17": "德国",        # 大累国：德日轴心，取德国
    "19": "美国",        # 无黑人民：红色美国（美国主体）
    "23": "蒙古",        # 北末国：外蒙古/伪满洲，取蒙古
    "33": "巴哈马",       # 是哈马：巴哈马（用户确认）
}

def clean_country(proto, cid):
    c = proto.split("（")[0].strip()
    for tag in NO_COUNTRY:
        if tag in c:
            return PROTO_FALLBACK.get(cid, "")
    if "+" in c:
        return c.split("+")[0].strip()   # 多主体合成 → 取第一国
    if "/" in c:
        return c.split("/")[0].strip()  # 多主体并列表述 → 取第一国
    return c

rows = []
with open(SRC, encoding="utf-8-sig") as f:  # BOM 处理
    r = csv.DictReader(f)
    fields = r.fieldnames
    for row in r:
        cat = row["category_cn"]
        country = clean_country(row["prototype"], row["country_id"])
        if country:
            subject = f"现代战争背景下的{country}老兵{cat}"
        else:
            subject = f"现代战争背景下的老兵{cat}"
        prompt = (
            "军事卡牌插画，" + subject + "，" + VET +
            "写实军事风格，精细金属质感与涂装，卡牌游戏UI构图，居中特写，无文字，超清8k，暗色背景"
        )
        row["prompt"] = prompt
        rows.append(row)

with open(DST, "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)

print(f"写出: {DST}  ({len(rows)} 行)")
print("样例:")
for cid, proto, cat in [("28", "美国（无黑元/加州归墨）", "中型坦克"),
                         ("17", "德国+日本合成体（南美累洲/轴心元素）", "战斗机"),
                         ("19", "无黑相关（沿用原设定）", "防空炮"),
                         ("33", "沿用原设定（未提供新原型）", "步兵"),
                         ("23", "外蒙古/伪满洲国（无黑西北/常光）", "主战坦克")]:
    country = clean_country(proto, cid)
    subject = f"现代战争背景下的{country}老兵{cat}" if country else f"现代战争背景下的老兵{cat}"
    print(f"  [{cid}] {proto} -> {subject}")
