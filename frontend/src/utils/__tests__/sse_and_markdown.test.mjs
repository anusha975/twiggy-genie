import assert from 'node:assert/strict'
import test from 'node:test'
import { formatChatError, isSafeToRetryMessage, parseSseBlock } from '../sse.ts'
import { parseInlineTokens, parseMarkdownBlocks } from '../markdown.ts'

test('parseSseBlock ignores heartbeats and parses normal events', () => {
  assert.equal(parseSseBlock(': keep-alive'), null)
  assert.equal(parseSseBlock('   \n  '), null)

  const session = parseSseBlock('event: session\ndata: {"session_id":"abc-123"}')
  assert.deepEqual(session, { event: 'session', data: { session_id: 'abc-123' } })

  const done = parseSseBlock('event: done\ndata: {"reply":"Hello","tool_trace":[]}')
  assert.deepEqual(done, { event: 'done', data: { reply: 'Hello', tool_trace: [] } })
})

test('parseSseBlock parses error events and handles malformed JSON', () => {
  const errEv = parseSseBlock(
    'event: error\ndata: {"code":"LLM_QUOTA_EXHAUSTED","message":"Daily limit","retry_after_seconds":56311,"retryable":false}',
  )
  assert.equal(errEv?.event, 'error')
  assert.equal(errEv?.data.code, 'LLM_QUOTA_EXHAUSTED')

  const bad = parseSseBlock('event: token\ndata: {not valid json')
  assert.equal(bad?.event, 'error')
  assert.equal(bad?.data.code, 'SSE_PARSE_ERROR')
  assert.equal(bad?.data.retryable, false)
})

test('formatChatError handles all required Gemini error codes clearly', () => {
  const quota = formatChatError({ code: 'LLM_QUOTA_EXHAUSTED', retry_after_seconds: 56311 })
  assert.equal(quota.retryable, false)
  assert.match(quota.title, /daily quota/i)
  assert.match(quota.message, /15\.6h/)

  const timeout = formatChatError({ code: 'LLM_TIMEOUT' })
  assert.equal(timeout.retryable, true)
  assert.match(timeout.message, /No order was placed/i)

  const unavail = formatChatError({ code: 'LLM_UNAVAILABLE' })
  assert.equal(unavail.retryable, true)
  assert.match(unavail.title, /unavailable/i)

  const rate = formatChatError({ code: 'LLM_RATE_LIMIT', retry_after_seconds: 28 })
  assert.equal(rate.retryable, true)
  assert.match(rate.message, /28s/)
})

test('isSafeToRetryMessage blocks order-mutating prompts', () => {
  assert.equal(isSafeToRetryMessage('confirm order'), false)
  assert.equal(isSafeToRetryMessage('place the order now'), false)
  assert.equal(isSafeToRetryMessage('yes'), false)
  assert.equal(isSafeToRetryMessage('add D0001 to my cart'), false)
  assert.equal(isSafeToRetryMessage('order 10 paneer biryanis'), false)
  assert.equal(isSafeToRetryMessage('cancel ORD-1234ABCD'), false)

  assert.equal(isSafeToRetryMessage('something nice'), true)
  assert.equal(isSafeToRetryMessage('show vegetarian restaurants in Bengaluru'), true)
})

test('safe Markdown parses bold, code, lists, and paragraphs without HTML/JS execution', () => {
  const inline = parseInlineTokens('Try **Mysore Dosa** (`D0001`) <script>alert(1)</script> [click](javascript:alert(1))')
  assert.deepEqual(inline, [
    { type: 'text', value: 'Try ' },
    { type: 'bold', value: 'Mysore Dosa' },
    { type: 'text', value: ' (' },
    { type: 'code', value: 'D0001' },
    { type: 'text', value: ') <script>alert(1)</script> [click](javascript:alert(1))' },
  ])

  const blocks = parseMarkdownBlocks(
    'Here are options:\n- **D0001** — ₹343\n- **D2707** — ₹92\n\n<img src=x onerror=alert(1)>',
  )
  assert.equal(blocks.length, 3)
  assert.equal(blocks[0].type, 'paragraph')
  assert.equal(blocks[1].type, 'list')
  assert.equal(blocks[1].items.length, 2)
  assert.equal(blocks[2].type, 'paragraph')
  // Verify <img> stays strictly plain escaped text token
  assert.deepEqual(blocks[2].lines[0], [{ type: 'text', value: '<img src=x onerror=alert(1)>' }])
})
