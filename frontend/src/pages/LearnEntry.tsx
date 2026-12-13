/** Tuần 14: link cũ /learn?exercise=<id> (bước "Bài hôm nay", dấu trang) → màn làm bài /lesson?exercise=<id>. */
import { Navigate, useSearchParams } from 'react-router-dom'
import { lessonPathForExercise } from '../lib/lessonSession'
import { LearnPage } from './LearnPage'

export function LearnEntry() {
  const [params] = useSearchParams()
  const exercise = params.get('exercise')
  return exercise ? <Navigate to={lessonPathForExercise(exercise)} replace /> : <LearnPage />
}
