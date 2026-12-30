// A mark that says in a word what something is, and in a tooltip what the word means: by pointer and by keyboard (QR-024).
import * as Tooltip from '@radix-ui/react-tooltip'
import type {ReactNode} from 'react'

export function Mark({className,id,means,children}:{className:string, id?:string, means:string, children:ReactNode}) {
  return <Tooltip.Provider><Tooltip.Root>
    <Tooltip.Trigger asChild><span className={className} id={id} tabIndex={0}>{children}</span></Tooltip.Trigger>
    <Tooltip.Portal><Tooltip.Content className="tooltip" sideOffset={6} collisionPadding={8}>{means}</Tooltip.Content></Tooltip.Portal>
  </Tooltip.Root></Tooltip.Provider>
}
