# -*- coding: utf-8 -*-
"""生成豆包 L8 金卡提示词 CSV（全部游戏国家 × 12 兵种）"""
import csv
import os

# 全部游戏国家（L8 卡作为可掉落内容存在于所有国家，不限于 T1）
# (id, 虚构名, 现实原型, 目录名)
COUNTRIES = [
    (13, "白迁共制共和国", "法国（巴黎/达索/竖蓝白红）", "baqian"),
    (14, "伊希维亚", "英国（伦敦/皇家空军/直布罗陀北岸）", "yixiweiya"),
    (16, "拿加共和国", "俄罗斯（莫斯克/横白蓝红）", "naga"),
    (18, "末国", "中国（末影城/赤石城/烛阴系统）", "moguo"),
    (21, "丹北王国", "阿尔及利亚/摩洛哥/利比亚（北非）", "danbei"),
    (28, "无黑共和国", "美国（无黑元/加州归墨）", "wuheigong"),
    (17, "大累国", "德国+日本合成体（南美累洲/轴心元素）", "dalei"),
    (22, "加大共和国", "加拿大（渥太华/无黑北部）", "jiada"),
    (24, "墨东哥共和国", "墨西哥（墨城/收复加州）", "modongge"),
    (32, "巴西", "巴西", "baxi"),
    (15, "葡萄牙", "葡萄牙（获直布罗陀全境）", "putaoya"),
    (33, "是哈马", "沿用原设定（未提供新原型）", "shihama"),
    (34, "意大利共和国", "意大利（被六国分区占领）", "yidali"),
    (35, "印度", "印度", "yindu"),
    (29, "埃及和冈比亚", "冈比亚+埃及（同盟国/获意冈占区/非联主席国）", "egypt_gambia"),
    (19, "无黑人民", "无黑相关（沿用原设定）", "wuhei_renmin"),
    (23, "北末国", "外蒙古/伪满洲国（无黑西北/常光）", "beimo"),
    (31, "南非联邦", "南非+博茨瓦纳+纳米比亚+津巴布韦+赞比亚+莫桑比克", "nanfei"),
    (25, "矿国", "中国（中立化/北津/CCTV/歼-50）", "kuangguo"),
    (26, "戴荷兰国", "荷兰（戴荷城/铁镀金郁金香勋章）", "daihelan"),
    (27, "卡塔赫纳", "哥伦比亚/累洲中立（停战谈判地）", "katahena"),
]

CATEGORIES = [
    ("infantry", "步兵"),
    ("light_tank", "轻型坦克"),
    ("medium_tank", "中型坦克"),
    ("heavy_tank", "重型坦克"),
    ("missile", "导弹"),
    ("submarine", "潜艇"),
    ("carrier", "航空母舰"),
    ("battleship", "战列舰"),
    ("aa_gun", "防空炮"),
    ("at_gun", "反坦克炮"),
    ("fighter", "战斗机"),
    ("bomber", "轰炸机"),
]

PROMPT_TMPL = (
    "军事卡牌插画，{prototype}风格的{cat_cn}，顶级装备L8传奇级，"
    "金光环绕，写实军事风格，精细金属质感与涂装，"
    "卡牌游戏UI构图，居中特写，无文字，超清8k，暗色背景"
)

OUT = r"C:\Users\xiaob\Desktop\M4_E_豆包L8提示词.csv"
# 共 21 国 × 12 兵种 = 252 条（已移除拿加T4，冈比亚合并埃及为埃及和冈比亚）
rows = []
for cid, cname, proto, cdir in COUNTRIES:
    for cat_id, cat_cn in CATEGORIES:
        prompt = PROMPT_TMPL.format(prototype=proto, cat_cn=cat_cn)
        fname = f"{cdir}/l8_{cat_id}_001.png"
        rows.append({
            "country_id": cid,
            "country_name": cname,
            "prototype": proto,
            "category": cat_id,
            "category_cn": cat_cn,
            "filename": fname,
            "prompt": prompt,
        })

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["country_id","country_name","prototype","category","category_cn","filename","prompt"])
    w.writeheader()
    w.writerows(rows)

print("OK rows=", len(rows))
