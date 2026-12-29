// The drawings of the shell: the mark of the factory and one line drawing per screen, decoration beside a text.
const DRAWINGS = {
  overview:'M4 4h7v9H4zM15 4h5v5h-5zM15 13h5v7h-5zM4 17h7v3H4z',
  projects:'M3 6h6l2 2h10v11H3zM3 11h18',
  decisions:'M4 13l3-8h10l3 8v6H4zM4 13h5l1 3h4l1-3h5',
  drafts:'M5 20l1-5L16 5l4 4L10 19zM14 7l4 4',
  plans:'M4 5h4v4H4zM4 15h4v4H4zM12 7h8M12 17h8M6 9v6',
  workflows:'M3 5h6v5H3zM15 14h6v5h-6zM9 7h5q4 0 4 7',
  evidence:'M12 3l8 3v6q0 6-8 9-8-3-8-9V6zM8 12l3 3 5-6',
  activity:'M3 12h4l3-8 4 16 3-8h4',
  agents:'M5 8h14v11H5zM12 8V4M9 13v2M15 13v2',
  costs:'M4 20V10M10 20V4M16 20v-8M21 20H3',
  session:'M8 15a4 4 0 1 1 3.5-2L20 13v4M16 13v3',
  chat:'M4 5h16v11h-9l-5 4v-4H4z',
  quick:'M13 3L5 14h6l-1 7 9-12h-7z',
  registry:'M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM3 20q0-6 6-6t6 6M16 5h5M16 10h5M18 15h3',
  book:'M4 5q5-2 8 1 3-3 8-1v14q-5-2-8 1-3-3-8-1zM12 6v14',
  chart:'M4 4v16h16M7 15l4-5 3 3 5-7',
  link:'M9 7H7a5 5 0 0 0 0 10h2M15 7h2a5 5 0 0 1 0 10h-2M8 12h8',
  engineering:'M4 13h7v7H4zM13 13h7v7h-7zM8 4h8v7H8z',
  repeat:'M4 11a8 8 0 0 1 14-5l2 2M20 3v5h-5M20 13a8 8 0 0 1-14 5l-2-2M4 21v-5h5',
  board:'M4 5h4v14H4zM10 5h4v9h-4zM16 5h4v6h-4z',
  layers:'M12 3l9 5-9 5-9-5zM3 13l9 5 9-5',
  settings:'M4 7h9M17 7h3M4 17h3M11 17h9M13 5v4M7 15v4'
}
export type Drawing = keyof typeof DRAWINGS

export function Icon({of}:{of:Drawing}) {
  return <svg className="icon" viewBox="0 0 24 24" aria-hidden="true"><path d={DRAWINGS[of]}/></svg>
}

export function Mark() {
  return <svg className="logo" viewBox="0 0 34 34" aria-hidden="true"><path d="M1 4h32l-4 6H5zm5.5 9H27l-4 6H10.5zM12 22h9l-4.5 8z"/></svg>
}
