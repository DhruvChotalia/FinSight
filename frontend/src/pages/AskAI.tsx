import { useState, useRef, useEffect } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Send, Bot, User, Loader2, ExternalLink, ChevronDown, ChevronUp } from 'lucide-react'
import { askQuestion } from '@/lib/api'
import type { LLMAnswer } from '@/lib/api'
import { AnswerText } from '@/components/ui/AnswerText'
import { clsx } from 'clsx'

interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  answer?: LLMAnswer
}

const SUGGESTED = [
  "What are the top risk factors for JPMorgan Chase?",
  "Compare Apple and Tesla's regulatory exposures",
  "Which companies are most exposed to credit risk right now?",
  "Summarize Goldman Sachs' main risk factors",
]

function CitationCard({ citation, number }: { citation: LLMAnswer['citations'][0]; number: number }) {
  return (
    <a
      href={citation.url ?? '#'}
      target="_blank"
      rel="noopener noreferrer"
      className="flex items-start gap-2 p-2 rounded border border-surface-border hover:border-brand/50
                 bg-surface hover:bg-surface-hover transition-all group text-left"
    >
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 mb-1">
          <span className="text-2xs font-mono text-brand">[{number}]</span>
          <span className="text-2xs font-mono bg-surface-elevated px-1.5 py-0.5 rounded text-text-muted uppercase">
            {citation.sourceType}
          </span>
          {citation.publishedAt && (
            <span className="text-2xs text-text-muted">{citation.publishedAt.slice(0, 10)}</span>
          )}
        </div>
        <p className="text-2xs text-text-secondary line-clamp-2 leading-relaxed">{citation.snippet}</p>
      </div>
      {citation.url && (
        <ExternalLink className="w-3 h-3 text-text-muted group-hover:text-brand flex-shrink-0 mt-0.5" />
      )}
    </a>
  )
}

function AssistantMessage({ msg }: { msg: Message }) {
  const [showCitations, setShowCitations] = useState(false)
  const citations = msg.answer?.citations ?? []

  return (
    <div className="flex gap-3 animate-slide-in">
      <div className="w-7 h-7 rounded bg-brand/20 border border-brand/30 flex items-center justify-center flex-shrink-0 mt-0.5">
        <Bot className="w-4 h-4 text-brand-glow" />
      </div>
      <div className="flex-1 min-w-0">
        {/* Answer */}
        <div className="panel-elevated p-4 rounded-lg">
          <AnswerText text={msg.content} sourceUrls={citations.map(c => c.url)} />
          {msg.answer && (
            <div className="flex items-center gap-3 mt-3 pt-3 border-t border-surface-border text-2xs text-text-muted font-mono">
              <span>{msg.answer.contextChunksUsed} chunks</span>
              <span>·</span>
              <span>{msg.answer.model?.split('-').slice(-2).join('-')}</span>
              {msg.answer.tokensUsed && <><span>·</span><span>{msg.answer.tokensUsed} tokens</span></>}
              {msg.answer.cached && <><span>·</span><span>saved answer</span></>}
            </div>
          )}
        </div>

        {/* Citations */}
        {citations.length > 0 && (
          <div className="mt-2">
            <button
              onClick={() => setShowCitations(v => !v)}
              className="flex items-center gap-1.5 text-2xs text-text-muted hover:text-text-secondary transition-colors font-mono"
            >
              {showCitations ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
              {citations.length} source{citations.length !== 1 ? 's' : ''}
            </button>
            {showCitations && (
              <div className="mt-2 grid grid-cols-1 gap-1.5">
                {citations.map((c, i) => <CitationCard key={c.chunkId} citation={c} number={i + 1} />)}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

export default function AskAI() {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [ticker, setTicker] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  const mutation = useMutation({
    mutationFn: (query: string) => askQuestion({ query, ticker: ticker || undefined, top_k: 6 }),
    onSuccess: (data) => {
      setMessages(prev => [...prev, {
        id: crypto.randomUUID(),
        role: 'assistant',
        content: data.answer,
        answer: data,
      }])
    },
    // Without this, a failed question would look like the chat ignored it
    onError: () => {
      setMessages(prev => [...prev, {
        id: crypto.randomUUID(),
        role: 'assistant',
        content: "Sorry, I couldn't answer that: a service failed or took too long. Please try again.",
      }])
    },
  })

  const send = (query: string) => {
    if (!query.trim() || mutation.isPending) return
    setMessages(prev => [...prev, { id: crypto.randomUUID(), role: 'user', content: query }])
    setInput('')
    mutation.mutate(query)
  }

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  return (
    <div className="flex-1 flex flex-col h-full overflow-hidden animate-fade-in">

      {/* Header */}
      <div className="flex-shrink-0 px-6 py-4 border-b border-surface-border">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-lg font-semibold text-text-primary">Ask FinSight AI</h1>
            <p className="text-xs text-text-muted mt-0.5">Retrieval-augmented Q&A · Needs an LLM endpoint configured</p>
          </div>
          {/* Ticker filter */}
          <div className="flex items-center gap-2">
            <span className="text-xs text-text-muted">Focus:</span>
            <input
              value={ticker}
              onChange={e => setTicker(e.target.value.toUpperCase())}
              placeholder="AAPL"
              maxLength={5}
              className="w-20 bg-surface-elevated border border-surface-border rounded px-2 py-1 text-xs
                         font-mono text-text-primary placeholder:text-text-muted
                         focus:outline-none focus:border-brand transition-colors"
            />
          </div>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-6 py-4 space-y-4">
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full gap-6">
            <div className="w-12 h-12 rounded-full bg-brand/10 border border-brand/20 flex items-center justify-center">
              <Bot className="w-6 h-6 text-brand" />
            </div>
            <div className="text-center">
              <p className="text-sm font-medium text-text-primary">Financial Intelligence Ready</p>
              <p className="text-xs text-text-muted mt-1">Ask anything about companies, risks, filings, or market events</p>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 w-full max-w-xl">
              {SUGGESTED.map(s => (
                <button
                  key={s}
                  onClick={() => send(s)}
                  className="text-left p-3 panel hover:border-brand/40 hover:bg-surface-hover
                             rounded-lg text-xs text-text-secondary hover:text-text-primary transition-all"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map(msg => (
          msg.role === 'user' ? (
            <div key={msg.id} className="flex gap-3 justify-end animate-slide-in">
              <div className="max-w-lg panel-elevated px-4 py-3 rounded-lg">
                <p className="text-sm text-text-primary">{msg.content}</p>
              </div>
              <div className="w-7 h-7 rounded bg-surface-elevated border border-surface-border flex items-center justify-center flex-shrink-0 mt-0.5">
                <User className="w-4 h-4 text-text-secondary" />
              </div>
            </div>
          ) : (
            <AssistantMessage key={msg.id} msg={msg} />
          )
        ))}

        {mutation.isPending && (
          <div className="flex gap-3 animate-slide-in">
            <div className="w-7 h-7 rounded bg-brand/20 border border-brand/30 flex items-center justify-center flex-shrink-0">
              <Bot className="w-4 h-4 text-brand-glow" />
            </div>
            <div className="panel-elevated px-4 py-3 rounded-lg flex items-center gap-2">
              <Loader2 className="w-3.5 h-3.5 text-brand animate-spin" />
              <span className="text-xs text-text-muted font-mono">Retrieving context · Generating answer…</span>
            </div>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="flex-shrink-0 px-6 py-4 border-t border-surface-border">
        <form
          onSubmit={e => { e.preventDefault(); send(input) }}
          className="flex gap-2"
        >
          <input
            value={input}
            onChange={e => setInput(e.target.value)}
            placeholder="Ask about risk factors, earnings, regulatory exposure…"
            className="flex-1 bg-surface-elevated border border-surface-border rounded-lg px-4 py-2.5
                       text-sm text-text-primary placeholder:text-text-muted
                       focus:outline-none focus:border-brand focus:ring-1 focus:ring-brand transition-colors"
          />
          <button
            type="submit"
            disabled={mutation.isPending || !input.trim()}
            className={clsx('btn-primary flex items-center gap-2 px-4',
              mutation.isPending && 'opacity-60 cursor-not-allowed')}
          >
            {mutation.isPending
              ? <Loader2 className="w-4 h-4 animate-spin" />
              : <Send className="w-4 h-4" />}
          </button>
        </form>
      </div>
    </div>
  )
}
