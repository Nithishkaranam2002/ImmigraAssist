export interface ChatNavState {
  syncedNav: string | null
  input: string
  historyLoadId: string | null
}

export interface ChatNavSnapshot {
  signature: string
  prompt?: string
  historyId?: string
}

/**
 * Copy a one-time router handoff into chat state.
 * A later snapshot whose prompt/history were stripped (refresh-safe URL cleanup)
 * must keep the input and history id already captured.
 */
export function reduceChatNavHandoff(
  state: ChatNavState,
  nav: ChatNavSnapshot,
): ChatNavState {
  if (nav.signature === state.syncedNav) return state
  return {
    syncedNav: nav.signature,
    input: nav.prompt ? nav.prompt : state.input,
    historyLoadId: nav.historyId ? nav.historyId : state.historyLoadId,
  }
}
