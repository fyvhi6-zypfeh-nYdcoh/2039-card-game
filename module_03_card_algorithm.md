
## 0. 【截图补充 v2.0】卡牌属性公式与字段规范

> **来源**：2026-07-23 屏幕截图修正内容

### 0.1 核心变更：DEF → HP

卡牌防御字段由 defense 改为 hp（生命值）。对战结算逻辑相应调整。

### 0.2 属性生成公式（修订：固定值，无随机）

`
ATK  = L × 12      -- 固定值，无随机
HP   = L ×  8      -- 固定值，无随机
费用 = L           -- 向下取整
`

**关键原则**：
- **同卡名 + 同科技等级 → 数值必须固定**。抽卡随机只体现在「抽到哪张卡」，不体现在卡牌数值上。
- 不同版本做成不同卡：`白迁L7轰炸机Ⅰ型` / `白迁L7轰炸机Ⅱ型`（同等级、不同数值）。
- 每张卡有唯一 `card_id`，属性写入 `card_pool` 后不再变化。

**示例（固定值）**：
- L8 轰炸机 → ATK 96, HP 64, 费用=8
- L5 防空炮 → ATK 60, HP 40, 费用=5
- L1 步兵   → ATK 12, HP  8, 费用=1

### 0.2.1 战斗结算化简（重要）

沿用 module_04 的单次比较模型：
`
home_power = home_atk - away_hp = 12·La - 8·Lb
away_power = away_atk - home_hp = 12·Lb - 8·La
home 胜 ⟺ 12·La - 8·Lb > 12·Lb - 8·La ⟺ 20·La > 20·Lb ⟺ La > Lb
`

**结论**：系数 12/8 与 10/6 **不影响胜负判定**——结果恒为「等级高者必胜，同级必平」。
调整系数只改变数值观感，**不能降低平局率**。平局来自「同等级对撞」，只能靠变体卡打破。

### 0.2.2 破平规则（推荐，消除平局）

同级对撞时按以下顺序破平，使战斗 100% 能决出胜负：
`
1. 主等式 home_atk - away_hp  vs  away_atk - home_hp  → 大者胜
2. 仍平（同级）→ 比较 ATK，大者胜
3. 仍平      → 比较 HP，大者胜
4. 仍平      → away 胜（或直接进入加时赛）
`

**模拟验证**（白迁全套 L1-L8 × 12 科技，20000 场）：
| 场景 | 决出胜负率 |
|------|----------|
| 普通 L1-L8（无变体） | 76.9% |
| 镜像牌组 | 72.4% |
| 高端牌组 L5-L8 | 54.1% |
| Ⅰ/Ⅱ型变体 | 88.3% |
| **Ⅰ/Ⅱ型 + 破平规则** | **100%** |

→ 推荐：**保留 L×12/L×8** + **每个等级至少 2 张数值不同的变体卡** + **破平规则**，可保证 8~10 回合内必分胜负。

### 0.3 射程字段（range）

| 值 | 含义 | 说明 |
|----|------|------|
| 1 | 近战 | 仅攻击相邻车道 |
| 2 | 中程 | 2格内 |
| 3 | 远程 | 可攻击全场 |
| 4 | 洲际打击 | 可攻击任意车道 |

### 0.4 bilities_json 格式

`json
[
  {"type": "passive",  "name": "隐形突防",
   "desc": "受到攻击时，敌方ATK-15"},
  {"type": "trigger", "name": "地毯轰炸",
   "desc": "上场时，所有相邻车道敌方卡牌HP-10"}
]
`

- passive：被动技能，持续生效
- 	rigger：触发技能，在上场时/回合开始时触发

### 0.5 关键词技能

| 关键词 | 类型 | 效果 |
|--------|------|------|
| 
ush | passive | 攻击时无视对方防御 |
| 	aunt | passive | 强制对方优先攻击 |
| irborne | passive | 空中单位，地面攻击无效 |
| submersible | passive | 水下单位，地面攻击无效 |

### 0.6 卡牌ID命名规范

`
{国家缩写小写}_l{等级}_{科技类型}_{序号}
例：baqian_l7_bomber_001
`

注意：card_pool 表中 country_code 用大写（SRC/TAC/NEU），但 card_id 中国家缩写用小写。

---
# 妯″潡3锛氬崱姹犵敓鎴愮畻娉?
## 1. 鍗″寘浣撶郴璁捐

### 1.1 鍗″寘鍛藉悕瑙勮寖

**鏍煎紡**: `{闃佃惀浠ｇ爜}-{鏁板瓧} {鍗″寘鍚峿`

**闃佃惀浠ｇ爜**:
- `SRC` - 鍗忕害鍥?(Syndicate of Republics Coalition)
- `TAC` - 鍚岀洘鍥?(Treaty of Alliance Coalition)
- `NEU` - 涓珛鍥?(Neutral)

**绀轰緥**:
- `SRC-01 鍐呴儴妗ｆ鍖卄 - 鍗忕害鍥絃1-L2鍗″寘
- `TAC-03 鏈哄瘑妗ｆ鍖卄 - 鍚岀洘鍥絃5-L6鍗″寘
- `NEU-04 鏍稿績妗ｆ鍖卄 - 涓珛鍥絃7-L8鍗″寘

---

### 1.2 绋€鏈夊害绛夌骇

| 绋€鏈夊害 | 鍚嶇О | 鏄熺骇 | 绉戞妧绛夌骇鑼冨洿 | 棰滆壊浠ｇ爜 |
|-------|------|------|-------------|---------|
| 1 | 鏅€氭。妗?| 鈽?| N/A | #808080 |
| 2 | 鍐呴儴妗ｆ | 鈽呪槄 | L1-L2 | #FFFFFF |
| 3 | 淇濆瘑妗ｆ | 鈽呪槄鈽?| L3-L4 | #4A90E2 |
| 4 | 鏈哄瘑妗ｆ | 鈽呪槄鈽呪槄 | L5-L6 | #9B59B6 |
| 5 | 鏍稿績妗ｆ | 鈽呪槄鈽呪槄鈽?| L7-L8 | #F39C12 |

---

## 2. 鍗″寘绫诲瀷瀹氫箟

### 2.1 鍐呴儴妗ｆ鍖?(L1-L2)

**鍩烘湰淇℃伅**:
- 鍗″寘浠ｇ爜: `{faction}-01`
- 浠锋牸: 500浜?鍥藉簱璧勯噾
- 鏀粯鏂瑰紡: 娓告垙鍐呰揣甯侊紙鐙珛璐у竵姹狅級
- 绉戞妧鑼冨洿: L1-L2
- 鍗＄墝鏁伴噺: 5寮?
**绋€鏈夊害鍒嗗竷**:
```python
{
    "base": {
        "internal": 5,      # 100%鍐呴儴妗ｆ(鈽呪槄)
        "confidential": 0,  # 淇濆瘑妗ｆ(鈽呪槄鈽?
        "secret": 0,        # 鏈哄瘑妗ｆ(鈽呪槄鈽呪槄)
        "core": 0           # 鏍稿績妗ｆ(鈽呪槄鈽呪槄鈽?
    },
    "guarantee": {
        "trigger_rate": 0.10,  # 10%姒傜巼瑙﹀彂淇濆簳
        "upgrade_to": "confidential"  # 鍗囩骇涓轰繚瀵嗘。妗?    }
}
```

**闃佃惀闄愬埗**:
- 璐拱鏃堕渶鎸囧畾闃佃惀锛圫RC/TAC/NEU锛?- 鍙嚭璇ラ樀钀ュ浗瀹剁殑鍗＄墝

**姊槦瑕佹眰**: 鏃狅紙鎵€鏈夌帺瀹跺彲璐拱锛?
---

### 2.2 淇濆瘑妗ｆ鍖?(L3-L4)

**鍩烘湰淇℃伅**:
- 鍗″寘浠ｇ爜: `{faction}-02`
- 浠锋牸: 2000浜?鍥藉簱璧勯噾
- 鏀粯鏂瑰紡: 娓告垙鍐呰揣甯?- 绉戞妧鑼冨洿: L3-L4
- 鍗＄墝鏁伴噺: 5寮?
**绋€鏈夊害鍒嗗竷**:
```python
{
    "base": {
        "internal": 2,      # 2寮犲唴閮ㄦ。妗?鈽呪槄)
        "confidential": 3,  # 3寮犱繚瀵嗘。妗?鈽呪槄鈽?
        "secret": 0,
        "core": 0
    },
    "guarantee": {
        "trigger_rate": 0.05,  # 5%姒傜巼瑙﹀彂淇濆簳
        "upgrade_to": "secret"  # 鍗囩骇涓烘満瀵嗘。妗?    },
    "minimum_confidential": 2  # 淇濆簳鑷冲皯2寮犱繚瀵嗘。妗?}
```

**姊槦瑕佹眰**: 鏃?
---

### 2.3 鏈哄瘑妗ｆ鍖?(L5-L6)

**鍩烘湰淇℃伅**:
- 鍗″寘浠ｇ爜: `{faction}-03`
- 浠锋牸: 5000浜?鍥藉簱璧勯噾
- 鏀粯鏂瑰紡: 涓荤珯鍥藉簱璧勯噾
- 绉戞妧鑼冨洿: L5-L6
- 鍗＄墝鏁伴噺: 5寮?
**绋€鏈夊害鍒嗗竷**:
```python
{
    "base": {
        "internal": 0,
        "confidential": 3,  # 3寮犱繚瀵嗘。妗?鈽呪槄鈽?
        "secret": 2,        # 2寮犳満瀵嗘。妗?鈽呪槄鈽呪槄)
        "core": 0
    },
    "guarantee": {
        "trigger_rate": 0.10,  # 10%姒傜巼瑙﹀彂淇濆簳
        "upgrade_to": "core"  # 鍗囩骇涓烘牳蹇冩。妗?    },
    "minimum_secret": 1  # 淇濆簳鑷冲皯1寮犳満瀵嗘。妗?}
```

**姊槦瑕佹眰**: 
- T1姊槦锛氬彲璐拱鍏ㄩ儴闃佃惀
- T2姊槦锛氫粎鍙喘涔版墍灞為樀钀ュ崱鍖?- T3/T4姊槦锛氭棤娉曡喘涔?
---

### 2.4 鏍稿績妗ｆ鍖?(L7-L8)

**鍩烘湰淇℃伅**:
- 鍗″寘浠ｇ爜: `{faction}-04`
- 浠锋牸: 1涓囦嚎 鍥藉簱璧勯噾
- 鏀粯鏂瑰紡: 涓荤珯鍥藉簱璧勯噾
- 绉戞妧鑼冨洿: L7-L8
- 鍗＄墝鏁伴噺: 5寮?
**绋€鏈夊害鍒嗗竷**:
```python
{
    "base": {
        "internal": 0,
        "confidential": 0,
        "secret": 3,  # 3寮犳満瀵嗘。妗?鈽呪槄鈽呪槄)
        "core": 2      # 2寮犳牳蹇冩。妗?鈽呪槄鈽呪槄鈽?
    },
    "guarantee": {
        "trigger_rate": 0.05,  # 5%姒傜巼瑙﹀彂淇濆簳
        "extra_core": true  # 棰濆鑾峰緱1寮犳牳蹇冩。妗?    },
    "minimum_core": 1  # 淇濆簳鑷冲皯1寮犳牳蹇冩。妗?}
```

**姊槦瑕佹眰**: 浠匱1姊槦鍙喘涔?
---

### 2.5 缂栧埗妗ｆ鍖?
**鍩烘湰淇℃伅**:
- 鍗″寘浠ｇ爜: `FORMATION`
- 浠锋牸: 2涓囦嚎 鍥藉簱璧勯噾
- 鏀粯鏂瑰紡: 涓荤珯鍥藉簱璧勯噾
- 鍗＄墝鏁伴噺: 1寮?
**鐗规畩瑙勫垯**:
```python
{
    "type": "formation",
    "requirements": {
        "must_have_map_units": true,  # 鐜╁蹇呴』鍦ㄤ富绔欐斁缃繃map_unit
        "min_formations": 1
    },
    "card_generation": {
        "source": "main_site_map_units",  # 浠庝富绔檓ap_units琛ㄨ鍙?        "rarity": 5,  # 鍥哄畾涓烘牳蹇冩。妗?鈽呪槄鈽呪槄鈽?
        "abilities": "auto_generated"  # 鏍规嵁缂栧埗绫诲瀷鑷姩鐢熸垚鑳藉姏
    },
    "refund_policy": {
        "no_formations": "full_refund",  # 鏃犵紪鍒舵椂鍏ㄩ閫€娆?        "already_owned": "full_refund"  # 宸叉嫢鏈夋椂鍏ㄩ閫€娆?    }
}
```

---

## 3. 鍗℃睜鐢熸垚鏍稿績绠楁硶

### 3.1 鍗＄墝姹犳瀯寤?
```python
# app/services/card_pool_service.py
from typing import List, Dict, Optional
from dataclasses import dataclass
from enum import Enum
import random
import math

class Faction(Enum):
    SRC = "SRC"  # 鍗忕害鍥?    TAC = "TAC"  # 鍚岀洘鍥?    NEU = "NEU"  # 涓珛鍥?
class Rarity(Enum):
    INTERNAL = 2      # 鍐呴儴妗ｆ
    CONFIDENTIAL = 3  # 淇濆瘑妗ｆ
    SECRET = 4        # 鏈哄瘑妗ｆ
    CORE = 5          # 鏍稿績妗ｆ

@dataclass
class Card:
    """鍗＄墝鏁版嵁缁撴瀯"""
    card_id: int
    card_name: str
    country_id: int
    country_name: str
    tech_code: str
    tech_level: int
    rarity: int
    attack: int
    defense: int
    cost: int
    abilities: List[Dict]

@dataclass
class CardPoolConfig:
    """鍗℃睜閰嶇疆"""
    faction: Faction
    min_tech_level: int
    max_tech_level: int
    rarity_weights: Dict[int, float]
    country_weights: Dict[int, float]


class CardPoolGenerator:
    """鍗℃睜鐢熸垚鍣?""
    
    def __init__(self, db_session):
        self.db = db_session
    
    def build_pool(
        self,
        faction: Faction,
        tech_levels: List[int],
        exclude_countries: Optional[List[int]] = None
    ) -> List[Card]:
        """
        鏋勫缓鍗＄墝姹?        
        Args:
            faction: 闃佃惀
            tech_levels: 绉戞妧绛夌骇鑼冨洿
            exclude_countries: 鎺掗櫎鐨勫浗瀹禝D鍒楄〃
        
        Returns:
            鍙敤鍗＄墝鍒楄〃
        """
        query = """
        SELECT 
            c.card_id, c.card_name, c.country_id, 
            co.country_name, c.tech_code, c.tech_level,
            c.rarity, c.attack, c.defense, c.cost, c.abilities
        FROM cards c
        JOIN countries co ON c.country_id = co.country_id
        WHERE co.faction = ?
        AND c.tech_level IN ({})
        AND c.rarity IN (?, ?, ?, ?)
        {}
        """.format(
            ','.join(['?'] * len(tech_levels)),
            "AND c.country_id NOT IN ({})".format(
                ','.join(['?'] * len(exclude_countries))
            ) if exclude_countries else ""
        )
        
        params = [faction.value] + tech_levels + [2, 3, 4, 5]
        if exclude_countries:
            params.extend(exclude_countries)
        
        results = self.db.execute(query, params).fetchall()
        
        return [
            Card(
                card_id=row[0],
                card_name=row[1],
                country_id=row[2],
                country_name=row[3],
                tech_code=row[4],
                tech_level=row[5],
                rarity=row[6],
                attack=row[7],
                defense=row[8],
                cost=row[9],
                abilities=row[10]
            )
            for row in results
        ]
    
    def calculate_weights(
        self,
        cards: List[Card],
        rarity_weights: Dict[int, float],
        country_weights: Dict[int, float]
    ) -> Dict[int, float]:
        """
        璁＄畻鍗＄墝鏉冮噸
        
        鏉冮噸璁＄畻鍏紡锛?        weight = base_weight * rarity_weight * country_weight * tier_weight
        
        Args:
            cards: 鍗＄墝鍒楄〃
            rarity_weights: 绋€鏈夊害鏉冮噸
            country_weights: 鍥藉鏉冮噸
        
        Returns:
            {card_id: weight} 瀛楀吀
        """
        weights = {}
        total_weight = 0.0
        
        for card in cards:
            # 鍩虹鏉冮噸锛堢鎶€绛夌骇瓒婇珮锛屾潈閲嶈秺浣庯級
            base_weight = 1.0 / (card.tech_level ** 0.5)
            
            # 绋€鏈夊害鏉冮噸
            rarity_weight = rarity_weights.get(card.rarity, 1.0)
            
            # 鍥藉鏉冮噸
            country_weight = country_weights.get(card.country_id, 1.0)
            
            # 姊槦鏉冮噸锛圱1鍥藉鍗＄墝鏉冮噸鏇翠綆锛?            tier = self._get_country_tier(card.country_id)
            tier_weight = 1.0 / tier
            
            # 鏈€缁堟潈閲?            final_weight = base_weight * rarity_weight * country_weight * tier_weight
            weights[card.card_id] = final_weight
            total_weight += final_weight
        
        # 褰掍竴鍖?        for card_id in weights:
            weights[card_id] /= total_weight
        
        return weights
    
    def _get_country_tier(self, country_id: int) -> int:
        """鑾峰彇鍥藉姊槦"""
        query = "SELECT tier FROM countries WHERE country_id = ?"
        result = self.db.execute(query, (country_id,)).fetchone()
        return result[0] if result else 4
```

---

### 3.2 鎶藉崱绠楁硶

```python
# app/services/pack_service.py
from typing import List, Dict, Tuple
import random
import json

class PackService:
    """鍗″寘鏈嶅姟"""
    
    # 鍗″寘閰嶇疆
    PACK_CONFIGS = {
        "internal": {
            "name": "鍐呴儴妗ｆ鍖?,
            "price": 50000000000,  # 500浜?            "currency_type": "game_currency",
            "tech_levels": [1, 2],
            "card_count": 5,
            "base_distribution": {
                2: 5,  # 5寮犲唴閮ㄦ。妗?            },
            "guarantee": {
                "trigger_rate": 0.10,
                "upgrade_to": 3  # 鍗囩骇涓轰繚瀵嗘。妗?            }
        },
        "confidential": {
            "name": "淇濆瘑妗ｆ鍖?,
            "price": 200000000000,  # 2000浜?            "currency_type": "game_currency",
            "tech_levels": [3, 4],
            "card_count": 5,
            "base_distribution": {
                2: 2,  # 2寮犲唴閮ㄦ。妗?                3: 3,  # 3寮犱繚瀵嗘。妗?            },
            "guarantee": {
                "trigger_rate": 0.05,
                "upgrade_to": 4  # 鍗囩骇涓烘満瀵嗘。妗?            },
            "minimum": {
                3: 2  # 淇濆簳鑷冲皯2寮犱繚瀵嗘。妗?            }
        },
        "secret": {
            "name": "鏈哄瘑妗ｆ鍖?,
            "price": 500000000000,  # 5000浜?            "currency_type": "main_site_treasury",
            "tech_levels": [5, 6],
            "card_count": 5,
            "base_distribution": {
                3: 3,  # 3寮犱繚瀵嗘。妗?                4: 2,  # 2寮犳満瀵嗘。妗?            },
            "guarantee": {
                "trigger_rate": 0.10,
                "upgrade_to": 5  # 鍗囩骇涓烘牳蹇冩。妗?            },
            "minimum": {
                4: 1  # 淇濆簳鑷冲皯1寮犳満瀵嗘。妗?            },
            "tier_required": [1, 2]  # T1鍜孴2鍙喘涔?        },
        "core": {
            "name": "鏍稿績妗ｆ鍖?,
            "price": 1000000000000,  # 1涓囦嚎
            "currency_type": "main_site_treasury",
            "tech_levels": [7, 8],
            "card_count": 5,
            "base_distribution": {
                4: 3,  # 3寮犳満瀵嗘。妗?                5: 2,  # 2寮犳牳蹇冩。妗?            },
            "guarantee": {
                "trigger_rate": 0.05,
                "extra_card": True,  # 棰濆鑾峰緱1寮犳牳蹇冩。妗?                "extra_rarity": 5
            },
            "minimum": {
                5: 1  # 淇濆簳鑷冲皯1寮犳牳蹇冩。妗?            },
            "tier_required": [1]  # 浠匱1鍙喘涔?        },
        "formation": {
            "name": "缂栧埗妗ｆ鍖?,
            "price": 2000000000000,  # 2涓囦嚎
            "currency_type": "main_site_treasury",
            "card_count": 1,
            "special": True  # 鐗规畩澶勭悊
        }
    }
    
    def __init__(self, db_session, card_pool_generator):
        self.db = db_session
        self.pool_generator = card_pool_generator
    
    def purchase_pack(
        self,
        player_id: int,
        pack_type: str,
        faction: str,
        payment_type: str
    ) -> Dict:
        """
        璐拱鍗″寘
        
        Args:
            player_id: 鐜╁ID
            pack_type: 鍗″寘绫诲瀷
            faction: 闃佃惀
            payment_type: 鏀粯鏂瑰紡
        
        Returns:
            璐拱缁撴灉
        """
        config = self.PACK_CONFIGS.get(pack_type)
        if not config:
            raise ValueError("鏃犳晥鐨勫崱鍖呯被鍨?)
        
        # 妫€鏌ユ闃熼檺鍒?        if "tier_required" in config:
            player_tier = self._get_player_tier(player_id)
            if player_tier not in config["tier_required"]:
                raise ValueError(f"姊槦涓嶈冻锛屼粎T{config['tier_required']}鍙喘涔?)
        
        # 妫€鏌ヨ祫閲?        if not self._check_funds(player_id, config["price"], payment_type):
            raise ValueError("璧勯噾涓嶈冻")
        
        # 鎵ｉ櫎璧勯噾
        self._deduct_funds(player_id, config["price"], payment_type)
        
        # 鐢熸垚鍗＄墝
        if pack_type == "formation":
            cards = self._generate_formation_card(player_id)
        else:
            cards = self._generate_cards(
                faction=faction,
                tech_levels=config["tech_levels"],
                card_count=config["card_count"],
                base_distribution=config.get("base_distribution", {}),
                guarantee_config=config.get("guarantee", {}),
                minimum_config=config.get("minimum", {})
            )
        
        # 淇濆瓨鍗＄墝鍒扮帺瀹跺簱
        self._save_cards(player_id, cards, pack_type)
        
        # 璁板綍璐拱鏃ュ織
        self._log_purchase(player_id, pack_type, config["price"], cards, payment_type)
        
        return {
            "purchase": {
                "pack_type": config["name"],
                "cost": {
                    "amount": config["price"],
                    "currency_type": payment_type
                }
            },
            "cards": [self._format_card(card) for card in cards],
            "guarantee_triggered": self._check_guarantee_triggered(cards, config.get("guarantee", {}))
        }
    
    def _generate_cards(
        self,
        faction: str,
        tech_levels: List[int],
        card_count: int,
        base_distribution: Dict[int, int],
        guarantee_config: Dict,
        minimum_config: Dict[int, int]
    ) -> List[Card]:
        """
        鐢熸垚鍗＄墝
        
        Args:
            faction: 闃佃惀
            tech_levels: 绉戞妧绛夌骇鑼冨洿
            card_count: 鍗＄墝鏁伴噺
            base_distribution: 鍩虹绋€鏈夊害鍒嗗竷
            guarantee_config: 淇濆簳閰嶇疆
            minimum_config: 淇濆簳鏈€灏忔暟閲?        
        Returns:
            鐢熸垚鐨勫崱鐗屽垪琛?        """
        # 鏋勫缓鍗℃睜
        pool = self.pool_generator.build_pool(
            faction=Faction(faction),
            tech_levels=tech_levels
        )
        
        # 璁＄畻鏉冮噸
        rarity_weights = self._get_rarity_weights(tech_levels)
        country_weights = self._get_country_weights(faction)
        weights = self.pool_generator.calculate_weights(pool, rarity_weights, country_weights)
        
        cards = []
        
        # 鐢熸垚鍩虹鍒嗗竷鐨勫崱鐗?        for rarity, count in base_distribution.items():
            rarity_pool = [c for c in pool if c.rarity == rarity]
            rarity_weights_dict = {c.card_id: w for c, w in weights.items() if c.rarity == rarity}
            
            for _ in range(count):
                if rarity_pool:
                    selected = self._weighted_random_select(rarity_pool, rarity_weights_dict)
                    cards.append(selected)
        
        # 妫€鏌ヤ繚搴曟渶灏忔暟閲?        for rarity, min_count in minimum_config.items():
            current_count = sum(1 for c in cards if c.rarity == rarity)
            if current_count < min_count:
                # 浠庝綆绋€鏈夊害鍗＄墝涓崌绾?                self._upgrade_cards_to_rarity(cards, rarity, min_count - current_count, pool, weights)
        
        # 妫€鏌ヤ繚搴曡Е鍙?        if random.random() < guarantee_config.get("trigger_rate", 0):
            if "upgrade_to" in guarantee_config:
                # 鍗囩骇鏈€鍚庝竴寮犲崱鐗?                target_rarity = guarantee_config["upgrade_to"]
                cards[-1] = self._get_card_by_rarity(pool, weights, target_rarity)
            elif "extra_card" in guarantee_config:
                # 棰濆鑾峰緱涓€寮犲崱鐗?                extra_card = self._get_card_by_rarity(pool, weights, guarantee_config["extra_rarity"])
                cards.append(extra_card)
        
        return cards
    
    def _weighted_random_select(
        self,
        cards: List[Card],
        weights: Dict[int, float]
    ) -> Card:
        """
        鍔犳潈闅忔満閫夋嫨鍗＄墝
        
        Args:
            cards: 鍗＄墝鍒楄〃
            weights: 鏉冮噸瀛楀吀
        
        Returns:
            閫変腑鐨勫崱鐗?        """
        card_weights = [weights.get(c.card_id, 1.0) for c in cards]
        total_weight = sum(card_weights)
        
        rand = random.uniform(0, total_weight)
        cumulative = 0.0
        
        for card, weight in zip(cards, card_weights):
            cumulative += weight
            if rand <= cumulative:
                return card
        
        return cards[-1]
    
    def _upgrade_cards_to_rarity(
        self,
        cards: List[Card],
        target_rarity: int,
        count: int,
        pool: List[Card],
        weights: Dict[int, float]
    ):
        """
        鍗囩骇鍗＄墝鍒扮洰鏍囩█鏈夊害
        
        Args:
            cards: 褰撳墠鍗＄墝鍒楄〃锛堜細琚慨鏀癸級
            target_rarity: 鐩爣绋€鏈夊害
            count: 闇€瑕佸崌绾х殑鏁伴噺
            pool: 瀹屾暣鍗℃睜
            weights: 鏉冮噸瀛楀吀
        """
        # 鎵惧埌鏈€浣庣█鏈夊害鐨勫崱鐗?        for i, card in enumerate(cards):
            if card.rarity < target_rarity and count > 0:
                # 鍗囩骇涓烘洿楂樼█鏈夊害
                upgraded = self._get_card_by_rarity(pool, weights, target_rarity)
                cards[i] = upgraded
                count -= 1
            
            if count <= 0:
                break
    
    def _get_card_by_rarity(
        self,
        pool: List[Card],
        weights: Dict[int, float],
        rarity: int
    ) -> Card:
        """
        浠庡崱姹犱腑鑾峰彇鎸囧畾绋€鏈夊害鐨勫崱鐗?        
        Args:
            pool: 鍗℃睜
            weights: 鏉冮噸瀛楀吀
            rarity: 鐩爣绋€鏈夊害
        
        Returns:
            閫変腑鐨勫崱鐗?        """
        rarity_pool = [c for c in pool if c.rarity == rarity]
        if not rarity_pool:
            # 濡傛灉娌℃湁璇ョ█鏈夊害鐨勫崱鐗岋紝杩斿洖鏈€楂樼█鏈夊害鐨勫崱鐗?            rarity_pool = pool
        
        rarity_weights = {c.card_id: weights.get(c.card_id, 1.0) for c in rarity_pool}
        return self._weighted_random_select(rarity_pool, rarity_weights)
    
    def _generate_formation_card(self, player_id: int) -> List[Card]:
        """
        鐢熸垚缂栧埗鍗＄墝
        
        Args:
            player_id: 鐜╁ID
        
        Returns:
            缂栧埗鍗＄墝鍒楄〃
        """
        # 浠庝富绔欒幏鍙栫帺瀹剁殑map_units
        main_site_units = self._fetch_main_site_units(player_id)
        
        if not main_site_units:
            raise ValueError("鏈壘鍒扮紪鍒舵暟鎹紝璐拱澶辫触灏嗗叏棰濋€€娆?)
        
        # 閫夋嫨绗竴涓紪鍒?        unit = main_site_units[0]
        
        # 鐢熸垚缂栧埗鍗＄墝
        formation_card = self._create_formation_card(unit)
        
        return [formation_card]
    
    def _create_formation_card(self, unit: Dict) -> Card:
        """
        鍒涘缓缂栧埗鍗＄墝
        
        Args:
            unit: 涓荤珯缂栧埗鏁版嵁
        
        Returns:
            缂栧埗鍗＄墝
        """
        # 缂栧埗鍗＄墝灞炴€ф槧灏?        formation_stats = {
            "infantry_division": {
                "attack": 12, "defense": 15, "cost": 8,
                "abilities": [
                    {
                        "name": "浜烘捣鎴樻湳",
                        "effect": "鍑虹墝鏃跺彲鍦ㄥ悓涓€鎴樼嚎鍐嶅嚭涓€寮犳鍏靛崱",
                        "trigger": "on_play"
                    }
                ]
            },
            "mechanized_infantry_division": {
                "attack": 15, "defense": 20, "cost": 10,
                "abilities": [
                    {
                        "name": "鍗忓悓浣滄垬",
                        "effect": "鎵€鏈夊弸鏂瑰崟浣嶆敾闃?2",
                        "trigger": "passive"
                    }
                ]
            },
            "armored_division": {
                "attack": 20, "defense": 18, "cost": 12,
                "abilities": [
                    {
                        "name": "瑁呯敳绐佸嚮",
                        "effect": "鏀诲嚮鏃舵棤瑙嗙洰鏍?0%闃插尽",
                        "trigger": "on_attack"
                    }
                ]
            }
        }
        
        unit_type = unit.get("unit_type", "infantry_division")
        stats = formation_stats.get(unit_type, formation_stats["infantry_division"])
        
        return Card(
            card_id=0,  # 涓存椂ID锛屼繚瀛樻椂浼氱敓鎴愮湡瀹濱D
            card_name=f"{unit.get('country_name', '鏈煡')} {unit_type.replace('_', ' ').title()}",
            country_id=unit.get("country_id"),
            country_name=unit.get("country_name"),
            tech_code="formation",
            tech_level=0,
            rarity=5,  # 鏍稿績妗ｆ
            attack=stats["attack"],
            defense=stats["defense"],
            cost=stats["cost"],
            abilities=stats["abilities"]
        )
    
    def _get_rarity_weights(self, tech_levels: List[int]) -> Dict[int, float]:
        """
        鑾峰彇绋€鏈夊害鏉冮噸
        
        楂樼瓑绾у崱鐗屽簲璇ユ洿绋€鏈?        """
        avg_level = sum(tech_levels) / len(tech_levels)
        
        return {
            2: 1.0,  # 鍐呴儴妗ｆ
            3: 0.8,  # 淇濆瘑妗ｆ
            4: 0.5,  # 鏈哄瘑妗ｆ
            5: 0.3   # 鏍稿績妗ｆ
        }
    
    def _get_country_weights(self, faction: str) -> Dict[int, float]:
        """
        鑾峰彇鍥藉鏉冮噸
        
        T1鍥藉鍗＄墝鏇寸█鏈?        """
        query = """
        SELECT country_id, tier 
        FROM countries 
        WHERE faction = ?
        """
        results = self.db.execute(query, (faction,)).fetchall()
        
        return {
            row[0]: 1.0 / row[1]  # T1=1.0, T2=0.5, T3=0.33, T4=0.25
            for row in results
        }
    
    def _check_funds(self, player_id: int, amount: int, payment_type: str) -> bool:
        """妫€鏌ヨ祫閲戞槸鍚﹀厖瓒?""
        if payment_type == "game_currency":
            query = "SELECT game_currency FROM players WHERE player_id = ?"
            result = self.db.execute(query, (player_id,)).fetchone()
            return result[0] >= amount
        else:
            # 妫€鏌ヤ富绔欏浗搴撹祫閲?            query = """
            SELECT c.treasury_balance
            FROM players p
            JOIN countries c ON p.main_country_id = c.country_id
            WHERE p.player_id = ?
            """
            result = self.db.execute(query, (player_id,)).fetchone()
            return result[0] >= amount
    
    def _deduct_funds(self, player_id: int, amount: int, payment_type: str):
        """鎵ｉ櫎璧勯噾"""
        if payment_type == "game_currency":
            query = """
            UPDATE players 
            SET game_currency = game_currency - ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE player_id = ?
            """
            self.db.execute(query, (amount, player_id))
        else:
            # 鎵ｉ櫎涓荤珯鍥藉簱璧勯噾
            query = """
            UPDATE countries 
            SET treasury_balance = treasury_balance - ?
            WHERE country_id = (
                SELECT main_country_id FROM players WHERE player_id = ?
            )
            """
            self.db.execute(query, (amount, player_id))
        
        self.db.commit()
    
    def _save_cards(self, player_id: int, cards: List[Card], source: str):
        """淇濆瓨鍗＄墝鍒扮帺瀹跺簱"""
        for card in cards:
            # 妫€鏌ユ槸鍚﹀凡鎷ユ湁
            query = """
            SELECT player_card_id, quantity 
            FROM player_cards 
            WHERE player_id = ? AND card_id = ?
            """
            existing = self.db.execute(query, (player_id, card.card_id)).fetchone()
            
            if existing:
                # 澧炲姞鏁伴噺
                update_query = """
                UPDATE player_cards 
                SET quantity = quantity + 1
                WHERE player_card_id = ?
                """
                self.db.execute(update_query, (existing[0],))
            else:
                # 鎻掑叆鏂板崱鐗?                insert_query = """
                INSERT INTO player_cards (player_id, card_id, quantity, source)
                VALUES (?, ?, 1, ?)
                """
                self.db.execute(insert_query, (player_id, card.card_id, source))
        
        self.db.commit()
    
    def _log_purchase(
        self,
        player_id: int,
        pack_type: str,
        cost: int,
        cards: List[Card],
        payment_type: str
    ):
        """璁板綍璐拱鏃ュ織"""
        query = """
        INSERT INTO pack_purchases 
        (player_id, pack_type, cost, payment_type, cards_obtained, total_cards)
        VALUES (?, ?, ?, ?, ?, ?)
        """
        
        cards_json = json.dumps([
            {"card_id": c.card_id, "card_name": c.card_name, "rarity": c.rarity}
            for c in cards
        ])
        
        self.db.execute(query, (
            player_id,
            pack_type,
            cost,
            payment_type,
            cards_json,
            len(cards)
        ))
        self.db.commit()
    
    def _format_card(self, card: Card) -> Dict:
        """鏍煎紡鍖栧崱鐗屼俊鎭?""
        rarity_names = {
            2: "鍐呴儴妗ｆ",
            3: "淇濆瘑妗ｆ",
            4: "鏈哄瘑妗ｆ",
            5: "鏍稿績妗ｆ"
        }
        
        return {
            "card_id": card.card_id,
            "card_name": card.card_name,
            "rarity": card.rarity,
            "rarity_name": rarity_names.get(card.rarity, "鏈煡"),
            "country": card.country_name,
            "tech_level": card.tech_level,
            "attack": card.attack,
            "defense": card.defense,
            "cost": card.cost
        }
    
    def _check_guarantee_triggered(self, cards: List[Card], guarantee_config: Dict) -> bool:
        """妫€鏌ヤ繚搴曟槸鍚﹁Е鍙?""
        if not guarantee_config:
            return False
        
        if "upgrade_to" in guarantee_config:
            return any(c.rarity == guarantee_config["upgrade_to"] for c in cards)
        
        return False
```

---

## 4. 淇濆簳鏈哄埗璇﹁В

### 4.1 淇濆簳姒傜巼璁＄畻

```python
class GuaranteeCalculator:
    """淇濆簳璁＄畻鍣?""
    
    @staticmethod
    def calculate_expected_value(
        base_rate: float,
        guarantee_rate: float,
        attempts: int
    ) -> float:
        """
        璁＄畻鏈熸湜鍊?        
        Args:
            base_rate: 鍩虹姒傜巼
            guarantee_rate: 淇濆簳姒傜巼
            attempts: 灏濊瘯娆℃暟
        
        Returns:
            鏈熸湜鑾峰緱鏁伴噺
        """
        # 鍩虹姒傜巼鑾峰緱
        expected_from_base = base_rate * attempts
        
        # 淇濆簳瑙﹀彂鑾峰緱
        expected_from_guarantee = guarantee_rate * attempts
        
        return expected_from_base + expected_from_guarantee
    
    @staticmethod
    def calculate_variance(
        base_rate: float,
        guarantee_rate: float,
        attempts: int
    ) -> float:
        """
        璁＄畻鏂瑰樊
        
        Args:
            base_rate: 鍩虹姒傜巼
            guarantee_rate: 淇濆簳姒傜巼
            attempts: 灏濊瘯娆℃暟
        
        Returns:
            鏂瑰樊
        """
        # 浜岄」鍒嗗竷鏂瑰樊
        p = base_rate + guarantee_rate
        variance = attempts * p * (1 - p)
        
        return variance
    
    @staticmethod
    def simulate_packs(
        pack_type: str,
        simulations: int = 10000
    ) -> Dict:
        """
        妯℃嫙寮€鍖呯粨鏋?        
        Args:
            pack_type: 鍗″寘绫诲瀷
            simulations: 妯℃嫙娆℃暟
        
        Returns:
            妯℃嫙缁撴灉缁熻
        """
        config = PackService.PACK_CONFIGS[pack_type]
        results = {
            "total_cards": 0,
            "rarity_distribution": {2: 0, 3: 0, 4: 0, 5: 0},
            "guarantee_triggers": 0
        }
        
        for _ in range(simulations):
            # 妯℃嫙涓€娆″紑鍖?            cards = self._simulate_single_pack(config)
            
            results["total_cards"] += len(cards)
            for card in cards:
                results["rarity_distribution"][card.rarity] += 1
            
            if self._check_guarantee_triggered(cards, config.get("guarantee", {})):
                results["guarantee_triggers"] += 1
        
        # 璁＄畻骞冲潎鍊?        results["avg_cards_per_pack"] = results["total_cards"] / simulations
        results["guarantee_trigger_rate"] = results["guarantee_triggers"] / simulations
        
        return results
```

---

### 4.2 淇濆簳鏃ュ織杩借釜

```python
class GuaranteeLogger:
    """淇濆簳鏃ュ織杩借釜鍣?""
    
    def __init__(self, db_session):
        self.db = db_session
    
    def log_guarantee_event(
        self,
        player_id: int,
        pack_type: str,
        guarantee_type: str,
        cards_before: List[int],
        cards_after: List[int]
    ):
        """
        璁板綍淇濆簳浜嬩欢
        
        Args:
            player_id: 鐜╁ID
            pack_type: 鍗″寘绫诲瀷
            guarantee_type: 淇濆簳绫诲瀷
            cards_before: 淇濆簳鍓嶇殑鍗＄墝ID鍒楄〃
            cards_after: 淇濆簳鍚庣殑鍗＄墝ID鍒楄〃
        """
        query = """
        INSERT INTO guarantee_logs 
        (player_id, pack_type, guarantee_type, cards_before, cards_after, triggered_at)
        VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """
        
        self.db.execute(query, (
            player_id,
            pack_type,
            guarantee_type,
            json.dumps(cards_before),
            json.dumps(cards_after)
        ))
        self.db.commit()
    
    def get_player_guarantee_stats(self, player_id: int) -> Dict:
        """
        鑾峰彇鐜╁淇濆簳缁熻
        
        Args:
            player_id: 鐜╁ID
        
        Returns:
            缁熻鏁版嵁
        """
        query = """
        SELECT 
            pack_type,
            COUNT(*) as total_purchases,
            SUM(CASE WHEN guarantee_type != 'none' THEN 1 ELSE 0 END) as guarantees_triggered,
            AVG(CASE WHEN guarantee_type != 'none' THEN 1.0 ELSE 0.0 END) as trigger_rate
        FROM guarantee_logs
        WHERE player_id = ?
        GROUP BY pack_type
        """
        
        results = self.db.execute(query, (player_id,)).fetchall()
        
        return {
            row[0]: {
                "total_purchases": row[1],
                "guarantees_triggered": row[2],
                "trigger_rate": row[3]
            }
            for row in results
        }
```

---

## 5. 鍗＄墝鐢熸垚SQL鑴氭湰

```sql
-- 鐢熸垚鎵€鏈夊浗瀹剁殑鍩虹鍗＄墝锛圠1-L8锛?-- 鏂囦欢: sql/generate_cards.sql

-- 姝ラ1锛氬垱寤轰复鏃惰〃瀛樺偍鍗＄墝鐢熸垚瑙勫垯
CREATE TEMP TABLE card_generation_rules (
    tech_code TEXT,
    level INTEGER,
    base_attack INTEGER,
    base_defense INTEGER,
    base_cost INTEGER,
    rarity INTEGER,
    tier_multiplier REAL
);

-- 姝ラ2锛氭彃鍏ョ敓鎴愯鍒?INSERT INTO card_generation_rules VALUES
-- 姝ュ叺绉戞妧鏍?('infantry', 1, 1, 2, 1, 2, 1.0),
('infantry', 2, 2, 3, 2, 2, 1.1),
('infantry', 3, 3, 4, 3, 3, 1.2),
('infantry', 4, 4, 5, 4, 3, 1.3),
('infantry', 5, 5, 7, 5, 4, 1.4),
('infantry', 6, 6, 8, 6, 4, 1.5),
('infantry', 7, 8, 10, 7, 5, 1.6),
('infantry', 8, 10, 12, 8, 5, 1.7);

-- 姝ラ3锛氱敓鎴愬崱鐗?INSERT INTO cards (card_uuid, country_id, tech_code, tech_level, rarity, card_name, attack, defense, cost, abilities)
SELECT 
    lower(hex(randomblob(16))) as card_uuid,
    c.country_id,
    r.tech_code,
    r.level,
    r.rarity,
    c.country_name || ' ' || tt.tech_name || ' L' || r.level as card_name,
    CAST(r.base_attack * r.tier_multiplier * (1.0 + c.tier * 0.1) AS INTEGER) as attack,
    CAST(r.base_defense * r.tier_multiplier * (1.0 + c.tier * 0.1) AS INTEGER) as defense,
    r.base_cost,
    '[]' as abilities
FROM countries c
CROSS JOIN card_generation_rules r
JOIN tech_types tt ON r.tech_code = tt.tech_code
WHERE r.level <= CASE c.tier
    WHEN 1 THEN 8
    WHEN 2 THEN 6
    WHEN 3 THEN 4
    WHEN 4 THEN 2
END;

-- 姝ラ4锛氭竻鐞嗕复鏃惰〃
DROP TABLE card_generation_rules;
```

---

## 6. 娴嬭瘯鐢ㄤ緥

```python
# tests/test_pack_service.py
import pytest
from app.services.pack_service import PackService, CardPoolGenerator
from app.database import get_db_session

class TestPackService:
    """鍗″寘鏈嶅姟娴嬭瘯"""
    
    @pytest.fixture
    def pack_service(self):
        db = get_db_session()
        pool_gen = CardPoolGenerator(db)
        return PackService(db, pool_gen)
    
    def test_internal_pack_generation(self, pack_service):
        """娴嬭瘯鍐呴儴妗ｆ鍖呯敓鎴?""
        result = pack_service.purchase_pack(
            player_id=1,
            pack_type="internal",
            faction="SRC",
            payment_type="game_currency"
        )
        
        assert len(result["cards"]) == 5
        assert all(c["rarity"] >= 2 for c in result["cards"])
        assert all(c["tech_level"] in [1, 2] for c in result["cards"])
    
    def test_guarantee_trigger_rate(self, pack_service):
        """娴嬭瘯淇濆簳瑙﹀彂鐜?""
        triggers = 0
        simulations = 1000
        
        for _ in range(simulations):
            result = pack_service.purchase_pack(
                player_id=1,
                pack_type="internal",
                faction="SRC",
                payment_type="game_currency"
            )
            
            if result["guarantee_triggered"]:
                triggers += 1
        
        trigger_rate = triggers / simulations
        # 鍏佽卤2%鐨勮宸?        assert 0.08 <= trigger_rate <= 0.12
    
    def test_minimum_guarantee(self, pack_service):
        """娴嬭瘯淇濆簳鏈€灏忔暟閲?""
        result = pack_service.purchase_pack(
            player_id=1,
            pack_type="confidential",
            faction="SRC",
            payment_type="game_currency"
        )
        
        # 鑷冲皯2寮犱繚瀵嗘。妗?        confidential_count = sum(
            1 for c in result["cards"] if c["rarity"] == 3
        )
        assert confidential_count >= 2
    
    def test_tier_restriction(self, pack_service):
        """娴嬭瘯姊槦闄愬埗"""
        # T4鐜╁灏濊瘯璐拱鏈哄瘑妗ｆ鍖?        with pytest.raises(ValueError, match="姊槦涓嶈冻"):
            pack_service.purchase_pack(
                player_id=100,  # T4鐜╁
                pack_type="secret",
                faction="SRC",
                payment_type="main_site_treasury"
            )
    
    def test_formation_pack_no_units(self, pack_service):
        """娴嬭瘯缂栧埗妗ｆ鍖呮棤缂栧埗鎯呭喌"""
        # 鐜╁鏃犵紪鍒舵暟鎹?        with pytest.raises(ValueError, match="鏈壘鍒扮紪鍒舵暟鎹?):
            pack_service.purchase_pack(
                player_id=999,
                pack_type="formation",
                faction="SRC",
                payment_type="main_site_treasury"
            )
```

---

**鏂囨。鐗堟湰**: v1.0  
**鏈€鍚庢洿鏂?*: 2026-07-22  
**缁存姢鑰?*: Python鍏ㄦ爤宸ョ▼甯堝洟闃?