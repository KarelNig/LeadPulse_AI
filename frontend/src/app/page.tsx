'use client'

import { useEffect, useState } from 'react'

// ── Types ────────────────────────────────────────────────────────────

type Status = 'idle' | 'loading' | 'success' | 'error'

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

// ── Sentiment helpers ────────────────────────────────────────────────

function sentimentLabel(s: number) {
  if (s > 80) return 'Рынок в восторге 🔥'
  if (s >= 40) return 'Спорное мнение 🤔'
  return 'Рынок против 🛑'
}

function scoreTextColor(s: number) {
  if (s > 80) return 'text-emerald-400'
  if (s >= 40) return 'text-yellow-400'
  return 'text-red-400'
}

function scoreStroke(s: number) {
  if (s > 80) return 'stroke-emerald-400'
  if (s >= 40) return 'stroke-yellow-400'
  return 'stroke-red-400'
}

function scoreBorder(s: number) {
  if (s > 80) return 'border-emerald-500/40 shadow-lg shadow-emerald-500/10'
  if (s >= 40) return 'border-yellow-500/40 shadow-lg shadow-yellow-500/10'
  return 'border-red-500/30 shadow-lg shadow-red-500/10'
}

function scoreGradient(s: number) {
  if (s > 80) return 'from-emerald-950/60 to-gray-900/40'
  if (s >= 40) return 'from-yellow-950/50 to-gray-900/40'
  return 'from-red-950/40 to-gray-900/40'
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
          className={scoreStroke(score)}
        />
      </svg>
      <span className={`text-sm font-bold ${scoreTextColor(score)}`}>{score}</span>
    </div>
  )
}

// ── Reddit icon ──────────────────────────────────────────────────────

function RedditIcon() {
  return (
    <svg className="w-3.5 h-3.5" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
      <circle cx="10" cy="10" r="10" fill="#FF4500" />
      <path fill="white" d="M16.67 10a1.46 1.46 0 0 0-2.47-1 7.12 7.12 0 0 0-3.85-1.23l.65-3.08 2.13.45a1 1 0 1 0 .28-.68l-2.38-.5a.26.26 0 0 0-.31.2l-.73 3.44a7.14 7.14 0 0 0-3.89 1.22 1.46 1.46 0 1 0-1.61 2.39 2.87 2.87 0 0 0 0 .44c0 2.24 2.61 4.06 5.83 4.06s5.83-1.82 5.83-4.06a2.87 2.87 0 0 0 0-.44 1.46 1.46 0 0 0 .43-1.21zM7.27 11a1 1 0 1 1 1 1 1 1 0 0 1-1-1zm5.58 2.65a3.55 3.55 0 0 1-2.85.86 3.55 3.55 0 0 1-2.85-.86.19.19 0 0 1 .27-.27 3.2 3.2 0 0 0 2.58.73 3.2 3.2 0 0 0 2.58-.73.19.19 0 0 1 .27.27zm-.16-1.65a1 1 0 1 1 1-1 1 1 0 0 1-1 1z" />
    </svg>
  )
}

// ── Main dashboard ───────────────────────────────────────────────────

export default function Dashboard() {
  const [text, setText] = useState('')
  const [status, setStatus] = useState<Status>('idle')
  const [errMsg, setErrMsg] = useState('')

  const [leads, setLeads] = useState<Lead[]>([])
  const [leadsLoading, setLeadsLoading] = useState(true)

  const canSubmit = text.trim().length > 0 && status !== 'loading'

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
        body: JSON.stringify({ source: 'web', idea: text }),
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
    <div className="min-h-screen bg-gray-950 text-white">

      {/* Ambient background orbs */}
      <div className="fixed inset-0 pointer-events-none overflow-hidden" aria-hidden="true">
        <div className="absolute -top-40 -left-40 w-[520px] h-[520px] rounded-full bg-violet-700/10 blur-3xl" />
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-96 h-96 rounded-full bg-blue-700/5 blur-3xl" />
        <div className="absolute -bottom-40 -right-40 w-[520px] h-[520px] rounded-full bg-cyan-700/10 blur-3xl" />
      </div>

      <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10">

        {/* ── Header ──────────────────────────────────────────────── */}
        <header className="mb-12 text-center">
          <div className="inline-flex items-center gap-2 mb-6 px-4 py-1.5 rounded-full
            bg-violet-500/10 border border-violet-500/20 text-violet-300 text-sm font-medium">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
            AI‑агент активен
          </div>

          <h1 className="text-5xl sm:text-6xl font-black tracking-tight mb-4">
            <span className="bg-linear-to-r from-violet-400 via-blue-400 to-cyan-400 bg-clip-text text-transparent">
              LeadPulse
            </span>
            <span className="text-white"> AI</span>
          </h1>

          <p className="text-lg text-gray-400 max-w-xl mx-auto leading-relaxed">
            Валидация бизнес-идей через{' '}
            <span className="text-white font-medium">реальные обсуждения Reddit</span>
            {' '}— Gemini анализирует настроение рынка и возвращает живые источники.
          </p>

          <div className="flex justify-center gap-10 mt-8">
            {[
              { val: String(leads.length || '…'), lbl: 'идей проверено' },
              { val: 'Reddit',                    lbl: 'источник данных' },
              { val: 'Gemini',                    lbl: 'модель AI' },
            ].map((s) => (
              <div key={s.lbl} className="text-center">
                <p className="text-2xl font-bold text-white">{s.val}</p>
                <p className="text-xs text-gray-500 mt-0.5">{s.lbl}</p>
              </div>
            ))}
          </div>
        </header>

        {/* ── Two-column grid ──────────────────────────────────────── */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">

          {/* ── LEFT: Input ───────────────────────────────────────── */}
          <section className="rounded-2xl bg-white/[0.03] border border-white/[0.08]
            backdrop-blur-sm p-6 flex flex-col gap-5">

            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-xl bg-violet-500/15 flex items-center justify-center text-lg">💡</div>
              <div>
                <h2 className="font-semibold text-white">Market Validation</h2>
                <p className="text-xs text-gray-500">Reddit · DuckDuckGo · Gemini</p>
              </div>
            </div>

            <div className="flex flex-col gap-1.5">
              <label className="text-xs font-medium text-gray-400 uppercase tracking-wider">
                Введите вашу бизнес-идею
              </label>
              <textarea
                value={text}
                onChange={(e) => { setText(e.target.value); if (status !== 'idle') setStatus('idle') }}
                placeholder="Пример: Создание ИИ-агентов для замены UI/UX дизайнеров..."
                rows={9}
                className="w-full resize-none rounded-xl bg-gray-900/70 border border-white/[0.08]
                  px-4 py-3 text-sm text-gray-200 placeholder-gray-600
                  focus:outline-none focus:ring-2 focus:ring-violet-500/50
                  focus:border-violet-500/40 transition-all"
              />
              <p className="text-xs text-gray-600 text-right">{text.length} симв.</p>
            </div>

            <button
              onClick={handleAnalyze}
              disabled={!canSubmit}
              className="w-full py-3.5 rounded-xl font-semibold text-sm transition-all duration-150
                select-none bg-linear-to-r from-violet-600 to-cyan-600
                hover:from-violet-500 hover:to-cyan-500 hover:shadow-lg hover:shadow-violet-500/25
                active:scale-[0.98] disabled:opacity-40 disabled:cursor-not-allowed"
            >
              {status === 'loading' ? (
                <span className="flex items-center justify-center gap-2">
                  <svg className="w-4 h-4 animate-spin" viewBox="0 0 24 24" fill="none">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
                  </svg>
                  Анализирую рынок…
                </span>
              ) : 'Анализировать рынок 🚀'}
            </button>

            {status === 'success' && (
              <div className="flex gap-3 items-start rounded-xl bg-emerald-500/[0.08] border border-emerald-500/20 px-4 py-3">
                <span className="text-emerald-400 mt-0.5 text-base">✓</span>
                <div>
                  <p className="text-sm font-medium text-emerald-300">Принято в обработку</p>
                  <p className="text-xs text-emerald-700 mt-0.5">Gemini ищет обсуждения на Reddit → результат появится через ~4 сек</p>
                </div>
              </div>
            )}

            {status === 'error' && (
              <div className="flex gap-3 items-start rounded-xl bg-red-500/[0.08] border border-red-500/20 px-4 py-3">
                <span className="text-red-400 mt-0.5 text-base">✗</span>
                <div>
                  <p className="text-sm font-medium text-red-300">Ошибка подключения</p>
                  <p className="text-xs text-red-700 mt-0.5">{errMsg} — убедитесь, что API Gateway запущен на :8000</p>
                </div>
              </div>
            )}

            {/* Pipeline visualization */}
            <div className="pt-4 border-t border-white/5">
              <p className="text-xs text-gray-600 uppercase tracking-wider font-medium mb-3">Конвейер</p>
              <div className="flex items-center gap-1.5 flex-wrap text-xs text-gray-500">
                {['💡 Идея', '→', '🐇 RabbitMQ', '→', '🔍 Reddit', '→', '🤖 Gemini', '→', '💾 Postgres'].map((step, i) =>
                  step === '→'
                    ? <span key={i} className="text-gray-700">{step}</span>
                    : <span key={i} className="bg-gray-800/60 rounded-lg px-2 py-1">{step}</span>
                )}
              </div>
            </div>
          </section>

          {/* ── RIGHT: Results ────────────────────────────────────── */}
          <section className="rounded-2xl bg-white/[0.03] border border-white/[0.08]
            backdrop-blur-sm p-6 flex flex-col gap-5">

            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-xl bg-cyan-500/15 flex items-center justify-center text-lg">📊</div>
                <div>
                  <h2 className="font-semibold text-white">Результаты анализа</h2>
                  <p className="text-xs text-gray-500">Живые данные из PostgreSQL</p>
                </div>
              </div>
              <button
                onClick={fetchLeads}
                disabled={leadsLoading}
                className="flex items-center gap-1.5 text-xs text-gray-500 bg-gray-800/50
                  hover:bg-gray-700/50 rounded-full px-3 py-1 transition-colors disabled:opacity-50"
              >
                <span className={`w-1.5 h-1.5 rounded-full ${leadsLoading ? 'bg-yellow-400 animate-pulse' : 'bg-emerald-400'}`} />
                {leadsLoading ? 'Загрузка…' : 'Обновить'}
              </button>
            </div>

            {/* Idea cards */}
            <div className="flex flex-col gap-3">
              {leadsLoading && leads.length === 0 ? (
                /* Skeleton */
                Array.from({ length: 3 }).map((_, i) => (
                  <div key={i} className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-4 flex gap-4 animate-pulse">
                    <div className="w-14 h-14 rounded-full bg-white/5 shrink-0" />
                    <div className="flex-1 space-y-2 pt-1">
                      <div className="h-3 bg-white/5 rounded w-2/3" />
                      <div className="h-2.5 bg-white/5 rounded w-1/2" />
                      <div className="h-2.5 bg-white/5 rounded w-3/4" />
                    </div>
                  </div>
                ))
              ) : leads.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-12 text-center gap-3">
                  <span className="text-4xl">🔍</span>
                  <p className="text-gray-400 font-medium">Идей пока нет</p>
                  <p className="text-xs text-gray-600">Введите первую идею — AI-агент найдёт обсуждения на Reddit и покажет настроение рынка</p>
                </div>
              ) : (
                leads.map((lead) => (
                  <article
                    key={lead.id}
                    className={`rounded-xl border bg-linear-to-br ${scoreGradient(lead.ai_score)}
                      ${scoreBorder(lead.ai_score)} p-4 flex gap-4 items-start
                      transition-transform hover:scale-[1.01]`}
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
                        <span className="text-gray-700">·</span>
                        <span className="text-xs text-gray-600">{formatDate(lead.created_at)}</span>
                      </div>

                      {/* Summary */}
                      {lead.summary && (
                        <p className="text-xs text-gray-500 italic leading-relaxed mb-3">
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
                                bg-orange-500/10 border border-orange-500/20
                                text-orange-300 text-xs font-medium
                                hover:bg-orange-500/20 hover:border-orange-500/40
                                transition-colors"
                            >
                              <RedditIcon />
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
              <p className="text-xs text-gray-600 uppercase tracking-wider font-medium mb-2">Отношение рынка</p>
              <div className="flex gap-5 text-xs text-gray-500">
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-emerald-400" />81–100 В восторге</span>
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-yellow-400" />40–80 Спорно</span>
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-red-400" />0–39 Против</span>
              </div>
            </div>
          </section>
        </div>

        <footer className="mt-10 text-center text-xs text-gray-700">
          LeadPulse AI · FastAPI + RabbitMQ + DuckDuckGo + Gemini + PostgreSQL
        </footer>
      </div>
    </div>
  )
}
