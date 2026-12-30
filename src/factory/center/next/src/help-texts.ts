// What the help of a screen says (FR-160): one entry per screen, in two to four short sentences: what it shows, where that comes from
// and what one can do there. Only what is true today. A new screen needs its entry here; a test fails without one.
import {unbuilt} from './navigation'

const built:Record<string,string[]> = {
  mission:['This is the whole workspace: what waits for you, every project as a folder, the requirements, the cost and the memory.',
    'The figures come from the records of the projects. The cost is an estimate, not a bill.',
    'Open a folder to go to its project, or choose a node of the memory to read it.'],
  projects:['This lists every registered project and says whether the factory can read its folder.', 'The list is the registry of the factory on this computer.',
    'Choose a project to open it.'],
  'new-project':['Here you give the name, the description and the confidentiality of a new project.',
    'The fields hold what you type, or what a manager has prepared for you.', 'Nothing is sent before you confirm the dialog. A step that needs the terminal is shown as a command.'],
  'general-manager':['This is the conversation with the General Manager about the whole workspace.',
    'Its answers are the words of a model about the records of your projects. Check at the source what matters.',
    'It never signs and never acts by itself: only you confirm an action, in its dialog.'],
  registry:['This lists the agents of the factory: what each one is for, its stage and its model.', 'The list comes from the factory itself, not from a project.',
    'A change to an agent takes effect only after you have approved and merged it.'],
  connections:['This shows what the factory is connected to and whether each connection works.', 'It is what the command factory doctor finds. A key is only named, never shown.',
    'Where something is missing, the step that fixes it stands beside it.'],
  network:['This shows how the records of one project belong together, from a requirement down to the release.', 'It is read from the records of that project.',
    'It is for reading only. Nothing can be changed here.'],
  decisions:['This shows what waits for a decision of yours, with the reason and the evidence, then the latest signatures and the plans.',
    'It is read from the records; inside a project, from those of that project only.',
    'Every decision opens a dialog first, which shows what you would sign.'],
  drafts:['This lists the drafts: an intent on its way to a requirement with its tasks and tests.', 'Each draft is read from its own branch in the repository of the project.',
    'Open one to answer the questions of the drafter, or to approve or reject it.'],
  plans:['This shows the plans with their team, their tasks, the attempts and the budget they have used.',
    'They are read from the records. Whether a plan is running now comes from this server.', 'You can start, pause, resume or approve a plan where its state allows it.'],
  engineering:['This shows the chain of every task of one project, from the intent to the merge.', 'Each link is a record of the project; the page says who signed it and what is missing.',
    'Open a link to read what it holds. Nothing can be changed here.'],
  traceability:['This shows each requirement of one project with its tasks, their tests and what the verification said.',
    'It is read from the records of that project. A requirement without a task is shown as a gap.', 'Choose a task to open its chain.'],
  graph:['This draws the chains of one project as a graph. The table below holds the same records.', 'It is read from the records of that project.',
    'Choose a record, then use Focus to see what it touches or Impact to see what rests on it.'],
  operations:['This shows the work in progress: the open runs, the plans with their budgets and the last stops.',
    'It comes from the records of the projects, from GitHub and from this server. It is read again when something changes.', 'Use it to see whether something is stuck and why.'],
  releases:['This shows the tasks of one project as cards. Each column is a state.', 'The state is read from the records, so no card can be moved by hand.',
    'Choose a card to open the chain of its task.'],
  workflows:['This lists each requirement with its tasks, their stages and their runs.', 'It is read from the records of the projects.', 'Open a task to see its stages and what comes next.'],
  evidence:['This counts for each project how many checks of the verification passed and how many failed.', 'The counts come from the evidence in the records.',
    'Choose a project to see its runs.'],
  activity:['This lists what happened in the projects, the newest first.', 'Every line is a record of a project.', 'It is for reading only.'],
  agents:['This lists the agents that took part in the work of the projects, with their role and their runs.', 'The names come from the records of the runs.',
    'What each agent of the factory is for stands in the Agent Registry.'],
  costs:['This shows the estimated cost of each project in US dollars.', 'It adds up the estimates in the records of the runs. It is not a bill.', 'Choose a project to see its runs.'],
  project:['This is one project: what waits for you, its Operations Manager, its session, its tasks, its runs and its memory.', 'All of it is read from this project alone.',
    'You can write an intent, start a run or act on one. Every action opens a dialog first.'],
  intent:['Here you write in your own words what you want from this project.', 'A drafter makes a requirement, tasks and tests of it. It may ask you questions first.',
    'Nothing is built before you have approved the draft.'],
  session:['This shows whether a session is open for this project, until when, and how many approvals are left.',
    'While a session is open, you can approve on this page what its policy lists.', 'A session is opened in the terminal. You can close it here.']
}

const planned = Object.entries(unbuilt).map(([screen,{source,decision}]) => [screen,['This screen is planned. It does not work yet and shows no data.',
  'Meant for it: ' + source[2] + '.', ...(decision ? ['It waits for a decision: ' + decision + '.'] : [])]])

export const helpTexts:Record<string,string[]> = {...built, ...Object.fromEntries(planned)}
export const NO_SCREEN = ['There is no screen at this address.','Choose one in the navigation.']
