import { Fragment } from 'react'
import { parseMarkdownBlocks, type InlineToken } from '../utils/markdown'

function renderInline(tokens: InlineToken[]) {
  return tokens.map((tok, idx) => {
    if (tok.type === 'bold') {
      return (
        <strong key={idx} className="font-semibold text-slate-900">
          {tok.value}
        </strong>
      )
    }
    if (tok.type === 'code') {
      return (
        <code
          key={idx}
          className="px-1.5 py-0.5 rounded bg-slate-200/80 text-slate-800 font-mono text-[12px] break-all"
        >
          {tok.value}
        </code>
      )
    }
    return <Fragment key={idx}>{tok.value}</Fragment>
  })
}

export function SafeMarkdown({ text }: { text: string }) {
  const blocks = parseMarkdownBlocks(text)

  return (
    <div className="space-y-2 break-words">
      {blocks.map((block, bIdx) => {
        if (block.type === 'list') {
          return (
            <ul key={bIdx} className="list-disc pl-5 space-y-1">
              {block.items.map((item, iIdx) => (
                <li key={iIdx} className="leading-relaxed">
                  {renderInline(item)}
                </li>
              ))}
            </ul>
          )
        }
        return (
          <p key={bIdx} className="leading-relaxed">
            {block.lines.map((lineTokens, lIdx) => (
              <Fragment key={lIdx}>
                {lIdx > 0 && <br />}
                {renderInline(lineTokens)}
              </Fragment>
            ))}
          </p>
        )
      })}
    </div>
  )
}
