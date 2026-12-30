// What the tests share: the fixtures of the contract, a fetch that answers them, and a rendering in the DOM of happy-dom.
import {existsSync,readFileSync} from 'node:fs'
import {act,type ReactNode} from 'react'
import {QueryClientProvider,notifyManager} from '@tanstack/react-query'
import {createRoot} from 'react-dom/client'
import {vi} from 'vitest'
import {newCache} from './data'

export const folder = '../../../../docs/03-architecture/spec/command-center/'
;(globalThis as {IS_REACT_ACT_ENVIRONMENT?:boolean}).IS_REACT_ACT_ENVIRONMENT = true

export function fixture(name:string) {
  return JSON.parse(readFileSync(folder + 'fixtures/' + name + '.json','utf8'))
}

const RESOURCES:[pattern:RegExp, resource:string, usual?:string][] = [[/^overview$/,'overview'], [/^inbox$/,'inbox'], [/^portfolio$/,'portfolio'], [/^projects$/,'projects'],
  [/^proposals$/,'proposals'], [/^projects\/[^/]+\/session$/,'session'], [/^projects\/[^/]+\/plans$/,'plans'],
  [/^projects\/[^/]+\/workflow$/,'workflow'], [/^projects\/[^/]+\/lifecycle$/,'lifecycle'], [/^projects\/[^/]+\/chains\/[^/]+$/,'chain'], [/^projects\/[^/]+$/,'project'], [/^plans\/[^/]+\/live$/,'plan-live'],
  [/^projects\/[^/]+\/drafts$/,'drafts'], [/^projects\/[^/]+\/drafts\/[^/]+$/,'draft'],
  [/^memory$/,'memory'], [/^projects\/[^/]+\/memory$/,'memory','project'], [/^manager$/,'conversation'], [/^projects\/[^/]+\/manager$/,'conversation','operations'],
  [/^projects\/[^/]+\/network$/,'network'], [/^projects\/[^/]+\/network\/[^/]+$/,'network-node','requirement'], [/^agent-registry$/,'agent-registry'], [/^settings$/,'settings']]
export type Cases = Record<string,string|((project:string) => string)>

// The fixture a GET of the mock server would answer, `cases` naming the case per resource (a function: per project).
export function fixtureFor(url:string, cases:Cases = {}) {
  const path = url.replace(/^\/v0\//,'').split('?')[0]
  const found = RESOURCES.find(([pattern]) => pattern.test(path))
  if (!found) return failure('route_unknown', 'no resource at ' + path)
  const chosen = cases[found[1]] ?? found[2] ?? 'normal'
  const name = found[1] + '.' + (typeof chosen === 'function' ? chosen(path.split('/')[1]) : chosen)
  return existsSync(folder + 'fixtures/' + name + '.json') ? fixture(name) : failure('fixture_unknown', 'no fixture ' + name)
}

export function failure(code:string, text:string, next:unknown = null) {
  return {schema:'factory/command-center/0', resource:'', outcome:'usage', data:{}, next, error:{code,text}, derived:{source:'mock'}}
}

export type Call = {url:string, init?:RequestInit}
type Answer = unknown | {status:number, body:unknown}

// A fetch of the tests: `answer` gives the body, or {status, body}; every call is recorded.
export function serve(answer:(url:string, init?:RequestInit) => Answer) {
  const calls:Call[] = []
  vi.stubGlobal('fetch', vi.fn(async (url:string, init?:RequestInit) => {
    calls.push({url,init})
    const given = answer(url,init)
    const {status,body} = given && typeof given === 'object' && 'status' in given && 'body' in given ?
      given as {status:number, body:unknown} : {status:200, body:given}
    return {ok:status < 400, status, json:async () => body}
  }))
  return calls
}

export const posts = (calls:Call[]) => calls.filter(call => call.init?.method === 'POST')
export const header = (call:Call, name:string) => (call.init?.headers as Record<string,string>)[name]

notifyManager.setScheduler(queueMicrotask)                  // an answer is drawn without a timer: some tests stop the clock
let cache = newCache()

// What an event of the stream does to a screen that is drawn without the shell.
export const again = async () => { await act(async () => { cache.invalidateQueries() }); await flush() }

export async function render(element:ReactNode) {
  cache = newCache()
  const container = document.createElement('div')
  document.body.append(container)
  const root = createRoot(container)
  await act(async () => root.render(<QueryClientProvider client={cache}>{element}</QueryClientProvider>))
  await flush()
  return {container, text:() => container.textContent ?? '', unmount:() => act(() => root.unmount())}
}

// Lets the answers of fetch arrive and React draw them (microtasks only; timers are advanced by the test).
export async function flush() {
  await act(async () => { for (let turn = 0; turn < 8; turn++) await Promise.resolve() })
}

export function click(node:Element|null) {
  if (!node) throw Error('nothing to click')
  return act(async () => { (node as HTMLElement).click() })
}

export function type(node:Element|null, value:string) {
  if (!node) throw Error('nothing to type in')
  const setter = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(node),'value')!.set!
  return act(async () => { setter.call(node,value); node.dispatchEvent(new Event('input',{bubbles:true})) })
}

export function button(container:Element, label:string) {
  return [...container.querySelectorAll('button')].find(node => node.textContent?.trim() === label) ?? null
}

export const dialog = () => document.querySelector('[role=dialog]')
