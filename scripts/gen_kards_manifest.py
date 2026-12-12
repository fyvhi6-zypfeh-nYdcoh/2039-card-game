# -*- coding: utf-8 -*-
"""
2039 KARDS 现代战争卡图 · 批量生成清单
数据源：C:/Users/xiaob/Desktop/M4AE/M4_E_豆包L8提示词_老兵_v4.csv（21 国 × 12 兵种 = 252 行，定稿口径）
输出：scripts/kards_manifest.json（每行一条 {id, country_id, cdir, category, prompt, raw_name}）
"""
import csv, json, os, sys

CSV_PATH = r"C:/Users/xiaob/Desktop/M4AE/M4_E_豆包L8提示词_老兵_v4.csv"
OUT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kards_manifest.json")

# ── 21 国风味（原型 → 视觉基调，源自卡牌总表 + 主站世界观）─────────────
COUNTRY_FLAVOR = {
    13: "西欧法兰西风格部队，数码迷彩与优雅金属线条，蓝白红徽记",
    14: "英伦风格部队，皇家海军深蓝涂装与多地形迷彩，白船锚徽记",
    15: "伊比利亚半岛风格部队，大西洋海岸色调，蓝白徽记",
    16: "北国严寒风格部队，雪地白绿迷彩与厚重棱角装甲，红星徽记",
    17: "轴心血统融合风格部队，精密机械感与铁灰涂装，几何徽记",
    18: "东方大国风格部队，赤红金纹徽记与数码迷彩",
    19: "工人共和国风格部队，工装与军装混合，镰锤纹样徽记",
    21: "北非沙漠风格部队，沙黄迷彩与烈日荒漠，柏柏尔纹样",
    22: "北美北方风格部队，极地雪原色调，枫叶徽记",
    23: "草原荒漠风格部队，戈壁黄沙与风蚀岩石",
    24: "中美高原风格部队，沙尘城镇与暖褐色调",
    25: "东方中立国风格部队，都市霓虹与钢铁丛林交织",
    26: "低地国家风格部队，运河圩田背景，橙色狮纹徽记",
    27: "南美热带风格部队，丛林绿与加勒比海岸",
    28: "北美超级大国风格部队，航母打击群血统与数码迷彩，星条徽记",
    29: "尼罗河风格部队，黄沙与河谷绿洲，金鹰徽记",
    31: "南部非洲风格部队，稀树草原金草色",
    32: "南美联邦风格部队，热带雨林迷彩",
    33: "加勒比海岛风格部队，碧海环礁与白色沙滩",
    34: "地中海风格部队，罗马古典浮雕元素与现代涂装混融",
    35: "南亚风格部队，季风尘土与彩色纹章",
}

# ── 12 兵种主体描述 ──────────────────────────────────────────────
CATEGORY_SUBJECT = {
    "infantry":    "三名现代机械化步兵小队在残破街巷中推进，多地形迷彩作战服、模块化头盔与先进步枪，装备磨损、脸上涂着泥污，背景是硝烟废墟",
    "light_tank":  "一辆轻型空运坦克高速机动中，细炮管、轻量化底盘，扬起烟尘",
    "medium_tank": "一辆主战坦克三分之侧面特写，复合装甲炮塔与120毫米滑膛炮，涂装斑驳剥落",
    "heavy_tank":  "一辆重型主战坦克正面特写，楔形复合装甲炮塔、大口径滑膛炮，炮管根部有烧焦焦痕与弹痕，履带沾满泥泞",
    "missile":     "机动式弹道导弹发射车，八轴重型越野底盘，竖起的一枚大型固体燃料导弹，金属筒体反光，地面被尾焰灼烧焦黑",
    "submarine":   "一艘战略核潜艇破水而出特写，黑色艇体与龟背发射井，海浪拍打艇身，水线锈迹",
    "carrier":     "核动力航空母舰，飞行甲板与舰岛高耸，甲板上排列着折叠机翼的舰载机，海浪拍打舰艏",
    "battleship":  "一艘导弹战列舰，前主炮与垂直发射系统阵列，舰体劈开海浪，舰桥凌厉",
    "aa_gun":      "机动近程防空系统，相控阵雷达与垂直发射单元，待发导弹尾翼泛着冷光",
    "at_gun":      "反坦克炮班组阵地，大口径线膛炮指向远方，伪装网与沙袋工事，炮管灼热",
    "fighter":     "一架隐身战斗机爬升穿云，无尾三角翼布局、锯齿状隐身涂层，机身编号已磨损掉漆",
    "bomber":      "一架飞翼布局战略轰炸机低空掠过，弹舱微开，机翼下有火烧焦痕",
}

TEMPLATE = ("{pid} KARDS卡牌美术风格写实军事插画，2039架空现代战争。{flavor}。{subject}。"
            "低饱和做旧色调，戏剧性侧光，硝烟与火星迸溅，战损烧焦痕迹与剥落涂装，"
            "身经百战老兵气质，写实油画质感，居中构图，竖幅肖像，无文字，无边框，无水印，超清细节")

CDIR_FIX = {  # v4 CSV filename 里的目录名即权威口径，这里仅做核对兜底
}

def main():
    rows = list(csv.DictReader(open(CSV_PATH, encoding="utf-8-sig")))
    assert len(rows) == 252, f"CSV 行数异常: {len(rows)}"
    seen = set()
    manifest = []
    for r in rows:
        cid = int(r["country_id"]); cat = r["category"]
        key = (cid, cat)
        assert key not in seen, f"重复: {key}"
        seen.add(key)
        # filename 形如 baqian/l8_infantry_001.png → 取目录名
        cdir = r["filename"].split("/")[0].strip()
        pid = f"{cdir}_{cat}"
        prompt = TEMPLATE.format(
            pid=pid,
            flavor=COUNTRY_FLAVOR[cid],
            subject=CATEGORY_SUBJECT[cat],
        )
        manifest.append({
            "id": pid,
            "country_id": cid,
            "country_name": r["country_name"],
            "cdir": cdir,
            "category": cat,
            "category_cn": r["category_cn"],
            "prompt": prompt,
            "raw_name": pid,
        })
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    print(f"OK manifest {len(manifest)} 条 → {OUT_PATH}")
    print("样例 prompt[0]:", manifest[0]["prompt"][:120])
    print("国家数:", len({m['country_id'] for m in manifest}), "| cdir:", sorted({m['cdir'] for m in manifest}))

if __name__ == "__main__":
    main()
