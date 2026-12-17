import { useEffect, useState } from 'react'
import { CheckCircle2, Cpu, KeyRound, RefreshCw, ShieldCheck, Zap } from 'lucide-react'
import { apiGet, apiPatch, apiPost, type AIControlState } from '../api'

interface Props {
  onToast: (msg: string) => void
}

export function AIControlCenter({ onToast }: Props) {
  const [state, setState] = useState<AIControlState | null>(null)
  const [loading, setLoading] = useState(false)
  const [keyInputs, setKeyInputs] = useState<Record<string, string>>({})

  const loadState = async (refresh = false) => {
    setLoading(true)
    try {
      const data = await apiGet<AIControlState>(`/api/ai/providers?refresh=${refresh ? 'true' : 'false'}`)
      setState(data)
    } catch (e) {
      onToast(`Failed to load AI providers: ${String(e)}`)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadState(false)
  }, [])

  const patchAI = async (patch: Record<string, unknown>) => {
    try {
      const updated = await apiPatch<AIControlState>('/api/ai/config', patch)
      setState(updated)
      onToast('AI routing configuration updated')
    } catch (e) {
      onToast(`Failed updating AI config: ${String(e)}`)
    }
  }

  const saveKey = async (provider: string) => {
    const val = (keyInputs[provider] || '').trim()
    try {
      await apiPost(`/api/ai/providers/${provider}/key`, { api_key: val })
      setKeyInputs({ ...keyInputs, [provider]: '' })
      await loadState(false)
      onToast(`Saved ${provider} API key securely to OS credential store`)
    } catch (e) {
      onToast(`Failed saving ${provider} key: ${String(e)}`)
    }
  }

  const testProvider = async (provider: string) => {
    try {
      const res = await apiPost<{ ok: boolean; models_count?: number; error?: string }>(
        `/api/ai/providers/${provider}/test`
      )
      await loadState(false)
      if (res.ok) {
        onToast(`${provider} healthy — discovered ${res.models_count ?? 0} models`)
      } else {
        onToast(`${provider} test failed: ${res.error}`)
      }
    } catch (e) {
      onToast(`Connection test failed: ${String(e)}`)
    }
  }

  const refreshModels = async (provider: string) => {
    try {
      const res = await apiPost<{ ok: boolean; models: unknown[]; error?: string }>(
        `/api/ai/providers/${provider}/models/refresh`
      )
      await loadState(false)
      onToast(res.ok ? `${provider}: ${res.models.length} models refreshed` : `${provider}: ${res.error}`)
    } catch (e) {
      onToast(`Refresh failed: ${String(e)}`)
    }
  }

  if (!state) {
    return <div className="text-xs text-zinc-400 p-4">Loading AI Control Center...</div>
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-white flex items-center gap-2">
            <Cpu className="w-5 h-5 text-sky-400" /> AI Control Center
          </h2>
          <p className="text-xs text-zinc-400 mt-0.5">
            Multi-provider zero-cost routing across Ollama, Groq, OpenRouter, and OpenAI-compatible hosts
          </p>
        </div>
        <button
          onClick={() => loadState(true)}
          disabled={loading}
          className="px-3.5 py-2 rounded-lg bg-zinc-900 border border-zinc-800 hover:border-sky-500/40 text-xs text-zinc-200 flex items-center gap-2"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh All Providers
        </button>
      </div>

      {/* Mode & Zero-Cost Summary Bar */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
        <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-3.5 space-y-1.5">
          <div className="text-[11px] text-zinc-400">Routing Mode</div>
          <select
            value={state.mode}
            onChange={(e) => patchAI({ mode: e.target.value })}
            className="w-full bg-[#08090D] border border-zinc-800 rounded px-2.5 py-1.5 text-xs text-white"
          >
            <option value="hybrid">Intelligent Hybrid</option>
            <option value="local">Local Only (Ollama)</option>
            <option value="groq">Groq Priority</option>
            <option value="openrouter">OpenRouter Priority</option>
          </select>
        </div>

        <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-3.5 flex items-center justify-between">
          <div>
            <div className="text-[11px] text-zinc-400">Zero-Cost Guard</div>
            <div className="text-xs font-semibold text-emerald-400 flex items-center gap-1 mt-1">
              <ShieldCheck className="w-4 h-4" />
              {state.zero_cost_mode ? 'Strict ₹0 Enforced' : 'Paid Permitted'}
            </div>
          </div>
          <input
            type="checkbox"
            checked={state.zero_cost_mode}
            onChange={(e) => patchAI({ zero_cost_mode: e.target.checked, allow_paid_models: !e.target.checked })}
          />
        </div>

        <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-3.5">
          <div className="text-[11px] text-zinc-400">Total Requests / Fallbacks</div>
          <div className="text-lg font-bold text-white mt-0.5">
            {state.usage.total_requests}{' '}
            <span className="text-xs font-normal text-amber-400">({state.usage.fallback_events} fallbacks)</span>
          </div>
        </div>

        <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-3.5">
          <div className="text-[11px] text-zinc-400">Estimated Cost / Tokens</div>
          <div className="text-lg font-bold text-emerald-400 mt-0.5">
            ${state.usage.estimated_cost_usd.toFixed(4)}{' '}
            <span className="text-xs font-normal text-zinc-400">({state.usage.total_tokens.toLocaleString()} tok)</span>
          </div>
        </div>
      </div>

      {/* Provider Cards */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {state.providers.map((prov) => {
          const status = prov.health?.status || 'unknown'
          const badgeCls =
            status === 'healthy'
              ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
              : status === 'cooldown' || status === 'degraded'
                ? 'bg-amber-500/15 text-amber-300 border-amber-500/30'
                : 'bg-zinc-800 text-zinc-400 border-zinc-700'

          return (
            <div key={prov.name} className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4 space-y-3">
              <div className="flex items-center justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-sm font-bold text-white uppercase tracking-wide">{prov.name}</h3>
                    <span className={`text-[10px] px-2 py-0.5 rounded-full border ${badgeCls}`}>{status}</span>
                  </div>
                  <p className="text-[11px] text-zinc-400 mt-0.5">{prov.config.base_url}</p>
                </div>
                <label className="flex items-center gap-1.5 text-xs text-zinc-300">
                  <input
                    type="checkbox"
                    checked={prov.config.enabled}
                    onChange={(e) =>
                      patchAI({ providers: { [prov.name]: { enabled: e.target.checked } } })
                    }
                  />
                  Enabled
                </label>
              </div>

              <div className="grid grid-cols-2 gap-2 text-[11px] bg-[#08090D] rounded-lg p-2.5 border border-zinc-800/60">
                <div>
                  <span className="text-zinc-500">Avg Latency:</span>{' '}
                  <span className="text-zinc-200">{prov.health?.avg_latency_ms ?? 0} ms</span>
                </div>
                <div>
                  <span className="text-zinc-500">Daily Budget:</span>{' '}
                  <span className="text-zinc-200">
                    {prov.daily_requests_used} / {prov.config.daily_request_budget}
                  </span>
                </div>
                <div>
                  <span className="text-zinc-500">Credentials:</span>{' '}
                  <span className={prov.secret.configured ? 'text-emerald-400' : 'text-zinc-400'}>
                    {prov.secret.configured ? `${prov.secret.masked_preview || 'configured'} (${prov.secret.source})` : 'Not set'}
                  </span>
                </div>
                <div>
                  <span className="text-zinc-500">Status Note:</span>{' '}
                  <span className="text-zinc-300">{prov.health?.message || '—'}</span>
                </div>
              </div>

              {/* Default Model Selector */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                <label className="space-y-1">
                  <span className="text-[11px] text-zinc-400">Default Model</span>
                  {prov.models.length > 0 ? (
                    <select
                      value={prov.config.default_model}
                      onChange={(e) =>
                        patchAI({ providers: { [prov.name]: { default_model: e.target.value } } })
                      }
                      className="w-full bg-[#08090D] border border-zinc-800 rounded px-2 py-1.5 text-xs text-white"
                    >
                      {prov.models.map((m) => (
                        <option key={m.id} value={m.id}>
                          {m.id} {m.zero_cost_eligible ? '[$0]' : '[PAID]'} {m.supports_vision ? '[VISION]' : ''}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <input
                      value={prov.config.default_model}
                      onChange={(e) =>
                        patchAI({ providers: { [prov.name]: { default_model: e.target.value } } })
                      }
                      className="w-full bg-[#08090D] border border-zinc-800 rounded px-2 py-1.5 text-xs text-white"
                    />
                  )}
                </label>

                <label className="space-y-1">
                  <span className="text-[11px] text-zinc-400">Daily Request Cap</span>
                  <input
                    type="number"
                    min={10}
                    max={5000}
                    value={prov.config.daily_request_budget}
                    onChange={(e) =>
                      patchAI({
                        providers: { [prov.name]: { daily_request_budget: Number(e.target.value) } },
                      })
                    }
                    className="w-full bg-[#08090D] border border-zinc-800 rounded px-2 py-1.5 text-xs text-white"
                  />
                </label>
              </div>

              {prov.name === 'groq' && (
                <label className="flex items-center gap-2 text-[11px] text-amber-300 bg-amber-500/10 border border-amber-500/20 rounded px-2.5 py-1.5">
                  <input
                    type="checkbox"
                    checked={prov.config.free_tier_confirmed}
                    onChange={(e) =>
                      patchAI({ providers: { groq: { free_tier_confirmed: e.target.checked } } })
                    }
                  />
                  Confirm Groq account uses non-billed Free Tier (required for zero-cost routing)
                </label>
              )}

              {prov.name !== 'ollama' && (
                <div className="flex gap-2">
                  <input
                    type="password"
                    placeholder={`Enter ${prov.name} API key...`}
                    value={keyInputs[prov.name] || ''}
                    onChange={(e) => setKeyInputs({ ...keyInputs, [prov.name]: e.target.value })}
                    className="flex-1 bg-[#08090D] border border-zinc-800 rounded px-2.5 py-1.5 text-xs text-white"
                  />
                  <button
                    onClick={() => saveKey(prov.name)}
                    className="px-3 py-1.5 rounded bg-purple-600 hover:bg-purple-500 text-xs text-white flex items-center gap-1"
                  >
                    <KeyRound className="w-3 h-3" /> Save Key
                  </button>
                </div>
              )}

              <div className="flex items-center justify-between pt-1">
                <div className="flex gap-2">
                  <button
                    onClick={() => testProvider(prov.name)}
                    className="px-2.5 py-1 rounded bg-zinc-900 border border-zinc-700 hover:border-sky-400 text-[11px] text-zinc-200 flex items-center gap-1"
                  >
                    <CheckCircle2 className="w-3 h-3 text-sky-400" /> Test Connection
                  </button>
                  <button
                    onClick={() => refreshModels(prov.name)}
                    className="px-2.5 py-1 rounded bg-zinc-900 border border-zinc-700 hover:border-purple-400 text-[11px] text-zinc-200 flex items-center gap-1"
                  >
                    <RefreshCw className="w-3 h-3" /> Refresh Models ({prov.models.length})
                  </button>
                </div>
                {prov.health?.circuit_open && (
                  <span className="text-[10px] text-red-400 flex items-center gap-1">
                    <Zap className="w-3 h-3" /> Circuit Open
                  </span>
                )}
              </div>
            </div>
          )
        })}
      </div>

      {/* Per-Agent Routing Table */}
      <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4 space-y-3">
        <h3 className="text-sm font-semibold text-white">Per-Agent Intelligent Routing</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="text-zinc-400 border-b border-zinc-800">
                <th className="py-2 pr-3">Agent Role</th>
                <th className="py-2 pr-3">Provider</th>
                <th className="py-2 pr-3">Model Override (optional)</th>
                <th className="py-2 pr-3">Requirements</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(state.agents).map(([agentName, acfg]) => (
                <tr key={agentName} className="border-b border-zinc-800/50">
                  <td className="py-2 pr-3 font-medium text-zinc-200">{agentName}</td>
                  <td className="py-2 pr-3">
                    <select
                      value={acfg.provider}
                      onChange={(e) =>
                        patchAI({ agents: { [agentName]: { provider: e.target.value } } })
                      }
                      className="bg-[#08090D] border border-zinc-800 rounded px-2 py-1 text-xs text-white"
                    >
                      <option value="auto">auto ({state.mode})</option>
                      <option value="groq">groq</option>
                      <option value="openrouter">openrouter</option>
                      <option value="ollama">ollama</option>
                      <option value="openai_compatible">openai_compatible</option>
                    </select>
                  </td>
                  <td className="py-2 pr-3">
                    <input
                      value={acfg.model || ''}
                      placeholder="Auto by capability"
                      onBlur={(e) =>
                        patchAI({ agents: { [agentName]: { model: e.target.value } } })
                      }
                      onChange={(e) => {
                        const updated = { ...state.agents, [agentName]: { ...acfg, model: e.target.value } }
                        setState({ ...state, agents: updated })
                      }}
                      className="bg-[#08090D] border border-zinc-800 rounded px-2 py-1 text-xs text-zinc-200 w-48"
                    />
                  </td>
                  <td className="py-2 pr-3 text-[11px] text-zinc-400">
                    {acfg.require_vision ? 'Vision + ' : ''}
                    {acfg.require_structured_output ? 'Structured JSON' : 'Text'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Fallback History */}
      {state.usage.fallback_history.length > 0 && (
        <div className="rounded-xl bg-[#0F121B] border border-zinc-800/80 p-4 space-y-2">
          <h3 className="text-sm font-semibold text-white">Recent Automatic Fallbacks</h3>
          <div className="space-y-1.5 text-xs">
            {state.usage.fallback_history.map((fh, i) => (
              <div key={i} className="flex justify-between text-zinc-300 bg-[#08090D] px-3 py-1.5 rounded border border-zinc-800/60">
                <span>
                  <strong className="text-amber-300">{fh.agent}</strong>: {fh.from_provider} →{' '}
                  <strong className="text-emerald-300">{fh.to_provider}</strong> ({fh.model})
                </span>
                <span className="text-zinc-500 text-[11px]">{fh.timestamp}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
