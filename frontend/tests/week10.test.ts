import assert from 'node:assert/strict'
import test from 'node:test'
import { pickEnglishVoice } from '../src/lib/speech.ts'

test('pickEnglishVoice ưu tiên giọng tiếng Anh cục bộ (localService=true) và bỏ qua ngôn ngữ khác', () => {
  const voices = [
    { lang: 'vi-VN', localService: true, name: 'Vietnamese Local' },
    { lang: 'en-US', localService: false, name: 'Cloud English' },
    { lang: 'en-GB', localService: true, name: 'Local UK' },
  ]
  const picked = pickEnglishVoice(voices)
  assert.equal(picked?.name, 'Local UK')
  assert.equal(pickEnglishVoice([{ lang: 'vi-VN', localService: true, name: 'VI' }]), null)
})
