import assert from "node:assert/strict"
import { test } from "node:test"
import { reduceChatNavHandoff, type ChatNavState } from "../src/lib/chatNavHandoff.ts"

const empty = (): ChatNavState => ({
  syncedNav: null,
  input: "",
  historyLoadId: null,
})

test("fresh mount applies a research prompt before the URL state is stripped", () => {
  const mounted = reduceChatNavHandoff(empty(), {
    signature: "What are H-1B specialty occupation requirements?|||",
    prompt: "What are H-1B specialty occupation requirements?",
  })
  assert.equal(mounted.input, "What are H-1B specialty occupation requirements?")

  const stripped = reduceChatNavHandoff(mounted, {
    signature: "|||",
  })
  assert.equal(stripped.input, "What are H-1B specialty occupation requirements?")
  assert.equal(stripped.historyLoadId, null)
})

test("fresh mount loads matter history and keeps it after the history param is removed", () => {
  const mounted = reduceChatNavHandoff(empty(), {
    signature: "|audit-1|matter-9|",
    historyId: "audit-1",
  })
  assert.equal(mounted.historyLoadId, "audit-1")

  const stripped = reduceChatNavHandoff(mounted, {
    signature: "||matter-9|",
  })
  assert.equal(stripped.historyLoadId, "audit-1")
  assert.equal(stripped.input, "")
})

test("legacy q and history query params are captured before they are deleted", () => {
  const mounted = reduceChatNavHandoff(empty(), {
    signature: "How long is OPT?|audit-2||How long is OPT?",
    prompt: "How long is OPT?",
    historyId: "audit-2",
  })
  const stripped = reduceChatNavHandoff(mounted, {
    signature: "|||",
  })
  assert.equal(stripped.input, "How long is OPT?")
  assert.equal(stripped.historyLoadId, "audit-2")
})

test("a plain chat visit does not invent a prompt", () => {
  const mounted = reduceChatNavHandoff(empty(), { signature: "|||" })
  assert.equal(mounted.input, "")
  assert.equal(mounted.historyLoadId, null)
  assert.equal(reduceChatNavHandoff(mounted, { signature: "|||" }), mounted)
})

test("a later handoff can replace the prompt and history id", () => {
  const first = reduceChatNavHandoff(empty(), {
    signature: "first|old||",
    prompt: "first",
    historyId: "old",
  })
  const second = reduceChatNavHandoff(first, {
    signature: "second|new||",
    prompt: "second",
    historyId: "new",
  })
  assert.equal(second.input, "second")
  assert.equal(second.historyLoadId, "new")
})
