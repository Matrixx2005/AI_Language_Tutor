/** Tự thêm một từ. Từ có sẵn trong danh mục thì không cần gõ nghĩa. */
import { useState, type FormEvent } from 'react'
import { Plus } from 'lucide-react'
import { api } from '../../api/client'
import type { VocabWordRow } from '../../types'
import { toUiError } from '../States'
import { tr } from '../../i18n.ts'

export function AddWordForm({ initialWord = '', needMeaning = false, onAdded }: { initialWord?: string; needMeaning?: boolean; onAdded: (word: VocabWordRow) => void }) {
  const [word, setWord] = useState(initialWord)
  const [meaning, setMeaning] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (busy || !word.trim()) return
    setBusy(true)
    setError('')
    try {
      onAdded(await api.vocabAddWord({ word: word.trim(), meaning_vi: meaning.trim() }))
      setWord('')
      setMeaning('')
    } catch (caught) {
      setError(toUiError(caught).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3" aria-label={tr('Thêm từ của bạn')}>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="field-label">{tr('Từ tiếng Anh')}
          <input className="field-input" value={word} onChange={(e) => setWord(e.target.value)} maxLength={64} autoCapitalize="none" autoComplete="off" spellCheck={false} required />
        </label>
        <label className="field-label">{needMeaning ? tr('Nghĩa tiếng Việt') : tr('Nghĩa tiếng Việt (có thể bỏ trống)')}
          <input className="field-input" value={meaning} onChange={(e) => setMeaning(e.target.value)} maxLength={120} autoComplete="off" required={needMeaning} />
        </label>
      </div>
      {error && <p role="alert" className="text-sm font-semibold text-[var(--wrong-text)]">{error}</p>}
      <button type="submit" disabled={busy || !word.trim()} className="feature-button"><Plus size={18} aria-hidden="true" />{tr('Lưu từ')}</button>
    </form>
  )
}
