// One question to a manager and what became of it (FR-197): sent without a dialog, because it signs nothing and changes nothing of a
// project, then followed as a job. It lives in the cache and not in the screen, so that it is still there when somebody comes back.
import {useEffect} from 'react'
import {skipToken,useQuery,useQueryClient} from '@tanstack/react-query'
import type {Conversation} from '../generated/conversation'
import type {Envelope} from '../generated/envelope'
import {operations,type Op} from './actions'
import {answered,followJob,isStarted,post} from './data'
import {useRefresh} from './shared'

export type Turn = Conversation['turns'][number]
// `asking` without a question: one that was asked before, from another window or before a reload.
export type Exchange = {state:'asking', question?:string, since?:number, resource?:string} | {state:'answered', turn:Turn} |
  {state:'failed', question?:string, problem:Envelope}

const silent = (text:string):Envelope => ({schema:'factory/command-center/0', resource:'action', outcome:'platform', data:{}, next:null,
  error:{code:'no_answer', text}, derived:{}})

export function useExchange(op:Op, project?:string) {
  const cache = useQueryClient(), refresh = useRefresh(), key = ['exchange',project ?? '']
  const {data:now} = useQuery<Exchange|null>({queryKey:key, queryFn:skipToken, initialData:null, gcTime:Infinity})
  const hold = (next:Exchange|null) => cache.setQueryData<Exchange|null>(key,next)
  const {question,since,resource} = now?.state === 'asking' ? now : {}
  useEffect(() => resource === undefined ? undefined : followJob(resource,({state,started,answer}) => {
    if (state === 'running') { if (!since && started) hold({state:'asking', since:Date.parse(started), resource}); return }
    const said = (answer as Envelope|null) ?? silent('the job ended without an answer')
    hold(answered(said) ? {state:'answered', turn:(said.data as {turn:Turn}).turn} : {state:'failed', question, problem:said})
    refresh()
  }),[resource])

  // True once the server took the question. While another one is answered it takes none (`job_running`): then that one is followed.
  async function ask(question:string) {
    const asking = {state:'asking', question, since:Date.now()} as const
    hold(asking)
    const answer = await post(operations[op].path({project}),{question}).catch(() => silent('the local server does not answer; the question was not sent'))
    if (isStarted(answer)) { hold({...asking, resource:answer.resource}); return true }
    const earlier = answer.error?.code === 'job_running' && answer.next && 'action' in answer.next && /\/v0\/jobs\/[\w-]+/.exec(answer.next.action)?.[0]
    hold(earlier ? {state:'asking', resource:earlier} : {state:'failed', question, problem:answer})
    return false
  }
  return {now, ask, forget:() => hold(null)}
}
