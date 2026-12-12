/**
 * 纯前端对战引擎（M4 离线模拟，8 回合制）
 * 卡牌属性：ATK=L×12, HP=L×8, 12 类, L1-L8
 * 5 车道对位结算，每回合各出 1 张 → 判定该车道胜负
 */
import { ref, reactive, computed } from 'vue'

export const CATEGORIES = [
  'infantry', 'light_tank', 'medium_tank', 'heavy_tank',
  'fighter', 'bomber', 'submarine', 'carrier',
  'missile', 'aa_gun', 'at_gun', 'battleship',
]
const CAT_NUKE = 'missile'

export const LANE_NAMES = ['中路', '左一', '右一', '左二', '右二']

export function useBattleEngine() {
  const turn = ref(0)
  const maxTurns = ref(8)
  const lanes = reactive([null, null, null, null, null])  // 每道 { player, opponent }
  const scores = reactive({ player: 0, opponent: 0 })
  const history = ref([])
  const winner = ref(null)        // 'player'|'opponent'|null
  const phase = ref('deploy')     // deploy | playing | finished

  const myHand = ref([])          // 8 张出牌手牌
  const oppHand = ref([])         // 对手 8 张（模拟）

  function initBattle(myDeck, oppDeck) {
    turn.value = 0
    lanes.forEach((_, i) => lanes[i] = null)
    scores.player = 0; scores.opponent = 0
    history.value = []
    winner.value = null
    phase.value = 'deploy'

    // 从 20 张中抽 8 张手牌
    const shuffle = arr => [...arr].sort(() => Math.random() - 0.5)
    myHand.value = shuffle(myDeck).slice(0, 8)
    oppHand.value = shuffle(oppDeck).slice(0, 8)
  }

  /** 玩家选择1张卡放到某车道 → 对手自动出 */
  function playCard(cardId, laneIdx) {
    if (phase.value !== 'playing' || turn.value >= maxTurns.value) return null
    const card = myHand.value.find(c => c.id === cardId || c.card_id === cardId)
    if (!card) return null
    if (lanes[laneIdx]) return null  // 已占

    // 对手 AI：选对手手中最高 ATK 的卡
    const oppCard = oppHand.value.reduce((best, c) =>
      (!best || (c.atk || 0) > (best.atk || 0)) ? c : best, null)

    myHand.value = myHand.value.filter(c => (c.id || c.card_id) !== (card.id || card.card_id))
    oppHand.value = oppHand.value.filter(c => (c.id || c.card_id) !== (oppCard.id || oppCard.card_id))

    const result = _resolveLane(card, oppCard)
    lanes[laneIdx] = { player: card, opponent: oppCard, result }
    history.value.push({ turn: turn.value + 1, lane: laneIdx, player: card, opponent: oppCard, result })

    if (result === 'win') scores.player++
    else if (result === 'loss') scores.opponent++

    // 核打击卡直胜
    if (card.category === CAT_NUKE || oppCard.category === CAT_NUKE) {
      winner.value = card.category === CAT_NUKE ? 'player' : 'opponent'
      phase.value = 'finished'
      return { winner: winner.value, nuclear: true }
    }

    turn.value++
    if (turn.value >= maxTurns.value || myHand.value.length === 0) {
      phase.value = 'finished'
      winner.value = scores.player > scores.opponent ? 'player'
        : scores.opponent > scores.player ? 'opponent' : null
      return { winner: winner.value, scores: { ...scores } }
    }
    return { continue: true }
  }

  function _resolveLane(pc, oc) {
    // 核打击直胜已在 playCard 处理
    const pa = pc.atk || (pc.level * 12)
    const oa = oc.atk || (oc.level * 12)
    return pa > oa ? 'win' : pa < oa ? 'loss' : 'draw'
  }

  function surrenderBattle() {
    winner.value = 'opponent'
    phase.value = 'finished'
    return { winner: 'opponent', surrender: true }
  }

  return {
    turn, maxTurns, lanes, scores, history, winner, phase,
    myHand, oppHand, initBattle, playCard, surrenderBattle,
  }
}

/** 占位图路径（M4 fallback） */
export function placeholderURL(card) {
  const lvl = card.level || 1
  const cat = card.category || 'infantry'
  const idx = String(CATEGORIES.indexOf(cat) + 1).padStart(3, '0')
  return new URL(`/src/assets/placeholder/placeholder_baqian_l${lvl}_${cat}_${idx}.png`, import.meta.url).href
}

// 21 国 country_id → 目录名（与 game/db/countries.py COUNTRY_DIR 一致）
export const COUNTRY_DIR = {
  13: 'baqian', 14: 'yixiweiya', 16: 'naga', 18: 'moguo',
  21: 'danbei', 28: 'wuheigong', 17: 'dalei', 22: 'jiada',
  24: 'modongge', 32: 'baxi', 25: 'kuangguo', 26: 'daihelan',
  15: 'putaoya', 33: 'shihama', 34: 'yidali', 35: 'yindu',
  29: 'egypt_gambia', 19: 'wuhei_renmin', 23: 'beimo',
  31: 'nanfei', 27: 'katahena',
}

/** M4-E 真卡图路径（L1-L7 PIL + L8 豆包统一命名） */
export function cardURL(card) {
  const lvl = card.level || 1
  const cat = card.category || 'infantry'
  const cdir = COUNTRY_DIR[card.country_id] || 'baqian'
  return `/assets/cards/${cdir}/l${lvl}_${cat}_001.png`
}

/** 车道颜色 */
export function laneResultClass(result) {
  if (result === 'win') return 'win'
  if (result === 'loss') return 'loss'
  return ''
}
