// The card every screen is made of: a titled panel, with a count where the title has one.
import type {ReactNode} from 'react'

export function Card({title,count,children}:{title:string, count?:number, children:ReactNode}) {
  return <section className="card"><h2>{title}{count !== undefined && <> <small className="counter">{count}</small></>}</h2>{children}</section>
}
