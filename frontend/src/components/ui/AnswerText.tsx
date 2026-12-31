import type { ReactNode } from 'react'

interface Props {
  text: string
  sourceUrls: Array<string | null>
}

// Bold text, or citations such as [chunk_0] and [chunk_0, chunk_4]
const TOKENS = /(\*\*[^*]+\*\*|\[chunk_\d+(?:,\s*(?:chunk_)?\d+)*\])/g

/** Shows the model's Markdown: headings, bullets, bold, and citations as numbers that match the source list. */
export function AnswerText({ text, sourceUrls }: Props) {
  const inline = (line: string): ReactNode[] =>
    line.split(TOKENS).map((part, i) => {
      if (/^\*\*[^*]+\*\*$/.test(part)) return <strong key={i}>{part.slice(2, -2)}</strong>
      if (!part.startsWith('[chunk_')) return part
      return (part.match(/\d+/g) ?? []).map(n => {
        const url = sourceUrls[Number(n)]
        const label = `[${Number(n) + 1}]`
        return url
          ? <a key={`${i}-${n}`} href={url} target="_blank" rel="noopener noreferrer" className="text-2xs text-brand hover:underline">{label}</a>
          : <span key={`${i}-${n}`} className="text-2xs text-text-muted">{label}</span>
      })
    })

  return (
    <div className="text-sm text-text-primary leading-relaxed space-y-2">
      {text.split('\n').filter(line => line.trim()).map((line, i) => {
        const heading = line.match(/^#+\s+(.*)/)
        if (heading) return <p key={i} className="font-semibold">{inline(heading[1])}</p>
        const bullet = line.match(/^(\s*)[*•-]\s+(.*)/)
        if (!bullet) return <p key={i}>{inline(line)}</p>
        return (
          <div key={i} className={`flex gap-2 ${bullet[1].length >= 2 ? 'ml-5' : ''}`}>
            <span className="text-text-muted">•</span>
            <p>{inline(bullet[2])}</p>
          </div>
        )
      })}
    </div>
  )
}
