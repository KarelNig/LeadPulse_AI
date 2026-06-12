'use client'

import { useEffect, useState } from 'react'

// ── Types ────────────────────────────────────────────────────────────

type Status = 'idle' | 'loading' | 'success' | 'error'

type Mode = 'validation' | 'competitors'

type Lead = {
  id: string
  company_name: string
  contact_info: string
  ai_score: number
  summary: string | null
  idea: string | null
  links: string[] | null
  created_at: string
}

// ── Mode configuration for the tab switcher ─────────────────────────

const MODES: Record<Mode, {
  label: string
  icon: string
  source: string
  heading: string
  sub: string
  placeholder: string
  cta: string
  ctaLoading: string
  successNote: string
  emptyHint: string
}> = {
  validation: {
    label: 'Валидация на Reddit',
    icon: '🔥',
    source: 'web',
    heading: 'Market Validation',
    sub: 'Reddit • DuckDuckGo • Gemini',
    placeholder: 'Пример: Создание ИИ-агентов для замены UI/UX дизайнеров...',
    cta: 'Анализировать рынок',
    ctaLoading: 'Анализирую рынок…',
    successNote: 'Gemini ищет обсуждения на Reddit → результат появится через ~4 сек',
    emptyHint: 'Введите первую идею — AI-агент найдёт обсуждения на Reddit и покажет настроение рынка',
  },
  competitors: {
    label: 'Поиск Конкурентов',
    icon: '🎯',
    source: 'competitors',
    heading: 'Competitor Research',
    sub: 'Web Search • Crunchbase • Gemini',
    placeholder: 'Пример: SaaS для автоматизации холодных рассылок в B2B...',
    cta: 'Найти конкурентов',
    ctaLoading: 'Ищу конкурентов…',
    successNote: 'Gemini изучает конкурентов, их цены и слабости → результат появится через ~4 сек',
    emptyHint: 'Введите первую идею — AI-агент найдёт конкурентов, их цены и слабые места',
  },
}

// ── Sentiment helpers ────────────────────────────────────────────────

function sentimentLabel(s: number) {
  if (s > 80) return 'Рынок в восторге 🔥'
  if (s >= 40) return 'Спорное мнение 🤔'
  return 'Рынок против 🛑'
}

function scoreTextColor(s: number) {
  if (s > 80) return 'text-emerald-400'
  if (s >= 40) return 'text-amber-400'
  return 'text-red-400'
}

function scoreStroke(s: number) {
  if (s > 80) return 'stroke-emerald-400'
  if (s >= 40) return 'stroke-amber-400'
  return 'stroke-red-400'
}

function formatDate(iso: string) {
  return new Date(iso).toLocaleString('ru-RU', {
    day: '2-digit', month: '2-digit',
    hour: '2-digit', minute: '2-digit',
  })
}

// ── SVG ring around the score number ────────────────────────────────

function ScoreRing({ score }: { score: number }) {
  const r = 20
  const circ = 2 * Math.PI * r
  return (
    <div className="relative flex items-center justify-center w-14 h-14 shrink-0">
      <svg className="absolute -rotate-90" width="56" height="56" viewBox="0 0 56 56">
        <circle cx="28" cy="28" r={r} strokeWidth="3" className="fill-none stroke-white/10" />
        <circle
          cx="28" cy="28" r={r} strokeWidth="3" fill="none"
          strokeDasharray={`${(score / 100) * circ} ${circ}`}
          strokeLinecap="round"
          className={`${scoreStroke(score)} transition-all duration-700`}
        />
      </svg>
      <span className={`text-sm font-bold ${scoreTextColor(score)}`}>{score}</span>
    </div>
  )
}

// ── Neutral external-link icon for source buttons ───────────────────

function ExternalLinkIcon() {
  return (
    <svg
      className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M15 3h6v6" />
      <path d="M10 14 21 3" />
      <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
    </svg>
  )
}

// ── Mode tab switcher ────────────────────────────────────────────────

function ModeTabs({ mode, onChange }: { mode: Mode; onChange: (m: Mode) => void }) {
  return (
    <div className="inline-flex p-1 rounded-full bg-zinc-900/80 border border-white/10 backdrop-blur-sm">
      {(Object.keys(MODES) as Mode[]).map((m) => {
        const active = m === mode
        return (
          <button
            key={m}
            onClick={() => onChange(m)}
            className={`relative px-5 py-2 rounded-full text-sm font-medium transition-all duration-300 select-none
              ${active
                ? 'text-white bg-linear-to-r from-violet-600 to-cyan-600 shadow-lg shadow-violet-500/25'
                : 'text-zinc-400 hover:text-zinc-200'}`}
          >
            <span className="mr-1.5">{MODES[m].icon}</span>
            {MODES[m].label}
          </button>
        )
      })}
    </div>
  )
}

// ── Main dashboard ───────────────────────────────────────────────────

export default function Dashboard() {
  const [mode, setMode] = useState<Mode>('validation')
  const [text, setText] = useState('')
  const [status, setStatus] = useState<Status>('idle')
  const [errMsg, setErrMsg] = useState('')

  const [leads, setLeads] = useState<Lead[]>([])
  const [leadsLoading, setLeadsLoading] = useState(true)

  const canSubmit = text.trim().length > 0 && status !== 'loading'
  const m = MODES[mode]

  // ── Fetch validated ideas from the API ────────────────────────────

  async function fetchLeads() {
    setLeadsLoading(true)
    try {
      const res = await fetch('http://localhost:8000/api/v1/leads/')
      if (res.ok) setLeads(await res.json())
    } catch {
      // network error — leave existing list in place
    } finally {
      setLeadsLoading(false)
    }
  }

  useEffect(() => { fetchLeads() }, [])

  // ── Submit idea to the analysis pipeline ──────────────────────────

  async function handleAnalyze() {
    if (!canSubmit) return
    setStatus('loading')
    setErrMsg('')
    try {
      const res = await fetch('http://localhost:8000/api/v1/ingest/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source: m.source, idea: text }),
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      setStatus('success')
      setText('')
      setTimeout(fetchLeads, 4000)
    } catch (e) {
      setStatus('error')
      setErrMsg(e instanceof Error ? e.message : 'Неизвестная ошибка')
    }
  }

  // ── Render ────────────────────────────────────────────────────────

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-50">

      {/* Ambient background: dot grid + aurora glow */}
      <div className="fixed inset-0 pointer-events-none overflow-hidden" aria-hidden="true">
        <div className="absolute inset-0 bg-grid" />
        <div className="absolute -top-48 left-1/2 -translate-x-1/2 w-[800px] h-[480px] rounded-full
          bg-linear-to-r from-violet-600/15 via-blue-600/10 to-cyan-500/15 blur-3xl" />
        <div className="absolute -bottom-40 -right-40 w-[520px] h-[520px] rounded-full bg-cyan-700/8 blur-3xl" />
        <div className="absolute -bottom-40 -left-40 w-[520px] h-[520px] rounded-full bg-violet-700/8 blur-3xl" />
      </div>

      <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">

        {/* ── Header ──────────────────────────────────────────────── */}
        <header className="mb-10 text-center animate-fade-up">
          <div className="inline-flex items-center gap-2 mb-6 px-4 py-1.5 rounded-full
            bg-violet-500/10 border border-violet-500/20 text-violet-300 text-sm font-medium
            backdrop-blur-sm">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
            AI‑агент активен
          </div>

          <h1 className="text-5xl sm:text-6xl font-black tracking-tight mb-4">
            <span className="bg-linear-to-r from-violet-400 via-blue-400 to-cyan-400 bg-clip-text text-transparent">
              LeadPulse
            </span>
            <span className="text-white"> AI</span>
          </h1>

          <p className="text-lg text-zinc-400 max-w-xl mx-auto leading-relaxed">
            Валидация бизнес-идей через{' '}
            <span className="text-white font-medium">реальные обсуждения Reddit</span>
            {' '}и поиск конкурентов — Gemini анализирует рынок и возвращает живые источники.
          </p>

          <div className="flex justify-center gap-10 mt-8">
            {[
              { val: String(leads.length || '…'), lbl: 'идей проверено' },
              { val: mode === 'validation' ? 'Reddit' : 'Global Web', lbl: 'источник данных' },
              { val: 'Gemini',                    lbl: 'модель AI' },
            ].map((s) => (
              <div key={s.lbl} className="text-center">
                <p className="text-2xl font-bold text-white">{s.val}</p>
                <p className="text-xs text-zinc-500 mt-0.5">{s.lbl}</p>
              </div>
            ))}
          </div>

          {/* Mode switcher */}
          <div className="mt-10">
            <ModeTabs mode={mode} onChange={(next) => { setMode(next); if (status !== 'idle') setStatus('idle') }} />
          </div>
        </header>

        {/* ── Two-column grid ──────────────────────────────────────── */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">

          {/* ── LEFT: Input ───────────────────────────────────────── */}
          <section
            key={`input-${mode}`}
            className="glass-card glass-card-hover rounded-2xl p-6 flex flex-col gap-5 animate-scale-in"
          >
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-xl bg-violet-500/15 border border-violet-500/20
                flex items-center justify-center text-lg">{m.icon}</div>
              <div>
                <h2 className="font-semibold text-white">{m.heading}</h2>
                <p className="text-xs text-zinc-500">{m.sub}</p>
              </div>
            </div>

            <div className="flex flex-col gap-1.5">
              <label className="text-xs font-medium text-zinc-400 uppercase tracking-wider">
                Введите вашу бизнес-идею
              </label>
              <textarea
                value={text}
                onChange={(e) => { setText(e.target.value); if (status !== 'idle') setStatus('idle') }}
                placeholder={m.placeholder}
                rows={9}
                className="w-full resize-none rounded-xl bg-zinc-900/70 border border-white/10
                  px-4 py-3 text-sm text-zinc-200 placeholder-zinc-600
                  focus:outline-none focus:ring-2 focus:ring-violet-500/50
                  focus:border-violet-500/40 transition-all"
              />
              <p className="text-xs text-zinc-600 text-right">{text.length} симв.</p>
            </div>

            <button
              onClick={handleAnalyze}
              disabled={!canSubmit}
              className="w-full py-3.5 rounded-xl font-semibold text-sm transition-all duration-300
                select-none bg-linear-to-r from-violet-600 to-cyan-600
                hover:from-violet-500 hover:to-cyan-500
                hover:shadow-[0_0_32px_-6px_rgba(139,92,246,0.6)]
                active:scale-[0.98] disabled:opacity-40 disabled:cursor-not-allowed"
            >
              {status === 'loading' ? (
                <span className="flex items-center justify-center gap-2">
                  <svg className="w-4 h-4 animate-spin" viewBox="0 0 24 24" fill="none">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
                  </svg>
                  {m.ctaLoading}
                </span>
              ) : `${m.cta} 🚀`}
            </button>

            {status === 'success' && (
              <div className="flex gap-3 items-start rounded-xl bg-emerald-500/[0.08]
                border border-emerald-500/20 px-4 py-3 animate-fade-up">
                <span className="text-emerald-400 mt-0.5 text-base">✓</span>
                <div>
                  <p className="text-sm font-medium text-emerald-300">Принято в обработку</p>
                  <p className="text-xs text-emerald-600 mt-0.5">{m.successNote}</p>
                </div>
              </div>
            )}

            {status === 'error' && (
              <div className="flex gap-3 items-start rounded-xl bg-red-500/[0.08]
                border border-red-500/20 px-4 py-3 animate-fade-up">
                <span className="text-red-400 mt-0.5 text-base">✗</span>
                <div>
                  <p className="text-sm font-medium text-red-300">Ошибка подключения</p>
                  <p className="text-xs text-red-600 mt-0.5">{errMsg} — убедитесь, что API Gateway запущен на :8000</p>
                </div>
              </div>
            )}

            {/* Pipeline visualization */}
            <div className="pt-4 border-t border-white/5">
              <p className="text-xs text-zinc-600 uppercase tracking-wider font-medium mb-3">Конвейер</p>
              <div className="flex items-center gap-1.5 flex-wrap text-xs text-zinc-500">
                {['💡 Идея', '→', '🐇 RabbitMQ', '→', mode === 'validation' ? '🔍 Reddit' : '🌐 Web Search', '→', '🤖 Gemini', '→', '💾 Postgres'].map((step, i) =>
                  step === '→'
                    ? <span key={i} className="text-zinc-700">{step}</span>
                    : <span key={i} className="bg-zinc-900/80 border border-white/5 rounded-lg px-2 py-1">{step}</span>
                )}
              </div>
            </div>
          </section>

          {/* ── RIGHT: Results ────────────────────────────────────── */}
          <section className="glass-card glass-card-hover rounded-2xl p-6 flex flex-col gap-5 animate-scale-in [animation-delay:100ms]">

            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-xl bg-cyan-500/15 border border-cyan-500/20
                  flex items-center justify-center text-lg">📊</div>
                <div>
                  <h2 className="font-semibold text-white">Результаты анализа</h2>
                  <p className="text-xs text-zinc-500">Живые данные из PostgreSQL</p>
                </div>
              </div>
              <button
                onClick={fetchLeads}
                disabled={leadsLoading}
                className="flex items-center gap-1.5 text-xs text-zinc-400 bg-zinc-900/80
                  border border-white/10 hover:border-violet-500/40 hover:text-zinc-200
                  rounded-full px-3 py-1.5 transition-all duration-300 disabled:opacity-50"
              >
                <span className={`w-1.5 h-1.5 rounded-full ${leadsLoading ? 'bg-amber-400 animate-pulse' : 'bg-emerald-400'}`} />
                {leadsLoading ? 'Загрузка…' : 'Обновить'}
              </button>
            </div>

            {/* Idea cards */}
            <div className="flex flex-col gap-3">
              {leadsLoading && leads.length === 0 ? (
                /* Skeleton */
                Array.from({ length: 3 }).map((_, i) => (
                  <div key={i} className="rounded-xl border border-white/5 bg-white/[0.02] p-4 flex gap-4 animate-pulse">
                    <div className="w-14 h-14 rounded-full bg-white/5 shrink-0" />
                    <div className="flex-1 space-y-2 pt-1">
                      <div className="h-3 bg-white/5 rounded w-2/3" />
                      <div className="h-2.5 bg-white/5 rounded w-1/2" />
                      <div className="h-2.5 bg-white/5 rounded w-3/4" />
                    </div>
                  </div>
                ))
              ) : leads.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-12 text-center gap-3 animate-fade-in">
                  <span className="text-4xl">🔍</span>
                  <p className="text-zinc-400 font-medium">Идей пока нет</p>
                  <p className="text-xs text-zinc-600">{m.emptyHint}</p>
                </div>
              ) : (
                leads.map((lead, i) => (
                  <article
                    key={lead.id}
                    style={{ animationDelay: `${Math.min(i, 8) * 70}ms` }}
                    className="glass-card glass-card-hover rounded-xl p-4 flex gap-4 items-start
                      animate-fade-up transition-all hover:-translate-y-0.5"
                  >
                    <ScoreRing score={lead.ai_score} />
                    <div className="flex-1 min-w-0">

                      {/* Idea title */}
                      <p className="font-bold text-white leading-snug mb-0.5">
                        {lead.idea || lead.company_name}
                      </p>

                      {/* Sentiment label + date */}
                      <div className="flex items-center gap-2 flex-wrap mb-2">
                        <span className={`text-xs font-semibold ${scoreTextColor(lead.ai_score)}`}>
                          {sentimentLabel(lead.ai_score)}
                        </span>
                        <span className="text-zinc-700">·</span>
                        <span className="text-xs text-zinc-600">{formatDate(lead.created_at)}</span>
                      </div>

                      {/* Summary */}
                      {lead.summary && (
                        <p className="text-xs text-zinc-500 italic leading-relaxed mb-3">
                          &ldquo;{lead.summary}&rdquo;
                        </p>
                      )}

                      {/* Reddit source links */}
                      {lead.links && lead.links.length > 0 && (
                        <div className="flex flex-wrap gap-1.5">
                          {lead.links.map((url, idx) => (
                            <a
                              key={idx}
                              href={url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex items-center gap-1 px-2 py-1 rounded-lg
                                bg-white/[0.04] border border-white/10
                                text-zinc-300 text-xs font-medium
                                hover:bg-cyan-500/10 hover:border-cyan-500/40 hover:text-cyan-300
                                hover:shadow-[0_0_16px_-4px_rgba(34,211,238,0.5)]
                                transition-all duration-300"
                            >
                              <ExternalLinkIcon />
                              Источник {idx + 1}
                            </a>
                          ))}
                        </div>
                      )}
                    </div>
                  </article>
                ))
              )}
            </div>

            {/* Sentiment legend */}
            <div className="pt-4 border-t border-white/5">
              <p className="text-xs text-zinc-600 uppercase tracking-wider font-medium mb-2">Отношение рынка</p>
              <div className="flex gap-5 text-xs text-zinc-500">
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-emerald-400" />81–100 В восторге</span>
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-amber-400" />40–80 Спорно</span>
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-red-400" />0–39 Против</span>
              </div>
            </div>
          </section>
        </div>

        <footer className="mt-10 text-center text-xs text-zinc-700">
          LeadPulse AI · FastAPI + RabbitMQ + DuckDuckGo + Gemini + PostgreSQL
        </footer>
      </div>
    </div>
  )
}
