export type InlineToken =
  | { type: 'text'; value: string }
  | { type: 'bold'; value: string }
  | { type: 'code'; value: string }

export type MarkdownBlock =
  | { type: 'paragraph'; lines: InlineToken[][] }
  | { type: 'list'; items: InlineToken[][] }

/**
 * Safe inline tokenizer supporting only **bold** and `inline code`.
 * Any raw HTML tags (e.g. <script>, <img onerror=...>) and markdown links with
 * unsafe URLs (e.g. javascript:...) remain strictly plain escaped text tokens.
 */
export function parseInlineTokens(text: string): InlineToken[] {
  const tokens: InlineToken[] = []
  // Match `code` or **bold** without allowing nested HTML/links
  const regex = /(`[^`]+`|\*\*[^*]+\*\*)/g
  let lastIndex = 0
  let match: RegExpExecArray | null

  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      tokens.push({ type: 'text', value: text.slice(lastIndex, match.index) })
    }
    const raw = match[0]
    if (raw.startsWith('`') && raw.endsWith('`') && raw.length >= 2) {
      tokens.push({ type: 'code', value: raw.slice(1, -1) })
    } else if (raw.startsWith('**') && raw.endsWith('**') && raw.length >= 4) {
      tokens.push({ type: 'bold', value: raw.slice(2, -2) })
    } else {
      tokens.push({ type: 'text', value: raw })
    }
    lastIndex = match.index + raw.length
  }

  if (lastIndex < text.length) {
    tokens.push({ type: 'text', value: text.slice(lastIndex) })
  }

  return tokens
}

/**
 * Safe block parser supporting paragraphs and unordered bullet lists (`- ` / `* `).
 * Zero HTML parsing and zero link generation.
 */
export function parseMarkdownBlocks(markdown: string): MarkdownBlock[] {
  const lines = markdown.replace(/\r\n/g, '\n').split('\n')
  const blocks: MarkdownBlock[] = []
  let paraLines: InlineToken[][] = []
  let listItems: InlineToken[][] = []

  const flushParagraph = () => {
    if (paraLines.length > 0) {
      blocks.push({ type: 'paragraph', lines: paraLines })
      paraLines = []
    }
  }

  const flushList = () => {
    if (listItems.length > 0) {
      blocks.push({ type: 'list', items: listItems })
      listItems = []
    }
  }

  for (const line of lines) {
    const trimmed = line.trim()
    if (!trimmed) {
      flushParagraph()
      flushList()
      continue
    }

    const bulletMatch = line.match(/^\s*[-*]\s+(.*)$/)
    if (bulletMatch) {
      flushParagraph()
      listItems.push(parseInlineTokens(bulletMatch[1]))
    } else {
      flushList()
      paraLines.push(parseInlineTokens(line))
    }
  }

  flushParagraph()
  flushList()
  return blocks
}
