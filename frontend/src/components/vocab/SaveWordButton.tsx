/** Nút "Lưu từ" đặt cạnh một từ ở nơi khác (gia sư, gói bài). Thiếu nghĩa thì mở ô nhập nghĩa ngay tại chỗ. */
import { useState } from 'react'
import { BookmarkCheck, BookmarkPlus } from 'lucide-react'
import { api, ApiRequestError } from '../../api/client'
import { toUiError } from '../States'
import { AddWordForm } from './AddWordForm'
import { tr } from '../../i18n.ts'

export function SaveWordButton({ word, meaning = '' }: { word: string; meaning?: string }) {
  const [state, setState] = useState<'idle' | 'busy' | 'saved' | 'ask'>('idle')
  const [error, setError] = useState('')

  async function save() {
    setState('busy')
    setError('')
    try {
      await api.vocabAddWord({ word, meaning_vi: meaning })
      setState('saved')
    } catch (caught) {
      const code = caught instanceof ApiRequestError ? caught.code : ''
      if (code === 'vocab_word_exists') return setState('saved')
      if (code === 'vocab_meaning_required') return setState('ask')
      setError(toUiError(caught).message)
      setState('idle')
    }
  }

  if (state === 'ask') return <AddWordForm initialWord={word} needMeaning onAdded={() => setState('saved')} />
  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <button type="button" onClick={() => void save()} disabled={state !== 'idle'} className="ghost-button" aria-label={state === 'saved' ? tr('Đã lưu từ {0}', word) : tr('Lưu từ {0} vào Từ vựng', word)}>
        {state === 'saved' ? <BookmarkCheck size={17} aria-hidden="true" /> : <BookmarkPlus size={17} aria-hidden="true" />}
        {state === 'saved' ? tr('Đã lưu') : tr('Lưu từ')}
      </button>
      {error && <span role="alert" className="text-sm font-semibold text-[var(--wrong-text)]">{error}</span>}
    </span>
  )
}
