export const actions = {
  intent: ['Describe a change','Draft a task','answers'],
  answers: ['Who will use this and what should they be able to do?','Prepare draft','approve'],
  approve: ['Review the task and acceptance test','Approve draft','run'],
  reject: ['What should change in the draft?','Request revision','approve'],
  run: ['Task approved · ready to start','Run task','review'],
  review: ['Run complete · 12 checks passed','Approve change','merge'],
  merge: ['Change approved · add it to the main branch','Merge change','done'],
  done: ['Change merged','Start another task','intent'],
  decide: ['Retry a blocked run','Record retry decision','done'],
  init: ['Set up the current repository','Set up project','done'],
  add: ['Register a local folder','Add project','done'],
  remove: ['Forget a project without deleting files','Remove project','done'],
  doctor: ['Check this project and its tools','Check setup','done'],
  open: ['Grant limited signing authority','Open session','done'],
  close: ['End signing authority','Close session','done'],
  shipped: ['Verify replaced factory files','Check shipped files','done'],
  pause: ['Pause a plan: nothing of it starts or merges until it is resumed','Pause plan','done'],
  resume: ['Resume a paused plan','Resume plan','done']
} as const
export type Step = keyof typeof actions

export async function simulate(step:Step, body:{task:string,text:string}, signal:AbortSignal) {
  await new Promise<void>((resolve,reject) => {
    const timer = setTimeout(resolve,step === 'run' ? 1600 : 550)
    signal.addEventListener('abort',() => {
      clearTimeout(timer)
      reject(signal.reason)
    },{once:true})
  })
  signal.throwIfAborted()
  return {next:actions[step][2], message:actions[step][1] + ' · simulated for ' + body.task}
}
