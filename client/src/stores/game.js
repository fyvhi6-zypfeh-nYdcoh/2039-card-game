import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { cardAPI, deckAPI, battleAPI, matchAPI } from '@/api'

export const useGameStore = defineStore('game', () => {
  const cards = ref([])
  const deck = ref([])        // 20 IDs
  const matchState = ref(null)
  const battleState = ref(null)
  const result = ref(null)
  const leaderboard = ref([])

  const deckCount = computed(() => deck.value.length)

  async function fetchCards() {
    try { const { data } = await cardAPI.list(); cards.value = data.cards || [] }
    catch { /* TODO: backend */ }
  }

  async function buyPack(tier) {
    const { data } = await cardAPI.buyPack(tier)
    if (data.cards) cards.value.push(...data.cards)
    return data
  }

  async function fetchDeck() {
    try { const { data } = await deckAPI.get(); deck.value = data.cards || [] }
    catch { /* TODO: backend */ }
  }

  async function saveDeck(cardIds) {
    await deckAPI.save(cardIds)
    deck.value = cardIds
  }

  async function enterQueue() {
    const { data } = await matchAPI.enterQueue()
    matchState.value = data
    return data
  }

  async function pollMatch() {
    const { data } = await matchAPI.poll()
    matchState.value = data
    return data
  }

  async function submitResult(matchId, winnerSide, mySide, surrender) {
    const { data } = await matchAPI.result({ match_id: matchId, winner_side: winnerSide, my_side: mySide, surrender })
    result.value = data
    return data
  }

  async function fetchLeaderboard(alignment = '', limit = 50) {
    const { data } = await matchAPI.leaderboard(alignment, limit)
    leaderboard.value = data
    return data
  }

  function leaveQueue() { matchState.value = null }
  function clearMatch()  { matchState.value = null; battleState.value = null; result.value = null }

  return {
    cards, deck, matchState, battleState, result, leaderboard,
    deckCount, fetchCards, buyPack, fetchDeck, saveDeck,
    enterQueue, pollMatch, submitResult, fetchLeaderboard,
    leaveQueue, clearMatch,
  }
})
